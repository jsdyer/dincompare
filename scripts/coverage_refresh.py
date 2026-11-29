"""Capture BC plan rows and Ontario public formulary search listings; never infer eligibility."""
import os
import csv,datetime as dt,hashlib,io,json,re,string,urllib.request,zipfile
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BC='https://www.health.gov.bc.ca/pharmacare/outgoing/pddf.zip'
ON='https://www.formulary.health.gov.on.ca/formulary/'
DPD='https://health-products.canada.ca/api/drug/drugproduct/?lang=en&type=json'
def fetch(url):
    cache_dir=os.environ.get('COOLCODE_CAPTURE_CACHE')
    path=Path(cache_dir)/(hashlib.sha256(url.encode()).hexdigest()+'.bin')if cache_dir else None
    if path and path.exists():return path.read_bytes()
    request=urllib.request.Request(url,headers={'User-Agent':'CoolCode DINCompare public formulary snapshot; https://coolcode.ca/dincompare/'})
    with urllib.request.urlopen(request,timeout=120)as response:data=response.read()
    if path:path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
    return data
def clean(text):return re.sub(r'\s+',' ',unescape(re.sub('<[^>]+>',' ',text))).strip()
def parse_ontario(html):
    if 'Search Results'not in html:
        title=re.search(r'<title[^>]*>(.*?)</title>',html,re.S|re.I)
        raise ValueError('Ontario did not return its results page; title='+clean(title[1])[:120]if title else 'Ontario response has no page title; '+str(len(html))+' characters')
    matched=re.search(r'Products found:\s*([\d,]+)',html)
    rows=[]
    for row in re.findall(r'<tr\s+data-ri="\d+"[^>]*>(.*?)</tr>',html,re.S):
        cells=re.findall(r'<td\b[^>]*>(.*?)</td>',row,re.S)
        if len(cells)!=9:raise ValueError('Ontario result columns changed')
        values=list(map(clean,cells));din=values[0]
        if not re.fullmatch(r'\d{8}',din):raise ValueError('Unexpected Ontario identifier')
        if any(values[i]not in ('YES','NO')for i in (6,7,8)):raise ValueError('Ontario flags changed')
        links={}
        for index,key in [(7,'limited_use_url'),(8,'notes_url')]:
            href=re.search(r'href="([^\"]+)"',cells[index])
            if href:
                path=unescape(href[1])
                if not re.fullmatch(r'(?:limitedUseNotes|therapeuticNotes|requirements)\.xhtml\?(?:pcg9Id|drugId)=\d+',path):raise ValueError('Unexpected criteria link: '+path)
                links[key]=ON+path
        rows.append(dict(din=din,generic=values[1],product=values[2],manufacturer=values[3],limited_use=values[7],therapeutic_notes=values[8],url=ON+'detail.xhtml?drugId='+din,**links))
    if matched and len(rows)!=int(matched[1].replace(',','')):raise ValueError('Ontario result count mismatch')
    if not matched and ('No products found'not in html and 'No Products Found'not in html and 'No records found'not in html):
        # The official empty-results view contains no table or product-count label.
        if 'Search Results'not in html or 'Printer for Ontario'not in html or 'Version 2.'not in html or 'data-ri='in html:raise ValueError('Unrecognized empty result')
    return rows
BC_FIELDS={'Plan':'plan','Pcare Plan Desc':'plan_description','Rec Eff Date':'effective','Rec End Date':'end','Brand Nm':'brand','Generic Nm':'generic','Dosage Form':'form','Ltd Use Flag':'limited_use','LCA Ind':'lca','Pay Gen Ind':'pay_generic','Max Days Supply':'max_days_supply','Qty Limit':'quantity_limit','Max Daily Qty':'max_daily_quantity','Max Period Qty':'max_period_quantity','Max Period Qty Days':'period_days','Max Annual Qty':'max_annual_quantity','Formulary List Date':'listed'}
def parse_bc(text,edition,valid):
    result={};reader=csv.DictReader(io.StringIO(text));excluded=0
    if not set(BC_FIELDS).union({'DIN/PIN'}).issubset(reader.fieldnames):raise ValueError('BC schema changed')
    date=edition.replace('-','')
    for row in reader:
        din=row['DIN/PIN'].strip().zfill(8)
        if row['Rec Eff Date']<=date<=row['Rec End Date']:
            if din not in valid:excluded+=1;continue
            result.setdefault(din,[]).append({value:row[key].strip()for key,value in BC_FIELDS.items()})
    if len(result)<1000:raise ValueError('BC capture unexpectedly small')
    for rows in result.values():rows.sort(key=lambda r:(r['plan'],r['effective'],r['generic']))
    return result,excluded

def main():
    now=dt.datetime.now(dt.timezone.utc).isoformat();products=json.loads(fetch(DPD));valid={str(p['drug_identification_number']).zfill(8):p for p in products}
    if len(valid)<30000:raise ValueError('Incomplete DPD validation set')
    zipped=fetch(BC)
    with zipfile.ZipFile(io.BytesIO(zipped))as archive:
        names=[n for n in archive.namelist()if re.fullmatch(r'pddf_\d{4}_\d{2}_\d{2}\.csv',n)]
        if len(names)!=1:raise ValueError('Unexpected BC archive')
        edition=names[0][5:15].replace('_','-');bc,excluded_bc=parse_bc(archive.read(names[0]).decode('utf-8-sig'),edition,valid)
    home=fetch(ON).decode();m=re.search(r'(?i)effective\s*(?:date|from)?\s*:?\s*(?:<[^>]+>\s*)*([A-Za-z]+\s+\d{1,2},?\s+\d{4})',home)
    if not m:raise ValueError('Ontario edition not identifiable')
    on_edition=dt.datetime.strptime(m[1].replace(',',''),'%B %d %Y').date().isoformat()
    prefixes=list(string.ascii_lowercase+string.digits)
    def collect(prefix):
        url=ON+'results.xhtml?q='+prefix+'&s=true&type=1';raw=fetch(url)
        try:rows=parse_ontario(raw.decode())
        except ValueError as error:raise ValueError('Ontario prefix '+prefix+': '+str(error))from error
        return rows,hashlib.sha256(raw).hexdigest()
    on={};hashes=[];excluded_on=set()
    with ThreadPoolExecutor(max_workers=2)as pool:
        for rows,digest in pool.map(collect,prefixes):
            hashes.append(digest)
            for row in rows:
                din=row.pop('din')
                if din not in valid:excluded_on.add(din);continue
                if din in on and on[din]!=row:raise ValueError('Conflicting Ontario DIN rows')
                on[din]=row
    if len(on)<1000:raise ValueError('Ontario capture unexpectedly small')
    records={din:dict(din=din,brand=valid[din]['brand_name'],company=valid[din]['company_name'],drug_code=valid[din]['drug_code'],bc=bc.get(din,[]),on=on.get(din))for din in sorted(set(bc)|set(on))}
    data=ROOT/'web/data/coverage';data.mkdir(parents=True,exist_ok=True)
    # Stable DIN-prefix shards avoid changing one enormous file on each refresh.
    for prefix in sorted({din[:3]for din in records}):
        (data/(prefix+'.json')).write_text(json.dumps({din:r for din,r in records.items()if din.startswith(prefix)},ensure_ascii=False,sort_keys=True,indent=1)+'\n')
    index=[dict(din=din,brand=r['brand'],company=r['company'],generic='; '.join(sorted({x['generic']for x in r['bc']}|({r['on']['generic']}if r['on']else set()))))for din,r in records.items()]
    (data/'index.json').write_text(json.dumps(index,ensure_ascii=False,separators=(',',':'))+'\n')
    status=dict(checked_at=now,record_count=len(records),bc_edition=edition,on_edition=on_edition,bc_dins=len(bc),on_dins=len(on),bc_non_din_rows_excluded=excluded_bc,on_non_dins_excluded=len(excluded_on),dpd_product_count=len(products),bc_sha256=hashlib.sha256(zipped).hexdigest(),on_prefixes='a–z, 0–9',on_results_sha256=hashes)
    (data/'status.json').write_text(json.dumps(status,indent=2)+'\n');print(json.dumps({k:v for k,v in status.items()if 'sha256'not in k}))
if __name__=='__main__':main()
