/* DEVELOPMENT-ONLY mock backend. Never loaded in production pages and refuses to run off localhost.
   Activate with  ?mock=<scenario>  (add &fail=1 to simulate failing requests). Clear with ?mock=off.
   Mock mode only fakes API responses in the browser. It never touches or bypasses the real backend's security.
   Everything here is fictional test data. Replace by simply not loading this file. */
(function () {
  window.LC = window.LC || {};
  const dev = ['localhost', '127.0.0.1'].includes(location.hostname);
  const q = new URLSearchParams(location.search);
  if (q.has('mock')) q.get('mock') === 'off' ? sessionStorage.removeItem('lc_mock') : sessionStorage.setItem('lc_mock', q.get('mock'));
  if (q.has('fail')) q.get('fail') === '1' ? sessionStorage.setItem('lc_mock_fail', '1') : sessionStorage.removeItem('lc_mock_fail');
  const scenario = dev ? sessionStorage.getItem('lc_mock') : null;

  const iso = (days) => new Date(Date.now() + days * 864e5).toISOString().slice(0, 10);
  const person = (role, extra) => Object.assign({ id: 'mock-' + role, email: role + '@example.test', role, first_name: 'Test', last_name: role[0].toUpperCase() + role.slice(1), mobile: null, status: 'active', doctor_verification: null }, extra);
  const baby = () => ({ id: 'mock-child-1', first_name: 'Sample', last_name: 'Baby', birth_date: iso(-185), sex: 'female', photo_path: null });

  const SCENARIOS = {
    'parent-new':       { me: person('parent', { first_name: 'Newly' }), children: [] },
    'parent-returning': { me: person('parent', { first_name: 'Returning' }), children: [baby()] },
    'parent-empty-records': { me: person('parent', { first_name: 'Returning' }), children: [baby()], empty: true },
    'doctor-pending':   { me: person('doctor', { doctor_verification: 'pending' }) },
    'doctor-verified':  { me: person('doctor', { doctor_verification: 'approved' }) },
    'admin':            { me: person('admin') },
  };
  const S = SCENARIOS[scenario];
  const E = (s, c, m) => new LC.ApiError(s, c, m);
  const ok = (data, meta) => Promise.resolve({ data, meta });

  function parentDashboard(childId) {
    const child = S.children.find(c => !childId || c.id === childId) || S.children[0];
    if (!child) return { child: null, latest_weight: null, latest_length: null, immunizations: { given: 0, scheduled_pending: 0 }, consultations: { upcoming: 0, pending_approval: 0 }, vaccines_due: [] };
    if (S.empty) return { child, latest_weight: null, latest_length: null, immunizations: { given: 0, scheduled_pending: 0 }, consultations: { upcoming: 0, pending_approval: 0 }, vaccines_due: [] };
    return { child, latest_weight: { value: 7.4, date: iso(-6) }, latest_length: { value: 65.5, bmi: 17.2 },
      immunizations: { given: 2, scheduled_pending: 1 }, consultations: { upcoming: 1, pending_approval: 1 },
      vaccines_due: [{ id: 'v1', vaccine_name: 'Pentavalent', dose_number: 2, scheduled_for: iso(5), status: 'due_soon' }] };
  }

  window.LC.mock = {
    active: !!S, scenario,
    me: () => Promise.resolve(S.me),
    handle(method, path, body, query) {
      if (sessionStorage.getItem('lc_mock_fail') === '1' && path !== '/me') return Promise.reject(E(500, 'INTERNAL_ERROR', 'Simulated server failure (mock).'));
      if (path === '/me') return ok(S.me);
      if (path === '/notifications') return ok(S.empty || !S.children || !S.children.length ? [] : [{ id: 'n1', title: 'Reminder', body: 'Pentavalent dose 2 is due soon.', created_at: new Date().toISOString(), read_at: null }], { unread_count: 1 });
      if (path === '/parent/dashboard') return ok(parentDashboard());
      if (path === '/children' && method === 'GET') return ok(S.children);
      if (path === '/children' && method === 'POST') { const c = Object.assign({ id: 'mock-child-' + (S.children.length + 1), photo_path: null }, body); S.children.push(c); return ok(c); }
      if (path === '/ai/conversations') return ok({ id: 'mock-conv' });
      if (/\/messages$/.test(path)) return ok({ id: 'm', role: 'assistant', content: 'This is a mock reply. General information only, not medical advice.', safety_flags: null });
      const more = window.LC.mockMore && window.LC.mockMore(method, path, body, query, S.me.role); if (more) return more;
      return Promise.reject(E(404, 'NOT_FOUND', 'This endpoint is not available in mock mode yet: ' + method + ' ' + path));
    },
  };
})();
