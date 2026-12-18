"""Dizionario locale emozione/momento -> parole chiave e immagini. Nessuna API esterna.
Ampliatelo liberamente: ogni voce migliora la ricerca."""
import re

EMOZIONI = {
    "gioia": {"sinonimi": ["felicità", "allegria", "festa", "joy", "happy", "celebration"],
              "visivi": ["sorrisi", "luce calda", "coriandoli", "salti", "sole", "smile", "sunlight", "party"]},
    "tensione": {"sinonimi": ["ansia", "attesa", "suspense", "nervosismo", "tension", "anxiety"],
                 "visivi": ["primo piano", "mani", "orologio", "buio", "respiro", "close up", "clock", "dark"]},
    "nostalgia": {"sinonimi": ["ricordo", "malinconia", "passato", "nostalgia", "memory"],
                  "visivi": ["pellicola", "tramonto", "foto vecchie", "luce dorata", "film grain", "sunset", "golden hour"]},
    "speranza": {"sinonimi": ["nuovo inizio", "rinascita", "fiducia", "hope", "new beginning"],
                 "visivi": ["alba", "germoglio", "orizzonte", "finestra", "sunrise", "horizon", "sprout"]},
    "solitudine": {"sinonimi": ["isolamento", "vuoto", "silenzio", "loneliness", "alone"],
                   "visivi": ["figura sola", "spazi vuoti", "pioggia", "strada deserta", "empty street", "rain", "silhouette"]},
    "energia": {"sinonimi": ["adrenalina", "dinamismo", "potenza", "energy", "power"],
                "visivi": ["corsa", "sport", "città di notte", "timelapse", "running", "city lights", "fast"]},
    "calma": {"sinonimi": ["pace", "serenità", "relax", "calm", "peaceful"],
              "visivi": ["mare", "natura", "lento", "acqua", "ocean", "forest", "slow motion"]},
    "successo": {"sinonimi": ["vittoria", "traguardo", "risultato", "success", "win", "achievement"],
                 "visivi": ["braccia alzate", "cima", "applausi", "podio", "mountain top", "applause"]},
    "amore": {"sinonimi": ["affetto", "coppia", "famiglia", "love", "family"],
              "visivi": ["abbraccio", "mani intrecciate", "sguardi", "hug", "holding hands"]},
    "lavoro": {"sinonimi": ["ufficio", "team", "produttività", "business", "work"],
               "visivi": ["laptop", "riunione", "scrivania", "tastiera", "meeting", "office", "typing"]},
}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower()).strip()


def interpreta(richiesta: str) -> dict:
    """Trova le emozioni presenti nella frase e restituisce i termini da cercare."""
    r = _norm(richiesta)
    trovate = [e for e, d in EMOZIONI.items()
               if e in r or any(_norm(s) in r for s in d["sinonimi"] + d["visivi"])]
    termini = [w for w in re.findall(r"\w{4,}", r)]
    visivi = []
    for e in trovate:
        termini += [e] + EMOZIONI[e]["sinonimi"]
        visivi += EMOZIONI[e]["visivi"]
    return {"emozioni": trovate, "termini": list(dict.fromkeys(termini + visivi)), "visivi": visivi,
            "pexels": [v for v in visivi if v.isascii()][:4] or termini[:3]}
