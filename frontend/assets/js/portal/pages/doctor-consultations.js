(async function () {
  const { esc, empty, modal, submitForm } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'doctor', page: 'consultations' }); if (!main) return;
  let status = 'confirmed', rows = [];
  main.innerHTML = K.pageHead('Consultations', 'Run consultations, record notes and review history.') + '<div id="tabs"></div><div class="card" id="body"></div>';
  const body = main.querySelector('#body');
  const TABS = [{ key: 'confirmed', label: 'Scheduled' }, { key: 'in_progress', label: 'In progress' }, { key: 'completed', label: 'Completed' }];
  const draw = () => K.load(body, async () => {
    const r = await S.appts.list({ status, page_size: 50 }); rows = r.data || [];
    main.querySelector('#tabs').innerHTML = K.tabs(TABS, status);
    main.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { status = b.dataset.tab; draw(); });
    setTimeout(() => body.querySelectorAll('[data-i]').forEach(b => b.onclick = async () => {
      const r = rows[+b.dataset.i];
      if (b.dataset.a === 'start') { if (await K.act(() => S.appts.start(r.id), 'Consultation started.')) { status = 'in_progress'; draw(); } }
      else notes(r);
    }), 0);
    if (!rows.length) return empty('comments', 'Nothing here yet.');
    return K.table([{ h: 'Baby', f: r => `<b>${esc(r.child_name)}</b>` }, { h: 'When', f: r => esc(K.when(r.starts_at)) }, { h: 'Reason', f: r => esc(r.reason) }, { h: 'Status', f: r => K.statusPill(r.status, r.status_label) },
      { h: '', f: r => { const i = rows.indexOf(r); return r.status === 'confirmed' ? `<button class="btn primary sm" data-a="start" data-i="${i}">Start</button>` : `<button class="btn ${r.status === 'in_progress' ? 'primary' : 'ghost'} sm" data-a="notes" data-i="${i}">${r.status === 'in_progress' ? 'Notes & complete' : 'View notes'}</button>`; } }], rows);
  });

  async function notes(r) {
    let n = {}; try { n = await S.appts.notes(r.id); } catch (e) { if (e.status !== 404) return toast(e.message, 'error'); }
    const locked = r.status === 'completed' && n.finalized_at, active = r.status === 'in_progress';
    const m = modal('Consultation notes · ' + r.child_name, `<form class="stack" novalidate>
      <div class="field"><label for="diagnosis">Assessment</label><textarea id="diagnosis" class="in" name="diagnosis" rows="3" required maxlength="2000" ${locked ? 'disabled' : ''}>${esc(n.diagnosis || '')}</textarea></div>
      <div class="field"><label for="recommendations">Recommendations for the parent</label><textarea id="recommendations" class="in" name="recommendations" rows="3" required maxlength="2000" ${locked ? 'disabled' : ''}>${esc(n.recommendations || '')}</textarea></div>
      <div class="two"><div class="field"><label for="follow_up_date">Follow-up date</label><input id="follow_up_date" class="in" type="date" name="follow_up_date" value="${esc(n.follow_up_date || '')}" ${locked ? 'disabled' : ''}></div></div>
      <div class="field"><label for="private_notes">Private notes (not shown to parents)</label><textarea id="private_notes" class="in" name="private_notes" rows="2" maxlength="2000" ${locked ? 'disabled' : ''}>${esc(n.private_notes || '')}</textarea></div>
      ${locked ? '<p class="muted small">These notes were finalized and shared with the parent.</p>' : '<p class="muted small">Recommendations are shared with the parent only after you finalize.</p>'}
      <div class="modal-actions"><button type="button" class="btn ghost" data-close>Close</button>${locked ? '' : '<button class="btn ghost" type="submit">Save draft</button>'}${active ? '<button class="btn primary" type="button" data-finish>Finalize &amp; complete</button>' : ''}</div></form>`, { wide: true });
    const f = m.el.querySelector('form'), val = () => Object.fromEntries(new FormData(f));
    const save = async v => S.appts.saveNotes(r.id, { diagnosis: v.diagnosis.trim(), recommendations: v.recommendations.trim(), follow_up_date: v.follow_up_date || undefined, private_notes: (v.private_notes || '').trim() });
    submitForm(f, async v => { await save(v); toast('Draft saved.', 'success'); const b = f.querySelector('[type=submit]'); b.disabled = false; b.textContent = 'Save draft'; });
    f.querySelector('[data-finish]')?.addEventListener('click', async () => {
      if (!validateForm(f)) return;
      if (!await K.confirm('Complete consultation', 'This shares your recommendations with the parent and marks the visit completed.', 'Finalize & complete')) return;
      const ok = await K.act(async () => { await save(val()); await S.appts.finalize(r.id); await S.appts.complete(r.id); }, 'Consultation completed.');
      if (ok) { m.close(); status = 'completed'; draw(); }
    });
  }
  draw();
})();
