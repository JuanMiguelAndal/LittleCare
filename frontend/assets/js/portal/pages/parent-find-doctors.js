(async function () {
  const { esc, empty, modal, submitForm } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'parent', page: 'find-doctors' }); if (!main) return;
  const qs = new URLSearchParams(location.search); let kids = [], specs = [], list = [];
  const MODE = { in_clinic: 'In-clinic', video: 'Video', chat: 'Chat' };
  main.innerHTML = K.pageHead('Find Doctors', 'Verified pediatricians who are accepting bookings.') + `
    <form class="toolbar" id="f" role="search" data-live><input class="in grow" name="q" placeholder="Search by doctor name or hospital…" aria-label="Search doctors" value="${esc(qs.get('q') || '')}">
    <select class="in" name="specialty_id" aria-label="Specialty"><option value="">All specialties</option></select>
    <select class="in" name="mode" aria-label="Consultation type"><option value="">Any type</option><option value="in_clinic">In-clinic</option><option value="video">Video</option><option value="chat">Chat</option></select></form><div id="list"></div>`;
  const f = main.querySelector('#f'), box = main.querySelector('#list');
  f.addEventListener('submit', e => e.preventDefault());

  const draw = () => K.load(box, async () => {
    const r = await S.doctors.list({ q: f.q.value.trim(), specialty_id: f.specialty_id.value, mode: f.mode.value, page_size: 50 });
    list = r.data || [];
    setTimeout(() => box.querySelectorAll('[data-book]').forEach(b => b.onclick = () => book(list.find(d => d.id === b.dataset.book))), 0);
    if (!list.length) return `<div class="card">${empty('user-doctor', 'No doctors match your search right now.')}</div>`;
    return '<div class="dgrid">' + list.map(d => `<div class="card pdoc"><div class="avatar"><img src="../assets/images/illustrations/doctor-avatar.png" alt=""></div>
      <h3>${esc(d.name)}</h3><span class="pill p-teal">${esc(d.specialty)}</span>
      <p>${esc(d.affiliation || '')}${d.years_experience ? ' · ' + esc(d.years_experience) + ' yrs experience' : ''}</p>
      <p>${(d.consultation_modes || []).map(m => esc(MODE[m] || m)).join(' · ')}</p>
      <p class="clamp">${esc(d.bio || '')}</p><span class="pill p-green" style="margin-bottom:14px"><i data-icon="circle-check"></i> PRC Verified</span>
      <button class="btn primary block" data-book="${esc(d.id)}">Book Consultation</button></div>`).join('') + '</div>';
  });

  function book(d) {
    if (!kids.length) return toast('Add your baby’s profile on the dashboard before booking.', 'error');
    const modes = d.consultation_modes && d.consultation_modes.length ? d.consultation_modes : ['in_clinic'];
    const m = modal('Book with ' + d.name, `<form class="stack" novalidate>
      <div class="two"><div class="field"><label for="child_id">Baby</label><select id="child_id" class="in" name="child_id" required>${kids.map(k => `<option value="${esc(k.id)}">${esc(k.first_name)}</option>`).join('')}</select></div>
      <div class="field"><label for="mode">Consultation type</label><select id="mode" class="in" name="mode" required>${modes.map(x => `<option value="${esc(x)}">${esc(MODE[x] || x)}</option>`).join('')}</select></div></div>
      <div class="field"><label>Available times</label><div id="slots">${LC.ui.loading(1)}</div></div>
      <div class="field"><label for="reason">Reason for visit</label><input id="reason" class="in" name="reason" required maxlength="120" placeholder="e.g. Routine checkup, fever"></div>
      <div class="field"><label for="parent_notes">Notes for the doctor (optional)</label><textarea id="parent_notes" class="in" name="parent_notes" rows="2" maxlength="500"></textarea></div>
      <div class="modal-actions"><button type="button" class="btn ghost" data-close>Cancel</button><button class="btn primary" type="submit">Request appointment</button></div></form>`, { wide: true });
    const form = m.el.querySelector('form'), slotBox = m.el.querySelector('#slots');
    const loadSlots = async () => {
      slotBox.innerHTML = LC.ui.loading(1);
      try {
        const to = new Date(Date.now() + 14 * 864e5).toISOString().slice(0, 10);
        const s = (await S.doctors.slots(d.id, { mode: form.mode.value, to })).slots || [];
        const by = {}; s.forEach(x => (by[x.date] = by[x.date] || []).push(x));
        slotBox.innerHTML = s.length ? Object.keys(by).map(day => `<div class="muted small">${esc(LC.ui.fmtDate(day, { weekday: 'long', month: 'short', day: 'numeric' }))}</div><div class="slots">${by[day].map(x =>
          `<label><input type="radio" name="starts_at" value="${esc(x.starts_at)}" required><span>${esc(LC.ui.fmtTime(x.starts_at))}</span></label>`).join('')}</div>`).join('') : '<div class="muted">No open times in the next two weeks.</div>';
      } catch (e) { slotBox.innerHTML = `<div class="muted">${esc(e.message)}</div>`; }
    };
    form.mode.addEventListener('change', loadSlots); loadSlots();
    submitForm(form, async v => {
      if (!v.starts_at) throw new Error('Please choose a time.');
      await S.appts.create({ child_id: v.child_id, doctor_id: d.id, starts_at: v.starts_at, mode: v.mode, reason: v.reason.trim(), parent_notes: v.parent_notes.trim() });
      m.close(); toast('Request sent. You’ll see the doctor’s response under Consultations.', 'success'); setTimeout(() => location.href = 'consultations.html', 900);
    });
  }

  try { kids = await S.children(); specs = await S.specialties(); f.specialty_id.innerHTML += specs.map(s => `<option value="${Number(s.id)}">${esc(s.name)}</option>`).join(''); } catch (e) {}
  f.addEventListener('input', K.debounce(draw, 350)); f.addEventListener('change', draw);
  await draw();
  if (qs.get('doctor')) { const d = list.find(x => x.id === qs.get('doctor')); d ? book(d) : toast('That doctor is not available for booking right now.', 'info'); }
})();
