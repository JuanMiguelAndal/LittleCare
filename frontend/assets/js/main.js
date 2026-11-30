/* LittleCare main.js: shared behaviour (menu, toasts, confirm dialogs, AI chat) */
const ROOT = document.body.dataset.root || '';
// Flask route the chat posts to once the backend is connected. Until then a canned reply is used.
const AI_ENDPOINT = `${window.LC_CONFIG?.API_BASE || ''}/api/ai/chat`;

function toast(msg, type = 'success') {
  let box = document.querySelector('.flashes');
  if (!box) { box = document.createElement('div'); box.className = 'flashes'; box.setAttribute('role', 'status'); document.body.appendChild(box); }
  const t = document.createElement('div');
  t.className = 'flash ' + type; t.textContent = msg; box.appendChild(t);
  setTimeout(() => t.remove(), 4500);
}

/* Public site: .menu-btn toggles the top .nav. Portal (.topbar.portal-top): .menu-btn toggles the left sidebar drawer. */
function setSidebar(open) {
  const sb = document.querySelector('.sidebar'), shell = document.querySelector('.shell'), btn = document.querySelector('.portal-top .menu-btn');
  if (!sb) return;
  const hb = document.querySelector('.topbar')?.getBoundingClientRect().bottom; // header may sit below a banner
  if (open && hb != null) shell?.style.setProperty('--top-h', Math.max(0, Math.round(hb)) + 'px');
  sb.classList.toggle('open', open); shell?.classList.toggle('nav-open', open);
  btn?.setAttribute('aria-expanded', String(open));
}
document.addEventListener('click', e => {
  if (e.target.closest('.portal-top .menu-btn')) return setSidebar(!document.querySelector('.sidebar')?.classList.contains('open'));
  if (e.target.classList?.contains('shell') || e.target.closest('.sidebar a')) setSidebar(false); // backdrop or link tap
});
window.addEventListener('resize', () => { if (innerWidth > 820) setSidebar(false); });
document.querySelector('.menu-btn:not(.portal-top .menu-btn)')?.addEventListener('click', () => document.querySelector('.nav')?.classList.toggle('open'));
document.addEventListener('keydown', e => {
  if (e.key !== 'Escape') return;
  if (document.querySelector('.sidebar.open')) { setSidebar(false); document.querySelector('.menu-btn')?.focus(); return; }
  const n = document.querySelector('.nav.open'); if (n) { n.classList.remove('open'); document.querySelector('.menu-btn')?.focus(); }
});

// <form data-confirm="Are you sure?">
document.addEventListener('submit', e => {
  const msg = e.target.dataset.confirm;
  if (msg && !confirm(msg)) e.preventDefault();
});


// ---------- Contact Us form (Flask backend) ----------
document.querySelectorAll('[data-contact-form]').forEach(form => {
  form.addEventListener('submit', async e => {
    e.preventDefault();

    if (!validateForm(form)) return;

    const button = form.querySelector('button[type="submit"], button:not([type])');
    const status = form.querySelector('#contact-form-status');

    const payload = {
      full_name: form.elements.full_name.value.trim(),
      email: form.elements.email.value.trim(),
      subject: form.elements.subject.value.trim(),
      message: form.elements.message.value.trim()
    };

    if (button) {
      button.disabled = true;
      button.textContent = 'Sending...';
    }

    if (status) status.textContent = 'Sending your message...';

    try {
      const response = await fetch(
        `${window.LC_CONFIG.API_BASE}/public/contact`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify(payload)
        }
      );

      const result = await response.json();

      if (!response.ok) {
        throw new Error(
          result.error?.message || 'Failed to send your message.'
        );
      }

      const successMessage =
        result.data?.message ||
        'Thank you! Your message has been received.';

      if (status) status.textContent = successMessage;
      toast(successMessage, 'success');

      form.reset();

    } catch (error) {
      console.error('Contact form error:', error);

      const errorMessage =
        error.message || 'Unable to send your message. Please try again.';

      if (status) status.textContent = errorMessage;
      toast(errorMessage, 'error');

    } finally {
      if (button) {
        button.disabled = false;
        button.innerHTML =
          '<i data-icon="paper-plane"></i> Send Message';
        hydrateIcons(form);
      }
    }
  });
});


// Forms that are not connected to the backend yet: nothing is saved, and the user is told so.
document.addEventListener('submit', e => {
  if (e.defaultPrevented) return;
  const f = e.target;
  if (f.hasAttribute('data-live') || f.matches('[data-ai-chat] form')) return;
  e.preventDefault();
  if (f.matches('.search, .filter-bar')) return;
  if (!validateForm(f)) return;
  toast('This form is a placeholder. It will save once the backend is connected.', 'info');
});

// ---------- icons (Font Awesome Free SVG paths in icons.js): <i data-icon="name"></i> ----------
function icon(name, cls = '') {
  const d = (window.LC_ICONS || {})[name];
  const v = ((window.LC_ICON_VB || {})[name] || [0, 0, 512]);
  return d ? `<svg class="ic ${cls}" viewBox="${v[0]} ${v[1]} ${v[2]} ${v[2]}" aria-hidden="true" focusable="false"><path d="${d}"/></svg>` : '';
}
function hydrateIcons(root = document) {
  root.querySelectorAll('i[data-icon]').forEach(el => { const svg = icon(el.dataset.icon, el.className); if (svg) el.outerHTML = svg; });
}
// Sidebar links get an icon automatically, chosen from the page they point to.
const SIDE_ICONS = {
  'dashboard': 'gauge', 'health-records': 'notes-medical', 'baby-profile': 'baby', 'find-doctors': 'stethoscope', 'consultations': 'calendar-check',
  'book-consultation': 'calendar-days', 'ai-assistant': 'robot', 'appointments': 'calendar-days', 'patients': 'baby', 'schedule': 'clock',
  'users': 'users', 'doctors': 'user-doctor', 'verifications': 'user-check', 'reports': 'chart-column',
};
document.querySelectorAll('.sidebar a').forEach(a => {
  const key = (a.getAttribute('href') || '').split('#')[0].split('/').pop().replace('.html', '');
  a.insertAdjacentHTML('afterbegin', icon(SIDE_ICONS[key] || 'circle-info'));
});
document.querySelectorAll('.search:not([data-noicon])').forEach(s => { if (!s.querySelector('.ic')) s.insertAdjacentHTML('afterbegin', icon('magnifying-glass')); });
document.querySelectorAll('.menu-btn').forEach(b => { b.innerHTML = icon('bars'); b.setAttribute('aria-expanded', 'false'); });
document.querySelector('.menu-btn:not(.portal-top .menu-btn)')?.addEventListener('click', function () { this.setAttribute('aria-expanded', document.querySelector('.nav')?.classList.contains('open')); });
hydrateIcons();

// ---------- form validation (accessible inline errors) ----------
function validateForm(form) {
  let first = null;
  form.querySelectorAll('input, select, textarea').forEach(el => {
    if (el.type === 'hidden' || el.disabled || el.type === 'file' && !el.required) return;
    const wrap = el.closest('.field') || el.parentElement;
    let msg = '';
    if (el.type === 'checkbox') { if (el.required && !el.checked) msg = el.dataset.msg || 'Please tick this box to continue.'; }
    else if (el.required && !el.value.trim()) msg = 'This field is required.';
    else if (el.type === 'email' && el.value && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(el.value)) msg = 'Enter a valid email address.';
    else if (el.minLength > 0 && el.value && el.value.length < el.minLength) msg = `Use at least ${el.minLength} characters.`;
    else if (el.pattern && el.value && !new RegExp('^(?:' + el.pattern + ')$').test(el.value)) msg = el.dataset.msg || 'Please match the requested format.';
    else if (el.dataset.match && form.elements[el.dataset.match] && form.elements[el.dataset.match].value !== el.value) msg = 'Passwords do not match.';
    else if (el.validity && !el.validity.valid && el.value) msg = 'Enter a valid value.';
    let err = wrap.querySelector(':scope > .field-error');
    wrap.classList.toggle('bad', !!msg);
    if (msg) {
      if (!err) { err = document.createElement('div'); err.className = 'field-error'; err.id = 'e-' + Math.random().toString(36).slice(2, 7); wrap.appendChild(err); }
      err.textContent = msg; el.setAttribute('aria-invalid', 'true'); el.setAttribute('aria-describedby', err.id);
      first = first || el;
    } else { err?.remove(); el.removeAttribute('aria-invalid'); el.removeAttribute('aria-describedby'); }
  });
  if (first) first.focus();
  return !first;
}
document.addEventListener('input', e => { const w = e.target.closest('.field.bad'); if (w) { w.classList.remove('bad'); w.querySelector(':scope > .field-error')?.remove(); e.target.removeAttribute('aria-invalid'); } });

// Password show/hide: <div class="pw-wrap"><input class="in" type="password"><button type="button" class="pw-toggle"></button></div>
document.querySelectorAll('.pw-toggle').forEach(b => {
  b.innerHTML = icon('eye'); b.setAttribute('aria-label', 'Show password'); b.setAttribute('aria-pressed', 'false');
  b.addEventListener('click', () => {
    const input = b.parentElement.querySelector('input'), show = input.type === 'password';
    input.type = show ? 'text' : 'password'; b.innerHTML = icon(show ? 'eye-slash' : 'eye');
    b.setAttribute('aria-label', show ? 'Hide password' : 'Show password'); b.setAttribute('aria-pressed', show);
  });
});

// ---------- AI chat (landing demo + parent assistant page) ----------
const CANNED = [
  [/vaccin|immuni/i, 'Under the Philippine schedule, babies get BCG and Hepatitis B at birth, then Pentavalent, OPV and PCV at 6, 10 and 14 weeks. Your pediatrician can confirm exact dates for your baby.'],
  [/fever|temperature/i, 'For babies under 3 months, any fever of 38°C or higher needs urgent medical care. For older babies, keep them hydrated and call your pediatrician if it lasts over a day or they seem unwell.'],
  [/feed|milk|breast|formula|solid/i, 'Exclusive breastfeeding is recommended for the first 6 months. Solids usually start around 6 months, one new food at a time. Ask your pediatrician about your baby’s needs.'],
  [/sleep|nap/i, 'Newborns sleep 14–17 hours a day in short stretches. Always place babies on their backs on a firm, flat surface with nothing loose in the crib.'],
];
function cannedReply(q) {
  const hit = CANNED.find(([re]) => re.test(q));
  return (hit ? hit[1] : 'I can help with feeding, sleep, growth and vaccines. For anything specific to your baby, please book a consultation.') +
    '\n\n(General information only, not medical advice.)';
}
document.querySelectorAll('[data-ai-chat]').forEach(box => {
  const list = box.querySelector('.bubbles');
  const form = box.querySelector('form');
  const input = form.querySelector('input');

  const isPublicPreview = document.body.dataset.page === 'index';
  let previewQuestions = 0;
  const PREVIEW_LIMIT = 1;

  const add = (cls, text) => {
    const d = document.createElement('div');
    d.className = 'b ' + cls;
    d.textContent = text;
    list.appendChild(d);
    list.scrollTop = list.scrollHeight;
    return d;
  };

  list.scrollTop = list.scrollHeight;

  form.addEventListener('submit', async e => {
    e.preventDefault();

    const text = input.value.trim();
    if (!text) return;

    if (isPublicPreview && previewQuestions >= PREVIEW_LIMIT) {
      const prompt = add(
        'a',
        'You’ve reached the free AI preview limit! Sign in to explore the full LittleCare AI Assistant.'
      );

      const link = document.createElement('a');
      link.href = `${ROOT}auth/login.html`;
      link.className = 'btn primary sm';
      link.textContent = 'Sign In to Explore More';
      prompt.appendChild(link);

      input.disabled = true;
      form.querySelector('button')?.setAttribute('disabled', 'true');
      return;
    }

    if (isPublicPreview) previewQuestions++;

    add('u', text);
    input.value = '';
    input.disabled = true;

    const wait = add('a typing', 'Thinking…');
    let answer;

    if (isPublicPreview) {
      await new Promise(resolve => setTimeout(resolve, 600));
      answer = cannedReply(text);
    } else {
      try {
        const r = await fetch(AI_ENDPOINT, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({ message: text })
        });

        if (!r.ok) throw new Error('no backend');

        const data = await r.json();
        answer = data.answer || data.error;
      } catch (err) {
        answer = cannedReply(text);
      }
    }

    wait.className = 'b a';
    wait.textContent = answer;

    if (isPublicPreview) {
      const prompt = add(
        'a',
        'Want to explore more? Sign in to access the full LittleCare AI Assistant!'
      );

      const link = document.createElement('a');
      link.href = `${ROOT}auth/login.html`;
      link.className = 'btn primary sm';
      link.textContent = 'Sign In to Explore More';
      prompt.appendChild(link);
    }

    input.disabled = isPublicPreview;
    if (!isPublicPreview) input.focus();

    form.querySelector('button')?.toggleAttribute('disabled', isPublicPreview);
    list.scrollTop = list.scrollHeight;
  });
});

// current page for assistive tech
document.querySelectorAll('.nav a.on, .sidebar a.on').forEach(a => a.setAttribute('aria-current', 'page'));

// Get Started dropdown: close on outside click or Escape
document.addEventListener('click', e => { document.querySelectorAll('details.gs[open]').forEach(d => { if (!d.contains(e.target)) d.removeAttribute('open'); }); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') document.querySelectorAll('details.gs[open]').forEach(d => { d.removeAttribute('open'); d.querySelector('summary')?.focus(); }); });

// On small screens, the header actions (Sign In / Get Started / Account) live inside the opened menu.
(() => {
  const nav = document.querySelector('.topbar .nav'), acts = document.querySelector('.topbar .top-actions');
  if (!nav || !acts) return;
  const mq = window.matchMedia('(max-width: 820px)');
  const place = () => { if (mq.matches) nav.appendChild(acts); else nav.after(acts); };
  place(); mq.addEventListener('change', place);
})();
