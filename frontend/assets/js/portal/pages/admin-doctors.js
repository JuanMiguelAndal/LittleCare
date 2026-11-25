(async function () {
  const { esc, empty, fmtDate } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'admin', page: 'doctors' }); if (!main) return;
  let rows = [];
  main.innerHTML = K.pageHead('Doctors', 'Registered healthcare professionals.') + `<form class="toolbar" data-live role="search"><input class="in grow" id="q" placeholder="Search name or email…" aria-label="Search doctors">
    <select class="in" id="st" aria-label="Verification"><option value="">All</option><option value="approved">Verified</option><option value="pending">Pending</option><option value="rejected">Rejected</option></select></form><div class="card" id="body"></div>`;
  const body = main.querySelector('#body'), q = main.querySelector('#q'), st = main.querySelector('#st');
  main.querySelector('form').addEventListener('submit', e => e.preventDefault());
  const draw = () => K.load(body, async () => {
    rows = (await S.admin.verifs({ q: q.value.trim(), status: st.value, page_size: 100 })).data || [];
    setTimeout(() => body.querySelectorAll('[data-i]').forEach(b => b.onclick = async () => {
      const r = rows[+b.dataset.i];
      if (b.dataset.a === 'suspend') { const reason = await K.ask('Deactivate doctor account', 'Reason (required)', { required: true, okLabel: 'Deactivate', danger: true }); if (reason && await K.act(() => S.admin.suspend(r.doctor_id, reason), 'Account deactivated.')) draw(); }
      else if (await K.act(() => S.admin.reactivate(r.doctor_id), 'Account activated.')) draw();
    }), 0);
    if (!rows.length) return empty('stethoscope', 'No doctors match.');
    return K.table([{ h: 'Doctor', f: r => `<b>${esc(r.name)}</b><div class="muted small">${esc(r.email || '')}</div>` }, { h: 'Specialty', f: r => esc(r.specialty || '—') }, { h: 'PRC license', f: r => esc(r.prc_license_no || '—') },
      { h: 'Affiliation', f: r => esc(r.affiliation || '—') }, { h: 'Experience', f: r => esc(r.years_experience != null ? r.years_experience + ' yrs' : '—') }, { h: 'Verification', f: r => K.statusPill(r.status) },
      { h: 'Account', f: r => r.status === 'approved' ? `<div class="acts"><button class="btn ghost sm" data-a="suspend" data-i="${rows.indexOf(r)}">Deactivate</button><button class="btn ghost sm" data-a="react" data-i="${rows.indexOf(r)}">Activate</button></div>` : '—' }], rows);
  });
  q.addEventListener('input', K.debounce(draw, 350)); st.addEventListener('change', draw); draw();
})();
