# Návod na spustenie (Windows)

Všetky príkazy píš v termináli VS Code (Terminal → New Terminal), v priečinku `sdwan-rag`.

## 1. Rozbaľ projekt

Obsah ZIP súboru rozbaľ do priečinka `sdwan-rag`, kde už máš podpriečinok `data` s PDF súbormi.

## 2. Virtuálne prostredie a knižnice (raz)

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Ak druhý príkaz hlási chybu „running scripts is disabled“, spusti raz:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` a skús znova.
Na začiatku riadku v termináli má byť `(.venv)`.

## 3. API kľúč

```
copy .env.example .env
```

Otvor `.env` vo VS Code a namiesto `paste-your-key-here` vlož svoj Gemini kľúč. Súbor `.env` sa na GitHub nikdy nedostane (je v `.gitignore`).

## 4. Postav index

```
python ingest.py
```

Prečíta PDF, rozdelí ich na úseky a pre každý vypýta od Gemini vektor. Pri pár PDF to trvá 1–5 minút. Ak uvidíš „retrying“, je to v poriadku: bezplatná úroveň má limit a skript počká.

## 5. Otestuj na 20 otázkach

```
python evaluate.py
```

Výsledok je v `results.md`. Pri každej odpovedi doplň verdikt (correct / partly / wrong / correctly refused). Posledné dve otázky (cena, MDM) agent **musí odmietnuť**.

## 6. Spusti webové rozhranie

```
streamlit run app.py
```

Otvorí sa prehliadač s aplikáciou. Ukončíš ju v termináli cez Ctrl+C.

## Čo robí ktorý súbor

| Súbor | Účel |
| --- | --- |
| `rag.py` | Celá logika: čítanie PDF, delenie na úseky, embeddingy, vyhľadávanie, generovanie odpovede |
| `ingest.py` | Postaví index z PDF v `data/` |
| `evaluate.py` | Prejde otázky z `questions.txt` a uloží odpovede do `results.md` |
| `app.py` | Webové rozhranie (Streamlit) |
| `questions.txt` | 20 vzorových RFP otázok |
| `README.md` | Popis projektu pre GitHub (doplníme po teste) |
