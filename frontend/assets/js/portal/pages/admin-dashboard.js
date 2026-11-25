(async function () {
  const { esc, empty } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'admin', page: 'dashboard' }); if (!main) return;
  const me = await LC.auth.me();
  main.innerHTML = K.pageHead('Welcome, ' + (me.first_name || 'Admin'), 'System overview and review queues.') + '<div id="body"></div>';
  const stat = (cls, ic, label, val, sub) => `<div class="card stat"><div class="ico ${cls}"><i data-icon="${ic}"></i></div><div><div class="lbl">${label}</div><div class="val">${val}</div><div class="sub">${sub}</div></div></div>`;
  K.load(main.querySelector('#body'), async () => {
    const [d, users, cons] = await Promise.all([S.admin.dashboard(), S.admin.users({ page_size: 1 }), S.admin.consultations({ page_size: 1 })]);
    const st = d.stats || {}, us = (users.meta && users.meta.stats) || {}, cm = cons.meta || {}, cs = cm.stats || {};
    const trend = (d.consultations_trend || []).map(t => ({ label: t.month, value: t.count }));
    return `<div class="grid g4">${stat('i-blue', 'users', 'Registered Parents', us.total_users ?? '—', (us.new_this_month ?? 0) + ' new this month')}
      ${stat('i-green', 'stethoscope', 'Verified Doctors', st.verified_doctors ?? '—', 'Approved by admin')}
      ${stat('i-amber', 'shield-halved', 'Pending Verifications', st.pending_verifications ?? 0, '<a class="link" href="verifications.html">Review now</a>')}
      ${stat('i-purple', 'comments', 'Total Consultations', cm.total ?? '—', (st.consultations_this_month ?? 0) + ' this month')}</div>
      <div class="grid mt panels"><div class="card"><div class="card-head"><h2>Consultations by month</h2><a class="link" href="reports.html">Reports</a></div>${trend.length ? K.barChart(trend, { label: 'Consultations by month' }) : empty('chart-column', 'No consultation data yet.')}</div>
      <div class="card"><h2>Consultation status</h2>${[['Completed', cs.completed, 'pill-green'], ['Pending', cs.pending, 'pill-amber'], ['Cancelled', cs.cancelled, 'pill-gray']].map(([l, v, c]) => `<div class="kv"><span>${l}</span><span class="pill ${c}">${esc(v ?? 0)}</span></div>`).join('')}<p class="muted small">This month</p></div></div>
      <div class="grid mt panels"><div class="card"><h2>Recent system activity</h2>${(d.recent_activity || []).length ? d.recent_activity.map(a => `<div class="row-item"><div class="grow"><b>${esc(a.title)}</b><span class="sub">${esc(a.subtitle || '')}</span></div><span class="muted small">${esc(a.time_ago || '')}</span></div>`).join('') : empty('clock', 'No recent activity.')}</div>
      <div class="card"><h2>Pending doctors</h2>${(d.pending_verifications || []).length ? d.pending_verifications.map(p => `<div class="row-item"><div class="grow"><b>${esc(p.name)}</b><span class="sub">${esc(p.specialty || '')}</span></div></div>`).join('') : empty('shield-halved', 'No pending verifications.')}</div></div>`;
  });
})();
