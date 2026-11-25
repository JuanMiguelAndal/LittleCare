(async function () {
  const { esc, empty, modal, submitForm } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'doctor', page: 'schedule' }); if (!main) return;
  const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'], MODE = { in_clinic: 'In-clinic', video: 'Video', chat: 'Chat' };
  const iso = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  const monday = (d => { const x = new Date(d); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); x.setHours(0, 0, 0, 0); return x; });
  let week = monday(new Date()), data;
  main.innerHTML = K.pageHead('Schedule', 'Your weekly availability and booked appointments.', '<button class="btn primary" id="add">Add availability</button>') +
    '<div class="toolbar"><button class="btn ghost sm" id="prev">‹ Previous week</button><button class="btn ghost sm" id="today">This week</button><button class="btn ghost sm" id="next">Next week ›</button><b id="range"></b></div><div id="body"></div>';
  const body = main.querySelector('#body'), t5 = s => String(s || '').slice(0, 5);
  const nav = n => () => { week = n === 0 ? monday(new Date()) : new Date(week.getTime() + n * 7 * 864e5); draw(); };
  main.querySelector('#prev').onclick = nav(-1); main.querySelector('#next').onclick = nav(1); main.querySelector('#today').onclick = nav(0);
  main.querySelector('#add').onclick = () => ruleForm();

  const draw = () => K.load(body, async () => {
    data = await S.doctor.schedule(iso(week));
    const days = [...Array(7)].map((_, i) => new Date(week.getTime() + i * 864e5));
    main.querySelector('#range').textContent = LC.ui.fmtDate(days[0], { month: 'short', day: 'numeric' }) + ' – ' + LC.ui.fmtDate(days[6], { month: 'short', day: 'numeric', year: 'numeric' });
    const rules = data.weekly_availability || [], appts = data.appointments || [], blocks = data.time_blocks || [];
    setTimeout(() => {
      body.querySelectorAll('[data-edit]').forEach(b => b.onclick = () => ruleForm(rules.find(r => r.id === b.dataset.edit)));
      body.querySelectorAll('[data-del]').forEach(b => b.onclick = async () => { if (await K.confirm('Remove availability', 'Parents will no longer see these times.', 'Remove', true) && await K.act(() => S.doctor.delRule(b.dataset.del), 'Removed.')) draw(); });
    }, 0);
    return `<div class="week">${days.map(d => {
      const wd = d.getDay(), day = rules.filter(r => r.weekday === wd), ap = appts.filter(a => iso(new Date(a.starts_at)) === iso(d));
      return `<div class="card daycol"><h3>${DAYS[wd].slice(0, 3)} <span class="muted small">${d.getDate()}</span></h3>` +
        (day.map(r => `<div class="avail"><b>${esc(t5(r.start_time))}–${esc(t5(r.end_time))}</b><span class="muted small">${esc(r.mode ? MODE[r.mode] || r.mode : 'All types')}</span><div class="acts"><button class="btn ghost sm" data-edit="${esc(r.id)}">Edit</button><button class="btn ghost sm" data-del="${esc(r.id)}">Remove</button></div></div>`).join('') || '<div class="muted small">Not available</div>') +
        ap.map(a => `<div class="appt-chip">${esc(LC.ui.fmtTime(a.starts_at))} ${esc(a.baby_name)}<br>${K.statusPill(a.status)}</div>`).join('') + '</div>';
    }).join('')}</div>` + (blocks.length ? `<div class="card mt"><h2>Time off</h2>${K.table([{ h: 'From', f: b => esc(K.when(b.starts_at)) }, { h: 'To', f: b => esc(K.when(b.ends_at)) }, { h: 'Reason', f: b => esc(b.reason || '—') }], blocks)}</div>` : '');
  });

  function ruleForm(r) {
    const x = r || {};
    const m = modal(r ? 'Edit availability' : 'Add availability', `<form class="stack" novalidate>
      <div class="field"><label for="weekday">Day</label><select id="weekday" class="in" name="weekday">${DAYS.map((d, i) => `<option value="${i}" ${x.weekday === i ? 'selected' : ''}>${d}</option>`).join('')}</select></div>
      <div class="two"><div class="field"><label for="start_time">Start</label><input id="start_time" class="in" type="time" name="start_time" required value="${esc(t5(x.start_time) || '09:00')}"></div>
      <div class="field"><label for="end_time">End</label><input id="end_time" class="in" type="time" name="end_time" required value="${esc(t5(x.end_time) || '12:00')}"></div></div>
      <div class="field"><label for="mode">Consultation type</label><select id="mode" class="in" name="mode"><option value="">All types</option>${Object.keys(MODE).map(k => `<option value="${k}" ${x.mode === k ? 'selected' : ''}>${MODE[k]}</option>`).join('')}</select></div>
      <div class="modal-actions"><button type="button" class="btn ghost" data-close>Cancel</button><button class="btn primary" type="submit">Save</button></div></form>`);
    submitForm(m.el.querySelector('form'), async v => {
      if (v.end_time <= v.start_time) throw new Error('End time must be after the start time.');
      const b = { weekday: +v.weekday, start_time: v.start_time, end_time: v.end_time, mode: v.mode || null };
      try { r ? await S.doctor.updRule(r.id, b) : await S.doctor.addRule(b); }
      catch (e) { throw (e.status === 404 || e.status === 405) ? new Error('Saving availability isn’t available on the server yet. The backend still needs the schedule endpoints (see docs/BACKEND_GAPS.md).') : e; }
      m.close(); toast('Availability saved.', 'success'); draw();
    });
  }
  draw();
})();
