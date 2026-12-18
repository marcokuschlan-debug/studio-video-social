"""Le parti "intelligenti": Claude capisce l'emozione richiesta, descrive i clip e sceglie i migliori."""
import base64
from pathlib import Path

import anthropic
from pydantic import BaseModel, Field

MODEL = "claude-opus-5-5"
client = anthropic.Anthropic()


class Intent(BaseModel):
    """Come Claude interpreta una richiesta tipo 'la solitudine prima di una vittoria'."""
    summary: str = Field(description="La richiesta riformulata in una frase, in italiano")
    emotions: list[str] = Field(description="Emozioni chiave, in italiano e inglese")
    visual_cues: list[str] = Field(description="Elementi visivi concreti che trasmettono l'emozione (luce, soggetti, movimento)")
    search_terms: list[str] = Field(description="Parole chiave brevi per la ricerca nell'archivio, in italiano e inglese")
    pexels_queries: list[str] = Field(description="3-5 query in inglese, brevi e visive, per Pexels")
    avoid: list[str] = Field(description="Cose da evitare perché tradirebbero il tono")


class ClipAnalysis(BaseModel):
    description: str = Field(description="Cosa si vede, in 1-2 frasi, in italiano")
    emotions: list[str]
    moments: list[str] = Field(description="Momenti narrativi che il clip può rappresentare (es. 'nuovo inizio', 'attesa')")
    tags: list[str] = Field(description="Soggetti, luogo, luce, stagione, in italiano e inglese")
    palette: str
    camera: str = Field(description="Movimento e inquadratura (es. 'drone, carrellata lenta')")


class Pick(BaseModel):
    candidate_id: str
    score: int = Field(description="Aderenza al contesto, da 0 a 100")
    why: str = Field(description="Perché funziona, in italiano, una frase")
    suggested_use: str = Field(description="Dove o come montarlo (apertura, transizione, chiusura, durata consigliata)")


class Ranking(BaseModel):
    picks: list[Pick]


def understand(request: str, platform: str | None = None) -> Intent:
    extra = f" Il video è per {platform}." if platform else ""
    resp = client.messages.parse(
        model=MODEL,
        max_tokens=4000,
        output_config={"effort": "low"},
        system="Sei un montatore e direttore della fotografia. Traduci emozioni e momenti narrativi in immagini concrete da cercare negli archivi di B-roll.",
        messages=[{"role": "user", "content": f"Richiesta: {request}.{extra}"}],
        output_format=Intent,
    )
    return resp.parsed_output


def analyze_frames(frames: list[Path], hint: str = "") -> ClipAnalysis:
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                      "data": base64.standard_b64encode(f.read_bytes()).decode()}}
        for f in frames
    ]
    content.append({"type": "text", "text": "Questi sono fotogrammi presi a intervalli dallo stesso clip B-roll. "
                    "Cataloga il clip per un archivio di montaggio." + (f" Contesto: {hint}" if hint else "")})
    resp = client.messages.parse(
        model=MODEL, max_tokens=4000, output_config={"effort": "low"},
        messages=[{"role": "user", "content": content}], output_format=ClipAnalysis,
    )
    return resp.parsed_output


def rank(request: str, intent: Intent, candidates: list[dict], top: int) -> Ranking:
    lines = "\n".join(
        f"- id={c['cid']} | {c['source']} | {c.get('duration') or '?'}s | {c.get('width')}x{c.get('height')} | {c['text']}"
        for c in candidates
    )
    resp = client.messages.parse(
        model=MODEL, max_tokens=8000, output_config={"effort": "medium"},
        system="Sei un montatore esperto. Scegli i B-roll che trasmettono davvero l'emozione richiesta, non quelli che contengono solo le parole giuste. Preferisci i clip dell'archivio interno a parità di qualità.",
        messages=[{"role": "user", "content":
                   f"Richiesta: {request}\nInterpretazione: {intent.model_dump_json()}\n\n"
                   f"Candidati:\n{lines}\n\nRestituisci al massimo {top} scelte, dalla migliore. "
                   "Scarta quelle che non funzionano invece di riempire la lista."}],
        output_format=Ranking,
    )
    return resp.parsed_output
