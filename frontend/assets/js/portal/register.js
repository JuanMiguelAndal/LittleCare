/* Registration: parent and doctor forms -> existing backend endpoints, then automatic sign-in.
   Role is fixed by the endpoint (parent or doctor). There is no way to ask for admin here. */
(function () {
  const api = LC.api, MODES = { 'In-Clinic & Teleconsultation': ['in_clinic', 'video'], 'In-Clinic only': ['in_clinic'], 'Teleconsultation only': ['video'] };
  const ALLOWED = ['application/pdf', 'image/jpeg', 'image/png'], MAX_TOTAL = 10 * 1024 * 1024;
  const busy = (btn, on, text) => { btn.disabled = on; if (on) { btn.dataset.l = btn.textContent; btn.textContent = text; } else btn.textContent = btn.dataset.l || btn.textContent; };

  async function signInAfter(email, password) {
    try { return await LC.auth.login(email, password, false); } catch (e) { return null; }
  }

  /* ---------- parent ---------- */
  const pf = document.getElementById('parent-form');
  pf && pf.addEventListener('submit', async e => {
    e.preventDefault();
    if (!validateForm(pf)) return;
    const btn = pf.querySelector('[type=submit]'); busy(btn, true, 'Creating account…');
    const email = pf.email.value.trim().toLowerCase();
    try {
      await api.post('/auth/register/parent', {
        first_name: pf.first_name.value.trim(), last_name: pf.last_name.value.trim(), email,
        mobile: pf.mobile.value.trim(), password: pf.password.value, accepted_privacy: true, privacy_version: '1.0',
      });
    } catch (err) { toast(err.status === 409 ? 'An account with this email already exists. Try signing in.' : err.message, 'error'); busy(btn, false); return; }
    const me = await signInAfter(email, pf.password.value);
    toast(me ? 'Welcome to LittleCare!' : 'Account created. Please sign in.', 'success');
    setTimeout(() => location.replace(me ? '../' + LC.auth.homeFor(me.role) : 'login.html'), 700);
  });

  /* ---------- doctor ---------- */
  const df = document.getElementById('doctor-form');
  if (!df) return;
  const sel = df.querySelector('[name=specialty]'), dbtn = df.querySelector('[type=submit]');
  fetch(LC_CONFIG.API_BASE + '/public/specialties').then(r => r.json()).then(j => {
    const list = j.data || []; if (!list.length) throw 0;
    sel.innerHTML = '<option value="" disabled selected>Select specialty</option>' + list.map(s => `<option value="${Number(s.id)}">${String(s.name).replace(/[<>&"]/g, '')}</option>`).join('');
  }).catch(() => { dbtn.disabled = true; toast('Could not load specialties. Check that the server is running, then refresh.', 'error'); });

  const file = df.querySelector('[name=credentials]'); file && file.setAttribute('accept', '.pdf,.png,.jpg,.jpeg');
  df.addEventListener('submit', async e => {
    e.preventDefault();
    if (!validateForm(df)) return;
    const files = Array.from(file.files);
    if (files.some(f => !ALLOWED.includes(f.type))) return toast('Credentials must be PDF, PNG or JPG files.', 'error');
    if (files.reduce((n, f) => n + f.size, 0) > MAX_TOTAL) return toast('Credential files must total 10 MB or less.', 'error');
    busy(dbtn, true, 'Submitting application…');
    const email = df.email.value.trim().toLowerCase(), password = df.password.value;
    let app;
    try {
      app = (await api.post('/auth/register/doctor', {
        first_name: df.first_name.value.trim(), last_name: df.last_name.value.trim(), email, clinic_phone: df.clinic_phone.value.trim(),
        specialty_id: Number(sel.value), prc_license_no: df.prc_license.value.trim(), primary_affiliation: df.affiliation.value.trim(),
        years_experience: Number(df.years.value), consultation_modes: MODES[df.mode.value] || ['in_clinic'],
        bio: df.bio.value.trim(), password, certified: df.certify.checked,
      })).data;
    } catch (err) { toast(err.status === 409 ? 'An account with this email already exists. Try signing in.' : err.message, 'error'); busy(dbtn, false); return; }

    const me = await signInAfter(email, password);          // needed: document upload requires the doctor's own session
    if (!me) { toast('Application submitted, but we could not sign you in to upload documents. Sign in to continue.', 'error'); setTimeout(() => location.replace('login.html'), 1800); return; }
    try {
      const sb = window.supabase.createClient(LC_CONFIG.SUPABASE_URL, LC_CONFIG.SUPABASE_ANON_KEY, { auth: { persistSession: false } });
      for (let i = 0; i < files.length; i++) {
        const f = files[i], doc_type = i === 0 ? 'prc_id' : 'other';
        const up = (await api.post('/auth/doctor-documents/upload-url', { application_id: app.application_id, doc_type, mime_type: f.type })).data;
        const { error } = await sb.storage.from('doctor-verification-documents').uploadToSignedUrl(up.storage_path, up.token, f, { contentType: f.type });
        if (error) throw error;
        await api.post('/auth/doctor-documents', { application_id: app.application_id, doc_type, storage_path: up.storage_path });
      }
    } catch (err) { toast('Your account was created but a document did not upload. Sign in to try again.', 'error'); setTimeout(() => location.replace('login.html'), 2200); return; }
    toast('Application submitted. An administrator will review your credentials.', 'success');
    setTimeout(() => location.replace('../' + LC.auth.homeFor(me.role)), 1200);
  });
})();
