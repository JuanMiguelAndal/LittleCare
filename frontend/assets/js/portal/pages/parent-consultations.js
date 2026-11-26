(async function () {
  const { esc, empty, modal } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'parent', page: 'consultations' }); if (!main) return;
  let status = '', rows = [], counts = {};
  const MODE = { in_clinic: 'In-clinic', video: 'Video', chat: 'Chat' };
  main.innerHTML = K.pageHead('Consultations', 'Your appointments and consultation history.', '<a class="btn primary" href="find-doctors.html">Book Consultation</a>') + '<div id="tabs"></div><div class="card" id="body"></div>';
  const body = main.querySelector('#body');

  const draw = () => K.load(body, async () => {
    const r = await S.appts.list({ status, page_size: 50 }); rows = r.data || []; counts = (r.meta && r.meta.counts) || counts;
    main.querySelector('#tabs').innerHTML = K.tabs([{ key: '', label: 'All', count: counts.all }, { key: 'confirmed', label: 'Upcoming', count: counts.upcoming }, { key: 'pending', label: 'Pending', count: counts.pending },
      { key: 'completed', label: 'Completed', count: counts.completed }, { key: 'cancelled', label: 'Cancelled', count: counts.cancelled }], status);
    main.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { status = b.dataset.tab; draw(); });
    setTimeout(() => body.querySelectorAll('[data-i]').forEach(b => b.onclick = () => ({ view, cancel, resched }[b.dataset.a](rows[+b.dataset.i]))), 0);
    if (!rows.length) return empty('calendar-days', status ? 'No consultations in this category.' : 'No consultations yet. Find a doctor to book your first one.');
    return K.table([{ h: 'Doctor', f: r => `<b>${esc(r.doctor_name)}</b><div class="muted small">${esc(r.doctor_affiliation || '')}</div>` }, { h: 'Baby', f: r => esc(r.child_name) },
      { h: 'When', f: r => esc(K.when(r.starts_at)) }, { h: 'Type', f: r => esc(MODE[r.mode] || r.mode) }, { h: 'Reason', f: r => esc(r.reason) }, { h: 'Status', f: r => K.statusPill(r.status, r.status_label) },
      { h: '', f: r => { const i = rows.indexOf(r), open = ['pending', 'confirmed'].includes(r.status); return `<div class="acts"><button class="btn ghost sm" data-a="view" data-i="${i}">Details</button>` +
        (open ? `<button class="btn ghost sm" data-a="resched" data-i="${i}">Reschedule</button><button class="btn ghost sm" data-a="cancel" data-i="${i}">Cancel</button>` : '') + '</div>'; } }], rows);
  });

  async function view(r) {
    const m = modal('Consultation details', `<dl class="kvs"><dt>Doctor</dt><dd>${esc(r.doctor_name)}</dd><dt>Baby</dt><dd>${esc(r.child_name)}</dd><dt>When</dt><dd>${esc(K.when(r.starts_at))}</dd><dt>Type</dt><dd>${esc(MODE[r.mode] || r.mode)}</dd>
      <dt>Reason</dt><dd>${esc(r.reason)}</dd><dt>Status</dt><dd>${K.statusPill(r.status, r.status_label)}</dd></dl><div id="n"></div>`);
    if (r.status !== 'completed') return;
    const n = m.el.querySelector('#n'); n.innerHTML = LC.ui.loading(1);
    try { const x = await S.appts.notes(r.id);
      n.innerHTML = `<h3 class="sub-h">Doctor’s notes</h3><div class="note-box"><b>Assessment</b><br>${esc(x.diagnosis || '—')}</div><div class="note-box"><b>Recommendations</b><br>${esc(x.recommendations || '—')}</div>` + (x.follow_up_date ? `<p>Follow-up: <b>${esc(LC.ui.fmtDate(x.follow_up_date))}</b></p>` : '');
    } catch (e) { n.innerHTML = '<p class="muted">The doctor hasn’t shared notes for this consultation yet.</p>'; }
  }
  async function cancel(r) { const reason = await K.ask('Cancel appointment', 'Reason (optional)', { okLabel: 'Cancel appointment', danger: true }); if (reason !== null && await K.act(() => S.appts.cancel(r.id, reason), 'Appointment cancelled.')) draw(); }
  async function resched(r) {
    const m = modal('Reschedule', `<form class="stack" novalidate><div id="slots">${LC.ui.loading(1)}</div><div class="modal-actions"><button type="button" class="btn ghost" data-close>Close</button><button class="btn primary" type="submit">Request new time</button></div></form>`, { wide: true });
    const box = m.el.querySelector('#slots'), form = m.el.querySelector('form');
    try { const s = (await S.doctors.slots(r.doctor_id, { mode: r.mode, to: new Date(Date.now() + 14 * 864e5).toISOString().slice(0, 10) })).slots || [], by = {}; s.forEach(x => (by[x.date] = by[x.date] || []).push(x));
      box.innerHTML = s.length ? Object.keys(by).map(day => `<div class="muted small">${esc(LC.ui.fmtDate(day, { weekday: 'long', month: 'short', day: 'numeric' }))}</div><div class="slots">${by[day].map(x => `<label><input type="radio" name="starts_at" value="${esc(x.starts_at)}"><span>${esc(LC.ui.fmtTime(x.starts_at))}</span></label>`).join('')}</div>`).join('') : '<div class="muted">No open times in the next two weeks.</div>';
    } catch (e) { box.innerHTML = `<div class="muted">${esc(e.message)}</div>`; }
    LC.ui.submitForm(form, async v => { if (!v.starts_at) throw new Error('Please choose a time.'); await S.appts.reschedule(r.id, v.starts_at); m.close(); toast('Reschedule requested. The doctor will confirm.', 'success'); draw(); });
  }
  draw();
})();
