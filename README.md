# portfolio
Camden Stroh portfolio site, built by AICO
## Deploy
Cloudflare Pages (D166) via Cloudflare's GitHub app; no key or secret is stored here (D171).
Settings: branch `main`, build `npm run build`, output `dist`, Node 24 (`.nvmrc`); `http://` and `www` redirect to `https://camdenstroh.com/` in Cloudflare.
Live check (read-only): `python scripts/live_check.py [base_url]`
