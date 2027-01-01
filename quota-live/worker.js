// AI Quota Live (pilot): one Cloudflare Worker that serves a small page and reads quota numbers from
// OpenRouter and Token Harbor. Separate from the main app. Paste this whole file into a Worker.
//
// Secrets (Worker → Settings → Variables and Secrets → type "Secret"; never put them in this file):
//   APP_TOKEN            your own long random string (24+ characters); the page asks for it
//   OPENROUTER_API_KEY   a normal OpenRouter API key (not a management key)
//   TOKENHARBOR_API_KEY  a Token Harbor API key

const TIMEOUT_MS = 10000;
const MIN_TOKEN = 24;

const SECURITY = {
  'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
  'X-Robots-Tag': 'noindex',
  'Content-Security-Policy':
    "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
};

const reply = (body, status, type) =>
  new Response(body, { status, headers: { ...SECURITY, 'Content-Type': type + '; charset=utf-8' } });
const json = (value, status = 200) => reply(JSON.stringify(value), status, 'application/json');

// Only whitelisted, type-checked fields leave the Worker. Upstream bodies are never forwarded as they are.
const num = v => (typeof v === 'number' && Number.isFinite(v) ? v : null);
const bool = v => (typeof v === 'boolean' ? v : null);
const iso = v => (typeof v === 'string' && v.length <= 40 && !Number.isNaN(Date.parse(v)) ? v : null);
const modelId = v => (typeof v === 'string' && /^[A-Za-z0-9._\-\/:~]{1,120}$/.test(v) ? v : null);
const ids = list => (Array.isArray(list) ? list.map(modelId).filter(Boolean).slice(0, 300).sort() : []);

class Upstream extends Error {}

async function getJson(url, key) {
  const headers = { Accept: 'application/json' };
  if (key) headers.Authorization = 'Bearer ' + key;
  let res;
  try {
    // redirect 'manual': a key is never re-sent to another address.
    res = await fetch(url, { headers, redirect: 'manual', signal: AbortSignal.timeout(TIMEOUT_MS) });
  } catch {
    throw new Upstream('unreachable');
  }
  if (res.status !== 200) throw new Upstream('http_' + res.status);
  try {
    return await res.json();
  } catch {
    throw new Upstream('bad_response');
  }
}

async function openrouter(key) {
  const body = await getJson('https://openrouter.ai/api/v1/key', key);
  const d = body && body.data;
  if (!d || typeof d !== 'object') throw new Upstream('bad_response');
  const f = d.free_model_daily_requests || {};
  let freeModels = null; // null means "the list could not be read", not "no free models"
  try {
    const list = await getJson('https://openrouter.ai/api/v1/models');
    if (Array.isArray(list && list.data)) freeModels = ids(list.data.map(m => m && m.id)).filter(id => id.endsWith(':free'));
  } catch {}
  return {
    freeRequests: { used: num(f.used), limit: num(f.limit), remaining: num(f.remaining) },
    keyCredit: { limit: num(d.limit), remaining: num(d.limit_remaining) },
    spend: { daily: num(d.usage_daily), weekly: num(d.usage_weekly), monthly: num(d.usage_monthly) },
    isFreeTier: bool(d.is_free_tier),
    freeModels,
  };
}

async function tokenharbor(key) {
  const d = await getJson('https://tokenharbor.ai/api/cli/free-tier', key);
  if (!d || typeof d !== 'object' || (num(d.used_pct) === null && num(d.plan_used_pct) === null))
    throw new Upstream('bad_response');
  return {
    plan: typeof d.plan_name === 'string' ? d.plan_name.slice(0, 40) : null,
    onPlan: bool(d.on_plan),
    planUsedPct: num(d.plan_used_pct),
    planExhausted: bool(d.plan_exhausted),
    freeUsedPct: num(d.used_pct),
    freeExhausted: bool(d.exhausted),
    freeUnavailable: bool(d.free_unavailable),
    modelsEnabled: bool(d.models_enabled),
    freeModels: Array.isArray(d.models) ? ids(d.models) : null,
    activated: bool(d.activated),
    resetAt: iso(d.reset_at),
  };
}

async function provider(read, key) {
  const checkedAt = new Date().toISOString();
  if (!key) return { ok: false, checkedAt, error: 'not_configured' };
  try {
    return { ok: true, checkedAt, data: await read(key) };
  } catch (e) {
    return { ok: false, checkedAt, error: e instanceof Upstream ? e.message : 'failed' };
  }
}

// Compare hashes so the time taken does not depend on how much of the token matched.
async function sameSecret(a, b) {
  const hash = async s => new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)));
  const [x, y] = await Promise.all([hash(a), hash(b)]);
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x[i] ^ y[i];
  return diff === 0;
}

const PAGE = String.raw`<!doctype html>
<html lang="bn">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Quota Live</title>
<style>
:root{color-scheme:light dark}
body{font:16px/1.5 system-ui,sans-serif;max-width:32rem;margin:0 auto;padding:12px;overflow-wrap:anywhere}
h1{font-size:1.25rem;margin:.25rem 0}h2{font-size:1.1rem;margin:0}
section{border:1px solid #8886;border-radius:12px;padding:12px;margin:12px 0}
input,button{font:inherit;min-height:44px;border-radius:8px;border:1px solid #888;padding:0 12px;box-sizing:border-box}
input{width:100%}button{margin:8px 8px 0 0;cursor:pointer}
.big{font-size:1.5rem;font-weight:700}.muted{opacity:.75;font-size:.875rem}
.stale{background:#ffe0b2;color:#5a1f00;border-radius:8px;padding:6px 8px;font-weight:600}
summary{min-height:44px;display:flex;align-items:center;cursor:pointer}
ul{padding-left:1.1rem;margin:0}
</style>
</head>
<body>
<h1>AI Quota Live <span class="muted">pilot</span></h1>
<label for="token">Access token (আপনার APP_TOKEN)</label>
<input id="token" type="password" autocomplete="off" spellcheck="false">
<div><button id="refresh" type="button">Refresh</button><button id="forget" type="button">Token মুছুন</button></div>
<p id="status" role="status" class="muted"></p>
<main id="out"></main>
<script src="app.js"></script>
</body>
</html>`;

const APP = String.raw`'use strict';
const TOKEN_KEY = 'quota-live-token', SNAP_KEY = 'quota-live-snapshot';
const $ = id => document.getElementById(id);
const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch {} },
  del(k) { try { localStorage.removeItem(k); } catch {} },
};
let snap = {};
try { snap = JSON.parse(store.get(SNAP_KEY)) || {}; } catch {}

const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const show = (v, suffix) => (v == null ? 'জানা নেই' : v + (suffix || ''));
const when = s => new Date(s).toLocaleString('en-GB', { timeZone: 'Asia/Dhaka', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', hour12: true }) + ' (Dhaka)';
const left = pct => (pct == null ? 'জানা নেই' : Math.max(0, 100 - pct) + '%');
const money = v => (v == null ? 'জানা নেই' : '$' + Number(v.toFixed(4)));

function modelList(title, models) {
  if (!models) return el('p', title + ': list পড়া যায়নি', 'muted');
  const d = el('details'), ul = el('ul');
  d.append(el('summary', title + ' (' + models.length + ')'));
  for (const m of models) ul.append(el('li', m));
  d.append(ul);
  return d;
}

// Why a saved number must not be read as current. Empty string means it is current.
function staleReason(name, entry) {
  if (entry.failed) return 'শেষ Refresh ব্যর্থ (' + entry.failed + ')';
  const now = new Date(), got = new Date(entry.checkedAt);
  if (name === 'openrouter' && now.toISOString().slice(0, 10) !== got.toISOString().slice(0, 10)) return 'দৈনিক reset হয়ে গেছে';
  if (name === 'tokenharbor' && entry.data.resetAt && now >= new Date(entry.data.resetAt)) return 'weekly reset হয়ে গেছে';
  if (now - got > 60 * 60 * 1000) return '১ ঘণ্টার বেশি পুরোনো';
  return '';
}

function openrouterView(box, d) {
  const f = d.freeRequests;
  box.append(el('p', 'আজকের free request বাকি: ' + show(f.remaining), 'big'));
  box.append(el('p', 'ব্যবহার হয়েছে ' + show(f.used) + ' / limit ' + show(f.limit)));
  box.append(el('p', 'Reset: প্রতিদিন সকাল ৬টা (Dhaka)। প্রতি মিনিটে সর্বোচ্চ ২০ request (docs অনুযায়ী, live মাপা নয়)।', 'muted'));
  box.append(el('p', d.keyCredit.limit == null ? 'এই key-তে credit limit বসানো নেই।' : 'এই key-এর credit বাকি: ' + money(d.keyCredit.remaining) + ' / ' + money(d.keyCredit.limit)));
  box.append(el('p', 'এই key-এর খরচ: আজ ' + money(d.spend.daily) + ', এই সপ্তাহে ' + money(d.spend.weekly) + ', এই মাসে ' + money(d.spend.monthly)));
  box.append(el('p', 'Account-এর মোট credit balance এখানে নেই, OpenRouter dashboard-এ দেখুন।', 'muted'));
  box.append(modelList('এখনকার :free model', d.freeModels));
}

function tokenharborView(box, d) {
  box.append(el('p', 'Pass: ' + (d.plan || 'নেই বা জানা নেই') + (d.onPlan === false ? ' (চালু নয়)' : '')));
  if (d.planUsedPct != null && d.onPlan !== false) {
    box.append(el('p', 'Pass বাকি: ' + left(d.planUsedPct), 'big'));
    box.append(el('p', 'এই সপ্তাহে ব্যবহার ' + show(d.planUsedPct, '%') + (d.planExhausted ? ' · শেষ' : '')));
  }
  box.append(el('p', d.freeUnavailable ? 'Free allowance এই account-এ পাওয়া যাচ্ছে না।' : 'Free allowance বাকি: ' + left(d.freeUsedPct) + ' (ব্যবহার ' + show(d.freeUsedPct, '%') + ')' + (d.freeExhausted ? ' · শেষ' : '')));
  box.append(el('p', d.resetAt ? 'Reset: ' + when(d.resetAt) : (d.activated === false ? 'Weekly window এখনো শুরু হয়নি (প্রথম request-এ শুরু হবে)।' : 'Reset time জানা নেই।')));
  if (d.modelsEnabled === false) box.append(el('p', 'Free model বন্ধ করা আছে (Token Harbor setting)।'));
  box.append(modelList('এখনকার :free model', d.freeModels));
  box.append(el('p', 'Token Harbor শুধু % দেয়, token সংখ্যা দেয় না। Pass-এ কোন model চলে, সেই list API-তে নেই।', 'muted'));
}

function render() {
  const out = $('out');
  const open = [...out.querySelectorAll('details')].map(d => d.open);
  out.replaceChildren();
  for (const [name, title, view] of [['openrouter', 'OpenRouter', openrouterView], ['tokenharbor', 'Token Harbor', tokenharborView]]) {
    const entry = snap[name], box = el('section');
    box.id = name;
    box.append(el('h2', title));
    if (!entry) box.append(el('p', 'এখনো কোনো data নেই।', 'muted'));
    else if (!entry.data) box.append(el('p', 'পড়া যায়নি (' + entry.failed + ')', 'stale'));
    else {
      const why = staleReason(name, entry);
      if (why) box.append(el('p', 'stale · পুরোনো সংখ্যা: ' + why, 'stale'));
      view(box, entry.data);
      box.append(el('p', 'শেষ update: ' + when(entry.checkedAt), 'muted'));
    }
    out.append(box);
  }
  out.querySelectorAll('details').forEach((d, i) => { d.open = !!open[i]; });
}

function fail(name, reason) {
  snap[name] = { ...(snap[name] || {}), failed: reason };
}

async function refresh() {
  const token = $('token').value.trim(), button = $('refresh');
  if (!token) { $('status').textContent = 'আগে access token দিন।'; return; }
  button.disabled = true;
  $('status').textContent = 'আনছি…';
  try {
    const res = await fetch('api/quota', { headers: { Authorization: 'Bearer ' + token }, cache: 'no-store' });
    if (res.status === 401) throw new Error('token ভুল');
    if (!res.ok) throw new Error('Worker error ' + res.status);
    const body = await res.json();
    store.set(TOKEN_KEY, token);
    let failed = 0;
    for (const name of ['openrouter', 'tokenharbor']) {
      const r = body[name];
      if (r && r.ok) snap[name] = { checkedAt: r.checkedAt, data: r.data };
      else { fail(name, (r && r.error) || 'failed'); failed++; }
    }
    $('status').textContent = failed ? 'কিছু provider পড়া যায়নি, নিচে দেখুন।' : 'Update হয়েছে।';
  } catch (e) {
    const reason = e instanceof TypeError ? 'internet বা Worker পাওয়া যায়নি' : e.message;
    for (const name of ['openrouter', 'tokenharbor']) fail(name, reason);
    $('status').textContent = 'Refresh ব্যর্থ: ' + reason;
  }
  store.set(SNAP_KEY, JSON.stringify(snap));
  button.disabled = false;
  render();
}

$('token').value = store.get(TOKEN_KEY) || '';
$('refresh').addEventListener('click', refresh);
$('forget').addEventListener('click', () => {
  store.del(TOKEN_KEY); store.del(SNAP_KEY); snap = {};
  $('token').value = ''; $('status').textContent = 'এই phone থেকে token আর সংখ্যা মুছে ফেলা হয়েছে।';
  render();
});
document.addEventListener('visibilitychange', () => { if (!document.hidden) render(); });
render();
`;

export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname;
    if (request.method !== 'GET') return json({ error: 'method_not_allowed' }, 405);
    if (path === '/') return reply(PAGE, 200, 'text/html');
    if (path === '/app.js') return reply(APP, 200, 'text/javascript');
    if (path !== '/api/quota') return json({ error: 'not_found' }, 404);

    // Fail closed: without a strong APP_TOKEN nothing is read from any provider.
    if (typeof env.APP_TOKEN !== 'string' || env.APP_TOKEN.length < MIN_TOKEN) return json({ error: 'app_token_not_set' }, 503);
    const auth = request.headers.get('Authorization') || '';
    if (!auth.startsWith('Bearer ') || !(await sameSecret(auth.slice(7), env.APP_TOKEN))) return json({ error: 'unauthorized' }, 401);

    const [or, th] = await Promise.all([
      provider(openrouter, env.OPENROUTER_API_KEY),
      provider(tokenharbor, env.TOKENHARBOR_API_KEY),
    ]);
    return json({ openrouter: or, tokenharbor: th });
  },
};
