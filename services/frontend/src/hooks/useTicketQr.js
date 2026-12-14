import { useEffect, useState } from 'react';
import { ticketsApi } from '../api/ticketsApi';

export function useTicketQr(ticketId, enabled = true) {
  const [qrUrl, setQrUrl] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!ticketId || !enabled) {
      setQrUrl('');
      return undefined;
    }
    let active = true;
    let objectUrl = '';
    setLoading(true);
    ticketsApi
      .getTicketQrBlobUrl(ticketId)
      .then((url) => {
        if (!active) {
          URL.revokeObjectURL(url);
          return;
        }
        objectUrl = url;
        setQrUrl(url);
      })
      .catch(() => {
        if (active) setQrUrl('');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [ticketId, enabled]);

  return { qrUrl, loading };
}
