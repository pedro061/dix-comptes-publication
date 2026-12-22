"""Outils API Meta des 10 comptes (Argent Malin, IA Décodée, Psycho Facts, Histoire Folle, ...).

Jetons : un jeton de Page par compte (ils n'expirent pas ; ils tombent si le mot de passe Facebook
d'Éclosia Coaching change). Lus dans le secret GitHub META_PAGES (JSON) ou, sur le PC, dans
..\\meta-api-10.json. Ne jamais afficher un jeton.

Usage (compte = argent-malin, ia-decodee, psycho-facts, histoire-folle) :
  python -I meta_api.py <compte> infos
  python -I meta_api.py <compte> tout <video.mp4> <legende.txt> [couverture.jpg]   PUBLIE MAINTENANT
  python -I meta_api.py <compte> test <video.mp4> [couverture.jpg]                 vérifie SANS PUBLIER
"""
import datetime, json, os, sys, time, urllib.parse, urllib.request, uuid

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

V = "v21.0"
BASE = f"https://graph.facebook.com/{V}"
ICI = os.path.dirname(os.path.abspath(__file__))
FICHIER = os.path.join(os.path.dirname(ICI), "meta-api-10.json")
LOG = os.path.join(ICI, "meta-api.log")

# nom court du compte -> id de la Page Facebook
COMPTES = {
    "argent-malin": "1434091179796435",
    "ia-decodee": "1547900525065289",
    "psycho-facts": "1482088594992110",
    "histoire-folle": "1501184726410414",
    "cosmos-explique": "1515363204990024",
    "mental-de-fer": "1550396354814058",
    "vie-de-milliardaire": "1519520977913695",
    "dossiers-inexpliques": "1552786007913825",
    "ton-corps-explique": "1543316498860954",
    "empires": "1585196688000481",
}


def _pages():
    if os.environ.get("META_PAGES"):
        return json.loads(os.environ["META_PAGES"])
    return json.load(open(FICHIER, encoding="utf-8-sig"))


PAGES = _pages()  # {page_id: {"name", "token", "ig_id", "ig"}}
TOKEN = IG = PAGE = None
# 22/12/2026 : adresse publique de la vidéo (Release GitHub), donnée par publier_du.py. Instagram va la chercher lui-même :
# l'envoi direct (rupload) échouait souvent (« ProcessingFailedError ») sur les 10 comptes, le lien passe avec les mêmes fichiers.
VIDEO_URL = None
NOM = ""


def choisir(compte):
    """Sélectionne le compte (nom court ou id de Page) pour tous les appels qui suivent."""
    global TOKEN, IG, PAGE, NOM
    pid = COMPTES.get(compte, compte)
    if pid not in PAGES:
        raise SystemExit(f"Compte inconnu ou sans jeton : {compte}")
    p = PAGES[pid]
    TOKEN, IG, PAGE, NOM = p["token"], p["ig_id"], pid, p.get("ig", "")
    return p


def log(msg):
    line = f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def _clean(s):
    s = str(s)
    for p in PAGES.values():
        s = s.replace(p["token"], "***")
    return s


def _open(req, timeout=300):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raise SystemExit("ERREUR API: " + _clean(e.read().decode()))


def call(method, url, data=None, token=None):
    data = dict(data or {}, access_token=token or TOKEN)
    if method == "GET":
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(data)
        body = None
    else:
        body = urllib.parse.urlencode(data).encode()
    return _open(urllib.request.Request(url, data=body, method=method))


def multipart(url, fields, file_field, path, token):
    b = uuid.uuid4().hex
    parts = []
    for k, v in dict(fields, access_token=token).items():
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    ctype = "image/png" if path.lower().endswith(".png") else "image/jpeg"
    parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{file_field}"; '
                 f'filename="{os.path.basename(path)}"\r\nContent-Type: {ctype}\r\n\r\n'.encode())
    parts.append(open(path, "rb").read() + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    req = urllib.request.Request(url, data=b"".join(parts), method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    return _open(req)


def page_token():
    """Le jeton stocké est déjà celui de la Page : il sert aussi pour Instagram."""
    return TOKEN


def rupload(url, path, token, essais=3):
    raw = open(path, "rb").read()
    req = urllib.request.Request(url, data=raw, method="POST", headers={
        "Authorization": "OAuth " + token, "offset": "0", "file_size": str(len(raw)),
        "Content-Type": "application/octet-stream"})
    etape = url.split("rupload.facebook.com/")[-1].split("/")[0]
    erreurs = []
    for essai in range(essais):
        try:
            return _open(req, timeout=900)
        except SystemExit as e:
            erreurs.append(str(e))
            if essai == essais - 1:
                # la première erreur est la vraie cause ; les suivantes disent souvent « déjà reçu »
                raise SystemExit(f"[{etape}, {len(raw)} octets] " + " || ".join(erreurs))
            time.sleep(10)


# ---------- lecture / commentaires ----------

def followers():
    return call("GET", f"{BASE}/{IG}", {"fields": "username,followers_count,media_count"})["followers_count"]


def comments(media_id):
    return call("GET", f"{BASE}/{media_id}/comments",
                {"fields": "id,text,username,timestamp,replies{text,username}"}).get("data", [])


def reply(comment_id, text):
    return call("POST", f"{BASE}/{comment_id}/replies", {"message": text})


def comment(media_id, text):
    return call("POST", f"{BASE}/{media_id}/comments", {"message": text})


# ---------- couverture ----------

def cover_url(cover):
    """Importe la couverture en photo NON publiée sur la Page et renvoie son URL publique."""
    r = multipart(f"{BASE}/{PAGE}/photos", {"published": "false", "temporary": "true"}, "source",
                  cover, page_token())
    imgs = call("GET", f"{BASE}/{r['id']}", {"fields": "images"}, page_token()).get("images", [])
    if not imgs:
        raise SystemExit("Couverture : URL introuvable")
    return max(imgs, key=lambda i: i.get("width", 0))["source"]


# ---------- Instagram ----------

def _ig_wait(container, tries=120):
    # 22/12/2026 : une lecture toutes les 15 s au lieu de 5 (même durée totale) : trois fois moins d'appels, l'application Meta
    # partagée par les 10 comptes ayant atteint sa limite (« Application request limit reached »).
    for _ in range(max(1, tries // 3)):
        s = call("GET", f"{BASE}/{container}", {"fields": "status_code,status"})
        if s.get("status_code") == "FINISHED":
            return
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise SystemExit("Traitement Instagram échoué: " + json.dumps(s))
        time.sleep(15)
    raise SystemExit("Délai dépassé pendant le traitement Instagram")


def ig_container(media_type, path, caption=None, cover=None, essais=3):
    """Un conteneur Instagram ne reçoit qu'un envoi : en cas d'échec, on en recrée un neuf."""
    data = {"media_type": media_type}
    if caption:
        data["caption"] = caption
    if media_type == "REELS":
        data["share_to_feed"] = "true"
        if cover:
            data["cover_url"] = cover_url(cover)
    erreurs = []
    for essai in range(essais):
        try:
            if VIDEO_URL and essai < essais - 1:   # par lien d'abord ; envoi direct en secours au dernier essai
                cid = call("POST", f"{BASE}/{IG}/media", dict(data, video_url=VIDEO_URL))["id"]
                _ig_wait(cid)
                return cid
            cid = call("POST", f"{BASE}/{IG}/media", dict(data, upload_type="resumable"))["id"]
            # 17/12/2026 : envoyer tout de suite après la création du conteneur donnait souvent
            # « ProcessingFailedError / Request processing failed » (1 sur 3 OK) ; avec 20 s d'attente : 4 sur 4 OK.
            time.sleep(20)
            rupload(f"https://rupload.facebook.com/ig-api-upload/{V}/{cid}", path, TOKEN, essais=1)
            _ig_wait(cid)
            return cid
        except SystemExit as e:
            erreurs.append(str(e))
            log(f"essai {essai + 1} {media_type} {NOM} : {e}")
            time.sleep(15)
    raise SystemExit(" || ".join(erreurs))


def ig_publish(cid):
    return call("POST", f"{BASE}/{IG}/media_publish", {"creation_id": cid})


def reel(path, caption, cover=None):
    return ig_publish(ig_container("REELS", path, caption, cover))


def story(path):
    return ig_publish(ig_container("STORIES", path))


# ---------- Facebook (Page) ----------

def _fb_start(kind):
    r = call("POST", f"{BASE}/{PAGE}/{kind}", {"upload_phase": "start"}, page_token())
    return r["video_id"], r.get("upload_url") or f"https://rupload.facebook.com/video-upload/{V}/{r['video_id']}"


def _fb_wait_upload(vid, tries=120):
    for _ in range(tries):
        s = call("GET", f"{BASE}/{vid}", {"fields": "status"}, page_token()).get("status", {})
        up = (s.get("uploading_phase") or {}).get("status")
        if up == "complete" or s.get("video_status") in ("ready", "upload_complete", "processing"):
            return s
        if s.get("video_status") == "error" or up == "error":
            raise SystemExit("Upload Facebook échoué: " + json.dumps(s))
        time.sleep(3)
    raise SystemExit("Délai dépassé pendant l'upload Facebook")


def fb_reel(path, caption, cover=None, state="PUBLISHED"):
    vid, url = _fb_start("video_reels")
    rupload(url, path, page_token())
    _fb_wait_upload(vid)
    if cover:
        multipart(f"{BASE}/{vid}/thumbnails", {"is_preferred": "true"}, "source", cover, page_token())
    r = call("POST", f"{BASE}/{PAGE}/video_reels",
             {"upload_phase": "finish", "video_id": vid, "video_state": state, "description": caption},
             page_token())
    r["video_id"] = vid
    return r


def fb_story(path):
    vid, url = _fb_start("video_stories")
    rupload(url, path, page_token())
    _fb_wait_upload(vid)
    return call("POST", f"{BASE}/{PAGE}/video_stories",
                {"upload_phase": "finish", "video_id": vid}, page_token())


# ---------- déjà en ligne ? (avant une reprise, pour ne jamais publier en double) ----------

def _date(s):
    if s is None:
        return None
    s = str(s)
    if s.isdigit():
        return datetime.datetime.fromtimestamp(int(s), datetime.timezone.utc)
    for f in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%f%z"):
        try:
            return datetime.datetime.strptime(s, f)
        except ValueError:
            pass
    return None


def deja_publie(nom, caption, depuis):
    """Cherche si la sortie <nom> est déjà en ligne depuis <depuis> (datetime avec fuseau).
    Renvoie une description de ce qui a été trouvé, ou None. En cas de doute (API muette) : None.
    17/12/2026 : sert aux reprises automatiques de publier_du.py."""
    debut = (caption or "").strip()[:60]
    try:
        if nom == "reel_instagram":
            for m in call("GET", f"{BASE}/{IG}/media", {"fields": "id,caption,timestamp", "limit": "15"}).get("data", []):
                t = _date(m.get("timestamp"))
                if t and t >= depuis and (m.get("caption") or "").strip()[:60] == debut:
                    return {"id": m["id"], "deja_en_ligne": True}
        elif nom == "reel_facebook":
            for m in call("GET", f"{BASE}/{PAGE}/video_reels", {"fields": "id,description,created_time", "limit": "15"},
                          page_token()).get("data", []):
                t = _date(m.get("created_time"))
                if t and t >= depuis and (m.get("description") or "").strip()[:60] == debut:
                    return {"video_id": m["id"], "deja_en_ligne": True}
        elif nom == "carrousel_instagram":
            for m in call("GET", f"{BASE}/{IG}/media", {"fields": "id,caption,timestamp", "limit": "15"}).get("data", []):
                t = _date(m.get("timestamp"))
                if t and t >= depuis and (m.get("caption") or "").strip()[:60] == debut:
                    return {"id": m["id"], "deja_en_ligne": True}
        elif nom == "carrousel_facebook":
            for m in call("GET", f"{BASE}/{PAGE}/posts", {"fields": "id,message,created_time", "limit": "15"}, page_token()).get("data", []):
                t = _date(m.get("created_time"))
                if t and t >= depuis and (m.get("message") or "").strip()[:60] == debut:
                    return {"id": m["id"], "deja_en_ligne": True}
        elif nom == "story_instagram":
            for m in call("GET", f"{BASE}/{IG}/stories", {"fields": "id,timestamp"}).get("data", []):
                t = _date(m.get("timestamp"))
                if t and t >= depuis:
                    return {"id": m["id"], "deja_en_ligne": True}
        elif nom == "story_facebook":
            for m in call("GET", f"{BASE}/{PAGE}/stories", {}, page_token()).get("data", []):
                t = _date(m.get("creation_time") or m.get("created_time"))
                if t and t >= depuis:
                    return {"post_id": m.get("post_id") or m.get("id"), "deja_en_ligne": True}
    except SystemExit as e:
        log(f"deja_publie {nom} : vérification impossible ({e})")
    return None


# ---------- les 4 ----------

def tout(path, legende_file, cover=None, seulement=None):
    """seulement : liste de noms (ex. [\"reel_instagram\"]) pour ne refaire que ceux-là (renvoi après un échec, 17/12/2026)."""
    caption = open(legende_file, encoding="utf-8-sig").read()
    res = {}
    for nom, fn in (("reel_instagram", lambda: reel(path, caption, cover)),
                    ("reel_facebook", lambda: fb_reel(path, caption, cover)),
                    ("story_instagram", lambda: story(path)),
                    ("story_facebook", lambda: fb_story(path))):
        if seulement and nom not in seulement:
            continue
        try:
            res[nom] = fn()
            log(f"OK {NOM} {nom}: {json.dumps(res[nom])}")
        except SystemExit as e:
            res[nom] = {"ERREUR": str(e)}
            log(f"ECHEC {NOM} {nom}: {e}")
    return res


# ---------- carrousel (18/12/2026, décision de l'utilisateur : un carrousel par jour sur les 10 comptes) ----------

def ig_carrousel(paths, caption=None):
    """Conteneur carrousel Instagram (2 à 10 images JPEG, 4:5) ; chaque image est hébergée comme une couverture."""
    if not 2 <= len(paths) <= 10:
        raise SystemExit(f"Carrousel : 2 à 10 images, pas {len(paths)}")
    enfants = []
    for pth in paths:
        enfants.append(call("POST", f"{BASE}/{IG}/media", {"image_url": cover_url(pth), "is_carousel_item": "true"})["id"])
    for cid in enfants:
        _ig_wait(cid, tries=60)
    data = {"media_type": "CAROUSEL", "children": ",".join(enfants)}
    if caption:
        data["caption"] = caption
    cid = call("POST", f"{BASE}/{IG}/media", data)["id"]
    _ig_wait(cid, tries=60)
    return cid


def carrousel_instagram(paths, caption):
    return ig_publish(ig_carrousel(paths, caption))


def carrousel_facebook(paths, caption):
    """Publication multi-photos sur la Page : photos importées non publiées, puis un seul post qui les regroupe."""
    ids = [multipart(f"{BASE}/{PAGE}/photos", {"published": "false"}, "source", pth, page_token())["id"] for pth in paths]
    data = {"message": caption}
    for i, pid in enumerate(ids):
        data[f"attached_media[{i}]"] = json.dumps({"media_fbid": pid})
    return call("POST", f"{BASE}/{PAGE}/feed", data, page_token())


def tout_carrousel(paths, legende_file, seulement=None):
    caption = open(legende_file, encoding="utf-8-sig").read()
    res = {}
    for nom, fn in (("carrousel_instagram", lambda: carrousel_instagram(paths, caption)),
                    ("carrousel_facebook", lambda: carrousel_facebook(paths, caption))):
        if seulement and nom not in seulement:
            continue
        try:
            res[nom] = fn()
            log(f"OK {NOM} {nom}: {json.dumps(res[nom])}")
        except SystemExit as e:
            res[nom] = {"ERREUR": str(e)}
            log(f"ECHEC {NOM} {nom}: {e}")
    return res


def test_carrousel(paths):
    """Crée le conteneur carrousel Instagram sans le publier (il expire en 24 h)."""
    return {"images": len(paths), "carrousel_instagram_conteneur": ig_carrousel(paths, "TEST - non publié"),
            "NOTE": "Conteneur carrousel créé mais NON publié."}


# ---------- test sans publication ----------

def test(path, cover=None):
    """Vérifie les 4 chaînes sans rien rendre public."""
    out = {"fichier": f"{os.path.basename(path)} {os.path.getsize(path)} octets"}
    out["instagram"] = call("GET", f"{BASE}/{IG}", {"fields": "username,followers_count"})
    out["page"] = call("GET", f"{BASE}/{PAGE}", {"fields": "name,instagram_business_account{username}"},
                       page_token())
    if cover:
        out["couverture_url"] = "ok" if cover_url(cover).startswith("http") else "KO"
    out["reel_instagram_conteneur"] = ig_container("REELS", path, "TEST - non publié", cover)
    out["story_instagram_conteneur"] = ig_container("STORIES", path)
    r = fb_reel(path, "TEST - brouillon", cover, state="DRAFT")
    out["reel_facebook_brouillon"] = r
    try:
        call("DELETE", f"{BASE}/{r['video_id']}", {}, page_token())
        out["reel_facebook_brouillon_supprime"] = True
    except SystemExit as e:
        out["reel_facebook_brouillon_supprime"] = str(e)
    vid, url = _fb_start("video_stories")
    rupload(url, path, page_token())
    out["story_facebook_upload"] = _fb_wait_upload(vid)
    out["NOTE"] = "Conteneurs Instagram créés mais NON publiés (ils expirent en 24 h). Story Facebook importée mais NON publiée."
    return out


def infos():
    return {"instagram": call("GET", f"{BASE}/{IG}", {"fields": "username,followers_count,media_count"}),
            "page": call("GET", f"{BASE}/{PAGE}", {"fields": "name,followers_count"})}


if __name__ == "__main__":
    a = sys.argv[1:]
    p = lambda o: print(json.dumps(o, ensure_ascii=False, indent=1))
    if len(a) < 2:
        print(__doc__)
        raise SystemExit
    choisir(a[0])
    if a[1] == "infos":
        p(infos())
    elif a[1] == "tout":
        p(tout(a[2], a[3], a[4] if len(a) > 4 else None))
    elif a[1] == "test":
        p(test(a[2], a[3] if len(a) > 3 else None))
    elif a[1] == "test-carrousel":
        p(test_carrousel(a[2:]))
    elif a[1] == "carrousel":
        p(tout_carrousel(a[3:], a[2]))
    else:
        print(__doc__)
