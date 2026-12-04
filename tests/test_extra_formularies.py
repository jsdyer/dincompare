import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from extra_formularies import nb_table, refresh, sk_rows, sk_source, save_capture


class ProvincialTests(unittest.TestCase):
    def test_sk_link_and_date_follow_the_visible_edition(self):
        values = iter([b'<script src=/js/app.abc123.js>',
                       b'FFWFormat:"/Publns/Formularyv64_200fw.txt",FFWFormatDt:"effective May 1, 2030"'])
        url, edition = sk_source(lambda _: next(values))
        self.assertTrue(url.endswith('Formularyv64_200fw.txt'))
        self.assertEqual(edition, '2030-05-01')

    def test_sk_checks_both_status_fields_and_preserves_zeroes(self):
        lines = ['41'.ljust(28)+'Example', '42'.ljust(28)+'Tablet',
                 '61'.ljust(28)+'00001234    Brand'.ljust(50)+'E']
        sample = '\n'.join(line.ljust(80) for line in lines).encode()
        din, row = next(sk_rows(sample))
        self.assertEqual((din,row['code']), ('00001234','E'))
        with self.assertRaises(ValueError):
            list(sk_rows(sample.replace(b'61 ', b'6  ')))

    def test_nb_limits_to_drug_table_and_preserves_combined_codes(self):
        sample = ('New Brunswick Drug Plans\n Formulary\n May 2030\fLegend special authorization\f'
                  'A ALIMENTARY TRACT\nBrand 00001234 ABC W (SA)\nMay 1, 2030    1\f'
                  'APPENDIX I-A\n Other 00001234 ABC A')
        edition, rows = nb_table(sample)
        self.assertEqual((edition,len(rows)), ('2030-05',1))
        din, row = rows[0]
        self.assertEqual((din,row['code'],row['page'],row['printed_page']), ('00001234','W (SA)',3,1))
        self.assertIn('Extra-Mural',row['label'])
        with self.assertRaises(ValueError):
            nb_table(sample.replace('W (SA)', 'ZZ (SA)'))
        with self.assertRaises(ValueError):
            nb_table(sample.replace('    1', '    2'))

    def test_retention_keeps_success_date_then_recovers(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'nb.gz'
            old = dict(status=dict(nb_checked_at='old',nb_edition='2030-01',nb_retained=False),records={'a':1})
            save_capture(path, old)
            with patch('extra_formularies.collect',side_effect=ValueError('bad PDF')):
                refresh(path,'nb',None,None,'later')
            read = lambda: json.loads(gzip.decompress(path.read_bytes()))
            self.assertEqual(read()['records'],old['records'])
            self.assertTrue(read()['status']['nb_retained'])
            self.assertEqual(read()['status']['nb_checked_at'],'old')
            old['status']['nb_checked_at']='new'
            with patch('extra_formularies.collect',return_value=old):
                refresh(path,'nb',None,None,'new')
            self.assertEqual(read(), old)
