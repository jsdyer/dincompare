const labels={active_confirmed:'Reported active',anticipated_shortage:'Anticipated',resolved:'Resolved',avoided_shortage:'Avoided'};
let pending;
export function summary(data,din){
  if(!/^\d{8}$/.test(din)||!/^\d{4}-\d{2}-\d{2}$/.test(data.edition)||!data.records)throw Error('Invalid edition');
  const match=data.records[din];
  if(!match)return {heading:'No exact shortage report in this edition',lines:[]};
  return {heading:match.count+' shortage report'+(match.count===1?'':'s')+' for this DIN',lines:match.reports.map(r=>{
    if(!/^\d+$/.test(r.id))throw Error('Invalid report');
    return {id:r.id,text:[labels[r.status]||r.status.replaceAll('_',' '),r.maker,r.reported&&'filed '+r.reported,
      r.updated&&'updated '+r.updated,r.end?'reported end '+r.end:r.estimate&&['active_confirmed','anticipated_shortage'].includes(r.status)?'estimated end '+r.estimate:''].filter(Boolean).join(' · ')};
  })};
}
function node(tag,text,href){const n=document.createElement(tag);n.textContent=text;if(href)n.href=href;return n}
function archive(){
  return pending??=fetch('/shortagediary/data/din-summary.json',{credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(14000)})
    .then(r=>{if(!r.ok)throw Error('Unavailable');return r.json()}).catch(e=>{pending=null;throw e});
}
export function shortagePanel(din){
  const box=node('div','Checking the manufacturer report archive…');box.className='shortage-box';
  if(!/^\d{8}$/.test(din)){box.textContent='An eight-digit DIN is needed to match a shortage report.';return box}
  archive().then(data=>{
    const info=summary(data,din);
    box.replaceChildren(node('strong','Manufacturer reports · '+data.edition),node('p',info.heading));
    for(const row of info.lines){
      const p=node('p',row.text+' · ');p.append(node('a','Official report '+row.id,'https://healthproductshortages.ca/shortage/'+row.id));box.append(p);
    }
    if(info.lines.length)box.append(node('small','Showing active or anticipated reports in this edition, otherwise the last updated filing. '));
    box.append(node('a','Full history for '+din,'/shortagediary/#din='+din));
  }).catch(()=>{box.replaceChildren(node('strong','Shortage history unavailable. '),node('a','Check Shortage Diary','/shortagediary/#din='+din))})
  .finally(()=>box.append(node('p','Reports can change. Check the official record for updates. Provincial plan listings describe coverage. Ask a pharmacy about local stock.')));
  return box;
}
