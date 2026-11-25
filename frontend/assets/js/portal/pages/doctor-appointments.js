(async function () {
  const { esc, empty, modal } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'doctor', page: 'appointments' }); if (!main) return;
  let status = 'pending', rows = [];
  const MODE = { in_clinic: 'In-clinic', video: 'Video', chat: 'Chat' };
  main.innerHTML = K.pageHead('Appointments', 'Requests from parents and your upcoming visits.') + '<div id="tabs"></div><div class="card" id="body"></div>';
  const body = main.querySelector('#body');
  const draw = () => K.load(body, async () => {
    const r = await S.appts.list({ status, page_size: 50 }); rows = r.data || []; const c = (r.meta && r.meta.counts) || {};
    main.querySelector('#tabs').innerHTML = K.tabs([{ key: 'pending', label: 'Requests', count: c.pending }, { key: 'confirmed', label: 'Upcoming', count: c.upcoming }, { key: 'completed', label: 'Completed', count: c.completed }, { key: 'cancelled', label: 'Cancelled', count: c.cancelled }, { key: '', label: 'All', count: c.all }], status);
    main.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { status = b.dataset.tab; draw(); });
    setTimeout(() => body.querySelectorAll('[data-i]').forEach(b => b.onclick = async () => {
      const r = rows[+b.dataset.i], a = b.dataset.a;
      if (a === 'view') return view(r);
      if (a === 'ok' && await K.act(() => S.appts.approve(r.id), 'Appointment accepted.')) draw();
      if (a === 'no') { const t = await K.ask('Decline request', 'Reason (optional)', { okLabel: 'Decline', danger: true }); if (t !== null && await K.act(() => S.appts.decline(r.id, t), 'Request declined.')) draw(); }
      if (a === 'cancel') { const t = await K.ask('Cancel appointment', 'Reason (optional)', { okLabel: 'Cancel appointment', danger: true }); if (t !== null && await K.act(() => S.appts.cancel(r.id, t), 'Appointment cancelled.')) draw(); }
    }), 0);
    if (!rows.length) return empty('calendar-check', status === 'pending' ? 'No pending requests.' : 'No appointments in this category.');
    return K.table([{ h: 'Baby', f: r => `<b>${esc(r.child_name)}</b>` }, { h: 'When', f: r => esc(K.when(r.starts_at)) }, { h: 'Type', f: r => esc(MODE[r.mode] || r.mode) }, { h: 'Reason', f: r => esc(r.reason) },
      { h: 'Status', f: r => K.statusPill(r.status, r.status_label) }, { h: '', f: r => { const i = rows.indexOf(r); return '<div class="acts">' + (r.status === 'pending' ? `<button class="btn primary sm" data-a="ok" data-i="${i}">Accept</button><button class="btn ghost sm" data-a="no" data-i="${i}">Decline</button>` : '') +
        (r.status === 'confirmed' ? `<button class="btn ghost sm" data-a="cancel" data-i="${i}">Cancel</button>` : '') + `<button class="btn ghost sm" data-a="view" data-i="${i}">Details</button></div>`; } }], rows);
  });
  function view(r) {
    modal('Appointment details', `<dl class="kvs"><dt>Baby</dt><dd>${esc(r.child_name)}</dd><dt>When</dt><dd>${esc(K.when(r.starts_at))}</dd><dt>Type</dt><dd>${esc(MODE[r.mode] || r.mode)}</dd><dt>Reason</dt><dd>${esc(r.reason)}</dd><dt>Status</dt><dd>${K.statusPill(r.status, r.status_label)}</dd></dl>`);
  }
  draw();
})();
