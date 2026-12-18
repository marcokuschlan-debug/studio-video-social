"""FFmpeg: metadati e fotogrammi per l'analisi."""
import json
import subprocess
import tempfile
from pathlib import Path

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height:format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    s = (data.get("streams") or [{}])[0]
    return {"duration": round(float(data["format"].get("duration", 0)), 2),
            "width": s.get("width"), "height": s.get("height")}


def keyframes(path: Path, count: int = 4) -> list[Path]:
    dur = probe(path)["duration"] or 1
    tmp = Path(tempfile.mkdtemp(prefix="broll_"))
    frames = []
    for i in range(count):
        t = dur * (i + 0.5) / count
        f = tmp / f"f{i}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(path),
                        "-frames:v", "1", "-vf", "scale=768:-2", "-q:v", "4", str(f)], check=True)
        if f.exists():
            frames.append(f)
    return frames
