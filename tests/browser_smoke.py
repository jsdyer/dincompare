"""Exercise the built starter at a project subpath in Chromium."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import os
import json
import tempfile
import threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    screenshots = ROOT / "browser-checks"
    screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT / "dist", Path(temporary) / "example-tool")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=temporary))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE"))
                page = browser.new_page(viewport={"width": 1280, "height": 1000})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                base = f"http://127.0.0.1:{server.server_port}/example-tool/"
                federal_requests = []
                page.on('request', lambda req: federal_requests.append(req.url) if 'health-products.canada.ca/api/' in req.url else None)
                page.goto(base+'?drug=02552795#searchForm')
                assert page.locator('#query').input_value() == '02552795'
                page.wait_for_function("document.querySelector('#coverage-message').textContent.includes('Showing the captured')")
                assert 'Special Authority required' in page.locator('#coverage-result').inner_text()
                assert 'Limited Use' in page.locator('#coverage-result').inner_text()
                status = json.loads((ROOT / 'dist/data/coverage/status.json').read_text())
                def captured(din):
                    shard = ROOT / ('dist/data/coverage/' + din[:3] + '.json')
                    return json.loads(shard.read_text()).get(din, {}) if shard.exists() else {}
                def check_ns(page_text, record):
                    rows = record.get('ns', [])
                    if not rows:
                        assert status['ns_no_match'] in page_text
                    for row in rows:
                        assert row['product'] in page_text
                        if row['benefit']:
                            for c in row['benefit'].strip('*'):
                                assert status['ns_plan_codes'][c] in page_text
                        else:
                            assert status['ns_blank'] in page_text
                check_ns(page.locator('#coverage-result').inner_text(), captured('02471469'))
                for key in ('sk', 'nb'):
                    panel = page.locator('#plan-'+key)
                    assert status[key+'_edition'] in panel.inner_text()
                    for row in captured('02471469').get(key, []):
                        assert row['label'] in panel.inner_text()
                        if key == 'nb':
                            assert panel.locator('a[href*="#page="]').first.get_attribute('href').endswith('#page='+str(row['page']))
                assert page.url.endswith('#searchForm')
                assert not federal_requests
                assert 'Drug Identification Number' in page.locator('.intro').first.inner_text()
                assert page.locator('#record-map a[href^="#plan-"]').count() == 5
                assert page.locator('#record-map a[href^="/shortagediary/"]').get_attribute('href').endswith('#din=02471469')
                page.click('#record-map button')
                page.fill('#coverage-query', '02237452')
                page.click('#coverage-form button')
                page.wait_for_selector('#record-map .plan-strip:nth-of-type(2)')
                assert page.locator('#record-map .plan-strip').count() == 2
                page.click('#record-map button')
                assert page.locator('#record-map .plan-strip').count() == 1
                page.fill('#coverage-query', '02471469')
                page.click('#coverage-form button')
                page.wait_for_selector('#record-map a[href$="02471469"]')
                page.set_viewport_size({'width':320, 'height':810})
                page.click('[data-example="Ozempic"]')
                assert page.locator('#coverage-hits button').count() > 1
                page.locator('#coverage-hits button', has_text='02471469').click()
                transfer = page.locator('#coverage-result button.secondary')
                page.locator('a[href="#plan-nb"]').click()
                assert page.url.endswith('#plan-nb')
                page.locator('#plan-nb .back').click()
                assert page.url.endswith('#record-map')
                page.locator('#coverage-edit').click()
                assert page.locator('#coverage-query:focus').count()==1
                assert page.evaluate("document.activeElement.selectionEnd-document.activeElement.selectionStart")==8
                assert not federal_requests
                transfer.click()
                assert page.locator('#query').input_value() == '02471469'
                assert page.locator('#statusFilter').input_value() == ''
                assert not federal_requests
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.fill('#coverage-query','2471469')
                page.click('#coverage-form button')
                assert 'zeros' in page.locator('#coverage-message').inner_text()
                page.fill('#coverage-query','DIN 0247 1469')
                page.click('#coverage-form button')
                transfer.wait_for()
                assert page.locator('#coverage-query').input_value() == '02471469'
                page.set_viewport_size({'width':1280, 'height':1000})
                page.goto(base+'natural-health/?npn=80067279#npn-form')
                assert page.locator('#npn').input_value() == '80067279'
                assert not federal_requests
                page.goto(base+'formulary/nova-scotia/')
                assert page.get_by_role('heading', name='Nova Scotia Pharmacare formulary by DIN').is_visible()
                page.get_by_role('link', name='Peridex', exact=True).click()
                check_ns(page.locator('main').inner_text(), captured('02237452'))
                page.get_by_role('link', name='Explore this DIN and search other medications').click()
                page.wait_for_function("document.querySelector('#coverage-message').textContent.includes('Showing the captured')")
                check_ns(page.locator('#coverage-result').inner_text(), captured('02237452'))
                example = captured('02544555')
                if example:
                    page.goto(base+'?din=02544555#provincial')
                    page.wait_for_function("document.querySelector('#coverage-message').textContent.includes('Showing the captured')")
                    check_ns(page.locator('#coverage-result').inner_text(), example)
                    if not example['bc']:
                        assert 'No matched DIN in the captured BC' in page.locator('#coverage-result').inner_text()
                page.locator('#coverage-query').fill('Jardiance')
                page.locator('#coverage-form button').click()
                page.locator('#coverage-hits button').first.click()
                page.wait_for_function("document.querySelector('#coverage-query').value.length===8")
                assert 'JARDIANCE' in page.locator('#coverage-result').inner_text().upper()
                with page.expect_download() as coverage_export: page.locator('#coverage-export').click()
                assert coverage_export.value.suggested_filename.endswith('.json')
                page.locator('#coverage-query').fill('00000000')
                page.locator('#coverage-form button').click()
                assert 'not a coverage decision' in page.locator('#coverage-result').inner_text()
                assert page.locator('#coverage-export').is_disabled()
                assert page.locator('#selection-menu').is_hidden()
                fixtures = {
                    'drugproduct': [{'drug_code':2049,'drug_identification_number':'00326925','brand_name':'Example <img src=x onerror=alert(1)>','company_name':'Test company','class_name':'Human','last_update_date':'2026-01-01'}],
                    'activeingredient': [{'drug_code':2049,'ingredient_name':'TEST INGREDIENT','strength':'5','strength_unit':'MG'}],
                    'form': [{'drug_code':2049,'pharmaceutical_form_name':'Tablet'}],
                    'route': [],
                    'status': {'drug_code':2049,'status':'Marketed','history_date':'2020-01-01'},
                }
                def route_api(route):
                    endpoint = route.request.url.split('/api/drug/')[1].split('/')[0]
                    route.fulfill(status=200, content_type='application/json', body=json.dumps(fixtures[endpoint]),headers={'Access-Control-Allow-Origin':'*'})
                page.route('https://health-products.canada.ca/api/drug/**', route_api)
                page.locator('#query').fill('00326925')
                page.locator('#searchButton').click()
                page.get_by_role('button',name='Add to comparison',exact=True).wait_for()
                assert page.locator('#results img').count()==0
                page.get_by_role('button',name='Add to comparison',exact=True).click()
                page.locator('#comparison table').wait_for()
                assert page.locator('#jumpCompare').is_visible()
                assert 'TEST INGREDIENT' in page.locator('#comparison').inner_text()
                assert 'Not supplied' in page.locator('#comparison').inner_text()
                assert 'Marketed' in page.locator('#comparison').inner_text()
                page.locator('#clear').click()
                assert page.locator('#results article').count()==0
                assert not page.locator('#compareSection').is_visible()
                page.locator('#query').fill('12345')
                page.locator('#searchButton').click()
                assert 'eight digits' in page.locator('#error').inner_text()
                page.screenshot(path=str(screenshots / "desktop.png"), full_page=True)
                page.set_viewport_size({"width": 390, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=str(screenshots / "mobile.png"), full_page=True)
                assert not errors, errors
                browser.close()
            print("Browser checks passed: project subpath, live-API rendering, comparison, safe text and mobile layout")
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
