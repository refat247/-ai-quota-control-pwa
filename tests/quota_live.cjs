'use strict';
// Synthetic-only tests for quota-live/worker.js. No network and no real keys.
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict'), vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '..', 'quota-live', 'worker.js'), 'utf8');

const TOKEN = 'synthetic-app-token-0000000000';
const OR_KEY = 'synthetic-openrouter-key', TH_KEY = 'synthetic-tokenharbor-key';
const ENV = { APP_TOKEN: TOKEN, OPENROUTER_API_KEY: OR_KEY, TOKENHARBOR_API_KEY: TH_KEY };
const UPSTREAM = {
  'https://openrouter.ai/api/v1/key': { data: { label: 'synthetic-label-must-not-leak', limit: 10, limit_remaining: 7.5,
    usage_daily: 0.1, usage_weekly: 1, usage_monthly: 2.5, is_free_tier: false,
    free_model_daily_requests: { used: 12, limit: 50, remaining: 38 } } },
  'https://openrouter.ai/api/v1/models': { data: [{ id: 'made-up/alpha:free' }, { id: 'made-up/paid' }, { id: '<img src=x>:free' }] },
  'https://tokenharbor.ai/api/cli/free-tier': { plan_name: 'Agent', on_plan: true, plan_used_pct: 41, plan_exhausted: false,
    used_pct: 8, exhausted: false, models_enabled: true, models: ['made-up/beta:free'], activated: true,
    reset_at: '2099-01-08T00:00:00Z', extra: 'must-not-leak' },
};

async function load() {
  const mod = 'data:text/javascript;base64,' + Buffer.from(source).toString('base64');
  return (await import(mod)).default;
}
function mock(overrides = {}) {
  const calls = [];
  global.fetch = async (url, init = {}) => {
    calls.push({ url, auth: (init.headers || {}).Authorization, redirect: init.redirect });
    const o = overrides[url];
    if (o instanceof Error) throw o;
    if (typeof o === 'number') return new Response('upstream secret detail', { status: o });
    return new Response(JSON.stringify(o === undefined ? UPSTREAM[url] : o), { status: 200 });
  };
  return calls;
}
const get = (worker, p, { env = ENV, token, method = 'GET' } = {}) =>
  worker.fetch(new Request('https://quota.example' + p, { method, headers: token ? { Authorization: 'Bearer ' + token } : {} }), env);

(async () => {
  const worker = await load();

  // Positive: numbers arrive, each key goes only to its own host, nothing extra is forwarded.
  let calls = mock();
  let res = await get(worker, '/api/quota', { token: TOKEN });
  assert.equal(res.status, 200);
  assert.equal(res.headers.get('cache-control'), 'no-store');
  assert.equal(res.headers.get('access-control-allow-origin'), null);
  const text = await res.text(), body = JSON.parse(text);
  assert.deepEqual(body.openrouter.data.freeRequests, { used: 12, limit: 50, remaining: 38 });
  assert.deepEqual(body.openrouter.data.freeModels, ['made-up/alpha:free']);
  assert.equal(body.tokenharbor.data.planUsedPct, 41);
  assert.equal(body.tokenharbor.data.resetAt, '2099-01-08T00:00:00Z');
  for (const secret of [OR_KEY, TH_KEY, TOKEN, 'must-not-leak']) assert.ok(!text.includes(secret), 'leaked ' + secret);
  for (const c of calls) {
    assert.equal(c.redirect, 'manual');
    const want = c.url.endsWith('/models') ? undefined : 'Bearer ' + (c.url.includes('tokenharbor') ? TH_KEY : OR_KEY);
    assert.equal(c.auth, want, c.url);
  }

  // Negative: wrong or missing token, weak or missing APP_TOKEN: no data and no upstream call.
  for (const [opts, status] of [[{}, 401], [{ token: TOKEN + 'x' }, 401], [{ token: TOKEN, env: { ...ENV, APP_TOKEN: 'short' } }, 503],
    [{ env: {} }, 503], [{ token: TOKEN, method: 'POST' }, 405]]) {
    calls = mock();
    res = await get(worker, '/api/quota', opts);
    assert.equal(res.status, status);
    assert.equal(calls.length, 0);
    assert.ok(!/made-up|synthetic/.test(await res.text()));
  }

  // One provider failing does not hide the other, and upstream error text is not echoed.
  for (const [override, error] of [[401, 'http_401'], [302, 'http_302'], [new Error('boom ' + OR_KEY), 'unreachable'], [{ data: null }, 'bad_response']]) {
    mock({ 'https://openrouter.ai/api/v1/key': override });
    const t = await (await get(worker, '/api/quota', { token: TOKEN })).text(), b = JSON.parse(t);
    assert.equal(b.openrouter.ok, false);
    assert.equal(b.openrouter.error, error);
    assert.equal(b.tokenharbor.ok, true);
    assert.ok(!t.includes(OR_KEY) && !t.includes('upstream secret detail'));
  }
  mock({ 'https://openrouter.ai/api/v1/models': 500 });
  assert.equal((await (await get(worker, '/api/quota', { token: TOKEN })).json()).openrouter.data.freeModels, null);
  mock({ 'https://tokenharbor.ai/api/cli/free-tier': {} });
  assert.equal((await (await get(worker, '/api/quota', { token: TOKEN })).json()).tokenharbor.error, 'bad_response');
  assert.equal((await (await get(worker, '/api/quota', { token: TOKEN, env: { APP_TOKEN: TOKEN } })).json()).openrouter.error, 'not_configured');

  // Page: served without secrets, script parses, strict CSP, no HTML injection sink.
  const page = await get(worker, '/'), app = await (await get(worker, '/app.js')).text();
  assert.match(page.headers.get('content-security-policy'), /default-src 'none'; script-src 'self'/);
  new vm.Script(app);
  assert.ok(!/innerHTML|insertAdjacentHTML|document\.write|\beval\(/.test(app));
  assert.equal((await get(worker, '/nope')).status, 404);
  console.log('PASS: quota-live worker (synthetic)');
})().catch(e => { console.error(e); process.exit(1); });
