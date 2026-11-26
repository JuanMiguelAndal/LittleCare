/* LittleCare doctors.js: public doctor directory.
   Backend hand-off: call renderDoctors([{ name, specialty, hospital, rating, consultations }]) with verified doctors
   (or render the .pdoc cards server-side). Until then the directory shows an empty state. */
(function () {
  const list = document.getElementById('doc-list'), tpl = document.getElementById('doctor-card');
  if (!list || !tpl) return;
  const empty = document.getElementById('doc-empty'), q = document.getElementById('doc-q'), spec = document.getElementById('doc-spec');
  let doctors = [];
  function paint() {
    const t = q.value.trim().toLowerCase(), s = spec.value;
    const rows = doctors.filter(d => (!s || d.specialty === s) && (!t || (d.name + ' ' + (d.hospital || '')).toLowerCase().includes(t)));
    list.innerHTML = '';
    rows.forEach(d => {
      const node = tpl.content.cloneNode(true);
      node.querySelector('[data-f=name]').textContent = 'Dr. ' + d.name;
      node.querySelector('[data-f=specialty]').textContent = d.specialty;
      node.querySelector('[data-f=meta]').textContent = [d.rating ? 'Rating ' + d.rating : '', d.consultations ? d.consultations + ' consultations' : '', d.hospital || ''].filter(Boolean).join(' · ');
      const book = node.querySelector('a.btn'); if (book) { book.href = LCPublic.bookHref(d.id); book.textContent = 'Book Appointment'; }
      list.appendChild(node);
    });
    hydrateIcons(list);
    empty.hidden = rows.length > 0;
    if (!rows.length && doctors.length) empty.querySelector('.empty').innerHTML = 'No doctors match your search. Try a different name or specialty.';
  }
  window.renderDoctors = function (data) {
    doctors = Array.isArray(data) ? data : [];
    const keep = spec.value;
    spec.innerHTML = '<option value="">All Specialties</option>' + [...new Set(doctors.map(d => d.specialty))].sort().map(x => `<option></option>`).join('');
    [...spec.options].slice(1).forEach((o, i) => { const v = [...new Set(doctors.map(d => d.specialty))].sort()[i]; o.value = v; o.textContent = v; });
    spec.value = keep; paint();
  };
  document.getElementById('doc-filter').addEventListener('submit', e => e.preventDefault());
  q.addEventListener('input', paint); spec.addEventListener('change', paint);
  paint();
})();
