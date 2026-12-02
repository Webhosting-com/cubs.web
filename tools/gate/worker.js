// TAB members' gate — Cloudflare Worker.
// Checks an email against The Audio Box's beehiiv list, and signs new members up.
// Secrets (set in Cloudflare, never in this file): BEEHIIV_API_KEY
// Variables: PUB_ID (beehiiv publication id), ALLOW_ORIGIN (https://theaudiobox.co.uk)
export default {
  async fetch(req, env) {
    const origin = req.headers.get('Origin') || '';
    const allowed = (env.ALLOW_ORIGIN || 'https://theaudiobox.co.uk').split(',').map(s => s.trim());
    const cors = { 'Access-Control-Allow-Origin': allowed.includes(origin) ? origin : allowed[0], 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type', 'Vary': 'Origin' };
    const json = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...cors, 'Content-Type': 'application/json' } });
    if (req.method === 'OPTIONS') return new Response(null, { headers: cors });
    if (req.method !== 'POST') return json({ error: 'method' }, 405);
    if (!allowed.includes(origin)) return json({ error: 'origin' }, 403);
    const path = new URL(req.url).pathname.replace(/\/+$/, '');
    let email = '';
    try { email = String((await req.json()).email || '').trim().toLowerCase(); } catch (e) {}
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email) || email.length > 254) return json({ error: 'email' }, 400);
    const api = 'https://api.beehiiv.com/v2/publications/' + env.PUB_ID;
    const auth = { Authorization: 'Bearer ' + env.BEEHIIV_API_KEY, 'Content-Type': 'application/json' };
    const isMember = async () => {
      const r = await fetch(api + '/subscriptions/by_email/' + encodeURIComponent(email), { headers: auth });
      if (r.status === 404) return false;
      if (!r.ok) throw new Error('lookup ' + r.status);
      const d = (await r.json()).data || {};
      return ['active', 'validating', 'pending'].includes(d.status);
    };
    try {
      if (path === '/check') return json({ member: await isMember() });
      if (path === '/join') {
        if (await isMember()) return json({ member: true, existing: true });
        const r = await fetch(api + '/subscriptions', { method: 'POST', headers: auth, body: JSON.stringify({ email, reactivate_existing: false, send_welcome_email: true, utm_source: 'site_gate', utm_medium: 'website', referring_site: 'theaudiobox.co.uk' }) });
        if (!r.ok) return json({ error: 'join' }, 502);
        return json({ member: true });
      }
      return json({ error: 'path' }, 404);
    } catch (e) { return json({ error: 'upstream' }, 502); }
  }
};
