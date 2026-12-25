# Resume-Builder

A local, single-user tool that scores a resume the way ATS platforms and resume checkers do, and compares a resume against a job description.

- **ATS check** — parseability, formatting, sections, wording and content rules, each with a pass/fail result and a reason.
- **Resume vs JD match** — keyword, skill, title, education and experience coverage against a pasted job description.
- **Deterministic** — the same resume and JD always produce the same score. No LLM calls in the scoring path.
- **Local only** — no login, no accounts, no data leaves the machine.

## Status

Working. The web app, the scoring engine and the resume updater are implemented; see "Limits" for what is not.

## Run it

```
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m resume_ats serve
```

Then open http://127.0.0.1:8765. The server listens on this machine only.

Command line, without the browser:

```
.venv\Scripts\ats check path\to\resume.pdf
.venv\Scripts\ats match path\to\resume.pdf path\to\jd.txt
.venv\Scripts\python -m pytest
```

## What the app does

| Tab | What it shows |
| --- | --- |
| Overview | Overall, parseability, quality and JD-match scores, the A-D qualification grade, knockout risks and the top fixes. |
| What to fix | Every failed check, ordered by how many points fixing it would add. |
| Keywords | Missing required and preferred keywords with the points each would add, exact-wording mismatches, soft skills, action verbs, and the full keyword table. |
| Update resume | Proposed edits. Tick the ones you want, apply, see the score before and after, and download a clean DOCX or TXT. |
| All checks | The result of every rule, with its basis. |
| What the parser read | Contact, jobs, education and skills as extracted, so you can see what a parser would get wrong. |
| Recruiter search | Boolean searches built from the JD, plus your own, run against the resume. |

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
- The updated resume is rebuilt as a plain single-column document. The original file's styling is not kept.
- Tested on synthetic resumes only (`tests/fixtures/`). Expect parsing mistakes on unusual real layouts; the parser tab shows them.

## Where things are

| Path | What it holds |
| --- | --- |
| `src/resume_ats/` | The application: extraction, parsing, rules, scoring, matching, updater, API server, CLI. |
| `web/` | The browser UI: plain HTML, CSS and JavaScript, no build step. |
| `config/scoring.yaml` | Weights, bands, caps and per-rule overrides. |
| `tests/` | Tests and synthetic fixtures. `scripts/make_fixtures.py` regenerates the PDF fixtures. |
| `docs/BUILD_SPEC.md` | The build specification: rules, scoring formulas, data files, architecture. |
| `data/` | Word lists and dictionaries: action verbs, weak phrases, buzzwords, skills, headings, degrees. |
| `scripts/verify_data.py` | Validates the data files: `python scripts/verify_data.py data` |
| `reports/` | The research report the spec is derived from, with sources. |
| `research_notes/` | Raw research notes per topic, with source URLs. |
