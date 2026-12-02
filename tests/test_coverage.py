import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from coverage_refresh import parse_ontario
class OntarioTests(unittest.TestCase):
 def row(self,identifier='02471469'):
  cells=[identifier,'INGREDIENT','Product','M','1.00','1.00','NO','<a href="limitedUseNotes.xhtml?pcg9Id=123">YES</a>','NO']
  return 'Search Results Products found: 1<tr data-ri="0">'+''.join('<td>'+s+'</td>'for s in cells)+'</tr>'
 def test_dates_and_restrictions_remain_source_data(self):
  r=parse_ontario(self.row())[0];self.assertEqual(r['din'],'02471469');self.assertEqual(r['limited_use'],'YES');self.assertTrue(r['limited_use_url'].endswith('pcg9Id=123'));self.assertNotIn('price',r);self.assertNotIn('eligible',r)
 def test_incomplete_results_are_not_silently_imported(self):
  with self.assertRaises(ValueError):parse_ontario(self.row().replace('found: 1','found: 2'))
  with self.assertRaises(ValueError):parse_ontario('Server unavailable')
 def test_empty_official_view_is_explicitly_recognized(self):
  self.assertEqual(parse_ontario("Search Results King's Printer for Ontario Version 2.17"),[])

import gzip, json
from unittest.mock import patch
from nova_scotia import capture, CAPTURE, WORKBOOK

class NovaScotiaTests(unittest.TestCase):
    def test_saved_provenance_and_federal_identity(self):
        root = Path(__file__).resolve().parents[1]
        ns = json.loads(gzip.decompress((root/'web/data'/CAPTURE).read_bytes()))
        self.assertEqual(ns['status']['ns_workbook'], WORKBOOK)
        self.assertRegex(ns['status']['ns_edition'], r'^\d{4}-\d{2}$')
        self.assertEqual(ns['status']['ns_dins'], len(ns['records']))
        for din, record in ns['records'].items():
            self.assertRegex(din, r'^\d{8}$')
            self.assertTrue(record['drug_code'])
            self.assertTrue(record['rows'])
            for row in record['rows']:
                self.assertEqual(set(row), {'product','category','atc','benefit'})

    def test_unknown_codes_do_not_become_blank_benefits(self):
        row = {'A':'A', 'C':'01111111', 'D':'Product', 'G':'?'}
        with patch('nova_scotia.workbook_rows', return_value=('2030-05', [row])):
            with self.assertRaisesRegex(ValueError, 'benefit code'):
                capture(b'test', {'01111111':{}}, '2030-05-01')

    def test_retains_different_statuses_on_repeated_din_and_excludes_pin(self):
        rows = [{'C':str(i).zfill(8), 'D':'Example', 'G':'SFC*'} for i in range(5010)]
        rows.extend([{'C':'00000000','D':'Different row','G':''}, {'C':'99999999','D':'Local PIN','G':'SF'}])
        valid = {r['C']:dict(brand_name='Example', company_name='Example Co.', drug_code=i) for i,r in enumerate(rows[:-1])}
        with patch('nova_scotia.workbook_rows', return_value=('2030-05',rows)):
            ns = capture(b'test', valid, '2030-05-01')
        self.assertEqual([r['benefit'] for r in ns['records']['00000000']['rows']], ['SFC*',''])
        self.assertEqual(ns['status']['ns_non_din_rows_excluded'], 1)
        self.assertNotIn('99999999', ns['records'])

    def test_reads_dated_named_sheet_and_preserves_blank_last_column(self):
        import io, zipfile
        from nova_scotia import workbook_rows, HEADERS
        from xml.sax.saxutils import escape
        strings = [*HEADERS.values(), 'A01', '00222222', 'Example']
        with io.BytesIO() as stream:
            with zipfile.ZipFile(stream, 'w') as archive:
                archive.writestr('xl/workbook.xml', '<workbook xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Supplies" r:id="rId1"/><sheet name="NS Formulary-March 2031" r:id="rId2"/></sheets></workbook>')
                archive.writestr('xl/_rels/workbook.xml.rels','<Relationships><Relationship Id="rId2" Target="worksheets/sheet2.xml"/></Relationships>')
                archive.writestr('xl/sharedStrings.xml','<sst>'+''.join('<si><t>'+escape(t)+'</t></si>' for t in strings)+'</sst>')
                header = ''.join(f'<c r="{col}1" t="s"><v>{i}</v></c>' for i,col in enumerate(HEADERS))
                data = ''.join(f'<c r="{col}2" t="s"><v>{strings.index(value)}</v></c>' for col,value in {'A':'A01','C':'00222222','D':'Example'}.items())
                archive.writestr('xl/worksheets/sheet2.xml', '<worksheet><sheetData><row>'+header+'</row><row>'+data+'</row></sheetData></worksheet>')
            edition,rows = workbook_rows(stream.getvalue())
        self.assertEqual(edition,'2031-03')
        self.assertEqual(rows, [{'A':'A01','C':'00222222','D':'Example'}])
