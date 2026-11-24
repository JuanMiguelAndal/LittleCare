/* LittleCare dashboard.js: charts, tabs, filters, search, filters, search */

// ---------- SVG line chart: <div class="chart" data-points='[{"label":"May","value":3}]'> ----------
function lineChart(el) {
  const pts = JSON.parse(el.dataset.points || '[]');
  if (pts.length < 2) { el.innerHTML = '<div class="empty">' + (pts.length ? 'Add at least two entries to see the trend.' : 'No data to show yet.') + '</div>'; return; }
  const W = 560, H = 240, px = 20, top = 16, bot = 30;
  const vals = pts.map(p => p.value), min = Math.min(...vals), max = Math.max(...vals), span = (max - min) || 1;
  const x = i => px + i * (W - 2 * px) / (pts.length - 1);
  const y = v => top + (1 - (v - min) / span) * (H - top - bot);
  let g = '';
  for (let i = 0; i < 3; i++) { const gy = top + i * (H - top - bot) / 2; g += `<line class="grid-l" x1="${px}" x2="${W - px}" y1="${gy}" y2="${gy}"/>`; }
  const d = pts.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(' ');
  const dots = pts.map((p, i) => `<circle cx="${x(i).toFixed(1)}" cy="${y(p.value).toFixed(1)}" r="4"><title>${p.label}: ${p.value}</title></circle>`).join('');
  const labels = pts.map((p, i) => `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${p.label}</text>`).join('');
  el.innerHTML = `<svg class="line-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${el.dataset.title || 'Trend chart'}">${g}<path d="${d}"/>${dots}${labels}</svg>`;
}
document.querySelectorAll('.chart').forEach(lineChart);

// ---------- Health Records tabs (one page, five panels, #hash deep links) ----------
const tabLinks = document.querySelectorAll('[data-tab]');
if (tabLinks.length) {
  const names = [...tabLinks].map(t => t.dataset.tab);
  const showTab = name => {
    if (!names.includes(name)) name = 'overview';
    tabLinks.forEach(t => t.classList.toggle('on', t.dataset.tab === name));
    document.querySelectorAll('[data-panel]').forEach(p => p.hidden = p.dataset.panel !== name);
  };
  tabLinks.forEach(t => t.addEventListener('click', e => { e.preventDefault(); history.replaceState(null, '', '#' + t.dataset.tab); showTab(t.dataset.tab); }));
  window.addEventListener('hashchange', () => showTab(location.hash.slice(1)));
  showTab(location.hash.slice(1));
}

// ---------- filter chips: highlight + filter table rows by their status pill  ----------
document.querySelectorAll('.chips').forEach(group => {
  group.addEventListener('click', e => {
    const chip = e.target.closest('.chip');
    if (!chip) return;
    e.preventDefault();
    group.querySelectorAll('.chip').forEach(c => c.classList.toggle('on', c === chip));
    const label = chip.textContent.replace(/\(.*?\)/, '').trim().toLowerCase();
    const scope = group.parentElement;
    const rows = [...scope.querySelectorAll('table tr')].filter(r => r.querySelector('td'));
    if (!rows.length) return;
    const matches = r => label === 'all' || r.textContent.toLowerCase().includes(label);
    const any = rows.some(matches);
    rows.forEach(r => r.hidden = any ? !matches(r) : false);
  });
});

// ---------- search boxes filter table rows and doctor cards as you type ----------
document.querySelectorAll('.search input, .filter-bar input').forEach(input => {
  input.addEventListener('input', () => {
    const q = input.value.trim().toLowerCase();
    const scope = input.closest('.main') || document;
    scope.querySelectorAll('table tr, .doc-card, [data-search]').forEach(el => {
      if (el.querySelector('th')) return;
      el.hidden = q && !el.textContent.toLowerCase().includes(q);
    });
  });
});

// ---------- pagination highlight ----------
document.querySelectorAll('.pager nav').forEach(nav => nav.addEventListener('click', e => {
  const a = e.target.closest('a'); if (!a || !/^\d+$/.test(a.textContent.trim())) return;
  e.preventDefault(); nav.querySelectorAll('a').forEach(x => x.classList.toggle('on', x === a));
}));

// ---------- approve / decline / reject: placeholder until the backend is connected (nothing is changed) ----------
document.addEventListener('click', e => {
  const btn = e.target.closest('.pending-box button, td .actions button');
  if (!btn) return;
  const label = btn.textContent.trim().toLowerCase();
  if (!['approve', 'decline', 'reject'].includes(label)) return;
  e.preventDefault();
  toast('Placeholder: this action will work once the backend is connected.', 'info');
});

// ---------- close open dropdowns on outside click ----------
document.addEventListener('click', e => {
  document.querySelectorAll('details.switch[open]').forEach(d => { if (!d.contains(e.target)) d.removeAttribute('open'); });
});
