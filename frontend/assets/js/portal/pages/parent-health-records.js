(async function () {
  const { esc, fmtDate, ageLabel, empty, modal, submitForm } = LC.ui, K = LC.kit, R = LC.svc.rec;
  const main = await LC.layout.mount({ role: 'parent', page: 'health-records' }); if (!main) return;
  let child, tab = (location.hash || '#growth').slice(1);
  const TABS = [{ key: 'growth', label: 'Growth' }, { key: 'immunizations', label: 'Immunizations' }, { key: 'history', label: 'Medical history & notes' }, { key: 'checkups', label: 'Checkups' }];
  const today = new Date().toISOString().slice(0, 10), num = v => (v === '' || v == null ? undefined : +v);
  const body = () => document.getElementById('tab-body');

  async function init() {
    main.innerHTML = K.pageHead('Health Records', 'Growth, vaccines, medical history and checkups for your baby.') + LC.ui.loading(2);
    try { const r = await LC.svc.currentChild(); child = r.child; } catch (e) { main.innerHTML = K.pageHead('Health Records') + LC.ui.errorBox(e, true); main.querySelector('[data-retry]').onclick = init; hydrateIcons(main); return; }
    if (!child) { main.innerHTML = K.pageHead('Health Records') + `<div class="card">${LC.svc.noChild()}</div>`; hydrateIcons(main); return; }
    if (!TABS.some(t => t.key === tab)) tab = 'growth';
    main.innerHTML = K.pageHead('Health Records', `${child.first_name} · ${ageLabel(child.birth_date)}`) + K.tabs(TABS, tab) + '<div class="card" id="tab-body"></div>';
    main.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { tab = b.dataset.tab; history.replaceState(null, '', '#' + tab); main.querySelectorAll('[data-tab]').forEach(x => x.classList.toggle('on', x === b)); show(); });
    show();
  }
  const show = () => K.load(body(), { growth, immunizations, history: hist, checkups }[tab]);
  const reload = () => show();
  const form = (title, html, onSave, okLabel = 'Save') => {
    const m = modal(title, `<form class="stack" novalidate>${html}<div class="modal-actions"><button type="button" class="btn ghost" data-close>Cancel</button><button class="btn primary" type="submit">${okLabel}</button></div></form>`);
    submitForm(m.el.querySelector('form'), async v => { await onSave(v); m.close(); toast('Saved.', 'success'); reload(); }); return m;
  };
  const fld = (id, label, extra = '', val = '') => `<div class="field"><label for="${id}">${label}</label><input id="${id}" class="in" name="${id}" value="${esc(val)}" ${extra}></div>`;

  /* ---- growth ---- */
  async function growth() {
    const rows = (await R.growth(child.id)).slice().sort((a, b) => a.measured_on < b.measured_on ? -1 : 1);
    const head = `<div class="card-head"><h2>Growth measurements</h2><button class="btn primary sm" data-add>Add measurement</button></div>`;
    setTimeout(() => body().querySelector('[data-add]').onclick = () => growthForm(), 0);
    if (!rows.length) return head + empty('chart-line', 'No growth measurements yet. Add your baby’s first weight and length.');
    const chart = K.lineChart(rows.map(r => ({ x: fmtDate(r.measured_on, { month: 'short', day: 'numeric' }), y: r.weight_kg })), { unit: ' kg', label: 'Weight over time' });
    setTimeout(() => body().querySelectorAll('[data-edit]').forEach(b => b.onclick = () => growthForm(rows.find(r => r.id === b.dataset.edit))), 0);
    setTimeout(() => body().querySelectorAll('[data-del]').forEach(b => b.onclick = async () => { if (await K.confirm('Delete measurement', 'This cannot be undone.', 'Delete', true) && await K.act(() => R.delGrowth(b.dataset.del), 'Deleted.')) reload(); }), 0);
    return head + (chart ? `<h3 class="sub-h">Weight (kg)</h3>${chart}` : '') + K.table([
      { h: 'Date', f: r => esc(fmtDate(r.measured_on)) }, { h: 'Weight (kg)', f: r => esc(r.weight_kg ?? '—') }, { h: 'Length (cm)', f: r => esc(r.length_cm ?? '—') },
      { h: 'Head (cm)', f: r => esc(r.head_circ_cm ?? '—') }, { h: 'BMI', f: r => esc(r.bmi ?? '—') }, { h: 'Source', f: r => esc(K.cap(r.source)) },
      { h: '', f: r => `<div class="acts"><button class="btn ghost sm" data-edit="${esc(r.id)}">Edit</button><button class="btn ghost sm" data-del="${esc(r.id)}">Delete</button></div>` }], rows.slice().reverse());
  }
  function growthForm(r) {
    const f = r || {};
    form(r ? 'Edit measurement' : 'Add measurement', fld('measured_on', 'Date measured', `type="date" max="${today}" required`, f.measured_on || today) +
      `<div class="two">${fld('weight_kg', 'Weight (kg)', 'type="number" step="0.01" min="0.3" max="30"', f.weight_kg ?? '')}${fld('length_cm', 'Length (cm)', 'type="number" step="0.1" min="20" max="130"', f.length_cm ?? '')}</div>` +
      fld('head_circ_cm', 'Head circumference (cm, optional)', 'type="number" step="0.1" min="20" max="70"', f.head_circ_cm ?? ''), async v => {
      const b = { measured_on: v.measured_on, weight_kg: num(v.weight_kg), length_cm: num(v.length_cm), head_circ_cm: num(v.head_circ_cm) };
      if (b.weight_kg == null && b.length_cm == null) throw new Error('Enter a weight or a length.');
      r ? await R.updGrowth(r.id, b) : await R.addGrowth(child.id, b);
    });
  }

  /* ---- immunizations ---- */
  async function immunizations() {
    const rows = await R.imms(child.id);
    setTimeout(() => {
      body().querySelectorAll('[data-log]').forEach(b => b.onclick = () => immForm(rows[+b.dataset.log], false));
      body().querySelectorAll('[data-edit]').forEach(b => b.onclick = () => immForm(rows[+b.dataset.edit], true));
      body().querySelectorAll('[data-del]').forEach(b => b.onclick = async () => { if (await K.confirm('Delete vaccine record', 'This cannot be undone.', 'Delete', true) && await K.act(() => R.delImm(b.dataset.del), 'Deleted.')) reload(); });
    }, 0);
    if (!rows.length) return '<div class="card-head"><h2>Immunization schedule</h2></div>' + empty('syringe', 'No vaccine schedule available yet.');
    return '<div class="card-head"><h2>Immunization schedule</h2></div>' + K.table([
      { h: 'Vaccine', f: r => `<b>${esc(r.vaccine_name)}</b><div class="muted small">${esc(r.vaccine_code || '')}</div>` }, { h: 'Dose', f: r => esc(r.dose_number) },
      { h: 'Status', f: r => K.statusPill(r.status) }, { h: 'Recommended', f: r => esc(fmtDate(r.recommended_date)) },
      { h: 'Given on', f: r => esc(r.administered_on ? fmtDate(r.administered_on) : '—') }, { h: 'Facility', f: r => esc(r.facility || '—') },
      { h: '', f: (r, i) => '' }].map((c, i, a) => i === a.length - 1 ? { h: '', f: r => { const i = rows.indexOf(r);
        return r.status === 'given' && r.id ? `<div class="acts"><button class="btn ghost sm" data-edit="${i}">Edit</button><button class="btn ghost sm" data-del="${esc(r.id)}">Delete</button></div>` : `<button class="btn primary sm" data-log="${i}">Log dose</button>`; } } : c), rows);
  }
  function immForm(r, editing) {
    form((editing ? 'Edit ' : 'Log ') + r.vaccine_name + ' · dose ' + r.dose_number,
      fld('administered_on', 'Date given', `type="date" max="${today}" required`, r.administered_on || today) + fld('facility', 'Clinic or hospital', '', r.facility || '') +
      `<div class="two">${fld('administered_by', 'Given by', '', r.administered_by || '')}${fld('lot_number', 'Lot number', '', r.lot_number || '')}</div>` + fld('notes', 'Notes', '', r.notes || ''), async v => {
      const b = { administered_on: v.administered_on, facility: v.facility.trim(), administered_by: v.administered_by.trim(), lot_number: v.lot_number.trim(), notes: v.notes.trim() };
      editing ? await R.updImm(r.id, b) : await R.addImm(child.id, Object.assign({ vaccine_id: r.vaccine_id, dose_number: r.dose_number }, b));
    });
  }

  /* ---- medical history + notes ---- */
  async function hist() {
    const rows = await R.hist(child.id);
    setTimeout(() => body().querySelector('[data-add]').onclick = () => form('Add medical history or note',
      `<div class="field"><label for="entry_type">Type</label><select id="entry_type" class="in" name="entry_type" required><option value="note">Health note</option><option value="allergy">Allergy</option><option value="condition">Condition</option><option value="medication">Medication</option><option value="surgery">Surgery</option><option value="hospitalization">Hospitalization</option><option value="family_history">Family history</option></select></div>` +
      fld('title', 'Title', 'required maxlength="120"') + `<div class="field"><label for="description">Details</label><textarea id="description" class="in" name="description" rows="3" maxlength="800"></textarea></div>` + fld('onset_date', 'Date (optional)', `type="date" max="${today}"`),
      async v => R.addHist(child.id, { entry_type: v.entry_type, title: v.title.trim(), description: v.description.trim(), onset_date: v.onset_date || undefined })), 0);
    const head = '<div class="card-head"><h2>Medical history & health notes</h2><button class="btn primary sm" data-add>Add entry</button></div>';
    if (!rows.length) return head + empty('notes-medical', 'No entries yet. Add allergies, conditions or health notes.');
    return head + K.table([{ h: 'Type', f: r => K.statusPill('scheduled', K.cap(r.entry_type)).replace('pill-blue', 'pill-purple') }, { h: 'Title', f: r => `<b>${esc(r.title)}</b>` },
      { h: 'Details', f: r => esc(r.description || '—') }, { h: 'Date', f: r => esc(r.onset_date ? fmtDate(r.onset_date) : '—') }], rows) +
      '<p class="muted small" style="margin-top:10px">Editing or deleting entries is not available yet.</p>';
  }

  /* ---- checkups ---- */
  async function checkups() {
    const rows = await R.checkups(child.id);
    setTimeout(() => body().querySelector('[data-add]').onclick = () => form('Record pediatric checkup', fld('checkup_type', 'Type of checkup', 'required', 'Routine Checkup') +
      `<div class="two">${fld('checkup_date', 'Date', `type="date" max="${today}" required`, today)}${fld('provider_name', 'Doctor or clinic')}</div>` +
      `<div class="field"><label for="summary">Summary</label><textarea id="summary" class="in" name="summary" rows="3" maxlength="800"></textarea></div>`,
      async v => R.addCheckup(child.id, { checkup_type: v.checkup_type.trim(), checkup_date: v.checkup_date, provider_name: v.provider_name.trim(), summary: v.summary.trim() })), 0);
    const head = '<div class="card-head"><h2>Pediatric checkups</h2><button class="btn primary sm" data-add>Record checkup</button></div>';
    if (!rows.length) return head + empty('file-medical', 'No checkups recorded yet.');
    return head + K.table([{ h: 'Date', f: r => esc(fmtDate(r.checkup_date)) }, { h: 'Type', f: r => `<b>${esc(r.checkup_type)}</b>` }, { h: 'Provider', f: r => esc(r.provider_name || '—') }, { h: 'Summary', f: r => esc(r.summary || '—') }], rows);
  }
  init();
})();
