"""Exact federal DIN matches from Saskatchewan's text file and NB's PDF tables."""
import datetime as dt
import gzip
import hashlib
import json
import re
import subprocess
from urllib.error import URLError

from nova_scotia import save_capture

SK_HOST = 'https://formulary.drugplan.ehealthsask.ca'
SK = SK_HOST + '/FixedWidthFormat'
NB = 'https://www.gnb.ca/en/topic/health-wellness/nb-drug-plans/drug-plans-formulary.html'
PDF = 'https://www.gnb.ca/content/dam/GNB3/t/hw-sme/nb-drug-plans/docs/drug-plans-formulary.pdf'
NAMES = {'sk': 'Saskatchewan', 'nb': 'New Brunswick'}
GROUPS = dict(A='Seniors', B='Cystic fibrosis', C='Correctional services', D='New Brunswick Drug Plan',
              E='Adult residential facilities', F='Social development clients', G='Children in care and special needs children',
              H='Multiple sclerosis', I='Public health', J='Medical abortion', P='Tuberculosis', R='Organ transplant',
              T='Growth hormone deficiency', U='HIV/AIDS', V='Nursing home residents', W='Extra-Mural Program')


def one(pattern, text):
    hits = re.findall(pattern, text, re.M)
    if len(hits) != 1:
        raise ValueError('Unexpected formulary layout for ' + pattern)
    return hits[0]


def sk_source(fetch):
    # Follow the public download and effective date shown on the provincial page.
    script = one(r'src=["\']?(/js/app\.[\da-f]+\.js)', fetch(SK).decode())
    page = fetch(SK_HOST + script).decode()
    url = SK_HOST + one(r'FFWFormat:"(/Publns/Formulary[\w-]+\.txt)"', page)
    date = one(r'FFWFormatDt:"effective (\w+ \d+, \d{4})', page)
    return url, dt.datetime.strptime(date, '%B %d, %Y').date().isoformat()


def sk_rows(data):
    generic = form = ''
    for line in data.decode('cp1252').splitlines():
        if len(line) != 80 or line[0] not in '123456':
            raise ValueError('Saskatchewan fixed-width format changed')
        value = line[28:73].strip()
        if line[0] in '12':
            generic = form = ''
        elif line.startswith('41'):
            generic, form = value, ''
        elif line.startswith('42'):
            form = value
        elif line.startswith('43'):
            form += ' ' + value
        elif line.startswith('6'):
            din, name, flag = line[28:36], line[40:65].strip(), line[78]
            if (line[1], flag) not in [(' ', 'F'), ('1', 'E')] or not (din.isdigit() and name and generic and form):
                raise ValueError('Invalid Saskatchewan product ' + din)
            label = 'Exception Drug Status (E)' if flag == 'E' else 'Formulary drug (F)'
            yield din, dict(product=name, category=generic, form=form, code=flag, label=label)


def nb_table(text):
    pages = text.split('\f')
    edition = dt.datetime.strptime(one(r'New Brunswick Drug Plans\s+Formulary\s+(\w+ \d{4})', pages[0]), '%B %Y')
    first = next((i for i,p in enumerate(pages) if re.match(r'\s*A\s+ALIMENTARY TRACT', p)), None)
    end = next((i for i,p in enumerate(pages) if re.match(r'\s*APPENDIX I-A', p)), None)
    if not first or not end or first >= end or 'special authorization' not in pages[first-1].lower():
        raise ValueError('Missing New Brunswick legend or table boundaries')
    rows = []
    for i in range(first, end):
        page = pages[i]
        date, number = one(r'([A-Za-z]+ \d+, \d{4}) +([0-9]+)\s*\Z', page)
        if int(number) != i-first+1 or dt.datetime.strptime(date, '%B %d, %Y').strftime('%Y-%m') != edition.strftime('%Y-%m'):
            raise ValueError('New Brunswick page date or sequence changed')
        for line in page.splitlines():
            if not re.search(r'\d{8}', line):
                continue
            # Some provincial identifiers lack a manufacturer. Filter by DPD after parsing.
            din, codes = one(r'\b(\d{8}) +(?:[A-Z0-9]{2,5} +)?([A-Z-\d]+(?: +\(SA\))?|\(SA\)) *$', line)
            codes = ' '.join(codes.split())
            letters = codes.replace('(SA)', '').strip()
            if letters and not re.fullmatch(r'[A-Z]+(?:-18[A-Z]+)?', letters):
                raise ValueError('New Brunswick plan notation changed')
            if set(letters.replace('-18', '')) - GROUPS.keys():
                raise ValueError('Unknown New Brunswick plan')
            label = codes
            if '(SA)' in codes:
                label += ' · Special authorization marker. Check Appendix III for conditions.'
            if letters and '-' not in letters:
                label += ' · ' + ', '.join(GROUPS[c] for c in letters)
            if '-' in letters:
                label += ' · Check the age notation in the original listing.'
            rows.append((din, dict(code=codes, label=label, page=i+1, printed_page=int(number))))
    return edition.strftime('%Y-%m'), rows


def collect(key, fetch, valid, now):
    if key == 'sk':
        url, edition = sk_source(fetch)
        data = fetch(url)
        rows = sk_rows(data)
    else:
        url = PDF
        if PDF.removeprefix('https://www.gnb.ca') not in fetch(NB).decode():
            raise ValueError('New Brunswick no longer links the expected PDF')
        data = fetch(url)
        text = subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', '-', '-'], input=data,
                              stdout=subprocess.PIPE, check=True, timeout=90).stdout.decode()
        edition, rows = nb_table(text)
    records, excluded = {}, 0
    for din, row in rows:
        if din not in valid:
            excluded += 1
            continue
        drug = valid[din]
        item = records.setdefault(din, dict(brand=drug['brand_name'], company=drug['company_name'],
                                             drug_code=drug['drug_code'], rows=[]))
        item['rows'].append(row)
    if len(records) < 5000 or excluded > len(records) // 4:
        raise ValueError('Incomplete provincial DIN capture')
    meta = dict(edition=edition, checked_at=now, dins=len(records), non_din_rows_excluded=excluded,
                sha256=hashlib.sha256(data).hexdigest(), source=SK if key == 'sk' else NB,
                file=url, retained=False)
    return dict(status={key+'_'+k:v for k,v in meta.items()}, records=records)


def refresh(path, key, fetch, valid, now):
    old = json.loads(gzip.decompress(path.read_bytes()))
    try:
        fresh = collect(key, fetch, valid, now)
        edition = key+'_edition'
        if fresh['status'][edition] < old['status'][edition] or len(fresh['records']) < .9*len(old['records']):
            raise ValueError('Edition went backwards or DIN count fell by more than 10%')
    except (URLError, TimeoutError, ConnectionError, ValueError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        print(f'::warning::{NAMES[key]} retained its earlier edition after {error}')
        fresh = old
        fresh['status'][key+'_retained'] = True
    save_capture(path, fresh)
    print(fresh['status'])
