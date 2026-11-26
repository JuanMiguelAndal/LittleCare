/* Sign-in: Supabase verifies the password, then the backend (/me) tells us the role to route by. */
(function () {
  const form = document.querySelector('form.auth'); if (!form) return;
  const REASONS = {
    signin: 'Please sign in to continue.', expired: 'Your session expired. Please sign in again.',
    signedout: 'You have been signed out.', blocked: 'This account is suspended or deactivated. Please contact support.',
  };
  const r = new URLSearchParams(location.search).get('reason'); if (REASONS[r]) toast(REASONS[r], 'info');
  form.addEventListener('submit', async e => {
    e.preventDefault();
    if (!validateForm(form)) return;
    const btn = form.querySelector('[type=submit]'), label = btn.textContent;
    btn.disabled = true; btn.textContent = 'Signing in…';
    try {
      const me = await LC.auth.login(form.email.value.trim(), form.password.value, form.remember.checked);
      const next = new URLSearchParams(location.search).get('next');
      const safe = me.role === 'parent' && /^parent\/[a-z-]+\.html(\?doctor=[\w-]+)?$/.test(next || '');
      location.replace('../' + (safe ? next : LC.auth.homeFor(me.role)));    // role comes from the backend, never from the form
    } catch (err) {
      toast(err.message || 'Could not sign in. Please try again.', 'error');
      btn.disabled = false; btn.textContent = label;
    }
  });
})();
