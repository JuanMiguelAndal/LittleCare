(async function () {
  const { esc, empty } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'admin', page: 'consultations' }); if (!main) return;
  let rows = [];
  const MODE = { in_clinic: 'In-clinic', video: 'Video', chat: 'Chat' };
  main.innerHTML = K.pageHead('Consultations', 'Appointment activity across the system. Clinical notes are not shown to administrators.') + `<form class="toolbar" data-live>
    <input class="in grow" id="doc" placeholder="Filter by doctor…" aria-label="Doctor"><select class="in" id="st" aria-label="Status"><option value="">All statuses</option>${['pending', 'confirmed', 'in_progress', 'completed', 'declined', 'cancelled', 'no_show'].map(s => `<option value="${s}">${K.cap(s)}</option>`).join('')}</select>
    <label class="muted small">From <input class="in" type="date" id="from"></label><label class="muted small">To <input class="in" type="date" id="to"></label></form><div class="card" id="body"></div>`;
  const body = main.querySelector('#body'), $ = id => main.querySelector('#' + id);
  main.querySelector('form').addEventListener('submit', e => e.preventDefault());
  const day = r => (r.date_time || '').slice(0, 10);
  const draw = () => K.load(body, async () => {
    const all = (await S.admin.consultations({ status: $('st').value, page_size: 100 })).data || [], d = $('doc').value.trim().toLowerCase();
    rows = all.filter(r => (!d || (r.doctor_name || '').toLowerCase().includes(d)) && (!$('from').value || day(r) >= $('from').value) && (!$('to').value || day(r) <= $('to').value));
    if (!rows.length) return empty('comments', 'No consultations match these filters.');
    return K.table([{ h: 'Date & time', f: r => esc(K.when(r.date_time)) }, { h: 'Parent', f: r => esc(r.parent_name) }, { h: 'Baby', f: r => esc(r.baby_label) }, { h: 'Doctor', f: r => esc(r.doctor_name) },
      { h: 'Type', f: r => esc(MODE[r.mode] || r.mode) }, { h: 'Status', f: r => K.statusPill(r.status) }], rows);
  });
  main.querySelector('form').addEventListener('input', K.debounce(draw, 300)); draw();
})();
