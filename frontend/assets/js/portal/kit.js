/* LC.kit: shared building blocks for portal pages (tables, tabs, status pills, dialogs, small SVG charts). */
(function () {
  const { esc, modal, loading, errorBox } = LC.ui;
  const PILL = { pending: 'pill-amber', confirmed: 'pill-blue', in_progress: 'pill-purple', completed: 'pill-green', declined: 'pill-red', cancelled: 'pill-gray',
    no_show: 'pill-red', approved: 'pill-green', rejected: 'pill-red', active: 'pill-green', suspended: 'pill-red', deactivated: 'pill-gray', given: 'pill-green',
    due: 'pill-amber', due_soon: 'pill-amber', overdue: 'pill-red', upcoming: 'pill-blue', scheduled: 'pill-blue' };
  const cap = s => String(s || '').replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());
  const statusPill = (s, label) => `<span class="pill ${PILL[s] || 'pill-gray'}">${esc(label || cap(s))}</span>`;
  const when = iso => iso ? LC.ui.fmtDate(iso) + ', ' + LC.ui.fmtTime(iso) : '';

  function table(cols, rows) {
    return `<div class="tbl-wrap"><table class="tbl"><thead><tr>${cols.map(c => `<th>${esc(c.h)}</th>`).join('')}</tr></thead><tbody>` +
      rows.map(r => `<tr>${cols.map(c => `<td data-label="${esc(c.h)}">${c.f(r)}</td>`).join('')}</tr>`).join('') + '</tbody></table></div>';
  }
  const pageHead = (title, sub, actions) => `<div class="page-head"><div><h1>${esc(title)}</h1>${sub ? `<p>${esc(sub)}</p>` : ''}</div>${actions ? `<div class="head-actions">${actions}</div>` : ''}</div>`;
  const tabs = (items, active) => `<div class="tabbar" role="tablist">${items.map(t => `<button type="button" role="tab" data-tab="${esc(t.key)}" class="${t.key === active ? 'on' : ''}" aria-selected="${t.key === active}">${esc(t.label)}${t.count != null ? ` <span class="cnt">${esc(t.count)}</span>` : ''}</button>`).join('')}</div>`;
  const debounce = (fn, ms = 300) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

  /* Fills `el` with a loading state, runs `fn` (which returns html or fills el itself), shows an error with retry. */
  async function load(el, fn) {
    el.innerHTML = loading(2); hydrateIcons(el);
    try { const html = await fn(); if (typeof html === 'string') el.innerHTML = html; }
    catch (e) { el.innerHTML = errorBox(e, true); el.querySelector('[data-retry]')?.addEventListener('click', () => load(el, fn)); }
    hydrateIcons(el);
  }
  function confirm(title, message, okLabel = 'Confirm', danger) {
    return new Promise(res => {
      const m = modal(title, `<p>${esc(message)}</p><div class="modal-actions"><button class="btn ghost" data-close>Cancel</button><button class="btn ${danger ? 'danger' : 'primary'}" data-ok>${esc(okLabel)}</button></div>`);
      m.el.querySelector('[data-ok]').onclick = () => { m.close(); res(true); };
      m.el.addEventListener('click', e => { if (e.target === m.el || e.target.closest('.x') || e.target.closest('[data-close]')) res(false); });
    });
  }
  /* Ask for a short text (for example a cancellation or rejection reason). Resolves with the text, or null if cancelled. */
  function ask(title, label, { required, okLabel = 'Submit', danger } = {}) {
    return new Promise(res => {
      const m = modal(title, `<form class="stack" novalidate><div class="field"><label for="ask-t">${esc(label)}</label><textarea id="ask-t" class="in" rows="3" maxlength="500" ${required ? 'required' : ''}></textarea></div>
        <div class="modal-actions"><button type="button" class="btn ghost" data-close>Cancel</button><button class="btn ${danger ? 'danger' : 'primary'}" type="submit">${esc(okLabel)}</button></div></form>`);
      const f = m.el.querySelector('form'); let done = false;
      f.addEventListener('submit', e => { e.preventDefault(); const v = f.querySelector('textarea').value.trim(); if (required && !v) return f.querySelector('textarea').focus(); done = true; m.close(); res(v); });
      m.el.addEventListener('click', e => { if (!done && (e.target === m.el || e.target.closest('.x') || e.target.closest('[data-close]'))) res(null); });
    });
  }
  /* Run an action button's async work, show success or error toast. Returns true on success. */
  async function act(fn, okMsg) { try { await fn(); okMsg && toast(okMsg, 'success'); return true; } catch (e) { toast(e.message || 'Action failed.', 'error'); return false; } }

  /* Tiny dependency-free SVG charts. */
  function lineChart(points, { unit = '', label = '' } = {}) {
    const pts = points.filter(p => p.y != null && !isNaN(p.y)); if (pts.length < 2) return '';
    const W = 560, H = 190, P = 34, ys = pts.map(p => p.y), lo = Math.min(...ys), hi = Math.max(...ys), span = hi - lo || 1;
    const x = i => P + i * (W - 2 * P) / (pts.length - 1), y = v => H - P - (v - lo) / span * (H - 2 * P);
    const d = pts.map((p, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(p.y).toFixed(1)).join(' ');
    return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}"><path d="${d}" fill="none" stroke="var(--blue)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>` +
      pts.map((p, i) => `<circle cx="${x(i).toFixed(1)}" cy="${y(p.y).toFixed(1)}" r="4.5" fill="#fff" stroke="var(--blue)" stroke-width="2.5"><title>${esc(p.x)}: ${p.y}${unit}</title></circle>` +
        (i === 0 || i === pts.length - 1 || pts.length < 7 ? `<text x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(p.x)}</text>` : '')).join('') +
      `<text x="${P - 6}" y="${y(hi) + 4}" text-anchor="end" font-size="11" fill="var(--muted)">${hi}</text><text x="${P - 6}" y="${y(lo) + 4}" text-anchor="end" font-size="11" fill="var(--muted)">${lo}</text></svg>`;
  }
  function barChart(items, { label = '' } = {}) {
    if (!items.length) return '';
    const W = 560, H = 190, P = 30, max = Math.max(...items.map(i => i.value), 1), bw = (W - 2 * P) / items.length;
    return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}">` + items.map((it, i) => {
      const h = (H - 2 * P) * it.value / max, x = P + i * bw + bw * 0.18;
      return `<rect x="${x.toFixed(1)}" y="${(H - P - h).toFixed(1)}" width="${(bw * 0.64).toFixed(1)}" height="${h.toFixed(1)}" rx="6" fill="${it.color || 'var(--blue)'}"><title>${esc(it.label)}: ${it.value}</title></rect>` +
        `<text x="${(x + bw * 0.32).toFixed(1)}" y="${(H - P - h - 6).toFixed(1)}" text-anchor="middle" font-size="12" font-weight="600" fill="var(--ink)">${it.value}</text>` +
        `<text x="${(x + bw * 0.32).toFixed(1)}" y="${H - 10}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(it.label)}</text>`;
    }).join('') + '</svg>';
  }
  function downloadCsv(name, header, rows) {
    const q = v => '"' + String(v == null ? '' : v).replace(/"/g, '""').replace(/^([=+\-@])/, "'$1") + '"';   // neutralise spreadsheet formulas
    const blob = new Blob([[header, ...rows].map(r => r.map(q).join(',')).join('\n')], { type: 'text/csv' });
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  LC.kit = { statusPill, cap, when, table, pageHead, tabs, debounce, load, confirm, ask, act, lineChart, barChart, downloadCsv };
})();
