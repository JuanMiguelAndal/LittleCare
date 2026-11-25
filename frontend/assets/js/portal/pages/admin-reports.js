(async function () {
  const { esc, empty } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'admin', page: 'reports' }); if (!main) return;
  main.innerHTML = K.pageHead('Reports', 'Registrations, verifications and consultations.', '<button class="btn ghost" id="exp">Export CSV</button>') + '<div id="body"></div>';
  let exportRows = [];
  K.load(main.querySelector('#body'), async () => {
    const [d, users, ver, cons] = await Promise.all([S.admin.dashboard(), S.admin.users({ page_size: 1 }), S.admin.verifs({ status: 'pending', page_size: 1 }), S.admin.consultations({ page_size: 1 })]);
    const us = (users.meta && users.meta.stats) || {}, vs = (ver.meta && ver.meta.stats) || {}, cm = cons.meta || {}, cs = cm.stats || {}, st = d.stats || {};
    exportRows = [['Parents registered', us.total_users], ['New parents this month', us.new_this_month], ['Suspended parents', us.suspended], ['Verified doctors', st.verified_doctors], ['Pending verifications', vs.pending],
      ['Approved this month', vs.approved_this_month], ['Rejected this month', vs.rejected_this_month], ['Average review time (days)', vs.avg_review_time_days], ['Consultations (all time)', cm.total], ['Consultations this month', cs.total_this_month ?? st.consultations_this_month]];
    const trend = (d.consultations_trend || []).map(t => ({ label: t.month, value: t.count }));
    const kv = rows => rows.map(([l, v]) => `<div class="kv"><span>${esc(l)}</span><b>${esc(v ?? '—')}</b></div>`).join('');
    return `<div class="grid g3"><div class="card"><h2>User registrations</h2>${kv([['Total parents', us.total_users], ['New this month', us.new_this_month], ['Active today', us.active_today], ['Suspended', us.suspended]])}</div>
      <div class="card"><h2>Doctor verifications</h2>${kv([['Verified doctors', st.verified_doctors], ['Pending', vs.pending], ['Approved this month', vs.approved_this_month], ['Rejected this month', vs.rejected_this_month], ['Avg. review (days)', vs.avg_review_time_days]])}</div>
      <div class="card"><h2>Consultations</h2>${kv([['All time', cm.total], ['This month', cs.total_this_month ?? st.consultations_this_month], ['Completed', cs.completed], ['Pending', cs.pending], ['Cancelled', cs.cancelled]])}</div></div>
      <div class="card mt"><h2>Consultations by month</h2>${trend.length ? K.barChart(trend, { label: 'Consultations by month' }) : empty('chart-column', 'No consultation data yet.')}</div>`;
  });
  main.querySelector('#exp').onclick = () => exportRows.length ? K.downloadCsv('littlecare-report-' + new Date().toISOString().slice(0, 10) + '.csv', ['Metric', 'Value'], exportRows) : toast('Report is still loading.', 'info');
})();
