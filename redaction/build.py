#!/usr/bin/env python3
"""Fabrique les pages d'articles à partir de redaction/contenus/*.json.

Le contenu (textes, tableau, schémas, FAQ, faits) vient du JSON ; la mise en page,
les balises SEO, les données structurées et le sitemap viennent d'ici.
Choix : aucune page du site ne mène aux articles, ni bouton ni liste. On y arrive par le lien
complet, par un moteur de recherche (sitemap.xml) ou par une IA (llms.txt).
Usage : python3 redaction/build.py
"""
import html, json, re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://greenance.fr"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
FIXES = {"methodologie.html": "Méthodologie", "solution.html": "La Solution", "faq.html": "FAQ", "glossaire.html": "Glossaire",
         "encore.html": "ENCORE", "tnfd-leap.html": "TNFD et LEAP", "reglementation-bce-2026.html": "Réglementation BCE 2026",
         "barometre-2026-risques-nature-analyse-credit.html": "Baromètre 2026"}
SANS = "font-family:'Plus Jakarta Sans',sans-serif;"
esc = lambda s: html.escape(s, quote=True)
plain = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s))


def typo(t):
    """Espaces insécables du français, uniquement dans le texte (jamais dans les balises)."""
    f = lambda x: re.sub(r"« ", "«\u00a0", re.sub(r" (?=[:;?!%»€])", "\u00a0", re.sub(r"(?<=\d) (?=\d{3}\b|m³|L\b)", "\u202f", x)))
    return "".join(x if x.startswith("<") else f(x) for x in re.split(r"(<[^>]+>)", t))


def jour(iso):
    a, m, j = map(int, iso.split("-"))
    return f"{'1er' if j == 1 else j} {MOIS[m - 1]} {a}"


def chrome():
    """En-tête, bandeau démo et pied de page repris de tnfd-leap.html : une seule source."""
    s = (ROOT / "tnfd-leap.html").read_text()
    cut = lambda a, b: s[s.index(a):s.index(b)]
    nav, fin = cut("<!-- NAV -->", "<!-- HERO -->"), cut("<!-- DEMO CTA -->", "</x-dc>")
    css = cut("<style>\n*{box-sizing", "</style>\n</helmet>")[8:]
    def clean(t):
        t = re.sub(r' data-(i18n|reveal)="[^"]*"', "", t)
        t = re.sub(r'(href|src)="(?!https?:|mailto:|#|/)([^"]+)"', r'\1="/\2"', t)
        return t.replace('href="/index.html"', 'href="/"')
    nav = clean(nav)
    nav = re.sub(r'<div style="[^"]*">\s*<span id="lang-fr".*?</div>', "", nav, flags=re.S)
    nav = re.sub(r'<div style="[^"]*">\s*<span data-setlang="fr".*?</div>', "", nav, flags=re.S)
    return css, nav, clean(fin)


CSS = """
.art{max-width:1080px;margin:0 auto;}
.duo2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px 44px;align-items:start;margin-top:44px;}
.duo2.haut{grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:24px;margin-top:0;align-items:stretch;}
.duo2>div>:first-child{margin-top:0;}
.duo2>div>:last-child{margin-bottom:0;}
@media(max-width:860px){.duo2,.duo2.haut{grid-template-columns:minmax(0,1fr);gap:28px;}}
.art h2{font-family:'Plus Jakarta Sans',sans-serif;font-weight:800;font-size:clamp(24px,3vw,30px);line-height:1.2;letter-spacing:-0.015em;margin:44px 0 16px;text-wrap:balance;}
.art p,.art li{font-size:16px;line-height:1.7;color:#4B5563;margin:0 0 14px;text-wrap:pretty;}
.art strong{color:#1A1A1A;font-weight:600;}
.art p a,.art li a,.art td a{color:#2F6B45;text-decoration:underline;text-underline-offset:3px;text-decoration-thickness:1px;}
.rep{background:#fff;border-radius:24px;box-shadow:0 20px 50px -34px rgba(30,60,40,0.3);padding:28px 30px;}
.rep p{font-size:19px;line-height:1.65;color:#1A1A1A;margin:0;}
.haut .rep{height:100%;display:flex;align-items:center;}
.fig{margin:0;background:#fff;border-radius:24px;box-shadow:0 20px 50px -34px rgba(30,60,40,0.3);padding:24px 26px 20px;}
.fig h3,.faq h3{font-family:'Plus Jakarta Sans',sans-serif;font-weight:700;font-size:18px;line-height:1.35;margin:0 0 14px;}
.fig .duo{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,200px),1fr));gap:26px;}
.fig svg{display:block;width:100%;height:auto;max-width:340px;margin:0 auto;}
.fig .large svg{max-width:none;}
.fig figcaption{font-size:13px;line-height:1.6;color:#6B7280;margin-top:16px;}
.fig figcaption a{color:#6B7280;}
.tab{overflow-x:auto;margin:0;}
.tab table{width:100%;border-collapse:collapse;font-size:15.5px;line-height:1.55;}
.tab th{font-family:'Plus Jakarta Sans',sans-serif;font-weight:700;text-align:left;padding:12px 14px;border-bottom:2px solid #5A9E6F;}
.tab td{padding:11px 14px;border-bottom:1px solid #DDE6DF;color:#4B5563;vertical-align:top;}
.tab td:first-child{color:#1A1A1A;font-weight:600;}
.ex{background:#E9F3EC;border-radius:24px;padding:26px 28px;margin:0;}
.ex h3{font-family:'Plus Jakarta Sans',sans-serif;font-weight:700;font-size:18px;margin:0 0 12px;color:#2F4A3A;}
.ex p:last-child{margin:0;}
.faq{border-top:1px solid #DDE6DF;}
.faq:last-child{border-bottom:1px solid #DDE6DF;}
.faq summary{display:flex;justify-content:space-between;gap:16px;align-items:center;cursor:pointer;padding:13px 0;list-style:none;}
.faq summary::-webkit-details-marker{display:none;}
.faq summary::after{content:'+';font-size:22px;line-height:1;color:#5A9E6F;}
.faq[open] summary::after{content:'–';}
.faq h3{margin:0;font-size:16px;}
.faq p{margin:0 0 16px;}
.src{margin:0;padding-left:18px;}
.art .src li{font-size:14px;line-height:1.55;margin:0 0 6px;}
"""


def bloc(b):
    t = b["type"]
    if t == "h2": return f'<h2>{b["texte"]}</h2>'
    if t == "p": return f'<p>{b["texte"]}</p>'
    if t == "liste": return "<ul>" + "".join(f"<li>{x}</li>" for x in b["items"]) + "</ul>"
    if t == "exemple": return f'<div class="ex"><h3>{b["titre"]}</h3>' + "".join(f"<p>{x}</p>" for x in b["textes"]) + "</div>"
    if t == "tableau":
        h = "".join(f'<th scope="col">{x}</th>' for x in b["entetes"])
        return f'<div class="tab"><table><thead><tr>{h}</tr></thead><tbody>' + "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in b["lignes"]) + "</tbody></table></div>"
    if t == "deux": return '<div class="duo2">' + "".join("<div>" + "".join(map(bloc, b[c])) + "</div>" for c in ("gauche", "droite")) + "</div>"
    if t == "schema":
        cl = "duo" if len(b["svg"]) > 1 else "large"
        return f'<figure class="fig"><h3>{b["titre"]}</h3><div class="{cl}">' + "".join(f"<div>{x}</div>" for x in b["svg"]) + f'</div><figcaption>{b["legende"]}</figcaption></figure>'
    raise ValueError(f"bloc inconnu : {t}")


def page(head, body, css, nav, fin):
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="icon" type="image/png" sizes="96x96" href="/favicon-96x96.png">
<link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
{head}
<link href="/assets/fonts/fonts.css" rel="stylesheet">
<script defer src="/lang.js"></script>
<script defer src="/consent.js"></script>
<script defer src="/posthog.js"></script>
<script>window.va=window.va||function(){{(window.vaq=window.vaq||[]).push(arguments);}};</script>
<script defer src="/_vercel/insights/script.js"></script>
<style>{css}{CSS}</style>
</head>
<body>
<div id="top" style="font-family:'Inter',system-ui,sans-serif;color:#1A1A1A;background:linear-gradient(180deg,#EEF5F0 0%,#F8F6F1 25%,#EDF5EF 55%,#F8F6F1 85%,#EEF5F0 100%);">
{nav}
{body}
{fin}
<script>
(function(){{var b=document.getElementById('burger'),p=document.getElementById('mobile-panel');if(b&&p)b.addEventListener('click',function(){{p.classList.toggle('open');}});}})();
</script>
</body>
</html>
"""


def hero(sur, titre, sous):
    return f"""<section style="padding:clamp(36px,4vw,56px) 24px clamp(24px,3vw,32px);"><div style="max-width:1080px;margin:0 auto;text-align:center;">
<div style="{SANS}font-size:14px;font-weight:700;letter-spacing:0.12em;text-transform:uppercase;color:#5A9E6F;margin-bottom:12px;">{sur}</div>
<h1 style="{SANS}font-weight:800;font-size:clamp(30px,3.5vw,42px);line-height:1.12;letter-spacing:-0.035em;margin:0 0 12px;text-wrap:balance;">{titre}</h1>
<p style="font-size:14px;color:#6B7280;margin:0;">{sous}</p></div></section>"""


def article(a, morceaux):
    url = f"{SITE}/articles/{a['slug']}.html"
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": a["h1"], "description": a["description"], "inLanguage": "fr",
           "author": {"@type": "Organization", "name": "Greenance", "url": SITE}, "datePublished": a["date"], "dateModified": a.get("maj", a["date"]),
           "publisher": {"@type": "Organization", "name": "Greenance", "logo": {"@type": "ImageObject", "url": f"{SITE}/assets/logo-dark.png"}},
           "mainEntityOfPage": url, "citation": [s["url"] for s in a["sources"]]},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": plain(q["r"])}} for q in a["faq"]]},
          {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate([("Accueil", SITE + "/"), (a["h1"], url)], 1)]}]
    head = f'<title>{esc(a["title"])}</title>\n<meta name="description" content="{esc(a["description"])}">\n<link rel="canonical" href="{url}">\n<meta property="og:type" content="article">\n<meta property="og:title" content="{esc(a["h1"])}">\n<meta property="og:description" content="{esc(a["description"])}">\n<meta property="og:url" content="{url}">\n<meta property="og:locale" content="fr_FR">\n'
    head += "\n".join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace("</", "<\\/") + "</script>" for x in ld)
    voir = "".join(f'<a class="seealsolink" href="{u}" style="font-size:14px;font-weight:700;color:#5A9E6F;text-decoration:none;margin-right:18px;">{FIXES[u[1:]]} →</a>' for u in a["voir_aussi"])
    sous = f'Greenance · {jour(a["date"])} · article rédigé avec une IA à partir des sources citées'
    corps = f"""{hero(a["rubrique"], a["h1"], sous)}
<main style="padding:0 24px clamp(40px,4vw,56px);"><article class="art">
<div class="duo2 haut"><div><div class="rep"><p>{a["reponse"]}</p></div></div><div>{bloc(a["schema"])}</div></div>
{"".join(bloc(b) for b in a["blocs"])}
<div class="duo2"><div><h2>Questions fréquentes</h2>
{"".join(f'<details class="faq"><summary><h3>{q["q"]}</h3></summary><p>{q["r"]}</p></details>' for q in a["faq"])}</div>
<div><h2>Sources</h2><ul class="src">{"".join(f'<li><a href="{esc(s["url"])}" target="_blank" rel="noopener">{s["nom"]}</a></li>' for s in a["sources"])}</ul>
<div style="margin-top:26px;"><div style="font-size:12.5px;font-weight:600;text-transform:uppercase;letter-spacing:0.08em;color:#5A9E6F;margin-bottom:10px;">Voir aussi</div>{voir}</div></div></div>
</article></main>"""
    return page(head, typo(corps), *morceaux)


def sitemap(tous):
    p = ROOT / "sitemap.xml"; s = re.sub(r"  <url>\s*<loc>[^<]*/articles/[^<]*</loc>.*?</url>\n", "", p.read_text(), flags=re.S)
    if not tous: return
    ligne = lambda u, d: f"  <url>\n    <loc>{SITE}/articles/{u}</loc>\n    <lastmod>{d}</lastmod>\n  </url>\n"
    p.write_text(s.replace("</urlset>", "".join(ligne(a["slug"] + ".html", a.get("maj", a["date"])) for a in tous) + "</urlset>"))


def llms(tous):
    p = ROOT / "llms.txt"; s = p.read_text(); m = "## Articles (French)\n"
    s = re.sub(re.escape(m) + r".*?\n(?=## )", "", s, flags=re.S)
    p.write_text(s.replace("## Contact", m + "".join(f'- [{a["h1"]}]({SITE}/articles/{a["slug"]}.html): {a["description"]}\n' for a in tous) + "\n## Contact"))


def main():
    tous = sorted((json.loads(f.read_text()) for f in (ROOT / "redaction/contenus").glob("*.json")), key=lambda a: (a["date"], a["slug"]), reverse=True)
    out = ROOT / "articles"; out.mkdir(exist_ok=True); m = chrome()
    for a in tous: (out / f"{a['slug']}.html").write_text(article(a, m))
    sitemap(tous); llms(tous)
    print(f"{len(tous)} article(s) fabriqué(s)")


if __name__ == "__main__": main()
