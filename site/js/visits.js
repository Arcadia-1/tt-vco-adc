/* First-party privacy-friendly visitor counter & hit tracker for vco-dsm.tokenzhang.com.
   Matches the unified analytics system across *.tokenzhang.com sites. */
(() => {
  const fmt = new Intl.NumberFormat('en');
  let latest = null;

  function applyStats(stats) {
    if (!stats || !Number.isFinite(stats.pv) || !Number.isFinite(stats.uv)) return;
    if (latest && (stats.pv < latest.pv || stats.uv < latest.uv)) return;
    latest = { pv: stats.pv, uv: stats.uv };
    document.querySelectorAll('[data-visitors]').forEach((el) => {
      el.textContent = fmt.format(Math.round(stats.uv));
    });
    document.querySelectorAll('[data-views]').forEach((el) => {
      el.textContent = fmt.format(Math.round(stats.pv));
    });
  }

  function visitorId() {
    const key = 'vco_vid';
    let current = '';
    document.cookie.split(';').some((part) => {
      const pieces = part.trim().split('=');
      if (pieces.shift() === key) {
        current = pieces.join('=');
        return true;
      }
      return false;
    });
    if (!/^[0-9a-f-]{36}$/i.test(current)) {
      current = typeof crypto !== 'undefined' && crypto.randomUUID
        ? crypto.randomUUID()
        : 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
            const r = (Math.random() * 16) | 0;
            return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16);
          });
    }
    const secure = location.protocol === 'https:' ? '; Secure' : '';
    document.cookie = `${key}=${current}; Path=/; Max-Age=31536000; SameSite=Lax${secure}`;
    return current;
  }

  const host = location.hostname;
  const isProd = host === 'vco-dsm.tokenzhang.com';
  const isLocal = host === 'localhost' || host === '127.0.0.1';
  if (!isProd && !isLocal) return;

  const apiBase = isProd ? '' : 'https://vco-dsm.tokenzhang.com';
  const path = location.pathname === '/index.html' ? '/' : (location.pathname || '/');
  const dnt = navigator.doNotTrack === '1' || navigator.globalPrivacyControl === true;

  if (isProd && !dnt && !/^\/analytics\/?$/.test(path)) {
    try {
      const params = new URLSearchParams(location.search);
      fetch(`${apiBase}/api/hit`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        keepalive: true,
        cache: 'no-store',
        body: JSON.stringify({
          visitorId: visitorId(),
          referrer: document.referrer || '',
          utmSource: (params.get('utm_source') || '').trim().toLowerCase().slice(0, 40),
          path,
        }),
      })
        .then((res) => (res.ok ? res.json() : null))
        .then((stats) => { if (stats) applyStats(stats); })
        .catch(() => {});
    } catch {
      // analytics must never affect page behavior
    }
  }

  let attempts = 0;
  function loadStats() {
    attempts += 1;
    fetch(`${apiBase}/api/stats`, { cache: 'no-store' })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((stats) => {
        if (!stats || !Number.isFinite(stats.pv) || !Number.isFinite(stats.uv)) {
          throw new Error('Invalid stats');
        }
        applyStats(stats);
      })
      .catch(() => {
        if (attempts < 4) setTimeout(loadStats, 3000);
      });
  }
  loadStats();
})();
