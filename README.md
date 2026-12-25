# Resume-Builder

A local, single-user tool that scores a resume the way ATS platforms and resume checkers do, and compares a resume against a job description.

- **ATS check** — parseability, formatting, sections, wording and content rules, each with a pass/fail result and a reason.
- **Resume vs JD match** — keyword, skill, title, education and experience coverage against a pasted job description.
- **Deterministic** — the same resume and JD always produce the same score. No LLM calls in the scoring path.
- **Local only** — no login, no accounts, no data leaves the machine.

## Status

Working. The web app, the scoring engine and the resume updater are implemented; see "Limits" for what is not.

## Run it

Setup, once:

```
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
cd frontend
npm install
```

Then two terminals:

```
.venv\Scripts\ats serve        (backend API, http://127.0.0.1:8765)
cd frontend && npm run dev      (frontend, http://localhost:5173)
```

Open http://localhost:5173. Both listen on this machine only. All commands are in `COMMANDS.md`.

## How it is built

- **Backend**: Python, FastAPI, API only (`/api/...`, interactive docs at `/docs`). It reads the resume, scores it, matches it to the job description and writes the updated resume. It serves no pages.
- **Frontend**: React (Vite), in `frontend/`, run as its own process. Vite forwards `/api` to the backend.
- **Look**: five colour themes with light and dark mode (top right), remembered in the browser. Animations are switched off for people who ask their system for reduced motion.

## What the app does

Three pages, switched from the bar at the top.

**Analyse**: upload or paste a resume (PDF, DOCX, LaTeX `.tex` or plain text) and, optionally, a job description.

| Tab | What it shows |
| --- | --- |
| Overview | Overall, parseability, quality and JD-match scores, the A-D qualification grade, knockout risks and the top fixes. |
| What to fix | Every failed check, ordered by how many points fixing it would add. |
| Keywords | Missing required and preferred keywords with the points each would add, exact-wording mismatches, soft skills, action verbs, and the full keyword table. |
| Update resume | Proposed edits. Tick the ones you want, apply, see the score before and after, view the result with the changes highlighted, and download it as DOCX, LaTeX or TXT. |
| Resume viewer | The resume as a page preview, as LaTeX code, as plain text, and (for a PDF upload) the original file, embedded in the page. |
| All checks | The result of every rule, with its basis. |
| Parser view | Contact, jobs, education and skills as extracted, so you can see what a parser would get wrong. |
| Recruiter search | Boolean searches built from the JD, plus your own, run against the resume. |

**LaTeX studio**: a code editor beside a live page preview. Paste or write LaTeX (or plain text and convert it), press "Find fixes",
tick the changes you want, and they are applied back into the code. "Open in LaTeX studio" on the Analyse page sends a resume there.

**History**: every analysis and update, read from the local database, with scores, the changes applied and the keywords found and missing.

Applied changes are highlighted in the page preview (yellow marks; hover a line to see what it said before). The highlights are on screen only. Downloaded files never contain them.

## Run history (SQLite)

Each run is saved to `output/ats.db` on this machine (set `ATS_DB` to use another file). `output/` is git-ignored.

| Table | One row per | Columns |
| --- | --- | --- |
| `runs` | analysis or update | time, kind, resume name, candidate, file type, resume hash, job title, region, strictness, the four scores, grade, issues, missing keywords, changes applied, score before the update, parent run |
| `run_changes` | edit applied in an update | rule, category, kind, title, text before, text after |
| `run_keywords` | job keyword in a run | keyword, required or preferred, status |

The resume text is not stored, only names, hashes, scores and the edits applied. Open the file with any SQLite tool, for example `sqlite3 output/ats.db "select id, created_at, kind, overall from runs"`.

## LaTeX

- A `.tex` resume is converted to text and scored on what it says. Common resume templates and moderncv are handled; an unknown macro is replaced by its arguments.
- The LaTeX the tool writes uses its own plain single-column template, not your original template. It has not been compiled here (no TeX is installed on the build machine); compile it with pdfLaTeX or Overleaf.
- The page preview is drawn from the text the tool read. It is not a compiled copy of the LaTeX or of your file.

## Adding an AI rewriter

Resume updating is rule-based today. `src/resume_ats/rewrite.py` defines a `Rewriter` protocol and a `REWRITERS` list.
An AI rewriter is a class with a `propose(analysis, data)` method that returns `Edit` objects; append it to `REWRITERS`.
Its edits then appear in the Update tab next to the rule-based ones, and are applied, rendered and re-scored by the
same code. Scoring stays deterministic: the model only proposes edits, it never sets a score. Set `needs_confirmation`
on any edit that adds a claim so it is never ticked by default.

## Limits

- 170 of the 184 rules in the spec are implemented. Not yet: FILE-05/06/11, LAY-10/11/13, TYP-12/13, DATE-10, LANG-02, LEN-03, EDU-02, QUANT-05, STUFF-03.
- No candidate profile yet, so knockout checks that need one (work authorisation, notice period, salary, relocation) report "could not tell".
- No run-to-run diff or Markdown export. History keeps scores and applied edits, not the full report.
- Scanned (image-only) PDFs are reported as unreadable; there is no OCR.
- The updated resume is rebuilt as a plain single-column document (DOCX, LaTeX or text). The original file's styling or LaTeX template is not kept.
- Tested on synthetic resumes only (`tests/fixtures/`). Expect parsing mistakes on unusual real layouts; the parser tab shows them.

## Where things are

| Path | What it holds |
| --- | --- |
| `src/resume_ats/` | The application: extraction, parsing, rules, scoring, matching, updater, API server, CLI. |
| `frontend/` | The React UI (Vite), run separately from the backend. |
| `config/scoring.yaml` | Weights, bands, caps and per-rule overrides. |
| `tests/` | Backend tests and synthetic fixtures. `scripts/make_fixtures.py` regenerates the PDF fixtures. Frontend tests are in `frontend/src/App.test.jsx`. |
| `docs/BUILD_SPEC.md` | The build specification: rules, scoring formulas, data files, architecture. |
| `data/` | Word lists and dictionaries: action verbs, weak phrases, buzzwords, skills, headings, degrees. |
| `scripts/verify_data.py` | Validates the data files: `python scripts/verify_data.py data` |
| `reports/` | The research report the spec is derived from, with sources. |
| `research_notes/` | Raw research notes per topic, with source URLs. |
