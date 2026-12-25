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

Resume in: PDF, DOCX, LaTeX (`.tex`) or plain text, as a file or pasted.

| Tab | What it shows |
| --- | --- |
| Overview | Overall, parseability, quality and JD-match scores, the A-D qualification grade, knockout risks and the top fixes. |
| What to fix | Every failed check, ordered by how many points fixing it would add. |
| Keywords | Missing required and preferred keywords with the points each would add, exact-wording mismatches, soft skills, action verbs, and the full keyword table. |
| Update resume | Proposed edits. Tick the ones you want, apply, see the score before and after, view the result, and download it as DOCX, LaTeX or TXT. |
| Resume viewer | The resume as a page preview, as LaTeX code, as plain text, and (for a PDF upload) the original file, embedded in the page. |
| All checks | The result of every rule, with its basis. |
| Parser view | Contact, jobs, education and skills as extracted, so you can see what a parser would get wrong. |
| Recruiter search | Boolean searches built from the JD, plus your own, run against the resume. |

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
- No saved report history, run-to-run diff or Markdown export.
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
