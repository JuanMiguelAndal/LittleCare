/* LC.svc: every backend call the portals make, in one place. Replace or mock here only. */
(function () {
  const A = LC.api, d = r => r.data;
  const item = (id, p) => '/' + p + '/' + encodeURIComponent(id);
  LC.svc = {
    children: () => A.get('/children').then(r => Array.isArray(r.data) ? r.data : []),
    specialties: () => A.get('/public/specialties').then(d),
    appts: {
      list: q => A.get('/appointments', q), create: b => A.post('/appointments', b).then(d),
      cancel: (id, reason) => A.post('/appointments/' + id + '/cancel', { reason }), reschedule: (id, starts_at) => A.post('/appointments/' + id + '/reschedule', { starts_at }),
      approve: id => A.post('/appointments/' + id + '/approve'), decline: (id, reason) => A.post('/appointments/' + id + '/decline', { reason }),
      start: id => A.post('/appointments/' + id + '/start'), complete: id => A.post('/appointments/' + id + '/complete'),
      notes: id => A.get('/appointments/' + id + '/notes').then(d), saveNotes: (id, b) => A.put('/appointments/' + id + '/notes', b),
      finalize: id => A.post('/appointments/' + id + '/notes/finalize'),
    },
    doctors: { list: q => A.get('/doctors', q), slots: (id, q) => A.get('/doctors/' + id + '/availability', q).then(d) },
    rec: {
      growth: c => A.get('/children/' + c + '/growth').then(d), addGrowth: (c, b) => A.post('/children/' + c + '/growth', b),
      updGrowth: (id, b) => A.patch('/growth/' + id, b), delGrowth: id => A.del('/growth/' + id),
      imms: c => A.get('/children/' + c + '/immunizations').then(d), addImm: (c, b) => A.post('/children/' + c + '/immunizations', b),
      updImm: (id, b) => A.patch('/immunizations/' + id, b), delImm: id => A.del('/immunizations/' + id),
      hist: c => A.get('/children/' + c + '/medical-history').then(d), addHist: (c, b) => A.post('/children/' + c + '/medical-history', b),
      checkups: c => A.get('/children/' + c + '/checkups').then(d), addCheckup: (c, b) => A.post('/children/' + c + '/checkups', b),
    },
    doctor: { dashboard: () => A.get('/doctor/dashboard').then(d), patients: q => A.get('/doctor/patients', q), patient: id => A.get('/doctor/patients/' + id).then(d),
      schedule: week => A.get('/doctor/schedule', { week_start: week }).then(d),
      addRule: b => A.post('/doctor/schedule/rules', b), updRule: (id, b) => A.patch('/doctor/schedule/rules/' + id, b), delRule: id => A.del('/doctor/schedule/rules/' + id) },
    admin: { dashboard: () => A.get('/admin/dashboard').then(d), users: q => A.get('/admin/users', q), suspend: (id, reason) => A.post('/admin/users/' + id + '/suspend', { reason }),
      reactivate: id => A.post('/admin/users/' + id + '/reactivate'), verifs: q => A.get('/admin/verifications', q), docs: id => A.get('/admin/verifications/' + id + '/documents').then(d),
      approve: id => A.post('/admin/verifications/' + id + '/approve', { confirm_credentials_reviewed: true }), reject: (id, reason) => A.post('/admin/verifications/' + id + '/reject', { reason }),
      consultations: q => A.get('/admin/consultations', q) },
  };
  /* The child the parent is currently viewing (id only is remembered in the browser). */
  LC.svc.currentChild = async () => {
    const kids = await LC.svc.children(), want = sessionStorage.getItem('lc_child');
    return { kids, child: kids.find(k => k.id === want) || kids[0] || null };
  };
  LC.svc.noChild = () => LC.ui.empty('baby', 'Add your baby’s profile on the dashboard to use this page.', '<br><a class="btn primary sm" style="margin-top:14px" href="dashboard.html">Go to dashboard</a>');
})();
