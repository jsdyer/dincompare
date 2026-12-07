import {shortagePanel} from './shortages.mjs';
import{API,searchParams,products,array,recordUrl,comparisonRows}from'./model.mjs';
const $=s=>document.querySelector(s);let settings,results=[],selected=[],busy=false,generation=0;const cache=new Map();const endpoints={ingredients:'activeingredient',forms:'form',routes:'route',status:'status'};
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
function error(message){$('#error').textContent=message;$('#error').hidden=!message}
async function request(path,params){const url=API+path+'/?'+params.toString();const old=cache.get(url);if(old&&Date.now()-old.time<settings.cacheMinutes*60000)return old.value;const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),settings.timeoutMs);try{const response=await fetch(url,{signal:controller.signal,credentials:'omit',referrerPolicy:'no-referrer',headers:{Accept:'application/json'}});if(!response.ok)throw Error('Health Canada returned HTTP '+response.status+'. Try again later or open its official database.');const text=await response.text();if(text.length>12000000)throw Error('Response is too broad; use a more specific search.');let value;try{value=JSON.parse(text)}catch{throw Error('Health Canada returned an unreadable response.')}if(cache.size>=250)cache.clear();cache.set(url,{time:Date.now(),value});return value}catch(e){if(e.name==='AbortError')throw Error('Health Canada did not respond within 30 seconds. Please try again later.');throw e}finally{clearTimeout(timer)}}
function showResults(){$('#results').replaceChildren();const cls=$('#classFilter').value,term=$('#resultFilter').value.toLowerCase(),filtered=results.filter(p=>(!cls||p.class_name===cls)&&(!term||[p.brand_name,p.company_name,p.drug_identification_number].join(' ').toLowerCase().includes(term)));for(const p of filtered.slice(0,settings.maxResults)){const card=el('article'),h=el('h3',p.brand_name),meta=el('p','DIN '+p.drug_identification_number+' · '+p.company_name,'muted'),badge=el('span',p.class_name,'badge'),button=el('button',selected.some(s=>s.product.drug_code===p.drug_code)?'Added':'Add to comparison'),link=el('a','Official record & monograph ↗');link.href=recordUrl(p.drug_code);link.target='_blank';link.rel='noopener noreferrer';button.disabled=busy||selected.length>=settings.maxCompare||selected.some(s=>s.product.drug_code===p.drug_code);button.onclick=()=>add(p);const actions=el('div',undefined,'actions');actions.append(button,link);card.append(h,meta,badge,shortagePanel(p.drug_identification_number));if(p.descriptor)card.append(el('p',p.descriptor));card.append(actions);$('#results').append(card)}if(results.length)$('#status').textContent=`${results.length.toLocaleString()} API matches · ${filtered.length.toLocaleString()} match local filters · showing ${Math.min(settings.maxResults,filtered.length)}. Select up to ${settings.maxCompare} products.${filtered.length>settings.maxResults?' Refine your search to see more specific results.':''}`}
async function add(product){if(busy||selected.length>=settings.maxCompare)return;busy=true;showResults();const token=generation,item={product,retrievedAt:new Date().toISOString()};$('#status').textContent='Loading official details for DIN '+product.drug_identification_number+'…';for(const [key,path]of Object.entries(endpoints)){if(token!==generation){busy=false;return}try{const value=await request(path,new URLSearchParams({id:product.drug_code,lang:settings.language,type:'json'}));item[key]={rows:array(value)}}catch(e){item[key]={error:e.message}}}if(token!==generation){busy=false;return}selected.push(item);busy=false;showComparison();showResults()}
function showComparison(){$('#jumpCompare').hidden=!selected.length;$('#compareSection').hidden=!selected.length;$('#comparison').replaceChildren();$('#removeButtons').replaceChildren();if(!selected.length)return;const table=el('table'),head=el('thead'),hr=el('tr');hr.append(el('th','Field'));selected.forEach(p=>hr.append(el('th',p.product.brand_name+' · '+p.product.drug_identification_number)));head.append(hr);table.append(head);const body=el('tbody');for(const row of comparisonRows(selected)){const tr=el('tr');row.forEach((v,i)=>tr.append(el(i?'td':'th',v)));body.append(tr)}const sr=el('tr');sr.append(el('th','Manufacturer shortage reports'));for(const item of selected){const cell=el('td');cell.append(shortagePanel(item.product.drug_identification_number));sr.append(cell)}body.prepend(sr);table.append(body);$('#comparison').append(table);selected.forEach((p,i)=>{const button=el('button','Remove '+p.product.drug_identification_number,'secondary');button.onclick=()=>{selected.splice(i,1);showComparison();showResults()};$('#removeButtons').append(button)})}
$('#searchForm').onsubmit=async e=>{e.preventDefault();if(!settings)return;let params;try{params=searchParams($('#query').value,$('#statusFilter').value)}catch(e){error(e.message);return}const token=++generation;busy=false;error('');$('#searchButton').disabled=true;$('#status').textContent='Searching Health Canada…';$('#results').replaceChildren();try{const value=await request('drugproduct',params);if(token!==generation)return;results=products(value);$('#resultFilter').value='';showResults();if(!results.length)$('#status').textContent='No products matched. Check the eight-digit DIN or try All statuses.'}catch(e){if(token===generation){results=[];error(e.message);$('#status').textContent='Search could not be completed.'}}finally{if(token===generation)$('#searchButton').disabled=false}};
$('#classFilter').onchange=showResults;$('#resultFilter').oninput=showResults;$('#clear').onclick=()=>{generation++;busy=false;cache.clear();results=[];selected=[];$('#query').value='';$('#resultFilter').value='';$('#searchButton').disabled=!settings;error('');showResults();showComparison();$('#status').textContent='Session cleared. No search history is saved.'};$('#export').onclick=()=>{const data={source:'Health Canada Drug Product Database',exportedAt:new Date().toISOString(),notice:'Product information only; no interchangeability or treatment recommendation.',records:selected},a=document.createElement('a'),u=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));a.href=u;a.download='dincompare-records.json';a.click();URL.revokeObjectURL(u)};

const requestedDrug = new URL(location.href).searchParams.get('drug');
if (/^\d{8}$/.test(requestedDrug)) $('#query').value = requestedDrug;

// Keep chosen comparisons, but remove results belonging to the previous lookup.
// A transfer is local. Only the visitor's explicit submit contacts Health Canada.
$('#query').addEventListener('prefill', () => {
  generation++;
  busy = false;
  results = [];
  $('#statusFilter').value = '';
  $('#classFilter').value = '';
  $('#resultFilter').value = '';
  $('#searchButton').disabled = !settings;
  error('');
  $('#results').replaceChildren();
  $('#status').textContent = 'DIN ready. Select Search Health Canada to check all product statuses.';
});

$('#searchButton').disabled = true;
try {
  settings = await fetch('./settings.json').then(r => r.json());
  $('#searchButton').disabled = false;
} catch {
  error('The comparison settings could not load. Reload the page or use the official database below.');
}
