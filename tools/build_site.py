import unicodedata
"""Baut die Website: verschluesselt die Tagesinhalte und schreibt sie ins Repository.

Klartext-Inhalte liegen in build/content/day-XX.json und werden NIE ins Repo kopiert.
Fehlt eine Datei, wird ein Platzhalter verschluesselt.
"""
import base64, hashlib, json, os, secrets
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

REPO = "/home/claude/xmas-mystery.github.io"
BUILD = "/home/claude/build"
SALT = b"xmas-mystery-2026"
ITER = 150000

tokens = json.load(open("/home/claude/private/tokens.json"))
preview = open("/home/claude/private/preview.txt").read().strip()


def b64(b):
    return base64.b64encode(b).decode()


def norm(s):
    s = s.lower().strip()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    s = "".join(ch for ch in unicodedata.normalize("NFD", s) if not unicodedata.combining(ch))
    return "".join(ch for ch in s if ch.isascii() and ch.isalnum())


os.makedirs(f"{REPO}/d", exist_ok=True)
for f in os.listdir(f"{REPO}/d"):
    os.remove(f"{REPO}/d/{f}")

for day_s, token in tokens.items():
    day = int(day_s)
    path = f"{BUILD}/content/day-{day:02d}.json"
    if os.path.exists(path):
        content = json.load(open(path))
    else:
        content = {"title": f"Tag {day}",
                   "story": "<p>Die Akte für diesen Tag wird noch geschrieben.</p>"}
    content["day"] = day
    # Klartext-Antworten in Hashes umwandeln, damit sie nicht lesbar mitgeliefert werden
    chk = content.get("check")
    if chk and "plain_answers" in chk:
        chk["answers"] = [hashlib.sha256(norm(a).encode()).hexdigest() for a in chk.pop("plain_answers")]

    wc = (content.get("welcome") or {}).get("confirm")
    if wc and "plain_answers" in wc:
        wc["answers"] = [hashlib.sha256(norm(a).encode()).hexdigest() for a in wc.pop("plain_answers")]

    ph = content.get("phone")
    if ph and "plain_pin" in ph:
        ph["pin"] = hashlib.sha256(norm(ph.pop("plain_pin")).encode()).hexdigest()

    for item in (content.get("passport") or {}).get("stamps", []) + ((content.get("check") or {}).get("special") or []):
        if "plain_answers" in item:
            item["answers"] = [hashlib.sha256(norm(a).encode()).hexdigest() for a in item.pop("plain_answers")]

    for song in content.get("songs", []):
        if "plain_keys" in song:
            song["keys"] = [hashlib.sha256(norm(a).encode()).hexdigest() for a in song.pop("plain_keys")]
        if "plain_answers" in song:
            song["answers"] = [hashlib.sha256(norm(a).encode()).hexdigest() for a in song.pop("plain_answers")]

    key = hashlib.pbkdf2_hmac("sha256", token.encode(), SALT, ITER, dklen=32)
    # Grosse Mediendateien separat verschluesselt ablegen, Akte enthaelt nur die Datei-ID
    media = content.pop("media", {})
    if media:
        content["mediaIds"] = {}
        for name, path in media.items():
            mid = hashlib.sha256((token + "/" + name).encode()).hexdigest()[:20]
            miv = secrets.token_bytes(12)
            open(f"{REPO}/d/{mid}.bin", "wb").write(miv + AESGCM(key).encrypt(miv, open(path, "rb").read(), None))
            content["mediaIds"][name] = mid
    # Optionale Code-Sperre: Inhalt zusaetzlich mit Token + Zugangscode verschluesseln
    gate = content.pop("gate", None)
    if gate:
        gpin = gate.pop("pin")
        gkey = hashlib.pbkdf2_hmac("sha256", (token + "#" + norm(gpin)).encode(), SALT, ITER, dklen=32)
        giv = secrets.token_bytes(12)
        gct = AESGCM(gkey).encrypt(giv, json.dumps(content, ensure_ascii=False).encode(), None)
        content = {"day": day, "title": content.get("title", ""), "gate": {**gate, "iv": b64(giv), "ct": b64(gct)}}
    iv = secrets.token_bytes(12)
    ct = AESGCM(key).encrypt(iv, json.dumps(content, ensure_ascii=False).encode(), None)
    rec = {"unlock": "2026-11-01" if day == 0 else f"2026-12-{day:02d}", "iv": b64(iv), "ct": b64(ct)}
    fid = hashlib.sha256(token.encode()).hexdigest()[:20]
    json.dump(rec, open(f"{REPO}/d/{fid}.json", "w"))

# Entwicklermodus: Liste aller Tages-Links, nur mit dem Vorschau-Code entschluesselbar
dkey = hashlib.pbkdf2_hmac("sha256", preview.encode(), b"xmas-mystery-dev", ITER, dklen=32)
div = secrets.token_bytes(12)
dct = AESGCM(dkey).encrypt(div, json.dumps({int(d): t for d, t in tokens.items()}).encode(), None)
dev_blob = json.dumps({"iv": b64(div), "ct": b64(dct)})

page = open(f"{BUILD}/template.html").read().replace(
    "__PREVIEW_HASH__", hashlib.sha256(preview.encode()).hexdigest()).replace("__DEV_BLOB__", dev_blob)
for name in ("index.html", "404.html"):
    open(f"{REPO}/{name}", "w").write(page)
open(f"{REPO}/.nojekyll", "w").write("")
open(f"{REPO}/robots.txt", "w").write("User-agent: *\nDisallow: /\n")
print("gebaut:", len(tokens), "Akten")
