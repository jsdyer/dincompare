export function records(payload) {
  return Array.isArray(payload) ? payload : Array.isArray(payload?.data) ? payload.data : [];
}
export function groupProducts(payload, number) {
  const grouped = new Map();
  for (const item of records(payload)) {
    if (String(item.licence_number) !== number || !/^\d+$/.test(String(item.lnhpd_id))) continue;
    const id = String(item.lnhpd_id);
    if (!grouped.has(id)) grouped.set(id, { record: item, names: [] });
    const group = grouped.get(id);
    if (item.flag_primary_name === 1) group.record = item;
    if (item.product_name && !group.names.includes(item.product_name)) group.names.push(item.product_name);
  }
  return [...grouped.values()];
}
export function medicinalIngredient(i) {
  const quantity = [i.quantity, i.quantity_unit_of_measure].filter(v => v !== null && v !== undefined && v !== '').join(' ');
  const unit = String(i.potency_unit_of_measure ?? '').trim();
  const amount = i.potency_amount;
  const potency = amount !== null && amount !== undefined && String(amount).trim() && (Number(amount) !== 0 || unit)
    ? ['potency', amount, unit].filter(v => v !== '').join(' ') : '';
  return [i.ingredient_name || 'Unnamed ingredient', quantity, potency, i.source_material ? 'source ' + i.source_material : ''].filter(Boolean).join(' · ');
}
const endpoint = 'https://health-products.canada.ca/api/natural-licences/';
async function fetchJson(path, id) {
  const query = new URLSearchParams({id, lang:'en', type:'json'});
  const response = await fetch(`${endpoint}${path}/?${query}`, {referrerPolicy:'no-referrer'});
  if (!response.ok) throw new Error(`Health Canada returned ${response.status}`);
  return response.json();
}
if (typeof document !== 'undefined') {
  const form = document.querySelector('#npn-form');
  const message = document.querySelector('#message');
  const results = document.querySelector('#results');
  const prefill = new URL(location.href).searchParams.get('npn');
  if (/^\d{8}$/.test(prefill)) {
    document.querySelector('#npn').value = prefill;
    results.replaceChildren();
    message.textContent = 'Submit to look up licence ' + prefill + ' in Health Canada’s database.';
  }
  function add(parent, tag, text) { const el = document.createElement(tag); el.textContent = text; parent.append(el); return el; }
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const number = document.querySelector('#npn').value.trim();
    if (!/^\d{8}$/.test(number)) { message.textContent = 'Enter exactly eight digits, including any leading zeroes.'; return; }
    results.replaceChildren(); message.textContent = 'Checking Health Canada…';
    try {
      const groups = groupProducts(await fetchJson('productlicence', number), number);
      if (!groups.length) { message.textContent = 'No matching licence was returned. Check the number and try the official search.'; return; }
      message.textContent = `Health Canada returned ${groups.length} licence record${groups.length === 1 ? '' : 's'}. Retrieved ${new Date().toLocaleString('en-CA')}.`;
      for (const {record, names} of groups) {
        const section = document.createElement('section'); results.append(section);
        add(section, 'h2', record.product_name || `Licence ${number}`);
        add(section, 'p', `Licence number: ${number} · Company: ${record.company_name || 'Not supplied'} · Form: ${record.dosage_form || 'Not supplied'}`);
        add(section, 'p', `Licence date: ${record.licence_date || 'Not supplied'} · Revised: ${record.revised_date || 'Not supplied'}`);
        if (names.length > 1) add(section, 'p', `Other names in the record: ${names.filter(n => n !== record.product_name).join('; ')}`);
        const ingredientText = add(section, 'p', 'Loading medicinal ingredients…');
        try {
          const ingredients = records(await fetchJson('medicinalingredient', String(record.lnhpd_id)));
          ingredientText.textContent = ingredients.length ? 'Medicinal ingredients: ' + ingredients.map(medicinalIngredient).join('; ') : 'No medicinal ingredients were returned; see the official record.';
        } catch { ingredientText.textContent = 'Medicinal ingredients could not be loaded. Check the official record.'; }
        const link = document.createElement('a'); link.href = `https://health-products.canada.ca/lnhpd-bdpsnh/info?licence=${encodeURIComponent(number)}`; link.textContent = 'Open the official product record'; section.append(link);
      }
    } catch { message.textContent = 'Health Canada could not be reached. Try again or use the official database linked below.'; }
  });
}
