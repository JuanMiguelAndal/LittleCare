/* Guarded landing page for doctor and admin portals until their full dashboards are built.
   Uses the real layout, role guard, sign-out and notifications. */
(async function () {
  const role = document.body.dataset.role, { esc } = LC.ui;
  const main = await LC.layout.mount({ role, page: 'dashboard' });
  if (!main) return;
  const me = await LC.auth.me();
  const v = me.doctor_verification;
  let banner = '';
  if (role === 'doctor') {
    const msg = { pending: ['pill-amber', 'Your application is under review. You will appear to parents once an administrator approves it.'],
      rejected: ['pill-red', 'Your application was not approved. Please contact support for next steps.'],
      approved: ['pill-blue', 'Your account is verified.'] }[v];
    if (msg) banner = `<div class="card" style="margin-bottom:16px"><span class="pill ${msg[0]}">${esc(v === 'approved' ? 'Verified' : v[0].toUpperCase() + v.slice(1))}</span> ${esc(msg[1])}</div>`;
  }
  main.innerHTML = `<div class="page-head"><div><h1>${role === 'doctor' ? 'Welcome, Dr. ' + esc(me.last_name || '') : 'Welcome, ' + esc(me.first_name || 'Admin')}</h1>
    <p>${role === 'doctor' ? 'Your patients and appointments will appear here.' : 'System overview and review queues will appear here.'}</p></div></div>${banner}
    <div class="card">${LC.ui.empty('clock', 'This portal’s pages are being connected to the backend. Sign-in, role protection and sign-out already work.')}</div>`;
  hydrateIcons(main);
})();
