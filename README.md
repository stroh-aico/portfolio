# portfolio
Camden Stroh portfolio site, built by AICO

## Deploy
Cloudflare Pages (D166) via Cloudflare's GitHub app; no key or secret is stored here (D171).
- Production branch `main`, build command `npm run build`, output directory `dist`, Node 24 (`.nvmrc`)
- Domain `camdenstroh.com`; `http://` and `www` redirect to it in Cloudflare.
- Live check (read-only): `python scripts/live_check.py [base_url]`
