import { useEffect, useState } from 'react';
import { Save, Upload, Building2 } from 'lucide-react';
import { paymentsApi } from '../api/paymentsApi';
import { useSettings } from '../context/SettingsContext';
import { useToast } from '../context/ToastContext';
import { validateRuc } from '../utils/format';

export default function AdminSettingsPage() {
  const { settings, setSettings, refreshSettings } = useSettings();
  const toast = useToast();

  const [form, setForm] = useState({
    business_name: '',
    ruc: '',
    phone: '',
    address: '',
    support_email: '',
  });
  const [saving, setSaving] = useState(false);
  const [uploadingLogo, setUploadingLogo] = useState(false);

  useEffect(() => {
    setForm({
      business_name: settings.business_name || '',
      ruc: settings.ruc || '',
      phone: settings.phone || '',
      address: settings.address || '',
      support_email: settings.support_email || '',
    });
  }, [settings]);

  const rucInvalid = form.ruc.trim().length > 0 && !validateRuc(form.ruc);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (rucInvalid) {
      toast.error('El RUC debe tener exactamente 11 dígitos numéricos.');
      return;
    }
    setSaving(true);
    try {
      const updated = await paymentsApi.updateSettings({
        business_name: form.business_name.trim(),
        ruc: form.ruc.trim() || null,
        phone: form.phone.trim() || null,
        address: form.address.trim() || null,
        support_email: form.support_email.trim() || null,
      });
      setSettings(updated);
      toast.success('Configuración comercial guardada (se aplicará en boletas y tickets PDF)');
    } catch (err) {
      toast.error(err.detail || 'No se pudo guardar la configuración.');
    } finally {
      setSaving(false);
    }
  };

  const handleLogoUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingLogo(true);
    try {
      const updated = await paymentsApi.uploadSettingsLogo(file);
      setSettings(updated);
      await refreshSettings();
      toast.success('Logo comercial actualizado');
    } catch (err) {
      toast.error(err.detail || 'Imagen inválida (PNG/JPEG/WEBP, máx. 5MB).');
    } finally {
      setUploadingLogo(false);
    }
  };

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <p className="text-xs font-mono uppercase tracking-widest text-coral-600 font-semibold">
          Identidad Comercial
        </p>
        <h1 className="text-3xl font-display font-bold text-slate-900 mt-0.5">
          Configuración de Productora
        </h1>
        <p className="text-sm text-slate-500 mt-1">
          Estos datos aparecen en la cabecera de la plataforma, boletas de pago PDF y tickets QR.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        <form onSubmit={handleSubmit} className="lg:col-span-2 tw-card p-6 space-y-4">
          <div>
            <label className="tw-label">Nombre comercial *</label>
            <input
              type="text"
              required
              minLength={2}
              value={form.business_name}
              onChange={(e) => setForm({ ...form, business_name: e.target.value })}
              placeholder="Ej. TicketWave Perú S.A.C."
              className="tw-input"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="tw-label">RUC (11 dígitos, opcional)</label>
              <input
                type="text"
                inputMode="numeric"
                maxLength={11}
                value={form.ruc}
                onChange={(e) => setForm({ ...form, ruc: e.target.value.replace(/\D/g, '').slice(0, 11) })}
                placeholder="20601234567"
                className={`tw-input font-mono ${rucInvalid ? 'border-red-500' : ''}`}
              />
              {rucInvalid && (
                <p className="text-xs text-red-600 mt-1">El RUC debe tener 11 dígitos exactos.</p>
              )}
            </div>

            <div>
              <label className="tw-label">Teléfono de soporte</label>
              <input
                type="text"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                placeholder="999888777"
                className="tw-input font-mono"
              />
            </div>
          </div>

          <div>
            <label className="tw-label">Correo de soporte</label>
            <input
              type="email"
              value={form.support_email}
              onChange={(e) => setForm({ ...form, support_email: e.target.value })}
              placeholder="soporte@ticketwave.pe"
              className="tw-input"
            />
          </div>

          <div>
            <label className="tw-label">Dirección fiscal / oficina</label>
            <input
              type="text"
              value={form.address}
              onChange={(e) => setForm({ ...form, address: e.target.value })}
              placeholder="Av. Javier Prado Este 1234, Lima"
              className="tw-input"
            />
          </div>

          <div className="flex justify-end pt-2">
            <button type="submit" disabled={saving || rucInvalid} className="tw-btn-primary">
              <Save className="w-4 h-4" />
              {saving ? 'Guardando...' : 'Guardar configuración'}
            </button>
          </div>
        </form>

        {/* Logo Card */}
        <div className="tw-card p-6 space-y-4">
          <h2 className="font-display font-bold text-base text-slate-900">Logo comercial</h2>
          <div className="h-40 rounded-2xl bg-stone-50 border border-stone-200 flex items-center justify-center p-4">
            {settings.logo_url ? (
              <img
                src={settings.logo_url}
                alt={settings.business_name}
                className="max-h-full max-w-full object-contain rounded-lg"
              />
            ) : (
              <div className="text-center text-slate-400">
                <Building2 className="w-10 h-10 mx-auto mb-1" />
                <p className="text-xs">Sin logo cargado</p>
              </div>
            )}
          </div>

          <label className="w-full tw-btn-dark cursor-pointer text-sm">
            <Upload className="w-4 h-4" />
            <span>{uploadingLogo ? 'Subiendo logo...' : 'Cargar logo (PNG/JPG/WEBP)'}</span>
            <input
              type="file"
              accept="image/png,image/jpeg,image/webp"
              className="hidden"
              disabled={uploadingLogo}
              onChange={handleLogoUpload}
            />
          </label>
          <p className="text-[11px] text-slate-500">
            Validado por magic bytes en servidor. Se refleja inmediatamente en la barra superior y
            boletas PDF.
          </p>
        </div>
      </div>
    </div>
  );
}
