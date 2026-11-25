/* Parent data access. Swap-in point: every call goes through LC.api, which is mocked only in dev mock mode. */
(function () {
  const api = LC.api;
  const list = r => Array.isArray(r.data) ? r.data : (r.data && r.data.children) || [];
  LC.parentService = {
    dashboard: childId => api.get('/parent/dashboard', { child_id: childId }).then(r => r.data),
    children: () => api.get('/children').then(list),
    createChild: body => api.post('/children', body).then(r => r.data),
    updateChild: (id, body) => api.patch('/children/' + id, body).then(r => r.data),
    addGrowth: (id, body) => api.post('/children/' + id + '/growth', body).then(r => r.data),
    recentActivity: () => api.get('/notifications', { page_size: 5 }).then(r => r.data || []),
    aiStart: childId => api.post('/ai/conversations', { child_id: childId || null }).then(r => r.data),
    aiSend: (convId, content) => api.post('/ai/conversations/' + convId + '/messages', { content }).then(r => r.data),
  };
})();
