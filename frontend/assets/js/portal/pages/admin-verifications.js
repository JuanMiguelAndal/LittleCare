(async function () {
  const { esc, empty, modal, fmtDate } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'admin', page: 'verifications' }); if (!main) return;
  let status = 'pending', rows = [];
  main.innerHTML = K.pageHead('Verifications', 'Review doctor applications before they go live.') + '<div id="tabs"></div><div class="card" id="body"></div>';
  const body = main.querySelector('#body');
  const draw = () => K.load(body, async () => {
    const r = await S.admin.verifs({ status, page_size: 50 }); rows = r.data || []; const s = (r.meta && r.meta.stats) || {};
    main.querySelector('#tabs').innerHTML = K.tabs([{ key: 'pending', label: 'Pending', count: s.pending }, { key: 'approved', label: 'Approved' }, { key: 'rejected', label: 'Rejected' }], status);
    main.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { status = b.dataset.tab; draw(); });
    setTimeout(() => body.querySelectorAll('[data-i]').forEach(b => b.onclick = () => review(rows[+b.dataset.i])), 0);
    if (!rows.length) return empty('shield-halved', 'No ' + status + ' applications.');
    return K.table([{ h: 'Doctor', f: r => `<b>${esc(r.name)}</b><div class="muted small">${esc(r.email || '')}</div>` }, { h: 'Specialty', f: r => esc(r.specialty || '—') }, { h: 'PRC license', f: r => esc(r.prc_license_no || '—') },
      { h: 'Submitted', f: r => esc(r.submitted_at ? fmtDate(r.submitted_at) : '—') }, { h: 'Documents', f: r => esc(r.documents_count ?? 0) }, { h: 'Status', f: r => K.statusPill(r.status) },
      { h: '', f: r => `<button class="btn ${r.status === 'pending' ? 'primary' : 'ghost'} sm" data-i="${rows.indexOf(r)}">${r.status === 'pending' ? 'Review' : 'View'}</button>` }], rows);
  });
  async function review(r) {
    const m = modal('Review · ' + r.name, `<dl class="kvs"><dt>Email</dt><dd>${esc(r.email || '')}</dd><dt>Specialty</dt><dd>${esc(r.specialty || '—')}</dd><dt>PRC license</dt><dd>${esc(r.prc_license_no || '—')}</dd>
      <dt>Affiliation</dt><dd>${esc(r.affiliation || '—')}</dd><dt>Experience</dt><dd>${esc(r.years_experience ?? '—')} years</dd><dt>Status</dt><dd>${K.statusPill(r.status)}</dd>${r.rejection_reason ? `<dt>Rejection reason</dt><dd>${esc(r.rejection_reason)}</dd>` : ''}</dl>
      <h3 class="sub-h">Submitted credentials</h3><div id="docs">${LC.ui.loading(1)}</div>
      ${r.status === 'pending' ? '<label class="check" style="margin:12px 0"><input type="checkbox" id="ok"> I have reviewed the submitted credentials</label><div class="modal-actions"><button class="btn danger" data-rej>Reject</button><button class="btn primary" data-app>Approve</button></div>' : ''}`, { wide: true });
    const box = m.el.querySelector('#docs');
    try { const d = await S.admin.docs(r.id); box.innerHTML = (d.documents || []).length ? d.documents.map(x => `<div class="row-item"><div class="grow"><b>${esc(K.cap(x.doc_type))}</b><span class="sub">Uploaded ${esc(fmtDate(x.uploaded_at))}</span></div>${x.download_url ? `<a class="btn ghost sm" href="${esc(x.download_url)}" target="_blank" rel="noopener noreferrer">Open</a>` : ''}</div>`).join('') + '<p class="muted small">Links expire after 5 minutes.</p>' : '<p class="muted">No documents were uploaded.</p>'; }
    catch (e) { box.innerHTML = `<p class="muted">${esc(e.message)}</p>`; }
    m.el.querySelector('[data-app]')?.addEventListener('click', async () => {
      if (!m.el.querySelector('#ok').checked) return toast('Please confirm you reviewed the credentials.', 'error');
      if (await K.act(() => S.admin.approve(r.id), 'Doctor approved. They will now appear to parents.')) { m.close(); draw(); }
    });
    m.el.querySelector('[data-rej]')?.addEventListener('click', async () => {
      const reason = await K.ask('Reject application', 'Rejection reason (required, shared with the doctor)', { required: true, okLabel: 'Reject', danger: true });
      if (reason && await K.act(() => S.admin.reject(r.id, reason), 'Application rejected.')) { m.close(); draw(); }
    });
  }
  draw();
})();
