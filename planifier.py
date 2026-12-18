"""Programme un reel d'un des 10 comptes dans le cloud (GitHub Actions publie à l'heure dite, PC éteint).

RIEN N'EST PROGRAMMÉ SANS L'ACCORD EXPLICITE DE L'UTILISATEUR (règle des 10 comptes).

Usage (compte = argent-malin, ia-decodee, psycho-facts, histoire-folle) :
  python -I planifier.py <compte> "AAAA-MM-JJ HH:MM" <reel.mp4> <legende.txt> <couverture.jpg> [--nom "pilote"] [--test]
  python -I planifier.py <compte> "AAAA-MM-JJ HH:MM" <dossier images 01.jpg…> <legende.txt> --carrousel [--nom "..."]   (18/12/2026)
  python -I planifier.py etat            -> affiche le planning (statuts, résultats)
  python -I planifier.py lancer          -> déclenche tout de suite une passe de publication
  python -I planifier.py annuler <tag> [<tag> ...] -> retire un créneau EN ATTENTE et supprime sa Release

Ce que fait la programmation :
  1. envoie reel.mp4 + couverture.jpg dans une Release privée « <compte>-AAAAMMJJ-HHMM » du dépôt
     pedro061/dix-comptes-publication ;
  2. ajoute le créneau (heure de Paris, légende) à planning.json et pousse sur GitHub.
Déclenchement : cron-job.org (tâche 9082126 « Dix comptes publication ») lance publier.yml toutes
les 5 min de 17:00 à 22:55, heure de Paris (élargi le 17/12/2026) : un créneau dans cette plage part dans les 5 min.
En secours, l'horloge GitHub passe à 12:17, 17:17, 18:17, 19:17 et 20:17 (heure d'hiver).
Au créneau, GitHub publie les 4 (reel + story Instagram, reel + story Facebook) puis supprime la Release.
--test : vérifie la chaîne sans rien publier (heure conseillée : maintenant).
"""
import datetime, json, os, subprocess, sys

OUTILS = os.path.dirname(os.path.abspath(__file__))
DEPOT = OUTILS  # ce fichier est dans le dépôt lui-même
REPO = "pedro061/dix-comptes-publication"
COMPTES = ("argent-malin", "ia-decodee", "psycho-facts", "histoire-folle", "cosmos-explique", "mental-de-fer", "vie-de-milliardaire", "dossiers-inexpliques", "ton-corps-explique", "empires")
# heure locale du PC = heure de Paris (été/hiver gérés par Windows)
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def run(*args, cwd=None, check=True):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        raise SystemExit(f"ÉCHEC {' '.join(args[:3])} : {(r.stderr or r.stdout).strip()}")
    return r.stdout


def git(*args, check=True):
    return run("git", *args, cwd=DEPOT, check=check)


def synchro():
    if not os.path.isdir(os.path.join(DEPOT, ".git")):
        run("gh", "repo", "clone", REPO, DEPOT)
    git("pull", "--rebase", "--quiet", check=False)


def charger():
    p = os.path.join(DEPOT, "planning.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []


def pousser(plan, message):
    json.dump(plan, open(os.path.join(DEPOT, "planning.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    git("add", "-A")
    if git("status", "--porcelain").strip():
        git("commit", "-m", message, "--quiet")
    for _ in range(3):
        if subprocess.run(["git", "push", "--quiet"], cwd=DEPOT).returncode == 0:
            return
        git("pull", "--rebase", "--quiet", check=False)
    raise SystemExit("ÉCHEC git push")


def programmer(compte, quand, video, legende, couverture, nom="", test=False):
    if compte not in COMPTES:
        raise SystemExit(f"Compte inconnu : {compte} (attendu : {', '.join(COMPTES)})")
    dt = datetime.datetime.strptime(quand, "%Y-%m-%d %H:%M").astimezone()
    if not test and dt <= datetime.datetime.now().astimezone() + datetime.timedelta(minutes=10):
        raise SystemExit("Créneau passé ou trop proche (moins de 10 min)")
    for f in (video, legende, couverture):
        if not os.path.isfile(f):
            raise SystemExit(f"Fichier introuvable : {f}")
    tag = ("test-" if test else "") + compte + "-" + dt.strftime("%Y%m%d-%H%M")
    synchro()
    plan = [it for it in charger() if it["tag"] != tag]
    run("gh", "release", "delete", tag, "--repo", REPO, "--yes", "--cleanup-tag", check=False)
    run("gh", "release", "create", tag, os.path.abspath(video) + "#reel.mp4",
        os.path.abspath(couverture) + "#couverture.jpg",
        "--repo", REPO, "--title", f"{tag} {nom}".strip(), "--notes", nom or tag)
    # vérifie les noms réellement stockés
    assets = json.loads(run("gh", "release", "view", tag, "--repo", REPO, "--json", "assets"))["assets"]
    noms = [a["name"] for a in assets]
    vid = next(n for n in noms if n.lower().endswith(".mp4"))
    cov = next((n for n in noms if n.lower().endswith((".jpg", ".jpeg", ".png"))), None)
    plan.append({"tag": tag, "compte": compte, "heure": dt.isoformat(), "nom": nom,
                 "legende": open(legende, encoding="utf-8-sig").read(),
                 "video": vid, "couverture": cov, "test": test,
                 "statut": "EN ATTENTE", "resultat": {}})
    plan.sort(key=lambda it: it["heure"])
    pousser(plan, f"Programme {tag} {nom}".strip())
    print(f"PROGRAMMÉ (cloud) : {tag} {nom} -> {dt:%d/%m/%Y %H:%M} (Paris)")
    return tag


def programmer_carrousel(compte, quand, dossier, legende, nom="", test=False):
    """18/12/2026 : carrousel (images 01.jpg, 02.jpg… du dossier, 2 à 10) : carrousel Instagram + post multi-photos Facebook."""
    if compte not in COMPTES:
        raise SystemExit(f"Compte inconnu : {compte} (attendu : {', '.join(COMPTES)})")
    dt = datetime.datetime.strptime(quand, "%Y-%m-%d %H:%M").astimezone()
    if not test and dt <= datetime.datetime.now().astimezone() + datetime.timedelta(minutes=10):
        raise SystemExit("Créneau passé ou trop proche (moins de 10 min)")
    images = sorted(f for f in os.listdir(dossier) if f.lower().endswith((".jpg", ".jpeg")) and f[:2].isdigit())
    if not 2 <= len(images) <= 10 or not os.path.isfile(legende):
        raise SystemExit(f"Carrousel : 2 à 10 images 01.jpg… et une légende (trouvé {len(images)} images)")
    tag = ("test-" if test else "") + "carrousel-" + compte + "-" + dt.strftime("%Y%m%d-%H%M")
    synchro()
    plan = [it for it in charger() if it["tag"] != tag]
    run("gh", "release", "delete", tag, "--repo", REPO, "--yes", "--cleanup-tag", check=False)
    run("gh", "release", "create", tag, *[os.path.abspath(os.path.join(dossier, f)) + "#" + f for f in images],
        "--repo", REPO, "--title", f"{tag} {nom}".strip(), "--notes", nom or tag)
    noms = [x["name"] for x in json.loads(run("gh", "release", "view", tag, "--repo", REPO, "--json", "assets"))["assets"]]
    if sorted(noms) != images:
        raise SystemExit(f"Images stockées différentes : {noms}")
    plan.append({"tag": tag, "compte": compte, "type": "carrousel", "heure": dt.isoformat(), "nom": nom,
                 "legende": open(legende, encoding="utf-8-sig").read(), "images": images, "test": test,
                 "statut": "EN ATTENTE", "resultat": {}})
    plan.sort(key=lambda it: it["heure"])
    pousser(plan, f"Programme {tag} {nom}".strip())
    print(f"PROGRAMMÉ (cloud) : {tag} {nom} -> {dt:%d/%m/%Y %H:%M} (Paris)")
    return tag


def annuler(*tags):
    synchro()
    plan = charger()
    for tag in tags:
        it = next((x for x in plan if x["tag"] == tag), None)
        if not it:
            print(f"introuvable : {tag}")
            continue
        if it["statut"] != "EN ATTENTE":
            print(f"pas annulé (statut {it['statut']}) : {tag}")
            continue
        plan.remove(it)
        run("gh", "release", "delete", tag, "--repo", REPO, "--yes", "--cleanup-tag", check=False)
        print(f"ANNULÉ : {tag} {it.get('nom', '')}")
    pousser(plan, "Annule " + " ".join(tags))


def etat():
    synchro()
    for it in charger():
        r = it.get("resultat") or {}
        res = " | ".join(f"{k}:{'ERREUR' if isinstance(v, dict) and 'ERREUR' in v else 'OK'}"
                         for k, v in r.items() if isinstance(v, dict)) if r else ""
        print(f"{it['heure'][:16]}  {it['statut']:<11} {it['tag']:<36} {it.get('nom', '')}  {res}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__)
    elif a[0] == "etat":
        etat()
    elif a[0] == "annuler":
        annuler(*a[1:])
    elif a[0] == "lancer":
        print(run("gh", "workflow", "run", "publier.yml", "--repo", REPO) or "Passe de publication lancée")
    else:
        nom = a[a.index("--nom") + 1] if "--nom" in a else ""
        if "--carrousel" in a:   # planifier.py <compte> "AAAA-MM-JJ HH:MM" <dossier des images> <legende.txt> --carrousel [--nom ...]
            programmer_carrousel(a[0], a[1], a[2], a[3], nom=nom, test="--test" in a)
        else:
            programmer(a[0], a[1], a[2], a[3], a[4], nom=nom, test="--test" in a)
