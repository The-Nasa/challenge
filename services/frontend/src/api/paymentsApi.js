import { apiRequest, buildQueryString, downloadBlob } from './http';

export const paymentsApi = {
  createPayment: (payload) =>
    apiRequest('/api/payments', {
      method: 'POST',
      body: payload,
    }),

  listPayments: (filters = {}) =>
    apiRequest(`/api/payments${buildQueryString(filters)}`),

  getPayment: (paymentId) => apiRequest(`/api/payments/${paymentId}`),

  uploadVoucher: (paymentId, file) => {
    const formData = new FormData();
    formData.append('file', file);
    return apiRequest(`/api/payments/${paymentId}/voucher`, {
      method: 'POST',
      body: formData,
    });
  },

  downloadReceiptPdf: (paymentId, receiptNumber) =>
    downloadBlob(
      `/api/payments/${paymentId}/receipt/pdf`,
      `boleta-${receiptNumber || paymentId}.pdf`
    ),

  refundPayment: (paymentId, reason) =>
    apiRequest(`/api/payments/${paymentId}/refund`, {
      method: 'POST',
      body: { reason },
    }),

  listCoupons: () => apiRequest('/api/payments/coupons'),

  createCoupon: (payload) =>
    apiRequest('/api/payments/coupons', {
      method: 'POST',
      body: payload,
    }),

  updateCoupon: (couponId, payload) =>
    apiRequest(`/api/payments/coupons/${couponId}`, {
      method: 'PATCH',
      body: payload,
    }),

  validateCoupon: (payload) =>
    apiRequest('/api/payments/coupons/validate', {
      method: 'POST',
      body: payload,
    }),

  getDashboardKpis: () => apiRequest('/api/payments/dashboard/kpis'),

  getDashboardCharts: () => apiRequest('/api/payments/dashboard/charts'),

  getSalesReport: (filters = {}) =>
    apiRequest(`/api/payments/reports/sales${buildQueryString(filters)}`),

  exportReportExcel: (filters = {}) =>
    downloadBlob(
      `/api/payments/reports/export/excel${buildQueryString(filters)}`,
      `reporte-${filters.report_type || 'sales'}.xlsx`
    ),

  exportReportPdf: (filters = {}) =>
    downloadBlob(
      `/api/payments/reports/export/pdf${buildQueryString(filters)}`,
      `reporte-${filters.report_type || 'sales'}.pdf`
    ),

  getSettings: () => apiRequest('/api/payments/settings'),

  updateSettings: (payload) =>
    apiRequest('/api/payments/settings', {
      method: 'PUT',
      body: payload,
    }),

  uploadSettingsLogo: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return apiRequest('/api/payments/settings/logo', {
      method: 'POST',
      body: formData,
    });
  },
};
