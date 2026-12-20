import {shortagePanel} from './shortages.mjs';
import {compactDin} from './model.mjs';
import {findProducts, planLabel, validateDin} from './coverage-model.mjs';

const $ = selector => document.querySelector(selector);
const cache = new Map();
let index = [], status = {}, current = null, generation = 0;

function el(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}
async function get(path) {
  const response = await fetch(path);
  if (!response.ok) throw Error('The saved formulary file could not be loaded. Try again or use the official source.');
  return response.json();
}
function link(parent, label, url) {
  const a = el('a', label);
  a.href = url;
  parent.append(a);
}
function line(parent, label, value) {
  const p = el('p');
  p.append(el('strong', label + ': '), document.createTextNode(value || 'Not supplied'));
  parent.append(p);
}
function bcPanel(rows) {
  const panel = el('article');
  panel.append(el('h4', 'British Columbia'), el('p', 'File edition ' + status.bc_edition + ' · Retrieved ' + status.bc_checked_at));
  if (!rows.length) panel.append(el('p', 'No matched DIN in the captured BC edition. This is not an eligibility or non-coverage decision.'));
  for (const row of rows) {
    const detail = el('details');
    detail.open = rows.length <= 3;
    detail.append(el('summary', planLabel(row) + ' (' + row.plan + ')'));
    const fields = {'Plan': row.plan_description, 'Source product': [row.brand,row.generic,row.form].join(' · '),
      'Effective date': row.effective, 'Source end-date code': row.end, 'Formulary listing date': row.listed,
      'Limited-use flag': row.limited_use, 'LCA indicator': row.lca, 'Pay-generic indicator': row.pay_generic,
      'Maximum days supply': row.max_days_supply, 'Quantity-limit flag': row.quantity_limit, 'Maximum daily quantity': row.max_daily_quantity,
      'Maximum period quantity': row.max_period_quantity, 'Period days': row.period_days, 'Maximum annual quantity': row.max_annual_quantity};
    for (const [label, value] of Object.entries(fields)) line(detail, label, value);
    panel.append(detail);
  }
  link(panel, 'BC PharmaCare official drug search', 'https://pharmacareformularysearch.gov.bc.ca/');
  panel.append(el('p', 'SA requires Special Authority approval. In BC, the plan code NB means non-benefit. Confirm your enrolment, deductible and reimbursement with the program. Quantity limits and LCA flags are source fields. Dates such as 40001230 are source end-date codes.'));
  return panel;
}
function onPanel(row) {
  const panel = el('article');
  panel.append(el('h4', 'Ontario'), el('p', 'Public formulary search edition ' + status.on_edition + ' · Captured ' + status.on_checked_at), el('p', status.on_refresh));
  if (row) {
    line(panel, 'Listing', 'Found in the public formulary search');
    for (const [label, value] of [['Source product', row.product], ['Generic', row.generic], ['Limited Use', row.limited_use], ['Therapeutic notes', row.therapeutic_notes]]) line(panel, label, value);
    for (const [label, url] of [['Official product and coverage status', row.url], ['Read the official Limited Use criteria', row.limited_use_url], ['Read the therapeutic notes', row.notes_url]]) {
      if (url) { const p = el('p'); link(p, label, url); panel.append(p); }
    }
  } else {
    panel.append(el('p', 'No match in the captured generic-name searches. Check the official formulary and Exceptional Access Program.'));
    link(panel, 'Ontario official formulary', 'https://www.formulary.health.gov.on.ca/formulary/');
  }
  panel.append(el('p', 'Ontario Drug Benefit eligibility, Limited Use criteria and any authorizations still apply.'));
  return panel;
}
function nsPanel(rows) {
  const panel = el('article');
  panel.append(el('h4', 'Nova Scotia Pharmacare'), el('p', 'Formulary edition ' + status.ns_edition + ' · Retrieved ' + status.ns_checked_at));
  if (!rows.length) panel.append(el('p', status.ns_no_match));
  for (const row of rows) {
    line(panel, 'Source product', row.product);
    if (row.benefit) {
      line(panel, 'Benefit status', row.benefit);
      const list = el('ul');
      for (const code of row.benefit.replace('*', '')) list.append(el('li', status.ns_plan_codes[code]));
      panel.append(list);
    } else panel.append(el('p', status.ns_blank));
    if (row.product.includes('*') || row.benefit.includes('*')) panel.append(el('p', status.ns_footnote));
  }
  link(panel, 'Official Nova Scotia formulary and vendor workbook', status.ns_formulary);
  const p = el('p');
  link(p, 'Read the official formulary and Appendix III', status.ns_pdf);
  panel.append(p);
  return panel;
}
function extraPanel(key, name, rows) {
  const panel = el('article');
  panel.append(el('h4', name), el('p', 'Edition ' + status[key+'_edition'] + ' · Retrieved ' + status[key+'_checked_at']));
  if (status[key+'_retained']) panel.append(el('strong', 'The latest check failed. Showing the earlier edition.'));
  if (!rows.length) panel.append(el('p', 'No matching DIN in this edition. Check the provincial plan for other options.'));
  for (const row of rows) {
    if (row.product) panel.append(el('p', [row.product, row.category, row.form].join(' · ')));
    panel.append(el('p', row.label));
    if (row.page) {
      const p = el('p');
      link(p, 'Formulary PDF · printed page ' + row.printed_page, status.nb_file + '#page=' + row.page);
      panel.append(p, el('p', 'If the PDF has changed, search for the DIN. Check dates, plan codes and restrictions in the original.'));
    }
  }
  link(panel, 'Official ' + name + ' formulary', status[key+'_source']);
  return panel;
}
function selection(record) {
  current = record;
  const menu = $('#selection-menu');
  if (menu) menu.hidden = !record;
  $('#coverage-copy').disabled = !record;
  $('#coverage-export').disabled = !record;
}
function selectedUrl(din) {
  const url = new URL(location.href);
  url.searchParams.delete('drug');
  url.searchParams.set('din', din);
  url.hash = 'provincial';
  return url;
}
let pinned = null;
function recordMap(record, keys) {
  const map = el('section');
  map.id = 'record-map';
  map.tabIndex = -1;
  map.append(el('h3','Where does this DIN appear?'),
    el('p','Each filled tile means we found at least one record, including restrictions and non-benefit entries. A dash means no match in that capture. Check the dated plan details for eligibility.'));
  const row = (item, active) => {
    const heading = el('strong', (active ? 'Selected' : 'Pinned') + ' · ' + item.brand + ' · ' + item.din);
    const strip = el('div');
    strip.className = 'plan-strip';
    for (const key of keys) {
      const found = key === 'on' ? Boolean(item.on) : Boolean(item[key]?.length);
      const tile = el(active ? 'a' : 'span');
      tile.className = found ? 'record-found' : 'record-absent';
      if (active) tile.href = '#plan-' + key;
      tile.append(el('strong',key.toUpperCase()),el('span',found ? 'Found' : '—'));
      tile.setAttribute('aria-label', key.toUpperCase() + (found ? ' record found' : ' no captured match'));
      strip.append(tile);
    }
    map.append(heading,strip);
  };
  if (pinned && pinned.din !== record.din) row(pinned,false);
  row(record,true);
  const toggle = el('button',pinned ? 'Clear pinned DIN' : 'Pin DIN to compare');
  toggle.type = 'button';
  toggle.onclick = () => {
    pinned = pinned ? null : record;
    map.replaceWith(recordMap(record,keys));
    $(pinned ? '#coverage-query' : '#record-map button').focus();
  };
  map.append(toggle,el('p',pinned ? 'Pinned in this tab. Choose another provincial result to compare. Copied links and exports contain the selected DIN only.' : 'Pin this row, then look up another DIN to put their records in the same chart.'));
  link(map,'Look for DIN ' + record.din + ' in Shortage Diary','/shortagediary/#din=' + record.din);
  return map;
}
function noMatch(query) {
  generation++;
  selection(null);
  $('#coverage-hits').replaceChildren();
  $('#coverage-result').replaceChildren(el('p', 'No matched DIN in the captured formularies. Check official sources; this is not a coverage decision.'));
  if (/^\d{8}$/.test(query)) link($('#coverage-result'),'Look for this DIN in Shortage Diary','/shortagediary/#din=' + query);
  $('#coverage-message').textContent = 'No captured match.';
  $('#coverage-query').value = query;
}
async function show(din, updateLocation=true) {
  const token = ++generation;
  try {
    din = validateDin(din);
    const prefix = din.slice(0, 3);
    if (!cache.has(prefix)) cache.set(prefix, await get('./data/coverage/' + prefix + '.json'));
    if (token !== generation) return;
    const record = cache.get(prefix)[din];
    if (!record) { noMatch(din); return; }
    selection(record);
    const grid = el('div');
    grid.className = 'grid thirds';
    grid.append(bcPanel(record.bc), extraPanel('sk', 'Saskatchewan', record.sk || []), onPanel(record.on),
      extraPanel('nb', 'New Brunswick', record.nb || []), nsPanel(record.ns || []));
    const keys = ['bc','sk','on','nb','ns'];
    Array.from(grid.children).forEach((panel,i) => {
      panel.id = 'plan-' + keys[i];
      panel.tabIndex = -1;
      const back = el('a','All provinces ↑');
      back.href = '#record-map';
      back.className = 'back';
      panel.querySelector('h4').after(back);
    });
    const transfer = el('button', 'Use DIN ' + din + ' in the Health Canada search');
    transfer.type = 'button';
    transfer.className = 'secondary';
    transfer.onclick = () => {
      $('#query').value = din;
      $('#query').dispatchEvent(new Event('prefill'));
      $('#federal').scrollIntoView();
      $('#query').focus({preventScroll:true});
    };
    const overview = el('div');
    overview.className = 'record-overview';
    overview.append(recordMap(record,keys), shortagePanel(din));
    $('#coverage-result').replaceChildren(el('h3', record.brand + ' · DIN ' + din), el('p', record.company), overview, transfer, grid);
    if (updateLocation) history.replaceState(null, '', selectedUrl(din));
    $('#coverage-message').textContent = 'Showing the captured records for DIN ' + din + '.';
    $('#coverage-query').value = din;
    $('#coverage-hits').replaceChildren();
  } catch (error) {
    if (token === generation) { selection(null); $('#coverage-result').replaceChildren(); $('#coverage-message').textContent = error.message; }
  }
}
$('#coverage-form').onsubmit = event => {
  event.preventDefault();
  const url = new URL(location.href);
  if (url.searchParams.has('din')) {
    url.searchParams.delete('din');
    history.replaceState(null, '', url);
  }
  const entered = $('#coverage-query').value.trim();
  const digits = compactDin(entered);
  const query = /^\d+$/.test(digits) ? digits : entered;
  if (/^\d+$/.test(query) && query.length !== 8) {
    generation++;
    selection(null);
    $('#coverage-hits').replaceChildren();
    $('#coverage-result').replaceChildren();
    $('#coverage-message').textContent = 'Enter all eight DIN digits, including any zeros at the start.';
    return;
  }
  if (/^\d{8}$/.test(query)) {
    if (index.some(row => row.din === query)) show(query);
    else noMatch(query);
    return;
  }
  generation++;
  selection(null);
  $('#coverage-result').replaceChildren();
  const hits = findProducts(index, query), out = $('#coverage-hits');
  out.replaceChildren();
  for (const row of hits) {
    const button = el('button', row.brand + ' · ' + row.din);
    button.type = 'button';
    button.onclick = () => show(row.din);
    out.append(button);
  }
  $('#coverage-message').textContent = hits.length ? hits.length + ' matching records shown. Select the exact product and DIN.' : 'No captured name match. Try the DIN or official source.';
};
$('#coverage-edit')?.addEventListener('click', () => {
  const query = $('#coverage-query');
  $('#provincial').scrollIntoView({block:'start'});
  query.focus({preventScroll:true});
  query.select();
});
$('#coverage-copy').onclick = async () => {
  if (!current) return;
  const url = selectedUrl(current.din);
  try { await navigator.clipboard.writeText(url.href); $('#coverage-message').textContent = 'Selection link copied.'; }
  catch { history.replaceState(null, '', url); $('#coverage-message').textContent = 'Copy the selection URL from your address bar.'; }
};
$('#coverage-export').onclick = () => {
  if (!current) return;
  const data = JSON.stringify({sources: status, notice: 'Listing is not eligibility, reimbursement or prescribing advice.', record: {...current, ns: current.ns || [], sk: current.sk || [], nb: current.nb || []}}, null, 2);
  const a = el('a');
  a.href = URL.createObjectURL(new Blob([data], {type:'application/json'}));
  a.download = 'din-' + current.din + '-formulary.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
$('#coverage-form button').disabled = true;
try {
  [index, status] = await Promise.all([get('./data/coverage/index.json'), get('./data/coverage/status.json')]);
  $('#coverage-form button').disabled = false;
  for (const button of document.querySelectorAll('[data-example]')) {
    button.onclick = () => {
      $('#coverage-query').value = button.dataset.example;
      $('#coverage-form').requestSubmit();
      ($('#coverage-hits button') || $('#coverage-query')).focus();
    };
  }
  $('.examples').hidden = false;
  const requested = new URL(location.href).searchParams.get('din') || $('#coverage-query').defaultValue;
  if (index.some(row => row.din === requested)) await show(requested, false);
  else noMatch(requested);
} catch (error) {
  selection(null);
  $('#coverage-message').textContent = error.message;
}
