# Stellas bokstäver

Bokstavsspel för små barn: bokstavspiano, ballongpang och skriv-ord. Allt ljud ligger inbakat i `index.html`.

## Bygga

Kräver macOS med rösten **Alva (Premium)** (Systeminställningar → Hjälpmedel → Uppläst innehåll) och `ffmpeg`.

```sh
python3 build.py
```

- `template.html` – sidan (HTML, CSS, JS)
- `build.py` – bokstäver, ord, uttal och ljudgenerering; bygger `index.html`
