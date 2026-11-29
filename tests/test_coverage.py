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
