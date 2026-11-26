/* LC.api: the one API client. Unwraps the backend envelope ({data, meta} / {error}). */
(function () {
  class ApiError extends Error {
    constructor(status, code, message, details) { super(message); this.status = status; this.code = code; this.details = details || {}; }
  }
  async function request(method, path, { body, query } = {}) {
    if (LC.mock.active) return LC.mock.handle(method, path, body, query);
    const qs = query ? '?' + new URLSearchParams(Object.entries(query).filter(([, v]) => v !== '' && v != null)) : '';
    let token = null; try { token = await LC.auth.token(); } catch (e) { /* not configured or signed out: public endpoints still work */ }
    let res;
    try {
      res = await fetch(LC_CONFIG.API_BASE + path + qs, {
        method,
        headers: Object.assign({ 'Content-Type': 'application/json' }, token ? { Authorization: 'Bearer ' + token } : {}),
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch (e) { throw new ApiError(0, 'NETWORK', 'Cannot reach the LittleCare server. Check your connection and try again.'); }
    const json = await res.json().catch(() => ({}));
    if (res.ok) {
      if ((json.data && json.data.dry_run) || (json.meta && json.meta.dry_run))
        throw new ApiError(503, 'DRY_RUN', 'The server is running without a database, so it returned sample data. Connect Supabase to see real records.');
      return json;
    }
    const err = json.error || {};
    if (res.status === 401) await LC.auth.expire('expired');
    if (res.status === 403 && /account is/i.test(err.message || '')) await LC.auth.expire('blocked');
    throw new ApiError(res.status, err.code || 'ERROR', err.message || 'Something went wrong.', err.details);
  }
  window.LC = window.LC || {};
  window.LC.ApiError = ApiError;
  window.LC.api = {
    get: (p, query) => request('GET', p, { query }),
    post: (p, body) => request('POST', p, { body: body || {} }),
    put: (p, body) => request('PUT', p, { body }),
    patch: (p, body) => request('PATCH', p, { body }),
    del: p => request('DELETE', p),
  };
})();
