# Greenance website

Marketing site for Greenance (greenance.fr), built from Claude Design
components (`.dc.html`) and deployed on Vercel from `main`.

## Structure

- `index.html`, `solution.html`, `a-propos.html`, `methodologie.html`,
  `faq.html`, `ressources.html`, `glossaire.html` and the article pages
  (`reglementation-bce-2026.html`, `tnfd-leap.html`, `encore.html`):
  bilingual FR/EN pages rendered by the dc-runtime
- `barometre-2026-risques-nature-analyse-credit.html`: Greenance × Junior
  ESSEC study page (built from the article layout); the four downloadable
  documents and the social share image live in `assets/etudes/`, unchanged
  from the files delivered
- `mentions-legales.html`, `politique-confidentialite.html`: legal notice and
  privacy/cookie policy (generated from the glossary page layout)
- `support.js`: dc-runtime (patched: the page only re-fetches itself when
  embedded in the design editor, see `boot()`)
- `lang.js`: language persistence shared by every page (`?lang=` > saved
  choice > French)
- `consent.js`: cookie consent banner. Google Analytics and Calendly only
  load after consent; "Gérer les cookies" in the footer reopens it; without
  consent, "Réserver une démo" buttons open a dialog instead of Calendly
- `analyse.js`: "Recevoir l'analyse d'un site" form in a dialog, opened by any
  `[data-analyse]` link (homepage and study page). It posts to
  `/api/demande-analyse`. Locally there is no such address, so sending shows
  the error message
- `api/demande-analyse.js`: Vercel function that emails the request through
  Azure Communication Services, without storing it. It needs two environment
  variables in Vercel: `ACS_CONNEXION` (connection string, secret) and
  `ACS_EXPEDITEUR` (sender address). `vercel.json` runs it in Paris (`cdg1`)
- `assets/vendor/`: self-hosted React 18.3.1 (same files and SRI hashes the
  runtime would otherwise fetch from unpkg)
- `assets/fonts/`: self-hosted Plus Jakarta Sans, Inter and Merriweather 900
  (no request to Google Fonts)
- `assets/greenance-platform-shot.webp`: platform screenshot on the homepage

## Run locally

```bash
python3 -m http.server 8099 --directory .
# then open http://localhost:8099
```

## Importing a new design export

The design export is the source for visuals and texts; everything below
belongs to the site and must be re-applied on top of it:

- `<head>`: SEO title (45-60 chars), meta description (150-160 chars),
  canonical, JSON-LD, then `assets/fonts/fonts.css`, the two React vendor
  scripts, `lang.js`, `consent.js`, `analyse.js` (homepage and study page),
  `support.js` and Vercel Analytics
- remove from `<helmet>`: title/description/canonical (they live in
  `<head>`), Google Fonts links, Calendly widget script/CSS
- `__gnBrand` must not load Merriweather from Google (it is in fonts.css)
- `.dc.html` links rewritten to `.html`
- header logo: `assets/logo-nav.webp` (`logo-dark-strong.png` trimmed of its
  transparent margins, 3x size, lossless WebP) at `height:16px`, so the
  letters sit on the same vertical axis as the menu links and the demo button;
  footer logo `assets/logo-footer.webp`; `__gnBrand` uses `logo-dark-crop.webp`
  and `logo-white.webp`
- favicon: the "G" and green dot cut from `logo-dark-strong.png`, dot at
  mid-height of the G as in the logo, on a white square. Files at the site
  root: `favicon.ico` (16, 32, 48), `favicon-96x96.png`, `icon-192.png`,
  `apple-touch-icon.png` (180); four `<link>` tags after the viewport meta in
  the 13 pages. No sharper source exists (logo is 1064x230), so no 512 size
- performance: the head scripts are `defer` and `<style>x-dc{display:none!important}</style>`
  hides the raw template until the runtime renders it
- footer: privacy policy link, "Mentions légales", "Gérer les cookies"
- each page's initial language via `window.__gnLang(this.props.defaultLang)`;
  JS `pageTitle` (FR) identical to the `<head>` title
- homepage Calendly placeholder with the consent button
- articles: LinkedIn bylines, clickable sources (`sources` uses innerHTML),
  "Voir aussi" links
- FAQ: static Q&A cards in `#accordion` (crawlable without JS), FAQPage
  JSON-LD matching the visible answers
- empty `data-i18n` elements filled with the French text (crawlable content)
