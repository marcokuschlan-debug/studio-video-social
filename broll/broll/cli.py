"""Gestione B-roll interna.

  python -m broll.cli trova "la tensione prima di un lancio importante" [--top 6] [--verticale] [--scarica]
  python -m broll.cli importa CARTELLA_O_FILE [--contesto "girato a Milano, evento X"]
  python -m broll.cli usa ID            # segna un clip come usato
  python -m broll.cli voto ID 1-5       # voto manuale, pesa nelle scelte
  python -m broll.cli backup            # copia l'archivio su Google Drive (rclone)
  python -m broll.cli elenco
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

from . import ai, db, media, pexels

LIB = db.ROOT / "library"
CLIPS = LIB / "clips"
load_dotenv(db.ROOT / ".env")


def cmd_importa(a):
    con = db.connect()
    target = Path(a.percorso)
    files = [target] if target.is_file() else sorted(
        p for p in target.rglob("*") if p.suffix.lower() in media.VIDEO_EXT)
    for f in files:
        dest = CLIPS / "local" / f.name
        if f.resolve() != dest.resolve():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
        info = media.probe(dest)
        an = ai.analyze_frames(media.keyframes(dest), a.contesto or "")
        cid = db.upsert(con, {"source": "local", "source_id": dest.name, "path": str(dest), **info,
                              **an.model_dump()})
        print(f"[{cid}] {dest.name}: {an.description}  ({', '.join(an.emotions)})")


def _candidate_text(row) -> str:
    parts = [row["description"] or ""]
    for k in ("emotions", "moments", "tags"):
        if row[k]:
            parts.append(f"{k}: {', '.join(json.loads(row[k]))}")
    if row["rating"]:
        parts.append(f"voto {row['rating']}/5")
    if row["times_used"]:
        parts.append(f"già usato {row['times_used']} volte")
    return " | ".join(parts)


def cmd_trova(a):
    con = db.connect()
    intent = ai.understand(a.richiesta, a.piattaforma)
    print(f"\nHo capito: {intent.summary}\nEmozioni: {', '.join(intent.emotions)}")
    print(f"Elementi visivi: {', '.join(intent.visual_cues)}\n")

    cands = {}
    for row in db.search_text(con, intent.search_terms + intent.emotions + intent.visual_cues):
        cands[f"L{row['id']}"] = {"cid": f"L{row['id']}", "source": "archivio", "duration": row["duration"],
                                  "width": row["width"], "height": row["height"],
                                  "text": _candidate_text(row), "row": dict(row)}
    if not a.solo_archivio:
        orient = "portrait" if a.verticale else None
        try:
            for q in intent.pexels_queries:
                for v in pexels.search(q, per_page=8, orientation=orient):
                    cands.setdefault(f"P{v['source_id']}", {
                        "cid": f"P{v['source_id']}", "source": "pexels", "duration": v["duration"],
                        "width": v["width"], "height": v["height"],
                        "text": f"{v['description']} (query: {q})", "pexels": v})
        except RuntimeError as e:
            print(f"Pexels saltato: {e}")

    if not cands:
        print("Nessun candidato trovato.")
        return
    ranking = ai.rank(a.richiesta, intent, list(cands.values()), a.top)
    for i, p in enumerate(ranking.picks, 1):
        c = cands.get(p.candidate_id)
        if not c:
            continue
        where = c["row"]["path"] if c["source"] == "archivio" else c["pexels"]["url"]
        print(f"{i}. [{p.score}] {p.candidate_id}  {c['duration']}s  {where}")
        print(f"   Perché: {p.why}\n   Uso: {p.suggested_use}")
        if a.scarica and c["source"] == "pexels" and c["pexels"]["download"]:
            v = c["pexels"]
            dest = pexels.download(v["download"], CLIPS / "pexels" / f"pexels_{v['source_id']}.mp4")
            an = ai.analyze_frames(media.keyframes(dest), f"Pexels: {v['description']}")
            cid = db.upsert(con, {"source": "pexels", "source_id": v["source_id"], "path": str(dest),
                                  "url": v["url"], **media.probe(dest), **an.model_dump()})
            print(f"   Scaricato e archiviato come [{cid}] -> {dest}")
    print("\nCrediti Pexels: cita gli autori quando possibile (pexels.com/license).")


def cmd_usa(a):
    con = db.connect()
    con.execute("UPDATE clips SET times_used = times_used + 1 WHERE id = ?", (a.id,))
    con.commit()


def cmd_voto(a):
    con = db.connect()
    con.execute("UPDATE clips SET rating = ? WHERE id = ?", (a.voto, a.id))
    con.commit()


def cmd_elenco(a):
    for r in db.connect().execute("SELECT * FROM clips ORDER BY id"):
        print(f"[{r['id']}] {r['source']:7} {r['duration']}s  {r['description']}")


def cmd_backup(a):
    if not shutil.which("rclone"):
        sys.exit("rclone non è installato: vedi README.md, sezione Google Drive.")
    remote = a.remote
    subprocess.run(["rclone", "copy", str(LIB), f"{remote}", "--progress"], check=True)
    print(f"Archivio copiato su {remote}")


def main():
    p = argparse.ArgumentParser(prog="broll", description="Gestione B-roll interna")
    sub = p.add_subparsers(required=True)
    s = sub.add_parser("trova"); s.add_argument("richiesta"); s.add_argument("--top", type=int, default=6)
    s.add_argument("--verticale", action="store_true", help="solo clip 9:16 (Reels/Shorts)")
    s.add_argument("--piattaforma", help="instagram, facebook, youtube")
    s.add_argument("--solo-archivio", action="store_true"); s.add_argument("--scarica", action="store_true")
    s.set_defaults(f=cmd_trova)
    s = sub.add_parser("importa"); s.add_argument("percorso"); s.add_argument("--contesto"); s.set_defaults(f=cmd_importa)
    s = sub.add_parser("usa"); s.add_argument("id", type=int); s.set_defaults(f=cmd_usa)
    s = sub.add_parser("voto"); s.add_argument("id", type=int); s.add_argument("voto", type=int, choices=range(1, 6)); s.set_defaults(f=cmd_voto)
    s = sub.add_parser("elenco"); s.set_defaults(f=cmd_elenco)
    s = sub.add_parser("backup"); s.add_argument("--remote", default="gdrive:B-roll"); s.set_defaults(f=cmd_backup)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
