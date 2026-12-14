"""Le contrôleur doit accepter le bon article et refuser chaque défaut injecté."""
import copy, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from controle import ROOT, controler

BON = json.loads((ROOT / "redaction/contenus/prelevement-ou-consommation-eau.json").read_text())

def cas(nom, attendu, fait, autres=()):
    a = copy.deepcopy(BON); fait(a); e = controler(a, list(autres))
    ok = not e if attendu is None else any(attendu in x for x in e)
    print("ok  " if ok else "RATÉ", nom, "" if ok else e); return ok

def p(texte): return lambda a: a["blocs"].append({"type": "p", "texte": texte})
def cite(a): a["faits"][2]["citation"] = "en 2020, l'agriculture a consommé 71 % de l'eau"

R = [
    cas("article correct accepté", None, lambda a: None),
    cas("chiffre inventé", "chiffre sans preuve", p("Les usines en perdent 38 %.")),
    cas("citation fausse", "citation introuvable", cite),
    cas("calcul faux", "calcul faux", lambda a: a["calculs"][0].update(valeur=95)),
    cas("promesse sur Greenance", "formule interdite", p("Greenance est leader du risque nature.")),
    cas("note de crédit", "formule interdite", p("Greenance calcule une note de crédit.")),
    cas("lien hors sources", "lien absent", p('Voir <a href="https://example.com/x">ici</a>.')),
    cas("lien interne cassé", "lien interne cassé", lambda a: a["voir_aussi"].append("/nexiste-pas.html")),
    cas("lien vers un autre article", "lien vers un article", lambda a: a["voir_aussi"].append("/articles/autre.html")),
    cas("sujet en double", "sujet déjà traité", lambda a: None, [{"slug": "autre", "sujet": "lot-1/2", "expression": "Prélèvement d’eau"}]),
    cas("schéma retiré", "aucun schéma", lambda a: a.update(schema={"type": "p", "texte": "x"})),
    cas("code dans un schéma", "code actif", lambda a: a["schema"]["svg"].__setitem__(0, a["schema"]["svg"][0].replace("</svg>", "<script>1</script></svg>"))),
    cas("code dans le nom d'une source", "balise non autorisée", lambda a: a["sources"][0].update(nom="<script>1</script>")),
    cas("code dans la rubrique", "balise non autorisée", lambda a: a.update(rubrique="<script>1</script>")),
    cas("redirection cachée", "balise non autorisée", p('<meta http-equiv="refresh" content="0;url=https://example.com">')),
    cas("lien sans guillemets", "balise non autorisée", p("<a href=https://example.com>ici</a>")),
    cas("formulaire", "balise non autorisée", p('<form action="https://example.com"><input></form>')),
    cas("action dans un schéma", "balise non autorisée", lambda a: a["schema"]["svg"].__setitem__(0, a["schema"]["svg"][0].replace("<svg ", '<svg onload="x" ', 1))),
    cas("source non https", "adresse de source invalide", lambda a: a["sources"][0].update(url="javascript:1")),
    cas("article trop long", "trop long", p("mot " * 400)),
    cas("chiffre inventé côte à côte", "chiffre sans preuve", lambda a: next(b for b in a["blocs"] if b["type"] == "deux")["gauche"].append({"type": "p", "texte": "Soit 38 %."})),
    cas("source disparue", "source illisible", lambda a: (a["sources"].append({"nom": "x", "url": "https://greenance.fr/nexiste-pas-404"}), a["faits"].append({"url": "https://greenance.fr/nexiste-pas-404", "citation": "x"}))),
]
sys.exit(not all(R))
