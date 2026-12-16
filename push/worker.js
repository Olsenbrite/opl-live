// Operator Premier League push (Cloudflare Worker). Phones send which operators they star; every 10 minutes the worker checks the published standings,
// and when the shift data moves on, each phone whose starred operators changed rank gets an empty push. The app's service worker writes the text.
const SITE = 'https://olsenbrite.github.io/opl-live/';
const CORS = {'access-control-allow-origin': 'https://olsenbrite.github.io', 'access-control-allow-methods': 'POST, OPTIONS', 'access-control-allow-headers': 'content-type'};
// only the browsers' own push services, so the worker never posts anywhere else
const PUSH_HOSTS = /^https:\/\/(fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|[a-z0-9.-]+\.push\.apple\.com|[a-z0-9.-]+\.notify\.windows\.com)\//;
const KEEP = 60 * 60 * 24 * 120;   // a phone that has not opened the app for 4 months drops out
const BATCH = 40;                  // pushes per run: the free plan allows 50 outgoing requests per run, the rest go 10 minutes later

const enc = s => new TextEncoder().encode(s);
export const b64u = buf => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const keyOf = async ep => b64u(await crypto.subtle.digest('SHA-256', enc(ep)));
const reply = (body, status = 200) => new Response(body, {status, headers: CORS});

export async function vapid(aud, jwk) {   // the VAPID token (ES256 JWT) that proves the push comes from this app's key
  const h = b64u(enc(JSON.stringify({typ: 'JWT', alg: 'ES256'}))), c = b64u(enc(JSON.stringify({aud, exp: Math.floor(Date.now() / 1000) + 12 * 3600, sub: SITE})));
  const {kty, crv, x, y, d} = jwk;
  const key = await crypto.subtle.importKey('jwk', {kty, crv, x, y, d}, {name: 'ECDSA', namedCurve: 'P-256'}, false, ['sign']);
  return `${h}.${c}.${b64u(await crypto.subtle.sign({name: 'ECDSA', hash: 'SHA-256'}, key, enc(`${h}.${c}`)))}`;
}

async function push(ep, env) {   // an empty push: no payload, so no encryption is needed
  // high: about one alert a day that always shows a notification; normal ones wait while an Android phone dozes
  const r = await fetch(ep, {method: 'POST', headers: {TTL: '86400', Urgency: 'high', 'Content-Length': '0',
    Authorization: `vapid t=${await vapid(new URL(ep).origin, JSON.parse(env.VAPID_JWK))}, k=${env.VAPID_PUB}`}});
  return r.status;
}

export const moved = (stars, d) => stars.some(n => { const o = d.ops.find(x => x.n === n), p = d.prevRanks?.[n]; return o && p != null && p !== o.rank });

async function run(env) {
  const d = await (await fetch(SITE + 'data.json?t=' + Date.now(), {cf: {cacheTtl: 0}})).json();
  if (!d.prevRanks || !d.asOf || (await env.SUBS.get('~done')) === d.asOf) return;   // nothing new since the last full pass
  let sent = 0, cursor;
  do {
    const l = await env.SUBS.list({cursor});
    for (const k of l.keys) {
      if (k.name.startsWith('~')) continue;
      try {   // one bad phone must not stop the pass for everyone after it
        const s = await env.SUBS.get(k.name, 'json');
        if (!s || s.seen === d.asOf) continue;
        if (moved(s.stars, d)) {
          if (sent >= BATCH) return;   // finish next run; ~done stays behind so this pass resumes
          sent++; const st = await push(s.ep, env);
          if (st === 404 || st === 410) { await env.SUBS.delete(k.name); continue }   // the phone unsubscribed
        }
        // keep the key's own expiry: only the app opening (/sub) renews the 4 months
        await env.SUBS.put(k.name, JSON.stringify({...s, seen: d.asOf}), k.expiration ? {expiration: Math.max(k.expiration, Math.floor(Date.now() / 1000) + 60)} : {expirationTtl: KEEP});
      } catch (e) { console.log('push skipped', k.name, String(e)) }
    }
    cursor = l.list_complete ? null : l.cursor;
  } while (cursor);
  await env.SUBS.put('~done', d.asOf);
}

export default {
  async fetch(req, env) {
    if (req.method === 'OPTIONS') return reply(null);
    if (req.method !== 'POST') return reply('Operator Premier League push');
    let b; try { b = await req.json() } catch { return reply('bad request', 400) }
    const path = new URL(req.url).pathname;
    if (path === '/sub') {
      const ep = b?.sub?.endpoint;
      if (typeof ep !== 'string' || ep.length > 1000 || !PUSH_HOSTS.test(ep) || !Array.isArray(b.stars)) return reply('bad request', 400);
      const stars = b.stars.filter(n => typeof n === 'string' && n.length <= 80).slice(0, 100), k = await keyOf(ep);
      const old = await env.SUBS.get(k, 'json');   // keep "seen" so a re-sent star list does not repeat today's alert
      await env.SUBS.put(k, JSON.stringify({ep, stars, seen: old?.seen}), {expirationTtl: KEEP});
      return reply('ok');
    }
    if (path === '/unsub') { if (typeof b?.endpoint === 'string') await env.SUBS.delete(await keyOf(b.endpoint)); return reply('ok') }
    return reply('not found', 404);
  },
  async scheduled(ev, env, ctx) { ctx.waitUntil(run(env)) },
};
