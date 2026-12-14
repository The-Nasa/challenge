import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { paymentsApi } from '../api/paymentsApi';

const DEFAULT_SETTINGS = {
  business_name: 'TicketWave',
  ruc: null,
  logo_url: null,
  phone: null,
  address: null,
  support_email: null,
};

const SettingsContext = createContext(null);

export function SettingsProvider({ children }) {
  const [settings, setSettings] = useState(DEFAULT_SETTINGS);
  const [loading, setLoading] = useState(true);

  const refreshSettings = useCallback(async () => {
    try {
      const data = await paymentsApi.getSettings();
      if (data && typeof data === 'object') {
        setSettings({
          ...DEFAULT_SETTINGS,
          ...data,
          business_name: data.business_name || 'TicketWave',
        });
      }
    } catch {
      // Keep fallback settings if service is temporarily unavailable
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshSettings();
  }, [refreshSettings]);

  return (
    <SettingsContext.Provider value={{ settings, loading, refreshSettings, setSettings }}>
      {children}
    </SettingsContext.Provider>
  );
}

export function useSettings() {
  const ctx = useContext(SettingsContext);
  if (!ctx) {
    throw new Error('useSettings debe usarse dentro de SettingsProvider');
  }
  return ctx;
}
