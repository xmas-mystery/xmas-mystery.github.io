"""Einzelne Akten entschluesseln/verschluesseln, ohne d/ zu leeren (Medien bleiben erhalten)."""
import base64, hashlib, json, secrets, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
REPO="/home/claude/xmas-mystery.github.io"; SALT=b"xmas-mystery-2026"; ITER=150000
tokens=json.load(open("/home/claude/private/tokens.json"))
def key(day): return hashlib.pbkdf2_hmac("sha256", tokens[str(day)].encode(), SALT, ITER, dklen=32)
def fid(day): return hashlib.sha256(tokens[str(day)].encode()).hexdigest()[:20]
def decrypt(day):
    rec=json.load(open(f"{REPO}/d/{fid(day)}.json"))
    return json.loads(AESGCM(key(day)).decrypt(base64.b64decode(rec["iv"]), base64.b64decode(rec["ct"]), None))
def encrypt(day, content):
    content["day"]=day
    iv=secrets.token_bytes(12); ct=AESGCM(key(day)).encrypt(iv, json.dumps(content, ensure_ascii=False).encode(), None)
    rec={"unlock": "2026-11-01" if day==0 else f"2026-12-{day:02d}", "iv": base64.b64encode(iv).decode(), "ct": base64.b64encode(ct).decode()}
    json.dump(rec, open(f"{REPO}/d/{fid(day)}.json","w"))
def page():
    preview=open("/home/claude/private/preview.txt").read().strip()
    dkey=hashlib.pbkdf2_hmac("sha256", preview.encode(), b"xmas-mystery-dev", ITER, dklen=32)
    div=secrets.token_bytes(12); dct=AESGCM(dkey).encrypt(div, json.dumps({int(d):t for d,t in tokens.items()}).encode(), None)
    blob=json.dumps({"iv":base64.b64encode(div).decode(),"ct":base64.b64encode(dct).decode()})
    p=open("/home/claude/build/template.html").read().replace("__PREVIEW_HASH__", hashlib.sha256(preview.encode()).hexdigest()).replace("__DEV_BLOB__", blob)
    for n in ("index.html","404.html"): open(f"{REPO}/{n}","w").write(p)
if __name__=="__main__" and sys.argv[1]=="dump":
    for d in range(1,25):
        json.dump(decrypt(d), open(f"/home/claude/build/content/day-{d:02d}.json","w"), ensure_ascii=False, indent=2)
    print("dumped 1-24")
