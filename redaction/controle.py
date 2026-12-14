#!/usr/bin/env python3
"""Contrôle un article avant publication. Sort en erreur (code 1) au premier refus.

Usage : python3 redaction/controle.py <slug>            (sources relues en ligne)
Règle centrale : tout chiffre écrit dans l'article doit se trouver dans une citation,
et toute citation doit se trouver mot pour mot dans la source indiquée.
"""
import html, json, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (controle des sources)"
INTERDITS = [  # ce que Greenance ne dit jamais d'elle-même (voir llms.txt)
    (r"notation de crédit|note de crédit|score de crédit", "Greenance ne donne pas de note de crédit"),
    (r"garanti(t|e|r)\b|\bà 100 ?%|le seul (outil|acteur)|leader|numéro 1", "promesse commerciale non prouvée"),
    (r"nos clients|client[s]? de Greenance|partenaires? de Greenance", "client ou partenaire cité"),
    (r"certifié|agréé par|validé par la BCE|conforme à 100", "validation officielle inventée"),
    (r"conseil en investissement|il faut (prêter|refuser le prêt)", "conseil financier"),
]
UNITE = r"(?:%|€|euros?|m³|m3|km|litres?|L\b|milliards?|millions?|Md|jours?|mois|ans?\b|fois|°C|degrés?)"
CHIFFRE = re.compile(rf"(?<![\w/°])(\d[\d\s  ]*(?:[.,]\d+)?)\s*({UNITE})", re.I)

# Seules ces balises sont permises, écrites exactement ainsi. Tout autre « < » est refusé, dans tous les champs.
TEXTE = re.compile(r'</?(?:strong|em)>|</a>|<a href="(?:https://|/)[^"<>\s]*"(?: target="_blank" rel="noopener")?>')
DESSIN = re.compile(r"""</?(?:svg|g|path|rect|circle|ellipse|line|polyline|polygon|text|tspan|title)(?:\s+(?!on|href|xlink|style)[a-zA-Z][\w:-]*="[^"<>]*")*\s*/?>""")


def chaines(x, cle=""):
    """Toutes les chaînes du fichier, avec le nom du champ qui les contient."""
    if isinstance(x, str): yield cle, x
    elif isinstance(x, dict):
        for k, v in x.items(): yield k, k; yield from chaines(v, k)
    elif isinstance(x, list):
        for v in x: yield from chaines(v, cle)


def norm(s):
    s = html.unescape(s).replace("’", "'").replace("ʼ", "'").replace("­", "").replace("m³", "m3")
    s = s.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("–", "-").replace("−", "-")
    s = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", s)
    s = re.sub(r"\s+", " ", s).lower()
    return re.sub(r"(?<=\d) (?=%)", "", s)


nu = lambda s: html.unescape(re.sub(r"<[^>]+>", " ", s))
cle = lambda n: re.sub(r"\s", "", n).replace(",", ".")


def lire(url, cache={}):
    """Texte de la source, page par page. Un PDF est lu de trois façons (colonnes, tableaux)."""
    if url not in cache:
        r = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "90", "--retry", "2", "-A", UA, "-w", "\n%{content_type}", "--", url], capture_output=True, check=True).stdout
        brut, genre = r.rsplit(b"\n", 1); genre = genre.decode()
        if "pdf" in genre or brut[:4] == b"%PDF":
            with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
                f.write(brut); f.flush()
                modes = [subprocess.run(["pdftotext", *o, f.name, "-"], capture_output=True, text=True, check=True).stdout.split("\f") for o in ([], ["-raw"], ["-layout"])]
            cache[url] = [[norm(p) for p in m] for m in modes]
        else:
            t = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", brut.decode("utf-8", "replace"))
            cache[url] = [[norm(nu(t))]]
    return cache[url]


def blocs(a):
    """Tous les blocs, y compris le schéma d'ouverture et ceux placés côte à côte."""
    for b in [a["schema"], *a["blocs"]]:
        if b["type"] == "deux": yield from [*b["gauche"], *b["droite"]]
        else: yield b


def textes(a):
    yield from (a["title"], a["h1"], a["description"], a["reponse"])
    for b in blocs(a):
        for k in ("texte", "titre", "legende"):
            if k in b: yield b[k]
        for k in ("items", "textes", "entetes", "svg"): yield from b.get(k, [])
        for l in b.get("lignes", []): yield from l
    for q in a["faq"]: yield q["q"]; yield q["r"]


def controler(a, autres, en_ligne=True):
    e, tout = [], " \n ".join(nu(t) for t in textes(a))
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", a["slug"]): e.append("adresse de page invalide")
    if not re.fullmatch(r"lot-\d+/\d+", a.get("sujet", "")): e.append("numéro de sujet absent (exemple : lot-1/12)")
    if not 45 <= len(a["title"]) <= 60: e.append(f"titre de {len(a['title'])} caractères (45 à 60)")
    if not 150 <= len(a["description"]) <= 160: e.append(f"description de {len(a['description'])} caractères (150 à 160)")
    if not 25 <= len(nu(a["reponse"]).split()) <= 70: e.append("réponse directe trop courte ou trop longue (25 à 70 mots)")
    if len(a["faq"]) < 3: e.append("moins de 3 questions fréquentes")
    schemas = [b for b in blocs(a) if b["type"] == "schema"]
    if a["schema"]["type"] != "schema": e.append("aucun schéma en ouverture")
    mots = len(" ".join(nu(t) for b in blocs(a) if b["type"] != "schema" for t in [b.get("texte", ""), *b.get("items", []), *b.get("textes", []), *(c for l in b.get("lignes", []) for c in l)]).split())
    if mots > 420: e.append(f"article trop long : {mots} mots (420 au plus, hors schémas et questions)")
    for b in schemas:
        if "http" not in b["legende"]: e.append(f"schéma « {b['titre']} » sans source")
        for s in b["svg"]:
            if 'role="img"' not in s or not re.search(r'aria-label="[^"]{20,}"', s): e.append(f"schéma « {b['titre']} » sans description")
            if re.search(r"<script|on\w+=|<foreignObject|href=", s, re.I): e.append("schéma avec du code actif")
    if not any(b["type"] == "exemple" for b in blocs(a)): e.append("aucun exemple parlant")
    if len({s["url"].split("/")[2] for s in a["sources"] if s["url"].count("/") > 1}) < 2: e.append("moins de 2 sources différentes")
    for x in autres:
        if x["slug"] == a["slug"] or norm(x["expression"]) == norm(a["expression"]) or x.get("sujet") == a.get("sujet"): e.append(f"sujet déjà traité : {x['slug']}")
    for motif, raison in INTERDITS:
        m = re.search(motif, tout, re.I)
        if m: e.append(f"formule interdite « {m.group(0)} » : {raison}")
    corps = " ".join(t for t in textes(a))
    if re.search(r"<(script|iframe|img|style)\b|javascript:|\son\w+=", corps, re.I): e.append("balise non autorisée dans le texte")
    for champ, t in chaines(a):
        if "<" in (DESSIN if champ == "svg" else TEXTE).sub("", t): e.append(f"balise non autorisée dans « {champ} »")
    for s in a["sources"]:
        if not re.fullmatch(r"https://[^\s\"'<>]+", s["url"]): e.append(f"adresse de source invalide : {s['url'][:80]}")
    declares = {s["url"] for s in a["sources"]}
    for u in set(html.unescape(u) for u in re.findall(r'href="([^"]+)"', corps)) | set(a["voir_aussi"]):
        if u.startswith("http"):
            if u not in declares: e.append(f"lien absent de la liste des sources : {u}")
        elif u.startswith("/articles/"): e.append(f"lien vers un article : {u} (on y arrive seulement par le lien complet)")
        elif not (ROOT / u.lstrip("/")).is_file(): e.append(f"lien interne cassé : {u}")
    # chaque chiffre doit venir d'une citation ou d'un calcul déclaré
    prouves = {(cle(n), u.lower().rstrip("s")[:3]) for f in a["faits"] for n, u in CHIFFRE.findall(f["citation"].replace("m3", "m³"))}
    valeurs = {n for n, _ in prouves}
    for c in a.get("calculs", []):
        if not re.fullmatch(r"[\d\s.+*/()-]+", c["formule"]): e.append(f"calcul illisible : {c['formule']}"); continue
        termes = {t for t in re.findall(r"\d+(?:\.\d+)?", c["formule"])} - {"100"}
        if termes - valeurs: e.append(f"calcul sur un chiffre non prouvé : {c['formule']}")
        if abs(eval(c["formule"], {"__builtins__": {}}) - c["valeur"]) > 0.05: e.append(f"calcul faux : {c['formule']} ≠ {c['valeur']}")
        valeurs.add(cle(str(c["valeur"])))
    for n, u in CHIFFRE.findall(tout):
        if cle(n) not in valeurs | {"100"}: e.append(f"chiffre sans preuve : {n.strip()} {u}")
    if en_ligne:
        for f in a["faits"]:
            if f["url"] not in declares: e.append(f"citation d'une source non listée : {f['url']}"); continue
            try: lectures = lire(f["url"])
            except Exception as x: e.append(f"source illisible ({type(x).__name__}) : {f['url']}"); continue
            ou = [m[f["page"] - 1] if f.get("page") else " ".join(m) for m in lectures]
            if not any(norm(f["citation"]) in p for p in ou): e.append(f"citation introuvable dans la source : « {f['citation'][:90]} »")
        for s in a["sources"]:
            if not any(f["url"] == s["url"] for f in a["faits"]): e.append(f"source listée mais jamais citée : {s['url']}")
    return sorted(set(e))


def main():
    tous = [json.loads(f.read_text()) for f in sorted((ROOT / "redaction/contenus").glob("*.json"))]
    a = next(x for x in tous if x["slug"] == sys.argv[1])
    err = controler(a, [x for x in tous if x is not a])
    page = (ROOT / "articles" / f"{a['slug']}.html").read_text()
    for j in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S): json.loads(j)
    print("\n".join(f"REFUS  {x}" for x in err) or f"OK  {a['slug']} : publiable, {len(a['faits'])} citations retrouvées")
    sys.exit(bool(err))


if __name__ == "__main__": main()
