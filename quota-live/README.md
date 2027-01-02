# AI Quota Live (pilot)

A separate, optional package. It does not change the main app (`index.html`, `sw.js`), its data or Firebase Hosting.
It is a recorded owner-directed exception (1 Jan 2027) to the main app's "no network requests" rule, for this package only.

`worker.js` is one Cloudflare Worker that serves a small page and reads, on **Refresh** only:

| Provider | Shown | Not available from the API |
|---|---|---|
| OpenRouter | free requests used/limit/remaining today, this key's credit limit and spend, current `:free` models | account credit balance (needs a management key, which is deliberately not used) |
| Token Harbor | Pass name, weekly used %, free allowance %, reset time, current `:free` models | token counts, the list of models a Pass covers |

## ফোন/PC থেকে চালু করার ধাপ (একবারই)

1. OpenRouter-এ এই কাজের জন্য একটা নতুন API key বানান (management key নয়)।
2. Token Harbor-এ একটা নতুন API key বানান।
3. নিজের জন্য একটা লম্বা random token বানান (কমপক্ষে ২৪ অক্ষর, password manager দিয়ে)। এটাই `APP_TOKEN`।
4. Cloudflare dashboard → **Workers & Pages** → **Create application** → "Hello World" Worker → **Deploy**।
5. Worker-এ **Edit code** → সব মুছে `worker.js`-এর পুরো লেখা paste → **Deploy**।
6. Worker → **Settings** → **Variables and Secrets** → **Add** → type **Secret**: `APP_TOKEN`, `OPENROUTER_API_KEY`, `TOKENHARBOR_API_KEY` → **Deploy**।
7. Phone-এ Worker-এর `workers.dev` address খুলুন → token দিন → **Refresh**।
8. সংখ্যাগুলো দুই provider-এর dashboard-এর সাথে মিলিয়ে দেখুন।

Key বা token কখনো chat, GitHub বা screenshot-এ দেবেন না। বন্ধ করতে চাইলে Worker মুছে দিন আর key দুটো revoke করুন।

## Test

`node tests/quota_live.cjs` (synthetic data, no network, no real keys).
`python tests/quota_live_smoke.py` runs the same Worker in a browser at 320 and 390 px (CI runs it).
