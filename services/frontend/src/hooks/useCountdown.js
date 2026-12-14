import { useEffect, useState } from 'react';

export function useCountdown(expiresAtIso) {
  const computeRemaining = () => {
    if (!expiresAtIso) return 0;
    const target = new Date(expiresAtIso).getTime();
    if (Number.isNaN(target)) return 0;
    return Math.max(0, Math.floor((target - Date.now()) / 1000));
  };

  const [totalSeconds, setTotalSeconds] = useState(computeRemaining);

  useEffect(() => {
    setTotalSeconds(computeRemaining());
    if (!expiresAtIso) return undefined;
    const interval = setInterval(() => {
      const rem = computeRemaining();
      setTotalSeconds(rem);
      if (rem <= 0) {
        clearInterval(interval);
      }
    }, 1000);
    return () => clearInterval(interval);
  }, [expiresAtIso]);

  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  const formatted = `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;

  return {
    totalSeconds,
    minutes,
    seconds,
    formatted,
    isExpired: Boolean(expiresAtIso) && totalSeconds <= 0,
    isUrgent: totalSeconds > 0 && totalSeconds <= 180,
  };
}
