(async function () {
  const { esc, fmtDate, ageLabel, loading, empty, errorBox, modal, submitForm } = LC.ui, P = LC.parentService;
  const main = await LC.layout.mount({ role: 'parent', page: 'dashboard' });
  if (!main) return;
  const me = await LC.auth.me();
  let childId = sessionStorage.getItem('lc_child') || undefined;   // an id only, never health data

  const head = () => `<div class="page-head"><div><h1>Hello, ${esc(me.first_name || 'there')}!</h1><p>Here’s your baby’s health overview and upcoming care reminders.</p></div>
    <div class="head-actions"><button class="btn pink" data-go="ai"><i data-icon="robot"></i> Ask AI Assistant</button><a class="btn primary" href="find-doctors.html">Book Consultation</a></div></div>`;

  
  async function render() { // fixes the session problem during presentation Dec 2 2026
    main.innerHTML = head() + loading(3);
    hydrateIcons(main);

    let d, kids;

    try {
      // First, load children belonging to the currently logged-in parent.
      kids = await P.children();

      // Check whether the previously selected child belongs to this parent.
      const childExists = kids.some(k => k.id === childId);

      // If not, select this parent's first child instead.
      if (!childExists) {
        childId = kids.length ? kids[0].id : undefined;

        if (childId) {
          sessionStorage.setItem('lc_child', childId);
        } else {
          sessionStorage.removeItem('lc_child');
        }
      }

      // Load the dashboard only after validating the child ID.
      d = await P.dashboard(childId);

    } catch (e) {
      main.innerHTML = head() + errorBox(e, true);
      hydrateIcons(main);
      main.querySelector('[data-retry]')?.addEventListener('click', render);
      wire();
      return;
    }

    if (d.child) {
      childId = d.child.id;
      sessionStorage.setItem('lc_child', childId);
    }

    main.innerHTML = head() +
      (d.child ? babyCard(d.child, kids) : welcomeCard()) +
      stats(d) +
      panels(d) +
      assistant() +
      activityCard();

    hydrateIcons(main);
    wire(d, kids);
    activity();
  }


  const welcomeCard = () => `<div class="card baby empty-baby"><img src="../assets/images/illustrations/bear.png" alt="" style="width:120px"><h2>Welcome to LittleCare</h2>
    <p class="muted">You haven’t added a baby profile yet. Add one to start tracking growth, vaccines and consultations.</p>
    <button class="btn primary" data-add-baby><i data-icon="plus"></i> Add Baby Profile</button></div>`;

  function babyCard(c, kids) {
    const w = null; // measurements come from the stats below
    return `<div class="card baby"><div class="baby-photo">${c.photo_path ? '' : '<i data-icon="baby"></i>'}</div>
      <div class="baby-info"><div class="baby-name"><h2>${esc([c.first_name, c.last_name].filter(Boolean).join(' '))}</h2>
        <span class="pill pill-blue">${esc(c.sex === 'female' ? 'Female' : 'Male')}</span><span class="pill pill-purple">${esc(ageLabel(c.birth_date))}</span></div>
        <div class="muted small">Born: ${esc(fmtDate(c.birth_date, { month: 'long', day: 'numeric', year: 'numeric' }))}</div></div>
      <div class="acts"><button class="btn ghost" data-profile>View Full Profile</button>
        <details class="switch"><summary class="btn ghost">Switch Baby (${kids.length}) <i data-icon="chevron-down"></i></summary><div class="menu">${kids.map(k =>
          `<button type="button" data-child="${esc(k.id)}">${esc(k.first_name)}${k.id === c.id ? ' (current)' : ''}</button>`).join('')}<button type="button" data-add-baby><i data-icon="plus"></i> Add another baby</button></div></details></div></div>`;
  }

  function stats(d) {
    const none = !d.child, W = d.latest_weight, L = d.latest_length, I = d.immunizations, C = d.consultations;
    const t = (cls, ic, lbl, val, sub) => `<div class="card stat"><div class="ico ${cls}"><i data-icon="${ic}"></i></div><div><div class="lbl">${lbl}</div><div class="val">${val}</div><div class="sub">${sub}</div></div></div>`;
    return `<div class="grid g4 mt">
      ${t('i-blue', 'weight-scale', 'Latest Weight', W && W.value != null ? W.value + ' kg' : '—', W ? esc(fmtDate(W.date)) : 'No data yet')}
      ${t('i-purple', 'ruler-vertical', 'Latest Length', L && L.value != null ? L.value + ' cm' : '—', L && L.bmi ? 'BMI: ' + esc(L.bmi) : 'No data yet')}
      ${t('i-green', 'syringe', 'Immunizations', none ? '—' : I.given + ' given', none ? 'No data yet' : I.scheduled_pending + ' scheduled / pending')}
      ${t('i-amber', 'calendar-check', 'Consultations', none ? '—' : C.upcoming + ' upcoming', none ? 'No data yet' : C.pending_approval + ' pending approval')}</div>`;
  }

  function panels(d) {
    const due = d.vaccines_due || [];
    const dueHtml = !d.child ? empty('syringe', 'Add a baby profile to see vaccine reminders.')
      : due.length ? due.map(v => `<div class="row-item"><div class="grow"><b>${esc(v.vaccine_name)} · dose ${esc(v.dose_number)}</b><span class="sub">${esc(fmtDate(v.scheduled_for))}</span></div><span class="pill ${v.status === 'overdue' ? 'pill-red' : 'pill-amber'}">${v.status === 'overdue' ? 'Overdue' : 'Due soon'}</span></div>`).join('')
      : empty('calendar-days', 'No vaccines currently overdue or due in the next 14 days.');
    const qa = (ic, cls, label, attr) => `<button class="qa" ${attr} ${d.child ? '' : 'disabled'}><span class="ico ${cls}"><i data-icon="${ic}"></i></span>${label}<i data-icon="chevron-right"></i></button>`;
    return `<div class="grid mt panels"><div class="card"><div class="card-head"><h2>Vaccines Due or Scheduled</h2><a class="link" href="health-records.html#immunizations">Vaccine Hub</a></div>${dueHtml}
        <a class="btn ghost block ${d.child ? '' : 'disabled'}" style="margin-top:14px;border-color:var(--green);color:var(--green)" href="health-records.html#immunizations">Log Vaccine Dose</a></div>
      <div class="card"><h2>Quick Actions</h2><div class="qa-list">${qa('chart-line', 'i-green', 'Log Growth Measurements', 'data-growth')}${qa('file-medical', 'i-red', 'Record Pediatric Checkup', 'data-go-link="health-records.html#checkups"')}${qa('robot', 'i-blue', 'Ask AI Health Question', 'data-go="ai"')}</div></div></div>`;
  }

  const assistant = () => `<div class="card mt" id="ai-card"><div class="card-head"><h2>AI Health Assistant</h2></div>
    <div data-ai class="ai-box"><div class="bubbles"><div class="b a">Hi! Ask me about feeding, sleep, growth or vaccines. I share general information only. I can’t diagnose or prescribe, so please book a consultation for medical advice.</div></div>
    <form class="ai-form"><input name="q" placeholder="Ask a health question…" aria-label="Ask a health question" maxlength="500" required><button class="btn primary" type="submit">Send</button></form></div></div>`;
  const activityCard = () => `<div class="card mt"><h2>Recent Activities</h2><div id="recent">${loading(1)}</div></div>`;

  async function activity() {
    const box = document.getElementById('recent');
    try { const a = await P.recentActivity(); box.innerHTML = a.length ? a.map(n => `<div class="kv"><span>${esc(n.title)}: ${esc(n.body)}</span><span class="muted small">${esc(fmtDate(n.created_at))}</span></div>`).join('') : empty('clock', 'No recent activity yet.'); }
    catch (e) { box.innerHTML = errorBox(e); }
    hydrateIcons(box);
  }

  function wire(d, kids) {
    main.querySelectorAll('[data-add-baby]').forEach(b => b.onclick = babyForm);
    main.querySelectorAll('[data-child]').forEach(b => b.onclick = () => { childId = b.dataset.child; sessionStorage.setItem('lc_child', childId); render(); });
    main.querySelector('[data-profile]')?.addEventListener('click', () => profile(d.child));
    main.querySelector('[data-growth]')?.addEventListener('click', () => growthForm(d.child));
    main.querySelectorAll('[data-go-link]').forEach(b => b.onclick = () => location.href = b.dataset.goLink);
    main.querySelectorAll('[data-go=ai]').forEach(b => b.onclick = () => { const c = document.getElementById('ai-card'); c?.scrollIntoView({ behavior: 'smooth' }); c?.querySelector('input')?.focus(); });
    ai(d && d.child);
  }

  function ai(child) {
    const box = main.querySelector('[data-ai]'); if (!box) return;
    const list = box.querySelector('.bubbles'), form = box.querySelector('form'); let conv;
    const add = (cls, text) => { const x = document.createElement('div'); x.className = 'b ' + cls; x.textContent = text; list.appendChild(x); list.scrollTop = list.scrollHeight; return x; };
    form.addEventListener('submit', async e => {
      e.preventDefault(); const q = form.q.value.trim(); if (!q) return;
      add('u', q); form.q.value = ''; form.q.disabled = true; const wait = add('a typing', 'Thinking…');
      try { conv = conv || (await P.aiStart(child && child.id)); const r = await P.aiSend(conv.id, q); wait.className = 'b a'; wait.textContent = r.content; }
      catch (err) { wait.className = 'b a err'; wait.textContent = err.message; conv = null; }
      form.q.disabled = false; form.q.focus();
    });
  }

  function babyForm() {
    document.querySelectorAll('details.switch[open]').forEach(x => x.removeAttribute('open'));
    const m = modal('Add baby profile', `<form class="stack" novalidate>
      <div class="two"><div class="field"><label for="b-fn">Baby’s first name</label><input id="b-fn" class="in" name="first_name" required></div>
      <div class="field"><label for="b-ln">Last name</label><input id="b-ln" class="in" name="last_name" required></div></div>
      <div class="two"><div class="field"><label for="b-bd">Date of birth</label><input id="b-bd" class="in" type="date" name="birth_date" max="${new Date().toISOString().slice(0, 10)}" required></div>
      <div class="field"><label for="b-sx">Sex</label><select id="b-sx" class="in" name="sex" required><option value="">Select</option><option value="female">Female</option><option value="male">Male</option></select></div></div>
      <div class="two"><div class="field"><label for="b-bw">Birth weight (kg)</label><input id="b-bw" class="in" type="number" step="0.01" min="0.3" max="8" name="birth_weight_kg"></div>
      <div class="field"><label for="b-bl">Birth length (cm)</label><input id="b-bl" class="in" type="number" step="0.1" min="20" max="70" name="birth_length_cm"></div></div>
      <div class="modal-actions"><button type="button" class="btn ghost" data-close>Cancel</button><button class="btn primary" type="submit">Save baby profile</button></div></form>`);
    submitForm(m.el.querySelector('form'), async v => {
      const body = { first_name: v.first_name.trim(), last_name: v.last_name.trim(), birth_date: v.birth_date, sex: v.sex };
      if (v.birth_weight_kg) body.birth_weight_kg = +v.birth_weight_kg;
      if (v.birth_length_cm) body.birth_length_cm = +v.birth_length_cm;
      const c = await P.createChild(body); childId = c.id; m.close(); toast('Baby profile saved.'); render();
    });
  }

  function profile(c) {
    const m = modal('Baby profile', `<form class="stack" novalidate>
      <div class="two"><div class="field"><label for="p-fn">First name</label><input id="p-fn" class="in" name="first_name" value="${esc(c.first_name)}" required></div>
      <div class="field"><label for="p-ln">Last name</label><input id="p-ln" class="in" name="last_name" value="${esc(c.last_name)}" required></div></div>
      <div class="two"><div class="field"><label>Date of birth</label><input class="in" value="${esc(fmtDate(c.birth_date))}" disabled></div>
      <div class="field"><label>Age</label><input class="in" value="${esc(ageLabel(c.birth_date))}" disabled></div></div>
      <div class="field"><label>Sex</label><input class="in" value="${esc(c.sex === 'female' ? 'Female' : 'Male')}" disabled></div>
      <p class="muted small">Date of birth and sex can’t be changed here. Contact support if they were entered incorrectly.</p>
      <div class="modal-actions"><button type="button" class="btn ghost" data-close>Close</button><button class="btn primary" type="submit">Save changes</button></div></form>`);
    submitForm(m.el.querySelector('form'), async v => { await P.updateChild(c.id, { first_name: v.first_name.trim(), last_name: v.last_name.trim() }); m.close(); toast('Profile updated.'); render(); });
  }

  function growthForm(c) {
    const m = modal('Log growth measurements', `<form class="stack" novalidate>
      <div class="field"><label for="g-d">Date measured</label><input id="g-d" class="in" type="date" name="measured_on" value="${new Date().toISOString().slice(0, 10)}" max="${new Date().toISOString().slice(0, 10)}" required></div>
      <div class="two"><div class="field"><label for="g-w">Weight (kg)</label><input id="g-w" class="in" type="number" step="0.01" min="0.3" max="30" name="weight_kg"></div>
      <div class="field"><label for="g-l">Length (cm)</label><input id="g-l" class="in" type="number" step="0.1" min="20" max="130" name="length_cm"></div></div>
      <div class="modal-actions"><button type="button" class="btn ghost" data-close>Cancel</button><button class="btn primary" type="submit">Save measurement</button></div></form>`);
    submitForm(m.el.querySelector('form'), async v => {
      if (!v.weight_kg && !v.length_cm) throw new Error('Enter a weight or a length.');
      const body = { measured_on: v.measured_on }; if (v.weight_kg) body.weight_kg = +v.weight_kg; if (v.length_cm) body.length_cm = +v.length_cm;
      await P.addGrowth(c.id, body); m.close(); toast('Measurement saved.'); render();
    });
  }
  render();
})();
