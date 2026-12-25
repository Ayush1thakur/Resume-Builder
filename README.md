# Resume-Builder

A local, single-user tool that scores a resume the way ATS platforms and resume checkers do, and compares a resume against a job description.

- **ATS check** — parseability, formatting, sections, wording and content rules, each with a pass/fail result and a reason.
- **Resume vs JD match** — keyword, skill, title, education and experience coverage against a pasted job description.
- **Deterministic** — the same resume and JD always produce the same score. No LLM calls in the scoring path.
- **Local** — no login, no accounts. Nothing leaves the machine unless you run the optional AI agents, which call Google Gemini.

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

The full resume is not stored, only names, hashes, scores, the edits applied and the lines the AI agents worked on. Open the file with any SQLite tool, for example `sqlite3 output/ats.db "select id, created_at, kind, overall from runs"`.

## LaTeX

- A `.tex` resume is converted to text and scored on what it says. Common resume templates and moderncv are handled; an unknown macro is replaced by its arguments.
- The LaTeX the tool writes uses its own plain single-column template, not your original template. It has not been compiled here (no TeX is installed on the build machine); compile it with pdfLaTeX or Overleaf.
- The page preview is drawn from the text the tool read. It is not a compiled copy of the LaTeX or of your file.

## AI agents

On the Update tab, "Run agents" rephrases your summary and bullets for the pasted job description. The pattern is an
**evaluator-optimizer loop** (also called generator-critic or reflection) run by a central **orchestrator**.

```
              +--------------------- problems found, next round ---------------------+
              v                                                                      |
resume + JD -> Implementation -> hard checks (code) -> Feedback (recruiter view)  -+ |
               rewrites lines    numbers, skills,      Validation (facts only)    -+-> pass? -> proposals -> you tick -> apply
                                 length                ATS scorer (code)          -+
```

- The orchestrator (`agents.py`) is plain code. Feedback and validation run in parallel and do not see each other's opinion.
- A rewrite passes only if every check agrees. A missing verdict counts as a no. The scorer, not a model, measures the ATS score.
- Accepted rewrites are never ticked for you. A job requirement your resume does not show is never written in; it stays under "Keywords from the job".
- Each run makes up to 3 Gemini calls per round (2 rounds by default). One run at a time.
- **Target score**: the scorer (code, not a model) measures the resume before the first call and after each round. If the overall ATS score is already at the target (80 by default, set on "AI settings", 0 = off), no model is called; once a round reaches it, no further round is run.
- **Validation checks three things** for each rewrite: its facts against the original line, its job wording against the job description (a term borrowed from the job must name something the original already shows), and its form against the ATS scorer's measured numbers. All three must pass. The job description is something to check against, never evidence for a claim, and the code guard runs first either way.
- **Run summary**: when a run ends, the panel shows a table of rounds (lines sent, accepted, blocked by code, rejected by review, calls, tokens, time, score after) and says how many rounds were worth their calls.
- **Rounds**: set next to the target score under "When the loop stops". The suggestion there is 2 until you have a few finished runs, then it is the fewest rounds that produced 90% of your accepted rewrites.
- **Slow or overloaded model**: lines go out in batches (6 per call by default), calls ask for low "thinking", and a call gets 90 seconds. A call that times out is tried once more; an overloaded model (429, 5xx) up to three times. After that the call goes to the fallback model (`gemini-3.5-flash-lite` by default). A batch that still gets no answer costs only its own lines, which are tried again next round; the run fails only when every call fails. Each retry is in the log.
- All agents use the one saved key and, by default, the same model. "Use a different model for each agent" on the settings page splits them.

**Setup**: open "AI settings", paste a key from https://aistudio.google.com/apikey, and press "Save and test". The key is kept in the
operating system's credential store (Windows Credential Manager), or read from `GEMINI_API_KEY`. An Antigravity login cannot be
used: its terms forbid using it as a model backend for another app's agent loop.

**Privacy**: only the summary, bullets, job titles and the job description are sent, not the contact section. On the free tier Google may
use them to improve its products and human reviewers may read them; with billing enabled Google does not use them to improve its products.

| Table | One row per | Columns |
| --- | --- | --- |
| `ai_settings` | (single row) | model of each agent, rounds, lines per run, passing score. Not the key. |
| `ai_runs` | agent run | analysis it started from, status, message, hashes, settings used, scores before and after |
| `ai_steps` | agent call | round, agent, model, time, tokens, the agent's answer |
| `ai_suggestions` | resume line | before, after, accepted / rejected / unchanged, reason, review score, score change, attempts, the update run that applied it |
| `ai_events` | log entry of an agent run | time, level, agent, round, message: every call, check and decision in order |
| `format_runs` | layout design | who chose it (agent, rules or default), visual score before and after, pages, font, sizes, margins, section order, every plan tried and why it was refused |

### Logs

- **In the app**: the agent panel shows the run's log live: each model call with its time and tokens, each line blocked, accepted or rejected with the reason, each score the scorer measured, and why the run stopped.
- **On disk**: `output/ats.log` (next to the database, rotated at 1 MB) and the server's console get one line per API request and per agent event. The Gemini key is never logged.

### Guardrails of the rewriting agents

The hard checks in `guard()` run before any model reviews a rewrite, and a rewrite they refuse is never accepted, whatever the
reviewing agents say. They refuse: a changed, dropped or added number or unit (40k to 40 million, 35% to 35x); a new tool, skill,
acronym, employer or other name; a new link, email or phone number; a new claim of leadership, ownership, quantity or result
("led", "owned", "twelve", "award-winning"); LaTeX or line breaks; a line much longer or much shorter than the original. A review
score that is missing, not a number, or not finite fails. Text inside the resume or job description is sent as data, and an
instruction hidden in it cannot change these checks. `tests/test_guardrails.py` plays a lying writer with reviewers that approve
everything, and asserts nothing invented gets through.

### Format agent: how the resume looks

"Layout and look" on the Update tab scores how the uploaded file looks (0-100, from the measured layout: columns, fonts, sizes,
margins, tables, images, section order, length) and designs a layout that fixes it.

```
layout facts + outline --> rules plan ----------+
(no resume text)           format agent plan ---+--> validate (code) --> build DOCX --> read it back --> same words? same sections?
                                 ^                   allowed fonts,                                       no layout faults? score and
                                 |                   sizes, margins                                       pages not worse?
                                 +------------------- problems, next round ---------------------------------- no | yes --> preview --> apply
```

- The format agent runs in the same run as the rewriting agents: "Run agents" rewrites the lines, then designs the layout, under one harness and one log. Its plan falls back to the rules plan, then to the plain default, when it fails the checks. It is not called when the rules layout already scores at or above the target score.
- "Fix the layout without AI" uses rules only and needs no key.
- A plan can set the font (nine standard ones), text size (10-12 pt), margins (0.5-1 in), line spacing, heading style and section order. Anything else in the model's answer is ignored, and values outside the ranges are pulled back in.
- A layout cannot change, add or drop a word: sections move whole, and the file built in the new layout is read back and compared word for word.
- The agent is sent section names and sizes, not the text of the resume or the job description.
- You can change the font, size, margins and heading style yourself before applying; the server validates the style again.

## How a job description is read

- **Ruled out**: "No experience with Rust is required", "we do not use PHP" and "React (not React Native)" name a skill only to exclude it. Such skills are not counted, and the Overview lists them so you can check the reading.
- **Alternatives**: "AWS, Azure or GCP" and "one of: Java, Python, C++" are one requirement, met by any one of them. A plain list ("Python, Java and Scala", "HTML/CSS/JS") still means all of them.
- **Years**: only figures about the candidate's experience count, not "18+ years old" or "10 years of history as a company".
- **Degree**: "Master's preferred; Bachelor's required" is read clause by clause.
- **Stuffing**: when long passages are copied from the JD the overall score is capped at 50, and keyword stuffing halves the JD match, so neither beats the honest resume.
- **Language**: the checks are English-only. A resume in another language gets a warning (LANG-08) instead of a silently wrong score.

## Limits

- 176 of the 184 rules in the spec are registered. Not yet, because each needs a measurement the PDF reader does not take yet (per-font embedding, doubled glyphs, reading order, image positions, per-line weight and italics, split date ranges) or regional marks data: FILE-06, FILE-11, LAY-10, LAY-11, TYP-12, TYP-13, DATE-10, EDU-02. FILE-05 (password-protected file) is handled as a fatal error before the rules run and is not listed as a rule. LANG-02 (spelling) runs only when you add `data/external/wordlist_en.txt`; STUFF-03 is reserved by the spec and always reports "skipped".
- No candidate profile yet, so knockout checks that need one (work authorisation, notice period, salary, relocation) report "could not tell".
- No run-to-run diff or Markdown export. History keeps scores and applied edits, not the full report.
- Scanned (image-only) PDFs are reported as unreadable; there is no OCR.
- The visual score is computed from measurements of the file, not from a picture of it. The page count of a new layout is an estimate from character counts, and the on-screen preview approximates the fonts. Generated LaTeX has not been compiled here (no TeX on this machine); LaTeX has no Calibri or Georgia, so it uses the nearest standard face.
- No live Gemini call has been made from this machine (no key was set): the agents are tested against scripted models, and the request format was checked against Google's documentation.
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
