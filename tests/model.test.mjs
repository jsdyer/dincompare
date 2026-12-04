import test from'node:test';import assert from'node:assert/strict';import{searchParams,products,array,recordUrl,ingredientText,fieldText}from'../web/model.mjs';
test('DIN keeps leading zeros; malformed numerals rejected',()=>{assert.equal(searchParams('0032 6925').get('din'),'00326925');assert.throws(()=>searchParams('326925'));assert.throws(()=>searchParams(''));});
test('brand search is URL encoded and arbitrary valid names supported',()=>{assert.equal(searchParams('Brand & extra').get('brandname'),'Brand & extra');assert.equal(searchParams('Brand','').has('status'),false);assert.throws(()=>searchParams('Brand','bogus'))});
test('DPD object and array forms are supported without inventing data',()=>{const p={drug_code:2049,brand_name:'SINEQUAN',drug_identification_number:'00326925'};assert.equal(products(p).length,1);assert.equal(products([p,{}]).length,1);assert.deepEqual(array({status:'Marketed'}),[{status:'Marketed'}]);assert.throws(()=>array(null))});
test('ingredient dose units stay distinct and unavailable endpoints visible',()=>{assert.equal(ingredientText({ingredient_name:'A',strength:'5',strength_unit:'MG',dosage_value:'1',dosage_unit:'ML'}),'A · 5 MG · per 1 ML');assert.equal(fieldText({status:{error:'HTTP 503'}},'status'),'Unavailable — HTTP 503');assert.equal(fieldText({forms:{rows:[]}},'forms'),'Not supplied')});
test('official links cannot inject arbitrary addresses',()=>{assert.ok(recordUrl(2049).endsWith('code=2049'));assert.throws(()=>recordUrl('javascript:bad'))});

test('accept the printed label without changing a brand name',()=>{
  assert.equal(searchParams('DIN 0247-1469').get('din'),'02471469');
  assert.equal(searchParams('din: 02471469').get('din'),'02471469');
  assert.equal(searchParams('DINA').get('brandname'),'DINA');
});
