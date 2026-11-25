(async function () {
  const { esc, empty, modal, fmtDate } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'doctor', page: 'patients' }); if (!main) return;
  let rows = [];
  main.innerHTML = K.pageHead('Patients', 'Babies whose records parents have shared with you.') + '<form class="toolbar" data-live role="search"><input class="in grow" id="q" placeholder="Search by baby’s name…" aria-label="Search patients"></form><div class="card" id="body"></div>';
  const body = main.querySelector('#body'), q = main.querySelector('#q');
  main.querySelector('form').addEventListener('submit', e => e.preventDefault());
  const draw = () => K.load(body, async () => {
    rows = (await S.doctor.patients({ q: q.value.trim(), page_size: 50 })).data || [];
    setTimeout(() => body.querySelectorAll('[data-i]').forEach(b => b.onclick = () => open(rows[+b.dataset.i])), 0);
    if (!rows.length) return empty('users', 'No patients yet. Babies appear here after a parent books with you and shares their records.');
    return K.table([{ h: 'Baby', f: r => `<b>${esc(r.name)}</b><div class="muted small">${esc(r.age_label || '')}</div>` }, { h: 'Sex', f: r => esc(K.cap(r.sex)) }, { h: 'Status', f: r => esc(r.health_status || '—') },
      { h: 'Last visit', f: r => esc(r.last_visit ? fmtDate(r.last_visit) : '—') }, { h: 'Next visit', f: r => esc(r.next_visit ? fmtDate(r.next_visit) : '—') },
      { h: '', f: r => `<button class="btn ghost sm" data-i="${rows.indexOf(r)}">View record</button>` }], rows);
  });
  q.addEventListener('input', K.debounce(draw, 350));

  async function open(r) {
    const m = modal(r.name, LC.ui.loading(2), { wide: true }), el = m.el.querySelector('.modal-body');
    const part = async (title, fn) => { try { return `<h3 class="sub-h">${title}</h3>` + await fn(); } catch (e) { return `<h3 class="sub-h">${title}</h3><p class="muted">${esc(e.status === 403 ? 'Not included in the access the parent has shared.' : e.message)}</p>`; } };
    try {
      const p = await S.doctor.patient(r.child_id);
      const html = [`<dl class="kvs"><dt>Age</dt><dd>${esc(p.age_label || '')}</dd><dt>Date of birth</dt><dd>${esc(fmtDate(p.birth_date))}</dd><dt>Sex</dt><dd>${esc(K.cap(p.sex))}</dd><dt>Blood type</dt><dd>${esc(p.blood_type || '—')}</dd><dt>Access granted</dt><dd>${esc(K.cap(p.grant_scope))}</dd></dl>`,
        await part('Growth', async () => { const g = await S.rec.growth(r.child_id); return g.length ? K.table([{ h: 'Date', f: x => esc(fmtDate(x.measured_on)) }, { h: 'Weight (kg)', f: x => esc(x.weight_kg ?? '—') }, { h: 'Length (cm)', f: x => esc(x.length_cm ?? '—') }, { h: 'Head (cm)', f: x => esc(x.head_circ_cm ?? '—') }], g.slice().reverse()) : '<p class="muted">No measurements recorded.</p>'; }),
        await part('Immunizations', async () => { const i = (await S.rec.imms(r.child_id)).filter(x => x.status === 'given'); return i.length ? K.table([{ h: 'Vaccine', f: x => esc(x.vaccine_name) }, { h: 'Dose', f: x => esc(x.dose_number) }, { h: 'Given on', f: x => esc(fmtDate(x.administered_on)) }], i) : '<p class="muted">No vaccines recorded.</p>'; }),
        await part('Medical history', async () => { const h = await S.rec.hist(r.child_id); return h.length ? K.table([{ h: 'Type', f: x => esc(K.cap(x.entry_type)) }, { h: 'Title', f: x => `<b>${esc(x.title)}</b>` }, { h: 'Details', f: x => esc(x.description || '—') }], h) : '<p class="muted">No entries.</p>'; }),
        await part('Previous consultations', async () => { const a = (await S.appts.list({ child_id: r.child_id, page_size: 20 })).data || []; return a.length ? K.table([{ h: 'When', f: x => esc(K.when(x.starts_at)) }, { h: 'Reason', f: x => esc(x.reason) }, { h: 'Status', f: x => K.statusPill(x.status, x.status_label) }], a) : '<p class="muted">None yet.</p>'; })].join('');
      el.innerHTML = html;
    } catch (e) { el.innerHTML = LC.ui.errorBox(e); }
    hydrateIcons(el);
  }
  draw();
})();
