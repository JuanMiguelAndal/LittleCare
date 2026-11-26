/* LittleCare auth.js: sign in / sign up / forgot password.
   PLACEHOLDER: these forms only validate. They do not sign anyone in, create accounts or route by role.
   Backend step: give each <form> a real action (+ CSRF token) or POST via fetch; the server decides the role and redirects. */
const page = document.body.dataset.page;
const PLACEHOLDER = 'Placeholder: this form is not connected to the backend yet, so nothing was submitted.';

document.querySelectorAll('form.auth').forEach(form => {
  if (page === 'login' || page === 'register') return;   // handled by portal/login.js and portal/register.js
  form.addEventListener('submit', e => {
    e.preventDefault();
    if (!validateForm(form)) return;
    toast(PLACEHOLDER, 'info');
  });
});

if (page === 'register') {
  const parent = document.getElementById('parent-form'), doctor = document.getElementById('doctor-form');
  const tabs = document.querySelectorAll('[data-role-tab]');
  const show = role => {
    parent.hidden = role !== 'parent'; doctor.hidden = role !== 'doctor';
    tabs.forEach(t => { t.classList.toggle('on', t.dataset.roleTab === role); t.setAttribute('aria-current', t.dataset.roleTab === role ? 'true' : 'false'); });
  };
  tabs.forEach(t => t.addEventListener('click', e => { e.preventDefault(); history.replaceState(null, '', '#' + t.dataset.roleTab); show(t.dataset.roleTab); }));
  show(location.hash === '#doctor' ? 'doctor' : 'parent');
  window.addEventListener('hashchange', () => show(location.hash === '#doctor' ? 'doctor' : 'parent'));
}
