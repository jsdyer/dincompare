"""Read the Nova Scotia vendor workbook and join its drug rows to exact federal DINs."""
from collections import defaultdict
import datetime as dt
import gzip
import hashlib
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile

SOURCE = 'https://www.novascotia.ca/documents/pharmacare-programs-formulary'
WORKBOOK = 'https://www.novascotia.ca/sites/default/files/documents/1-1212/excel-format-formulary-vendors-en.xlsx'
PDF = 'https://www.novascotia.ca/sites/default/files/documents/1-3839/formulary-en.pdf'
CAPTURE = 'nova-scotia.json.gz'
PLAN_CODES = {
    'S': "Seniors’ Pharmacare",
    'F': "Family Pharmacare, Community Services Pharmacare and Under 65–Long Term Care Pharmacare",
    'C': "Drug Assistance for Cancer Patients",
    'D': "Diabetes Assistance Program",
    'G': "Sensor-based Glucose Monitoring Program",
    'E': "Exception status applies. See Appendix III for the criteria.",
}
EMPTY_BENEFIT = "The DIN has a formulary row with a blank benefit field. The province defines this as no benefit under the programs in this formulary for this entry."
NO_MATCH = "No Nova Scotia row matched this DIN in the saved edition. Check the provincial formulary for current information."
FOOTNOTE = "An asterisk marks a source note. Look up the exact DIN in the official PDF for its wording."
HEADERS = {'A': 'ATC', 'B': 'Interchangeable Category Name', 'C': 'DIN', 'D': 'Product Description', 'G': 'Benefit Status'}


def workbook_rows(content):
    with zipfile.ZipFile(io.BytesIO(content)) as workbook:
        sheets = ET.fromstring(workbook.read('xl/workbook.xml')).find('{*}sheets')
        matching = [(sheet, re.fullmatch(r'NS Formulary\s*-\s*([A-Za-z]+ \d{4})', sheet.get('name', ''))) for sheet in sheets]
        choices = [(sheet, match[1]) for sheet, match in matching if match]
        if len(choices) != 1:
            raise ValueError('Expected one dated NS Formulary drug worksheet')
        sheet, name = choices[0]
        edition = dt.datetime.strptime(name, '%B %Y').strftime('%Y-%m')
        rel_id = sheet.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']
        rels = ET.fromstring(workbook.read('xl/_rels/workbook.xml.rels'))
        target = next(rel.attrib['Target'] for rel in rels if rel.get('Id') == rel_id)
        if not re.fullmatch(r'worksheets/sheet\d+\.xml', target):
            raise ValueError('Unexpected Nova Scotia worksheet target')
        strings = [''.join(t.text or '' for t in item.findall('.//{*}t')) for item in ET.fromstring(workbook.read('xl/sharedStrings.xml'))]
        sheet_rows = ET.fromstring(workbook.read('xl/' + target)).find('{*}sheetData')
        rows = []
        for row in sheet_rows:
            values = {}
            for cell in row:
                col = re.fullmatch(r'([A-Z]+)\d+', cell.attrib['r'])[1]
                value = cell.findtext('{*}v')
                if value is not None:
                    values[col] = (strings[int(value)] if cell.get('t') == 's' else value).strip()
            if values:
                rows.append(values)
    if any(rows[0].get(col) != name for col, name in HEADERS.items()):
        raise ValueError('Nova Scotia drug workbook columns changed')
    return edition, rows[1:]


def capture(content, valid, checked_at):
    edition, rows = workbook_rows(content)
    records = {}
    excluded = 0
    for row in rows:
        raw = row.get('C', '')
        if not raw:  # Free-standing note, not an identified product.
            if row.get('G') or row.get('H'):
                raise ValueError('Unidentified Nova Scotia drug row')
            continue
        if not re.fullmatch(r'\d{1,8}', raw):
            raise ValueError('Unexpected Nova Scotia DIN/PIN field')
        din = raw.zfill(8)
        if din not in valid:
            excluded += 1
            continue
        benefit = row.get('G', '')
        if not re.fullmatch(r'[SFCDGE]+\*?|', benefit) or not row.get('D'):
            raise ValueError('Unrecognized Nova Scotia benefit code or missing product')
        drug = valid[din]
        record = records.setdefault(din, dict(brand=drug['brand_name'], company=drug['company_name'], drug_code=drug['drug_code'], rows=[]))
        record['rows'].append(dict(product=row['D'], category=row.get('B', ''), atc=row.get('A', ''), benefit=benefit))
    if len(records) < 5000 or not any(r['benefit'] for v in records.values() for r in v['rows']):
        raise ValueError('Nova Scotia drug capture unexpectedly small or empty')
    status = dict(ns_edition=edition, ns_checked_at=checked_at, ns_dins=len(records),
                  ns_non_din_rows_excluded=excluded, ns_sha256=hashlib.sha256(content).hexdigest(),
                  ns_workbook=WORKBOOK, ns_formulary=SOURCE, ns_pdf=PDF, ns_plan_codes=PLAN_CODES,
                  ns_blank=EMPTY_BENEFIT, ns_no_match=NO_MATCH, ns_footnote=FOOTNOTE)
    return dict(status=status, records=records)


def save_capture(path, data):
    content = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    path.write_bytes(gzip.compress(content, mtime=0))


def join_coverage(data):
    """Merge each separate provincial snapshot into the existing browser shards."""
    for key, name in [("ns", CAPTURE), ("sk", "sk.json.gz"), ("nb", "nb.json.gz")]:
        join_snapshot(data, key, data.parent / name)


def join_snapshot(data, key, source):
    snapshot = json.loads(gzip.decompress(source.read_bytes()))
    index_file = data / 'index.json'
    index = {r['din']: r for r in json.loads(index_file.read_text())}
    by_prefix = defaultdict(dict)
    for din, entry in snapshot['records'].items():
        by_prefix[din[:3]][din] = entry
    for prefix, entries in by_prefix.items():
        path = data / (prefix + '.json')
        records = json.loads(path.read_text()) if path.exists() else {}
        for din, entry in entries.items():
            identity = {key: entry[key] for key in ('brand', 'company', 'drug_code')}
            record = records.setdefault(din, dict(din=din, **identity, bc=[], on=None))
            record[key] = entry['rows']
            row = index.setdefault(din, dict(din=din, brand=record['brand'], company=record['company'], generic=''))
            terms = {value for r in entry['rows'] for value in (r.get('product'), r.get('category')) if value}
            if terms:
                row[key+'_terms'] = ' · '.join(sorted(terms))
        path.write_text(json.dumps(records, ensure_ascii=False, separators=(',', ':')) + '\n')
    index_file.write_text(json.dumps([index[k] for k in sorted(index)], ensure_ascii=False, separators=(',', ':')) + '\n')
    status_file = data / 'status.json'
    status = json.loads(status_file.read_text())
    status.update(snapshot['status'], record_count=len(index))
    status_file.write_text(json.dumps(status, indent=2) + '\n')
    source.unlink()
