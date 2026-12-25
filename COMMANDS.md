# Commands

Windows PowerShell, from the project folder. Needs Python 3.11+.
On macOS or Linux, use `.venv/bin/` instead of `.venv\Scripts\`.

## Setup (once)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
```

## Run the web app

```powershell
.venv\Scripts\ats serve                 # http://127.0.0.1:8765
.venv\Scripts\ats serve --port 9000     # other port
```

Stop with `Ctrl+C`.

## Command line

```powershell
.venv\Scripts\ats check resume.pdf              # score a resume
.venv\Scripts\ats match resume.pdf jd.txt       # score against a job description
.venv\Scripts\ats match resume.pdf jd.txt --json
```

Options: `--region`, `--strictness`, `--stage`, `--as-of YYYY-MM-DD`, `--fail-under 70`.

## Develop

```powershell
.venv\Scripts\python -m pytest                      # tests
.venv\Scripts\python scripts\verify_data.py data    # validate word lists
.venv\Scripts\python scripts\make_fixtures.py       # rebuild test PDFs
```
