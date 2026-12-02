"""Crawlable Nova Scotia examples use the same DIN records as the search."""
from html import escape as h

from nova_scotia import SOURCE, PDF
from search_metadata import add_search_metadata


def ns_result(record, status):
    parts = ['<h4>Nova Scotia Pharmacare</h4>',
             '<p>Formulary edition ' + h(status['ns_edition']) + ' · Retrieved ' + h(status['ns_checked_at']) + '</p>']
    rows = record.get('ns', [])
    if not rows:
        parts.append('<p>' + h(status['ns_no_match']) + '</p>')
    for row in rows:
        code = row['benefit']
        parts.append('<p><strong>' + h(row['product']) + '</strong></p>')
        if code:
            labels = [status['ns_plan_codes'][c] for c in code if c != '*']
            parts.extend(['<p>Benefit status <strong>' + h(code) + '</strong></p>',
                          '<ul>' + ''.join('<li>' + h(label) + '</li>' for label in labels) + '</ul>'])
        else:
            parts.append('<p>' + h(status['ns_blank']) + '</p>')
        if '*' in code or '*' in row['product']:
            parts.append('<p>' + h(status['ns_footnote']) + '</p>')
    parts.append('<p><a href="' + SOURCE + '">Official Nova Scotia formulary and vendor workbook</a> · '
                 '<a href="' + PDF + '">Read the official formulary and Appendix III</a></p>')
    return ''.join(parts)


def guide(stage, tool, status, examples):
    route = 'formulary/nova-scotia/'
    title = 'Nova Scotia Pharmacare formulary by DIN'
    description = 'Read Nova Scotia benefit codes, exception status and blank entries using exact DINs, then compare the same product in BC and Ontario.'
    rows = []
    for label, din, path, record in examples:
        codes = ', '.join(dict.fromkeys(r['benefit'] or 'Blank' for r in record.get('ns', []))) or 'No matched row'
        rows.append(f'<tr><th scope="row"><a href="../{h(path)}/">{h(label)}</a></th>'
                    f'<td>{h(din)}</td><td>{h(codes)}</td></tr>')
    codes = ''.join(f'<dt>{h(code)}</dt><dd>{h(text)}</dd>' for code, text in status['ns_plan_codes'].items())
    content = f"""<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · DIN Compare</title><meta name="description" content="{description}"><link rel="stylesheet" href="../../style.css">
<script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head><body data-tool-id="dincompare">
<header><a href="../../">DIN Compare</a><a href="https://coolcode.ca/">CoolCode</a></header><main>
<h1>{title}</h1><p class="intro">Find the eight-digit drug identification number on the package. Different strengths or forms can have different DINs and separate benefit entries.</p>
<p><a href="../../#provincial">Search by DIN or medication name</a></p>
<section class="panel"><h2>Read a benefit field</h2><p>The workbook uses letters to identify programs or exception status. A code can contain several letters. Check the conditions for your plan with Nova Scotia Pharmacare or your pharmacist.</p>
<dl>{codes}</dl><p>{h(status['ns_footnote'])}</p>
<p>{h(status['ns_blank'])} If the search has no matched row, the capture supplies no provincial decision for that DIN.</p></section>
<section class="panel"><h2>Look up a published example</h2><p>These exact DINs open the Nova Scotia, British Columbia and Ontario entries with each province’s own edition date.</p>
<div class="table-wrap"><table><thead><tr><th scope="col">Product</th><th scope="col">DIN</th><th scope="col">Nova Scotia benefit field</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div></section>
<section><h2>Source and coverage</h2><p>Edition {h(status['ns_edition'])}, retrieved {h(status['ns_checked_at'])}. The drug worksheet contains {status['ns_dins']:,} distinct identifiers matched to Health Canada DINs. This search omits the separate supply sheets and identifiers without a federal DIN match. The workbook's reimbursement prices do not establish an individual's cost.</p>
<p><a href="{SOURCE}">Official Nova Scotia formulary and vendor workbook</a> · <a href="{PDF}">Printed guide, benefit legend and Appendix III</a></p></section>
</main></body></html>"""
    folder = stage / route
    folder.mkdir(parents=True)
    preset = dict(tool, title=title, description=description, url=tool['url'] + route)
    (folder / 'index.html').write_text(add_search_metadata(content, preset))
