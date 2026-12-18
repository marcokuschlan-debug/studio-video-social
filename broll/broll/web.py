"""Cabina di regia: http://localhost:8080  (avvio: .venv/bin/python -m broll.web)"""
import json
import subprocess
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, send_from_directory, url_for
from werkzeug.utils import secure_filename

from . import db, emozioni, media

LIB = db.ROOT / "library"
CLIPS = LIB / "clips" / "local"
THUMBS = LIB / "thumbs"
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024**3  # 4 GB per caricamento


def _thumb(path: Path, cid: int):
    THUMBS.mkdir(parents=True, exist_ok=True)
    dur = media.probe(path)["duration"] or 1
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{dur/2:.2f}", "-i", str(path), "-frames:v", "1",
                    "-vf", "scale=480:-2", str(THUMBS / f"{cid}.jpg")], check=False)


def _lista(s):
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def _row(r):
    d = dict(r)
    for k in ("emotions", "moments", "tags"):
        d[k] = json.loads(d[k]) if d[k] else []
    return d


@app.get("/")
def home():
    con = db.connect()
    q = request.args.get("q", "").strip()
    interp = None
    if q:
        interp = emozioni.interpreta(q)
        rows = db.search_text(con, interp["termini"], limit=60)
        # i clip votati bene salgono, quelli già usati spesso scendono
        rows = sorted(rows, key=lambda r: -((r["rating"] or 3) - 0.5 * r["times_used"]))
    else:
        rows = con.execute("SELECT * FROM clips ORDER BY id DESC").fetchall()
    stats = con.execute("SELECT COUNT(*) n, COALESCE(SUM(duration),0) d, "
                        "SUM(source='pexels') p FROM clips").fetchone()
    return render_template("index.html", clips=[_row(r) for r in rows], q=q, interp=interp,
                           stats=stats, emozioni=list(emozioni.EMOZIONI))


@app.post("/carica")
def carica():
    con = db.connect()
    CLIPS.mkdir(parents=True, exist_ok=True)
    for f in request.files.getlist("video"):
        if not f.filename or Path(f.filename).suffix.lower() not in media.VIDEO_EXT:
            continue
        dest = CLIPS / secure_filename(f.filename)
        f.save(dest)
        cid = db.upsert(con, {"source": "local", "source_id": dest.name, "path": str(dest),
                              **media.probe(dest),
                              "description": request.form.get("descrizione") or dest.stem.replace("_", " "),
                              "emotions": request.form.getlist("emozioni") + _lista(request.form.get("altre")),
                              "moments": _lista(request.form.get("momenti")),
                              "tags": _lista(request.form.get("tag"))})
        _thumb(dest, cid)
    return redirect(url_for("home"))


@app.post("/clip/<int:cid>")
def modifica(cid):
    con = db.connect()
    f = request.form
    con.execute("UPDATE clips SET description=?, emotions=?, moments=?, tags=?, rating=? WHERE id=?",
                (f["descrizione"], json.dumps(_lista(f["emozioni"]), ensure_ascii=False),
                 json.dumps(_lista(f["momenti"]), ensure_ascii=False),
                 json.dumps(_lista(f["tag"]), ensure_ascii=False), f.get("voto") or None, cid))
    con.commit()
    return redirect(request.referrer or url_for("home"))


@app.post("/clip/<int:cid>/usa")
def usa(cid):
    con = db.connect()
    con.execute("UPDATE clips SET times_used = times_used + 1 WHERE id=?", (cid,))
    con.commit()
    return jsonify(ok=True)


@app.get("/media/<path:p>")
def media_file(p):
    return send_from_directory(LIB, p)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
