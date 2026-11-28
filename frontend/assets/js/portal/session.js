/* LC.auth: Supabase sign-in, session, role guard, logout.
   The browser only holds the access token. The role shown in the UI comes from the backend (/me),
   and every API call is authorised again by the backend. */
(function () {
  const C = window.LC_CONFIG, ROOT = document.body.dataset.root || '';
  const HOME = { parent: 'parent/dashboard.html', doctor: 'doctor/dashboard.html', admin: 'admin/dashboard.html' };
  const remember = localStorage.getItem('lc_remember') === '1';
  let client = null, meCache = null;

  function sb() {
    if (client) return client;
    if (!C.SUPABASE_URL || !C.SUPABASE_ANON_KEY) throw new Error('Sign-in is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY in assets/js/portal/config.js.');
    client = window.supabase.createClient(C.SUPABASE_URL, C.SUPABASE_ANON_KEY, {
      auth: { persistSession: true, autoRefreshToken: true, storage: remember ? localStorage : sessionStorage },
    });
    return client;
  }
  const go = path => location.replace(ROOT + path);

  const auth = {
    HOME,
    homeFor: role => HOME[role] || 'auth/login.html',
    async token() {
      const { data } = await sb().auth.getSession();
      return data.session ? data.session.access_token : null;
    },
    async login(email, password, keep) {
      localStorage.setItem('lc_remember', keep ? '1' : '0');
      if (keep !== remember) client = null;               // storage choice applies on next page load
      const { error } = await sb().auth.signInWithPassword({ email, password });
      if (error) throw new Error(/invalid/i.test(error.message) ? 'Email or password is incorrect.' : error.message);
      const me = await LC.api.get('/me');
      meCache = me.data;
      return meCache;
    },
    /* Google sign-in via Supabase OAuth. Needs the Google provider enabled in Supabase and this page's URL in its redirect allow-list.
       Supabase returns the visitor to this page with a session; finishGoogle() then asks the backend (/me) for the role. */
    async loginWithGoogle(keep) {
      localStorage.setItem('lc_remember', keep ? '1' : '0');
      const redirectTo = location.origin + location.pathname.replace(/[^/]*$/, 'login.html') + '?provider=google';
      const { error } = await sb().auth.signInWithOAuth({ provider: 'google', options: { redirectTo, queryParams: { prompt: 'select_account' } } });
      if (error) throw new Error(error.message);
    },
    async finishGoogle() {
      const { data, error } = await sb().auth.getSession();
      if (error || !data.session) return null;
      meCache = (await LC.api.get('/me')).data;
      return meCache;
    },
    async me(force) {
      if (LC.mock.active) return LC.mock.me();
      if (meCache && !force) return meCache;
      meCache = (await LC.api.get('/me')).data;
      return meCache;
    },
    /* Call at the top of every portal page. Sends visitors to sign-in, or to their own portal. */
    async requireRole(role) {
      let me;
      try {
        if (!LC.mock.active && !(await auth.token())) return go('auth/login.html?reason=signin');
        me = await auth.me();
      } catch (e) { return auth.expire(e && e.status === 403 ? 'blocked' : 'signin'); }
      if (me.role !== role) { sessionStorage.setItem('lc_notice', 'That area belongs to a different account type.'); return go(auth.homeFor(me.role)); }
      return me;
    },
    async expire(reason) {
      meCache = null;
      try { if (!LC.mock.active) await sb().auth.signOut(); } catch (e) {}
      go('auth/login.html?reason=' + (reason || 'expired'));
      return new Promise(() => {});                          // stop the page script while redirecting
    },
    async logout() { await auth.expire('signedout'); },
  };
  window.LC = window.LC || {};
  window.LC.auth = auth;
})();
