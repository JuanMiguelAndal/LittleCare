/* Public doctor listing (landing page + Doctors page). Uses the public endpoint: verified, listed, available doctors only. */
(function () {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const inPages = location.pathname.includes('/pages/');
  const ROOT = inPages ? '../' : '';
  const bookHref = id => ROOT + 'auth/login.html?next=' + encodeURIComponent('parent/find-doctors.html?doctor=' + id);

  async function load(limit) {
    const r = await fetch(LC_CONFIG.API_BASE + '/public/doctors?page_size=' + limit);
    if (!r.ok) throw new Error('bad status');
    const json = await r.json();
    return (json.data || []).map(d => ({
      id: d.id, name: String(d.name || '').replace(/^Dr\.?\s+/i, ''), specialty: d.specialty || 'Pediatrics',
      hospital: d.affiliation, rating: d.rating_avg, consultations: d.consultation_count,
    }));
  }

  const home = document.getElementById('home-doctors');
  if (home) {
    const msg = t => `<div class="card" style="grid-column:1/-1"><div class="empty">${t}</div></div>`;
    home.innerHTML = msg('Loading doctors…');
    load(4).then(list => {
      home.innerHTML = list.length ? list.map(d => `<div class="card pdoc"><div class="avatar"><img src="assets/images/illustrations/doctor-avatar.png" alt=""></div>
        <h3>Dr. ${esc(d.name)}</h3><span class="pill p-teal">${esc(d.specialty)}</span>
        <p>${esc([d.rating ? 'Rating ' + d.rating : '', d.consultations ? d.consultations + ' consultations' : '', d.hospital || ''].filter(Boolean).join(' · '))}</p>
        <span class="pill p-green" style="margin-bottom:14px"><i data-icon="circle-check"></i> PRC Verified</span>
        <a class="btn primary block" href="${bookHref(esc(d.id))}">Book Appointment</a></div>`).join('')
        : msg('Verified pediatricians will appear here once they join and are approved.');
      hydrateIcons(home);
    }).catch(() => { home.innerHTML = msg('Doctors can’t be loaded right now. Please try again later.'); });
  }
  document.addEventListener('DOMContentLoaded', () => { if (window.renderDoctors) load(100).then(window.renderDoctors).catch(() => { const e = document.querySelector('#doc-empty .empty'); if (e) e.lastChild.textContent = 'Doctors can’t be loaded right now. Please try again later.'; }); });
  window.LCPublic = { bookHref };
})();
