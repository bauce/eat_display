async function request(url, options = {}) {
  const res = await fetch(url, {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (res.status === 204) return null;

  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }

  if (!res.ok) {
    const err = new Error(data?.detail || `请求失败 (${res.status})`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export const api = {
  getScreen: (dateStr) =>
    request(dateStr ? `/api/screen?date=${encodeURIComponent(dateStr)}` : "/api/screen"),

  login: (username, password) =>
    request("/api/admin/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),

  logout: () => request("/api/admin/logout", { method: "POST" }),

  getMe: () => request("/api/admin/me"),

  getRecords: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        qs.set(k, String(v));
      }
    });
    const query = qs.toString();
    return request(query ? `/api/admin/records?${query}` : "/api/admin/records");
  },

  parsePreview: (recordId) =>
    request(`/api/admin/records/${recordId}/parse-preview`, { method: "POST" }),

  saveRecordRules: (recordId, rules) =>
    request(`/api/admin/records/${recordId}/rules`, {
      method: "PUT",
      body: JSON.stringify({ rules }),
    }),

  createManualRule: (rule) =>
    request("/api/admin/rules", {
      method: "POST",
      body: JSON.stringify(rule),
    }),

  updateRule: (ruleId, rule) =>
    request(`/api/admin/rules/${ruleId}`, {
      method: "PUT",
      body: JSON.stringify(rule),
    }),

  deleteRule: (ruleId) =>
    request(`/api/admin/rules/${ruleId}`, {
      method: "DELETE",
    }),

  getRooms: () => request("/api/admin/rooms"),

  clearRoom: (roomName, remark) =>
    request(`/api/admin/rooms/${encodeURIComponent(roomName)}/clear`, {
      method: "POST",
      body: JSON.stringify({ remark }),
    }),

  restoreRoom: (roomName, reEnableRules = true) =>
    request(`/api/admin/rooms/${encodeURIComponent(roomName)}/restore`, {
      method: "POST",
      body: JSON.stringify({ re_enable_rules: reEnableRules }),
    }),

  getAdminConfig: () => request("/api/admin/config"),

  updateConfig: (payload) =>
    request("/api/admin/config", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  changePassword: (oldPassword, newPassword) =>
    request("/api/admin/account/password", {
      method: "POST",
      body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
    }),

  createAccount: (payload) =>
    request("/api/admin/accounts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteAccount: (username) =>
    request(`/api/admin/accounts/${encodeURIComponent(username)}`, {
      method: "DELETE",
    }),
};
