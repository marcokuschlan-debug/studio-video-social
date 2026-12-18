"""Client Pexels Videos (https://www.pexels.com/api/documentation/#videos-search)."""
import os
from pathlib import Path

import requests

API = "https://api.pexels.com/videos"


def _headers():
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        raise RuntimeError("Manca PEXELS_API_KEY nel file .env")
    return {"Authorization": key}


def search(query: str, per_page: int = 10, orientation: str | None = None) -> list[dict]:
    params = {"query": query, "per_page": per_page}
    if orientation:
        params["orientation"] = orientation  # landscape | portrait | square
    r = requests.get(f"{API}/search", headers=_headers(), params=params, timeout=30)
    r.raise_for_status()
    out = []
    for v in r.json().get("videos", []):
        files = sorted((f for f in v["video_files"] if f.get("width")),
                       key=lambda f: f["width"], reverse=True)
        hd = next((f for f in files if f["width"] <= 1920), files[0] if files else None)
        # Il nome della pagina Pexels descrive il clip (es. /video/woman-walking-on-beach-123/)
        slug = v["url"].rstrip("/").split("/")[-1].rsplit("-", 1)[0].replace("-", " ")
        out.append({"source": "pexels", "source_id": str(v["id"]), "url": v["url"],
                    "download": hd["link"] if hd else None, "duration": v["duration"],
                    "width": v["width"], "height": v["height"], "description": slug,
                    "author": v["user"]["name"], "query": query})
    return out


def download(link: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(link, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    return dest
