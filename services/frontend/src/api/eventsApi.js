import { apiRequest, buildQueryString } from './http';

export const eventsApi = {
  listPublicEvents: (filters = {}) =>
    apiRequest(`/api/events/public${buildQueryString(filters)}`),

  getPublicEvent: (eventId) => apiRequest(`/api/events/public/${eventId}`),

  listEvents: (filters = {}) =>
    apiRequest(`/api/events${buildQueryString(filters)}`),

  getEvent: (eventId) => apiRequest(`/api/events/${eventId}`),

  createEvent: (payload) =>
    apiRequest('/api/events', {
      method: 'POST',
      body: payload,
    }),

  updateEvent: (eventId, payload) =>
    apiRequest(`/api/events/${eventId}`, {
      method: 'PUT',
      body: payload,
    }),

  updateEventStatus: (eventId, status) =>
    apiRequest(`/api/events/${eventId}/status`, {
      method: 'PATCH',
      body: { status },
    }),

  deleteEvent: (eventId) =>
    apiRequest(`/api/events/${eventId}`, {
      method: 'DELETE',
    }),

  uploadCover: (eventId, file) => {
    const formData = new FormData();
    formData.append('file', file);
    return apiRequest(`/api/events/${eventId}/cover`, {
      method: 'POST',
      body: formData,
    });
  },

  createZone: (eventId, payload) =>
    apiRequest(`/api/events/${eventId}/zones`, {
      method: 'POST',
      body: payload,
    }),

  updateZone: (eventId, zoneId, payload) =>
    apiRequest(`/api/events/${eventId}/zones/${zoneId}`, {
      method: 'PUT',
      body: payload,
    }),

  deleteZone: (eventId, zoneId) =>
    apiRequest(`/api/events/${eventId}/zones/${zoneId}`, {
      method: 'DELETE',
    }),
};
