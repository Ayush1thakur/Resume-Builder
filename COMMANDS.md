# Commands

Windows PowerShell, from the project folder. Needs Python 3.11+ and Node 20+.
On macOS or Linux, use `.venv/bin/` instead of `.venv\Scripts\`.

## Setup (once)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
cd frontend; npm install; npm run build; cd ..
```

## Run the app

```powershell
.venv\Scripts\ats serve                 # http://127.0.0.1:8765
.venv\Scripts\ats serve --port 9000     # other port
```

One process serves both the API and the built React app. Stop with `Ctrl+C`.

## Work on the frontend (live reload)

```powershell
.venv\Scripts\ats serve                 # terminal 1: API on :8765
cd frontend; npm run dev                # terminal 2: UI on http://localhost:5173
```

Run `npm run build` when done so `ats serve` shows the new UI.

## Command line

```powershell
.venv\Scripts\ats check resume.pdf              # score a resume (.pdf .docx .tex .txt)
.venv\Scripts\ats match resume.tex jd.txt       # score against a job description
.venv\Scripts\ats match resume.pdf jd.txt --json
```

Options: `--region`, `--strictness`, `--stage`, `--as-of YYYY-MM-DD`, `--fail-under 70`.

## Test

```powershell
.venv\Scripts\python -m pytest                      # backend
cd frontend; npm test; cd ..                        # frontend
.venv\Scripts\python scripts\verify_data.py data    # validate word lists
.venv\Scripts\python scripts\make_fixtures.py       # rebuild test PDFs
.venv\Scripts\python scripts\make_ui_fixture.py     # refresh the UI test data after API changes
```
