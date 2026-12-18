# Gestione B-roll

Descrivi un'emozione o un momento: il sistema lo traduce in immagini concrete,
cerca nell'archivio interno e su Pexels, e Claude sceglie i clip più adatti spiegando perché.

## Configurazione
Copia `.env.example` in `.env` e inserisci `PEXELS_API_KEY` e `ANTHROPIC_API_KEY`.

## Uso
```bash
.venv/bin/python -m broll.cli trova "la tensione prima di un lancio importante" --verticale
.venv/bin/python -m broll.cli trova "nostalgia di un'estate finita" --scarica
.venv/bin/python -m broll.cli importa ~/girati/evento --contesto "evento aziendale, Milano"
.venv/bin/python -m broll.cli voto 12 5
.venv/bin/python -m broll.cli backup
```

- `importa`: Claude guarda 4 fotogrammi di ogni clip e lo cataloga (descrizione, emozioni, momenti, tag, palette, movimento di camera).
- `trova --scarica`: scarica i clip Pexels scelti e li aggiunge all'archivio, così la volta dopo sono già interni.
- Voti e utilizzi pesano nelle scelte, per evitare di riusare sempre lo stesso clip.

## Google Drive (backup)
Installa rclone e collega Drive con `rclone config` (remote chiamato `gdrive`).
`backup` copia `library/` (clip + database) in `gdrive:B-roll`.
