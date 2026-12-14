import { apiRequest, buildQueryString } from './http';

export const authApi = {
  login: (payload) =>
    apiRequest('/api/auth/login', {
      method: 'POST',
      body: payload,
      suppressAuthRedirect: true,
    }),

  register: (payload) =>
    apiRequest('/api/auth/register', {
      method: 'POST',
      body: payload,
      suppressAuthRedirect: true,
    }),

  logout: () =>
    apiRequest('/api/auth/logout', {
      method: 'POST',
      suppressAuthRedirect: true,
    }),

  getMe: () => apiRequest('/api/auth/me'),

  forgotPassword: (email) =>
    apiRequest('/api/auth/forgot-password', {
      method: 'POST',
      body: { email },
      suppressAuthRedirect: true,
    }),

  resetPassword: (payload) =>
    apiRequest('/api/auth/reset-password', {
      method: 'POST',
      body: payload,
      suppressAuthRedirect: true,
    }),

  listUsers: (filters = {}) =>
    apiRequest(`/api/auth/users${buildQueryString(filters)}`),

  createUser: (payload) =>
    apiRequest('/api/auth/users', {
      method: 'POST',
      body: payload,
    }),

  updateUser: (userId, payload) =>
    apiRequest(`/api/auth/users/${userId}`, {
      method: 'PATCH',
      body: payload,
    }),

  unlockUser: (userId) =>
    apiRequest(`/api/auth/users/${userId}/unlock`, {
      method: 'POST',
    }),

  listAuditLogs: (filters = {}) =>
    apiRequest(`/api/auth/audit-logs${buildQueryString(filters)}`),
};
