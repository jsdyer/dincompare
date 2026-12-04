"""Searchable static result pages derived from the exact captured DIN records."""
import json,re
from html import escape as h
from search_metadata import add_search_metadata
from ns_pages import ns_result, guide as nova_scotia_guide
from nova_scotia import SOURCE

def sources(status):
    return '<p>Nova Scotia formulary edition '+h(status['ns_edition'])+', retrieved '+h(status['ns_checked_at'])+'. <a href="'+SOURCE+'">Official provincial workbook and criteria</a>.</p><p>BC retrieval '+h(status['bc_checked_at'])+'; Ontario capture '+h(status['on_checked_at'])+'. '+h(status['on_refresh'])+'</p><p>BC edition '+h(status['bc_edition'])+'; Ontario search edition '+h(status['on_edition'])+'. Retrieval and source editions are different dates.</p><ul><li><a href="https://www2.gov.bc.ca/gov/content/health/practitioner-professional-resources/pharmacare/health-industry-professionals/downloadable-drug-data-files">BC PharmaCare downloadable data and field definitions</a></li><li><a href="https://www.formulary.health.gov.on.ca/formulary/">Ontario Drug Benefit formulary search</a></li><li><a href="https://health-products.canada.ca/dpd-bdpp/search?lang=eng">Health Canada DIN identity validation</a></li></ul>'
def result(record,status):
    din=record['din'];body='<h3>'+h(record['brand'])+' · DIN '+din+'</h3><p>'+h(record['company'])+'</p><h4>British Columbia — file edition '+status['bc_edition']+'</h4>'
    if not record['bc']:body+='<p>No DIN match in this capture; check the official source. This does not establish non-coverage.</p>'
    for r in record['bc']:
        label='Special Authority required'if r['plan']=='SA'else'Non-benefit record'if r['plan']=='NB'else'Plan record present'
        body+='<details><summary>'+h(label+' — '+r['plan']+' '+r['plan_description'])+'</summary><dl>'+''.join('<dt>'+h(k.replace('_',' '))+'</dt><dd>'+h(v or'Not supplied')+'</dd>'for k,v in r.items())+'</dl></details>'
    body+='<h4>Ontario — public search edition '+status['on_edition']+'</h4>'
    if record['on']:
        r=record['on'];body+='<p>Found in the public formulary search: '+h(r['product'])+'. Limited Use: '+h(r['limited_use'])+'. Therapeutic notes: '+h(r['therapeutic_notes'])+'.</p><p><a href="'+h(r['url'])+'">Official product and coverage status</a></p>'
        for key,label in [('limited_use_url','Official Limited Use criteria'),('notes_url','Official therapeutic notes')]:
            if r.get(key):body+='<p><a href="'+h(r[key])+'">'+label+'</a></p>'
    else:body+='<p>Not found in the captured generic-prefix searches. Check the official formulary and Exceptional Access Program. This does not establish non-coverage.</p>'
    return body + ns_result(record, status)

def generate(stage,tool):
    data=stage/'data/coverage';status=json.loads((data/'status.json').read_text());index=json.loads((data/'index.json').read_text());config=json.loads((stage/'coverage-config.json').read_text());links=[];urls=['https://coolcode.ca'+tool['url'], 'https://coolcode.ca'+tool['url']+'natural-health/'];selected=[]
    for name in config['guide_names']:
        matches=[r for r in index if name.lower()in r['brand'].lower()];matches.sort(key=lambda r:(not r['brand'].lower().startswith(name.lower()),r['din']))
        if not matches:raise ValueError('No real capture for guide '+name)
        selected.append((name,matches[0]['din']))
    selected.extend((name, din) for din, name in config['exact_guides'].items() if any(r['din'] == din for r in index))
    ns_examples = []
    for name,din in selected:
        record=json.loads((data/(din[:3]+'.json')).read_text())[din];route=re.sub('[^a-z0-9]+','-',name.lower()).strip('-')+'-'+din;folder=stage/'formulary'/route;folder.mkdir(parents=True);url='https://coolcode.ca'+tool['url']+'formulary/'+route+'/';title=name+' DIN '+din+': BC, Ontario and Nova Scotia formulary records';description='Dated provincial listing records, plan flags and official restriction links for '+name+' DIN '+din+'. Listing is separate from patient eligibility.'
        page='<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+h(title)+' · DIN Compare</title><meta name="description" content="'+h(description)+'"><link rel="stylesheet" href="../../style.css"><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head><body data-tool-id="dincompare"><header><a href="../../">DIN Compare</a><a href="https://coolcode.ca/">CoolCode</a></header><main><h1>'+h(title)+'</h1><p data-coolcode-commitments>No account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></p><p class="notice">This is one exact DIN, not every product with the same ingredient or brand. Listing does not establish your eligibility, deductible, reimbursement, stock or treatment suitability. Confirm plan rules and any prior authorization with the official program and your pharmacist.</p><p><a href="../../?din='+din+'#provincial">Explore this DIN and search other medications</a> · <a href="record.json">Download this captured record</a></p>'+result(record,status)+sources(status)+'<p>SA requires Special Authority. NB is a non-benefit record. Other plan codes identify plan records, not your enrolment. BC numeric dates and end-date sentinel 40001230 are retained as source fields. Quantity limits are not dosing advice. Ontario Limited Use criteria are linked for review, not evaluated for a patient. Missing matches are not coverage decisions.</p><p><a href="https://coolcode.ca/waitatlas/">Wait Atlas</a> · <a href="https://coolcode.ca/carecompass/">Care Compass</a> · <a href="https://coolcode.ca/field-notes/provincial-records-without-false-equivalence/">Reading provincial records</a></p></main></body></html>'
        record.setdefault('ns', [])
        if din in config['ns_example_dins']:
            ns_examples.append((name, din, route, record))
        preset=dict(tool,title=title,description=description,url=tool['url']+'formulary/'+route+'/');(folder/'index.html').write_text(add_search_metadata(page,preset));(folder/'record.json').write_text(json.dumps({'source_dates':status,'record':record},ensure_ascii=False,indent=2)+'\n');links.append('<li><a href="./formulary/'+route+'/">'+h(title)+'</a></li>');urls.append(url)
    nova_scotia_guide(stage, tool, status, ns_examples)
    links.insert(0, '<li><a href="./formulary/nova-scotia/">Nova Scotia Pharmacare benefit codes and DIN examples</a></li>')
    urls.append('https://coolcode.ca'+tool['url']+'formulary/nova-scotia/')
    default = config['default_din']
    initial = json.loads((data / (default[:3] + '.json')).read_text())[default]
    dates = ('BC ' + h(status['bc_edition']) + ' · Ontario ' + h(status['on_edition'])
             + ' (retained edition) · Nova Scotia ' + h(status['ns_edition']))
    summary = (f'<details class="editions"><summary>{dates}</summary>'
               f"<p>{status['record_count']:,} distinct DINs across the saved lists. "
               f"The totals are {status['bc_dins']:,} in BC, {status['on_dins']:,} in Ontario "
               f"and {status['ns_dins']:,} in Nova Scotia. A DIN can appear in more than one province.</p>"
               '<a href="#coverage-sources">Source dates and limits</a></details>')
    path = stage / 'index.html'
    page = (path.read_text().replace('__DEFAULT_DIN__', h(default))
            .replace('<!-- coverage-summary -->', summary)
            .replace('<!-- coverage-initial -->', result(initial, status))
            .replace('<!-- coverage-sources -->', sources(status))
            .replace('<!-- coverage-guides -->', '<ul>' + ''.join(links) + '</ul>'))
    path.write_text(page)
    (stage/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+h(u)+'</loc></url>'for u in urls)+'</urlset>')
