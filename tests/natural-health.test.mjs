import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {records,groupProducts} from '../web/natural-health/lookup.mjs';
test('groups alternate names by Health Canada internal identifier, preserving leading zeroes', () => {
 const rows=[{lnhpd_id:12,licence_number:'01234567',product_name:'Alternate',flag_primary_name:0},{lnhpd_id:12,licence_number:'01234567',product_name:'Primary',flag_primary_name:1},{lnhpd_id:13,licence_number:'99999999',product_name:'Other'}];
 const groups=groupProducts(rows,'01234567');
 assert.equal(groups.length,1); assert.equal(groups[0].record.product_name,'Primary'); assert.deepEqual(groups[0].names,['Alternate','Primary']);
});
test('understands both API response formats and does not infer a match', () => {
 assert.equal(records({data:[1]}).length,1); assert.deepEqual(records({}),[]); assert.deepEqual(groupProducts([{lnhpd_id:3,licence_number:'12345678'}],'01234567'),[]);
});
