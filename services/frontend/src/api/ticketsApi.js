import { apiRequest, buildQueryString, downloadBlob, fetchBlobObjectUrl } from './http';

export const ticketsApi = {
  createOrder: (payload) =>
    apiRequest('/api/tickets/orders', {
      method: 'POST',
      body: payload,
    }),

  listOrders: (filters = {}) =>
    apiRequest(`/api/tickets/orders${buildQueryString(filters)}`),

  listMyOrders: () => apiRequest('/api/tickets/orders/my'),

  getOrder: (orderId) => apiRequest(`/api/tickets/orders/${orderId}`),

  cancelOrder: (orderId) =>
    apiRequest(`/api/tickets/orders/${orderId}/cancel`, {
      method: 'POST',
    }),

  expireStaleOrders: () =>
    apiRequest('/api/tickets/orders/expire-stale', {
      method: 'POST',
    }),

  listMyTickets: () => apiRequest('/api/tickets/my'),

  getTicket: (ticketId) => apiRequest(`/api/tickets/${ticketId}`),

  getTicketQrBlobUrl: (ticketId) => fetchBlobObjectUrl(`/api/tickets/${ticketId}/qr`),

  downloadTicketPdf: (ticketId, ticketCode) =>
    downloadBlob(`/api/tickets/${ticketId}/pdf`, `ticket-${ticketCode || ticketId}.pdf`),

  checkinTicket: (payload) =>
    apiRequest('/api/tickets/checkin', {
      method: 'POST',
      body: payload,
    }),

  getEventAttendance: (eventId) =>
    apiRequest(`/api/tickets/events/${eventId}/attendance`),
};
