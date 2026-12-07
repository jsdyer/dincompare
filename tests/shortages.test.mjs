import test from 'node:test';
import assert from 'node:assert/strict';
import {summary} from '../web/shortages.mjs';
test('preserve zeroes and label the correct edition outcome',()=>{
 const data={edition:'2026-12-01',records:{'00001234':{count:2,reports:[{id:'42',status:'resolved',end:'2026-09-10'}]}}};
 assert.match(summary(data,'00001234').lines[0].text,/Resolved.*2026-09-10/);
 assert.match(summary(data,'00001235').heading,/No exact/);
 assert.throws(()=>summary(data,'1234'));
});
