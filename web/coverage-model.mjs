export function findProducts(index,query,limit=40){const q=String(query).trim().toLocaleLowerCase();return index.filter(r=>[r.din,r.brand,r.company,r.generic,r.ns_terms,r.sk_terms].join(' ').toLocaleLowerCase().includes(q)).slice(0,limit)}
export function planLabel(row){if(row.plan==='NB')return 'Non-benefit record';if(row.plan==='SA')return 'Special Authority required';return 'Plan record present: '+row.plan_description}
export function validateDin(value){const din=String(value).trim();if(!/^\d{8}$/.test(din))throw Error('Enter all eight DIN digits, including leading zeros.');return din}
