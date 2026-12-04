"""Capture BC plan rows and Ontario public formulary search listings; never infer eligibility."""
import csv,datetime as dt,hashlib,io,json,re,urllib.request,zipfile
from nova_scotia import CAPTURE, WORKBOOK, capture, save_capture
from extra_formularies import NAMES, refresh
from html import unescape
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BC='https://www.health.gov.bc.ca/pharmacare/outgoing/pddf.zip'
ON='https://www.formulary.health.gov.on.ca/formulary/'
DPD='https://health-products.canada.ca/api/drug/drugproduct/?lang=en&type=json'
def fetch(url):
    request=urllib.request.Request(url,headers={'User-Agent':'CoolCode DINCompare public formulary snapshot; https://coolcode.ca/dincompare/'})
    with urllib.request.urlopen(request,timeout=120)as response:data=response.read()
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
    ns = capture(fetch(WORKBOOK), valid, now)
    zipped=fetch(BC)
    with zipfile.ZipFile(io.BytesIO(zipped))as archive:
        names=[n for n in archive.namelist()if re.fullmatch(r'pddf_\d{4}_\d{2}_\d{2}\.csv',n)]
        if len(names)!=1:raise ValueError('Unexpected BC archive')
        edition=names[0][5:15].replace('_','-');bc,excluded_bc=parse_bc(archive.read(names[0]).decode('utf-8-sig'),edition,valid)
    # Ontario's search challenged GitHub Actions with a CAPTCHA. Keep the verified
    # prior snapshot; do not retry, rotate networks, or advance its retrieval date.
    snapshot=json.loads((ROOT/'data/ontario-snapshot.json').read_text())
    on={din:row['on']for din,row in snapshot['records'].items()}
    if len(on)<1000 or any(not re.fullmatch(r'\d{8}',din)for din in on):raise ValueError('Invalid reviewed Ontario snapshot')
    records={}
    for din in sorted(set(bc)|set(on)):
        if din in valid:
            product=valid[din];identity=dict(din=din,brand=product['brand_name'],company=product['company_name'],drug_code=product['drug_code'])
        else:identity={k:v for k,v in snapshot['records'][din].items()if k!='on'}
        records[din]=dict(**identity,bc=bc.get(din,[]),on=on.get(din))
    data=ROOT/'web/data/coverage';data.mkdir(parents=True,exist_ok=True)
    for key in NAMES:
        refresh(data.parent / (key+".json.gz"), key, fetch, valid, now)
    save_capture(data.parent / CAPTURE, ns)
    # Stable DIN-prefix shards avoid changing one enormous file on each refresh.
    for prefix in sorted({din[:3]for din in records}):
        (data/(prefix+'.json')).write_text(json.dumps({din:r for din,r in records.items()if din.startswith(prefix)},ensure_ascii=False,sort_keys=True,indent=1)+'\n')
    index=[dict(din=din,brand=r['brand'],company=r['company'],generic='; '.join(sorted({x['generic']for x in r['bc']}|({r['on']['generic']}if r['on']else set()))))for din,r in records.items()]
    (data/'index.json').write_text(json.dumps(index,ensure_ascii=False,separators=(',',':'))+'\n')
    status=dict(checked_at=now,bc_checked_at=now,on_checked_at=snapshot['checked_at'],record_count=len(records),bc_edition=edition,on_edition=snapshot['edition'],bc_dins=len(bc),on_dins=len(on),bc_non_din_rows_excluded=excluded_bc,on_non_dins_excluded=snapshot['non_dins_excluded'],dpd_product_count=len(products),bc_sha256=hashlib.sha256(zipped).hexdigest(),on_prefixes=snapshot['prefixes'],on_results_sha256=snapshot['results_sha256'],on_refresh='Retained dated snapshot. Automated Ontario retrieval is paused because its search presented a CAPTCHA to GitHub Actions; use the official site for newer listings.')
    (data/'status.json').write_text(json.dumps(status,indent=2)+'\n');print(json.dumps({k:v for k,v in status.items()if 'sha256'not in k}))
if __name__=='__main__':main()
