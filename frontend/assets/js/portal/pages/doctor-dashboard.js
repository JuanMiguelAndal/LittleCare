(async function () {
  const { esc, empty } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'doctor', page: 'dashboard' }); if (!main) return;
  const me = await LC.auth.me(), v = me.doctor_verification;
  const MODE = { in_clinic: 'In-clinic', video: 'Video', chat: 'Chat' };
  const banner = v === 'pending' ? '<div class="card notice">Your application is under review. You’ll appear to parents once an administrator approves it.</div>'
    : v === 'rejected' ? '<div class="card notice">Your application was not approved. Please contact support for next steps.</div>' : '';
  main.innerHTML = K.pageHead('Welcome, Dr. ' + (me.last_name || ''), 'Here’s your day at a glance.') + banner + '<div id="body"></div>';
  const body = main.querySelector('#body');
  const stat = (cls, ic, label, val, sub) => `<div class="card stat"><div class="ico ${cls}"><i data-icon="${ic}"></i></div><div><div class="lbl">${label}</div><div class="val">${val}</div><div class="sub">${sub}</div></div></div>`;

  const draw = () => K.load(body, async () => {
    const [d, up, notes] = await Promise.all([S.doctor.dashboard(), S.appts.list({ status: 'confirmed', page_size: 5 }).then(r => r.data || []), LC.api.get('/notifications', { page_size: 5 }).then(r => r.data || []).catch(() => [])]);
    const pend = (d.pending_requests && d.pending_requests.items) || [], sched = d.todays_schedule || [];
    setTimeout(() => {
      body.querySelectorAll('[data-ok]').forEach(b => b.onclick = async () => { if (await K.act(() => S.appts.approve(b.dataset.ok), 'Appointment accepted.')) draw(); });
      body.querySelectorAll('[data-no]').forEach(b => b.onclick = async () => { const r = await K.ask('Decline request', 'Reason (optional)', { okLabel: 'Decline', danger: true }); if (r !== null && await K.act(() => S.appts.decline(b.dataset.no, r), 'Request declined.')) draw(); });
    }, 0);
    return `<div class="grid g4">${stat('i-blue', 'calendar-check', 'Today’s Appointments', d.today.total, d.today.completed + ' completed')}
      ${stat('i-amber', 'clock', 'Pending Requests', d.pending_requests.count, 'Awaiting your response')}
      ${stat('i-purple', 'users', 'Patients', d.total_patients.count, d.total_patients.new_this_month + ' new this month')}
      ${stat('i-green', 'circle-check', 'Completed This Month', d.completed_this_month, 'Consultations')}</div>
      <div class="grid mt panels"><div class="card"><div class="card-head"><h2>Today’s schedule</h2><a class="link" href="appointments.html">Appointments</a></div>${sched.length ? sched.map(s => `<div class="row-item"><div class="grow"><b>${esc(s.time)} · ${esc(s.baby_name)}</b><span class="sub">${esc(s.age_label || '')} · ${esc(s.type)} · ${esc(MODE[s.mode] || s.mode)}</span></div>${K.statusPill(s.status)}</div>`).join('') : empty('calendar-days', 'No appointments scheduled for today.')}</div>
      <div class="card"><div class="card-head"><h2>Pending requests</h2></div>${pend.length ? pend.map(p => `<div class="row-item"><div class="grow"><b>${esc(p.baby_name)}</b><span class="sub">${esc(p.reason)} · ${esc(K.when(p.date_time))}</span></div><div class="acts"><button class="btn primary sm" data-ok="${esc(p.id)}">Accept</button><button class="btn ghost sm" data-no="${esc(p.id)}">Decline</button></div></div>`).join('') : empty('inbox', 'No pending requests.')}</div></div>
      <div class="grid mt panels"><div class="card"><div class="card-head"><h2>Upcoming appointments</h2></div>${up.length ? up.map(a => `<div class="row-item"><div class="grow"><b>${esc(a.child_name)}</b><span class="sub">${esc(K.when(a.starts_at))} · ${esc(a.reason)}</span></div></div>`).join('') : empty('calendar-days', 'Nothing upcoming yet.')}</div>
      <div class="card"><h2>Recent activities</h2>${notes.length ? notes.map(n => `<div class="kv"><span>${esc(n.title)}: ${esc(n.body)}</span><span class="muted small">${esc(LC.ui.fmtDate(n.created_at))}</span></div>`).join('') : empty('clock', 'No recent activity.')}</div></div>`;
  });
  draw();
})();
