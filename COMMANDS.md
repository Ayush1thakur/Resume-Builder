# Commands

Windows PowerShell, from the project folder. Needs Python 3.11+ and Node 20+.
On macOS or Linux, use `.venv/bin/` instead of `.venv\Scripts\`.

## Setup (once)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
cd frontend; npm install; cd ..
```

## Run

One step: `.\start.ps1` opens the backend and the frontend in two windows. Or by hand, in two terminals:

```powershell
.venv\Scripts\ats serve          # terminal 1: backend API on http://127.0.0.1:8765
cd frontend; npm run dev          # terminal 2: frontend on http://localhost:5173  <- open this
```

The backend serves the API only. The frontend forwards `/api` to it. The backend restarts itself when its code changes (`--no-reload` turns that off).
If a page says the backend is not running or is an older version, stop it and run `ats serve` again.
Stop each with `Ctrl+C`. Other ports: `ats serve --port 9000`, then `$env:ATS_API="http://127.0.0.1:9000"` before `npm run dev`.

Built frontend instead of live reload: `npm run build; npm run preview` (http://localhost:4173).

## Run history

```powershell
sqlite3 output\ats.db "select id, created_at, kind, overall, grade from runs order by id desc limit 10"
$env:ATS_DB="D:\somewhere\ats.db"; .venv\Scripts\ats serve     # keep the history in another file
```

Saved to `output\ats.db` (not committed), an ordinary SQLite file that never leaves this computer.
Browse it in the app under History → Database, or open the file in DB Browser for SQLite (File → Open Database).

## Logs

```powershell
Get-Content output\ats.log -Tail 40 -Wait      # follow requests and agent events live
```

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
