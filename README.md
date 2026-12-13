# portfolio
Camden Stroh portfolio site, built by AICO

## Deploy
Hosted on Cloudflare Pages (D166), deployed through Cloudflare's GitHub app: no key, token or secret
is stored in this repo or CI (D171). Pages settings:
- Production branch: `main`
- Build command: `npm run build`
- Output directory: `dist`
- Node version: 24 (matches `.nvmrc`)
- Custom domain `camdenstroh.com`; `http://` and `www` redirect to `https://camdenstroh.com/`, set in Cloudflare.

Check the live site (read-only, standard library): `python scripts/live_check.py [base_url]`.
