# Operator Premier League alerts (push worker)

A Cloudflare Worker (free plan) that sends a phone notification when a starred operator's rank moves.

- Phones tap **Turn on alerts** on the STARRED page. The app sends the worker its push address and the names it stars (`/sub`).
- Every 10 minutes the worker reads the published `data.json`. When the shift data has moved on, it sends an empty push to each phone whose starred operators changed rank against `prevRanks`. The app's service worker (`site/sw.js`) writes the text and sets the number on the icon (iPhone and desktop; Android shows its own dot).
- **Send a test alert** on the STARRED page is shown by the phone itself. It proves notifications are allowed, not that the server can reach the phone.
- iPhone: alerts work only after the app is added to the Home Screen and opened from there (iOS 16.4 or later).

## One-time setup (owner)
1. Create a free Cloudflare account (owner only).
2. In this folder: `npx wrangler login` (sign in in the browser).
3. `npx wrangler kv namespace create SUBS`, then put the printed id in `wrangler.toml`.
4. Secrets, from the key file kept outside the repo (`%USERPROFILE%\.opl-push\vapid.json`):
   - `npx wrangler secret put VAPID_JWK` and paste the `jwk` object (JSON).
   - `npx wrangler secret put VAPID_PUB` and paste the `pub` value.
5. `npx wrangler deploy`. Copy the `https://opl-push.<account>.workers.dev` address into `PUSH` in `site/index.html` and publish.

The public key in `site/index.html` (`VAPID`) must match `VAPID_PUB`. If the key pair is ever replaced, every phone has to turn alerts on again.

Self-check: `node push/test.mjs`.
