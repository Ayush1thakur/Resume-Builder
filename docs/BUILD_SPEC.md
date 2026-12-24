# Resume-Builder — Build Specification

| | |
|---|---|
| Spec version | 1.0.0 |
| Status | Ready to implement. No application code exists yet. |
| Audience | An AI coding model or developer who has not read the research. This document is self-contained. |
| Research basis | Five notes files in `research_notes/ATS scoring and resume matching rules/`. Every factual claim about a vendor below comes from those notes and carries its source key. |

**How to read this document.** Sections 1–3 say what to build and what the data looks like. Sections 4–6 give the parsing and matching algorithms. Section 7 is the rule catalogue, which is the heart of the tool. Section 8 gives the scoring formulas. Sections 9–12 cover reports, determinism, tests and the build order. Section 13 lists what is not known.

**Provenance markers used throughout.** Every number in this document is one of:

- **[S: KEY]** — sourced. `KEY` is a source key listed in §13.3 with its URL.
- **[PD]** — project default. This project's own choice. No vendor or study publishes it. It lives in `config/scoring.yaml` and the owner may change it.
- **[S+PD]** — the check itself is sourced, but the numeric threshold is a project default.

No ATS vendor publishes scoring weights. Almost every weight in this document is therefore **[PD]**. This is stated plainly wherever it applies, and the reports the tool generates must say the same.

---

## 1. Purpose, non-goals and grounding

### 1.1 Purpose

Resume-Builder is a local, single-user tool for one person: a software/data candidate in India applying to Indian and global companies. It does two jobs.

1. **ATS check.** It reads a resume file (PDF or DOCX) and reports how well a resume parser would read it and how well the content follows the rules that resume checkers and recruiters apply.
2. **JD comparison.** It compares the resume against a job description (JD) and reports which requirements are covered, which are missing, and what to change.

An *ATS* (applicant tracking system) is the software a company uses to receive applications, parse resumes into fields, let recruiters search and filter candidates, and sometimes grade candidates against a job.

The owner will run the tool repeatedly on successive versions of the resume and compare the reports. The tool must therefore give the same output for the same input, every time.

### 1.2 Fixed requirements

These come from the owner and are not open to reinterpretation.

| # | Requirement |
|---|---|
| R1 | Scores a resume the way ATS platforms, HR tools and resume checkers do. |
| R2 | Compares a resume against a JD. |
| R3 | Fully deterministic. Same inputs and same configuration always give the same output. No LLM call and no network call anywhere in the scoring path. |
| R4 | Runs locally and offline. No login, no accounts, no authentication, no cloud, no telemetry. |
| R5 | Uses deterministic word lists: action verbs ("good words"), weak phrases, buzzwords and the other lists in `data/`. |
| R6 | Produces reports that can be compared across resume versions, and implements all the rules that help a resume get shortlisted. |

### 1.3 Non-goals

- The tool does not predict hiring outcomes. It never prints a "probability of rejection" or "chance of passing the ATS". No data supports such a number (§1.4, finding F2).
- The tool never repeats the claim that "75% of resumes are rejected by ATS". That figure has no traceable study behind it (§1.4, finding F2).
- The tool does not imitate one named ATS product. No vendor publishes enough to do so. It outputs its own clearly defined measures.
- The tool does not rewrite the resume. It reports findings and a fix message for each. Rewriting needs a language model and risks inventing achievements; reviewers observed AI tailoring features adding skills the candidate never listed **[S: TOPTAL, ENH-CMP]**.
- No OCR (optical character recognition). A scanned resume is reported as unreadable, which is what most parsers do with it **[S: AV-10]**.
- No embeddings or semantic similarity in version 1.
- No multi-user features, no database server, no accounts.
- No checking of whether links are alive. That would need the network.
- No spelling or grammar check that needs a language model. A dictionary spelling check is optional (rule `LANG-02`).

### 1.4 What real ATS actually do — the evidence that shapes the design

Each finding below changes a design decision. Source keys resolve to URLs in §13.3.

**F1. There is no single "ATS score".** Publicly documented scoring falls into three mechanically different families **[S: TALEO-PS, SAP-KBA, WD-GR, GH-TM, BH]**:

| Family | Examples | What is scored |
|---|---|---|
| Questionnaire scoring | Oracle Taleo (Required / Asset / Weight, "ACE" alert), SAP SuccessFactors (question Score, Weight, Required Score) | The candidate's *answers to application questions*, not the resume text. |
| AI resume-vs-job grading, shown as coarse buckets | Workday HiredScore (grades A–D), Greenhouse Talent Matching (five labels), SmartRecruiters Winston Match (stars), iCIMS Job Fit (tiers), Ashby (per-criterion met / not met) | The resume against the job's required and preferred qualifications. No vendor publishes the formula. |
| Keyword relevance in recruiter search | Bullhorn (term-frequency score), Taleo, Greenhouse, Lever, Naukri Resdex (boolean search) | Presence of the recruiter's search terms. |

Resume-checker vendors say the same thing. Enhancv states there is "no such thing as an ATS score" **[S: ENH-CHK]**, and Rezi states that real ATS do not give a resume an official score **[S: REZI]**. When one resume is put through several checkers the scores differ by 30–70 points **[S: TOPTAL, ENH-CMP, RJA]**.

*Design consequence:* the tool reports six separately named results (§1.5) instead of one number that pretends to be "the ATS score".

**F2. Automatic rejection is driven by knockout questions, not by formatting.** A *knockout question* is an application-form question whose answer can disqualify a candidate automatically (for example "Are you authorised to work in this country?"). Taleo documents "disqualification questions" **[S: TALEO-PS]**; SuccessFactors documents a "Disqualifier" flag and a "Required Score" below which a candidate is automatically disqualified **[S: SAP-KBA]**; Greenhouse says auto-rejection runs on recruiter-set rules over application answers **[S: GH-BLOG]**. In a small interview study (25 US recruiters, 2025), 23 of 25 said their ATS does not auto-reject for formatting, content or design **[S: ENH-REC]**. The "75% rejected" figure traces to a 2012 sales pitch by a defunct vendor with no published method **[S: IG-75]**. A Harvard Business School survey (2021) found that employers do configure negative filters, and that about half of US companies filter out applicants with an employment gap longer than six months **[S: HBS, HBS-GAZ]**.

*Design consequence:* knockouts are a separate output, never folded into a score. An employment gap longer than six months is a flag. No rejection probability is ever shown.

**F3. Bad layout degrades parsing; it does not reject.** Greenhouse's own list of causes of failed or partial parses includes: file larger than 2.5 MB, image-only uploads, graphics and photos, tables, headers and footers, contact details in a header, footer or text box, multi-column layouts, letter-spaced text, unclear sections, company names without identifying words, and abbreviated job titles **[S: GH]**. Workable gives a similar list **[S: WK]**. The consequence is wrong or missing fields that a recruiter must fix by hand. Textkernel, a parser vendor, reports that its column handling improved well-rendered column resumes from 62% to 90%, and still calls column layouts "a HUGE MISTAKE" **[S: TK-COL, TK-RQ]**.

*Design consequence:* a **Parseability score** built from layout and structure rules, each backed by a vendor document where one exists. Columns are a configurable warning, not an automatic failure.

**F4. Parsers turn the file into plain text, split it into sections by heading text, then extract fields.** Textkernel's published output schema records, for each section, the exact heading text that identified it, or the word `CALCULATED` when the section was inferred without a heading **[S: TK-API]**. Total experience is computed from position date ranges, and "overlapping date ranges are not double-counted" **[S: TK-API]**. Each skill carries months of experience and a last-used date derived from the positions in which it appears **[S: TK-API, RCHILLI]**. Textkernel also publishes a list of "resume quality" codes — a vendor-written list of things that hurt parsing **[S: TK-RQ]**.

*Design consequence:* the resume parser in §4 copies this pipeline shape. A skill that appears only in a Skills list has no dates, so it gets no months of experience; the tool reports where each skill is evidenced.

**F5. Recruiter search is literal.** Taleo, Greenhouse and Lever document boolean search with `AND`, `OR`, `NOT`, quoted exact phrases, parentheses and a trailing `*` wildcard **[S: TALEO-KW, GH-BOOL, LEVER]**. No vendor documents automatic synonym or acronym expansion in standard search. Taleo does not index most punctuation **[S: TALEO-KW]**.

*Design consequence:* a **boolean search simulation** that matches literally, and a rule that both the acronym and the spelled-out form of a term must be present.

**F6. AI graders split the JD into required and preferred qualifications.** Workday HiredScore defines grade A as meeting all basic qualifications and most preferred qualifications with an average match above an unpublished threshold; B as meeting all basic qualifications; C as meeting most but not all; D as not meeting most **[S: WD-GR]**. Workday says C and D candidates "might still be a great fit" and describes no auto-reject **[S: WD-HS]**.

*Design consequence:* splitting the JD into required and preferred is the most important JD-parsing step, and the tool outputs an A–D grade modelled on these definitions.

**F7. The only published match weights are category weights, with no default numbers.** Textkernel's match API takes weights over categories (job titles, skills, education, industries, languages, certifications, management level) that should sum to 1, and uses only the categories supplied **[S: TK-MATCH]**. Jobscan publishes a priority order — hard skills, then education (only when the JD asks for an advanced degree), then job title, then soft skills, then other keywords — and a 75% target, but no numbers **[S: JS-TUT]**. The open-source Resume-Matcher publishes 40/20/15/15/10 over keyword match, skills coverage, job title, section completeness and date consistency **[S: RM]**.

*Design consequence:* the JD match score is a weighted sum over named categories. Categories the JD does not mention are dropped and the rest renormalised. All default weights are **[PD]**.

**F8. Naive scorers reward keyword stuffing.** A resume stuffed with 41 terms rose from 49 to 82 in one scanner **[S: RJA]**. The same test found scanners pulling "keywords" from benefits and location boilerplate and treating JD headings as job titles **[S: RJA]**.

*Design consequence:* the JD parser excludes boilerplate sections, never takes the job title from a heading, and discounts skills that appear only in a skills list. Hidden text is detected and excluded from matching.

### 1.5 The six outputs

| # | Output | Range | Needs a JD | Defined in |
|---|---|---|---|---|
| 1 | **Parseability score** — will a parser read the file correctly? | 0–100 | No | §8.2 |
| 2 | **Resume quality score** — content, wording and structure | 0–100 | No | §8.2 |
| 3 | **JD match score** — weighted coverage of the JD by category | 0–100 | Yes | §8.3 |
| 4 | **Qualification coverage** — required vs preferred, with an A–D grade | A / B / C / D | Yes | §8.4 |
| 5 | **Knockout flags** — binary checks a screening form would apply | pass / fail / unknown each | Yes (two work without) | §8.5 |
| 6 | **Recruiter search simulation** — would literal boolean queries find this resume? | hit / miss per query and per term | Yes, or user-supplied queries | §8.6 |

A headline **overall** number is also shown. It is defined as a fixed formula over outputs 1–3 (§8.7) and is always displayed next to its formula.

### 1.6 Glossary

| Term | Meaning in this document |
|---|---|
| JD | Job description: the text of a job posting. |
| Parser | Software that converts a resume file into structured fields (name, employers, dates, skills). |
| Hard skill | A technical or tool skill that can be looked up in a dictionary: Python, PostgreSQL, Docker. |
| Soft skill | An interpersonal trait: communication, teamwork. Listed in `data/soft_skills.json`. |
| Canonical skill | The one preferred spelling of a skill. Aliases map to it: "JS" → "JavaScript". |
| Surface form | The exact text as written in a document: "Postgres", "postgresql" and "PostgreSQL" are three surface forms of one canonical skill. |
| Bullet | A list item under a job or project, normally starting with a bullet glyph. |
| Entry | One job, one degree or one project inside a section. |
| Rule | One deterministic check with a stable ID, for example `LAY-01`. |
| Rule result | The outcome of running one rule on one resume. |
| Finding | One piece of evidence inside a rule result: the offending text and where it is. |
| Profile | A named bundle of configuration overrides. There are two kinds: region and strictness (§2.6). |
| `as_of` date | The reference date used wherever the resume says "Present". It is an explicit input (§10). |
| Career stage | `fresher` or `experienced`, computed from total months of experience (§4.13). |

---

## 2. Architecture

### 2.1 Stack (decided)

| Concern | Choice | Notes |
|---|---|---|
| Language | Python 3.11 or newer | |
| PDF extraction | `pdfplumber` (MIT; built on `pdfminer.six`) | Exposes per-character font name, size, fill colour and position, plus images, rectangles, lines and table finding **[S: PDFP]**. |
| PDF second opinion | `pypdf` | Used only for the reading-order cross-check (`LAY-10`) and as a fallback encryption probe. If it fails to import, the cross-check is skipped. |
| DOCX extraction | `python-docx`, plus direct reads of the DOCX zip XML with the standard-library `zipfile` and `xml.etree` | `python-docx` does not surface text boxes; the raw XML does. |
| Fuzzy matching | `rapidfuzz` (MIT) | Suggestions only. Never gives score credit (§6.8). |
| Stemming | `snowballstemmer` (pure Python, English Snowball / Porter2) | For non-dictionary keywords only (§6.7). |
| Config | `PyYAML`, safe loader only | |
| CLI | `argparse` from the standard library | |
| Server | `fastapi`, `uvicorn`, `python-multipart` | Bound to `127.0.0.1` only. |
| HTML rendering | `jinja2` with autoescape on | Report templates. |
| Web UI | Static HTML, CSS and plain JavaScript served by the FastAPI app | No build step, no CDN, no external fonts or scripts. |
| Tests | `pytest`, `hypothesis` | Dev dependencies. |
| Fixture generation | `reportlab` and `python-docx` | Dev dependencies, used only by `scripts/make_fixtures.py`. |

**Forbidden:**

- `PyMuPDF` / `fitz`. It is AGPL or commercial **[S: PYMUPDF]**. The repository is public, so linking it would impose AGPL on the project.
- Copying code from OpenResume. Its licence was not confirmed in research and may be AGPL. Its *ideas* are re-implemented in §4 from the public write-up **[S: OR]**.
- Any LLM, embedding model or network client in `src/`.
- Lightcast Open Skills data in the repository. Its terms are non-commercial and internally inconsistent **[S: LIGHTCAST]**.

Dependency licences other than pdfplumber, RapidFuzz and PyMuPDF were not confirmed from primary pages during research (§13.1). The implementer must check each licence when pinning versions in milestone M0.

### 2.2 Repository layout

```text
Resume-Builder/
├── pyproject.toml                # package metadata, pinned dependencies, console script "ats"
├── requirements.lock             # fully pinned lockfile with hashes (pip-tools or uv export)
├── README.md
├── .gitignore                    # already ignores /resumes/, /jds/, /output/, *.pdf, *.docx
├── config/
│   ├── scoring.yaml              # every weight, threshold and rule setting (§8.9)
│   └── candidate_profile.example.yaml   # template for knockout answers (§8.5)
├── data/                         # word lists and dictionaries (written separately; §2.5)
│   ├── action_verbs.json
│   ├── weak_phrases.json
│   ├── buzzwords.json
│   ├── section_headings.json
│   ├── skill_aliases.json
│   ├── soft_skills.json
│   ├── tech_term_casing.json
│   ├── ats_safe_fonts.json
│   ├── degrees.json
│   └── external/                 # gitignored; built by scripts/fetch_taxonomies.py
├── docs/
│   └── BUILD_SPEC.md             # this file
├── scripts/
│   ├── fetch_taxonomies.py       # the only code allowed to touch the network (§2.5.3)
│   └── make_fixtures.py          # builds synthetic test resumes
├── src/resume_ats/
│   ├── __init__.py               # __version__
│   ├── cli.py                    # argument parsing; the only place the system clock may be read
│   ├── server.py                 # FastAPI app
│   ├── config.py                 # load, validate and overlay profiles; compute config hash
│   ├── datafiles.py              # load and validate data/*.json; compute data hashes
│   ├── models.py                 # dataclasses for every schema in §3
│   ├── normalize.py              # text normalisation (§6.1)
│   ├── tokenize.py               # symbol-preserving tokenizer (§6.2)
│   ├── extract/
│   │   ├── pdf.py                # pdfplumber wrapper → RawDocument
│   │   ├── docx.py               # python-docx + raw XML → RawDocument
│   │   ├── text.py               # .txt / pasted text → RawDocument
│   │   └── layout.py             # columns, tables, images, zones, fonts, hidden text
│   ├── parse/
│   │   ├── lines.py              # words → lines, reading orders
│   │   ├── sections.py           # heading detection and section assignment
│   │   ├── contact.py            # name, email, phone, links, location
│   │   ├── dates.py              # date tokens, ranges, month arithmetic, gaps
│   │   ├── entries.py            # experience / education / project entries
│   │   ├── bullets.py            # bullet detection and per-bullet features
│   │   └── resume.py             # orchestrates the above → ParsedResume
│   ├── jd/
│   │   ├── parse.py              # JD segmentation, title, years, degree
│   │   └── weights.py            # term weighting
│   ├── match/
│   │   ├── trie.py               # token-level longest-match trie
│   │   ├── skills.py             # skill detection with context rules
│   │   ├── keywords.py           # residual keyword extraction, stem matching
│   │   ├── title.py              # job-title alignment
│   │   └── boolean.py            # boolean query parser and evaluator
│   ├── rules/
│   │   ├── registry.py           # rule registration, ordering, execution
│   │   ├── file.py  layout.py  typography.py  sections.py  contact.py  dates.py
│   │   ├── length.py  bullets.py  impact.py  wording.py  conventions.py  integrity.py
│   │   └── jdmatch.py  knockout.py  search.py
│   ├── scoring/
│   │   ├── engine.py             # parseability and quality scores
│   │   ├── jdscore.py            # JD match score
│   │   ├── grade.py              # qualification coverage and A–D grade
│   │   └── overall.py            # overall formula, bands, ceilings
│   └── report/
│       ├── build.py              # assembles the Report object
│       ├── markdown.py  html.py  diff.py
│       └── templates/            # jinja2 templates, inline CSS
├── web/
│   ├── index.html  app.js  style.css
├── tests/
│   ├── fixtures/                 # synthetic resumes and JDs (§11.1)
│   ├── golden/                   # expected report JSON
│   └── test_*.py
├── resumes/   jds/   output/     # gitignored working folders for the owner's real files
└── research_notes/   reports/    # research material (reports/ holds the research report, not tool output)
```

`reports/` already exists in the repository and holds the research report. Tool output therefore goes to `output/`, which is already gitignored.

### 2.3 Module responsibilities and data flow

Every function in `src/resume_ats/` outside `cli.py` and `server.py` is a pure function of its arguments. None of them reads the clock, the environment, the network or a random source.

```text
resume file ──► extract/* ──► RawDocument ──► parse/resume.py ──► ParsedResume ─┐
                                   │                                             │
                                   └──► extract/layout.py ──► LayoutFacts ───────┤
                                                                                 ├─► rules/registry.py ─► RuleResult[]
JD text ─────► jd/parse.py ──► ParsedJD ──► match/* ──► MatchResult ─────────────┤                           │
                                                                                 │                           ▼
config/scoring.yaml + profiles ──► EffectiveConfig ──────────────────────────────┤                    scoring/* ─► Scores
data/*.json ──► DataBundle (with hashes) ────────────────────────────────────────┘                           │
                                                                                                             ▼
                                                                                     report/build.py ─► Report (JSON)
                                                                                                             │
                                                                              report/markdown.py, html.py, diff.py
```

| Stage | Input | Output | Notes |
|---|---|---|---|
| Extract | File bytes | `RawDocument`: characters, words, images, rectangles, link annotations, fonts, metadata | No interpretation. Hidden text is tagged here and excluded from every later text view. |
| Layout | `RawDocument` | `LayoutFacts`: columns, tables, zones, margins, fonts, colours | §4.2–§4.4 |
| Parse resume | `RawDocument`, `LayoutFacts`, data, `as_of` | `ParsedResume` | §4.5–§4.13 |
| Parse JD | JD text, data | `ParsedJD` | §5 |
| Match | `ParsedResume`, `ParsedJD`, data | `MatchResult` | §6 |
| Rules | All of the above, `EffectiveConfig` | One `RuleResult` per enabled rule | §7 |
| Score | `RuleResult[]`, `MatchResult`, `EffectiveConfig` | `Scores` | §8 |
| Report | Everything | `Report` | §9 |

The top-level library API is two functions:

```python
def check_resume(resume_bytes: bytes, filename: str, *, as_of: date,
                 config: EffectiveConfig, data: DataBundle) -> Report: ...

def match_resume(resume_bytes: bytes, filename: str, jd_text: str, *, as_of: date,
                 config: EffectiveConfig, data: DataBundle,
                 candidate_profile: CandidateProfile | None = None,
                 user_queries: list[str] | None = None,
                 excluded_keywords: list[str] | None = None) -> Report: ...
```

`match_resume` returns a report that contains everything `check_resume` returns plus the JD-dependent outputs.

### 2.4 Interfaces

#### 2.4.1 CLI

The console script is named `ats`.

```text
ats check  RESUME            [common options]
ats match  RESUME JD         [common options] [--queries FILE] [--exclude-keyword TERM]...
                             [--candidate-profile FILE]
ats parse  RESUME            [--as-of DATE] [--json]         # dump ParsedResume: "what the parser sees"
ats parse-jd JD              [--json]                        # dump ParsedJD
ats search RESUME "QUERY"    [--mode literal|punct_stripped|related_terms|all]
ats diff   REPORT_A REPORT_B [--format md,html,json] [--out DIR]
ats history [RESUME_STEM]                                    # list earlier runs from output/index.jsonl
ats rules  [--json] [--category NAME]                        # print the rule catalogue with effective settings
ats config show [--region R] [--strictness S]                # print the effective config after overlays
ats config validate [--config FILE]
ats data verify                                              # schema-check data/*.json and print hashes
ats serve  [--port 8765]                                     # start the local web UI
```

Common options:

| Option | Default | Meaning |
|---|---|---|
| `--region` | `india_private` | `india_campus`, `india_private` or `global` (§2.6) |
| `--strictness` | `strict` | `strict` or `lenient` (§2.6) |
| `--stage` | `auto` | `auto`, `fresher` or `experienced`; overrides the computed career stage |
| `--as-of YYYY-MM-DD` | today's local date | Reference date for "Present". The CLI is the only place that reads the clock. The value used is stamped in the report. |
| `--config FILE` | `config/scoring.yaml` | |
| `--data-dir DIR` | `data/` | |
| `--out DIR` | `output/` | Reports are written under `<out>/<resume_stem>/<as_of>_<run_id>/`. |
| `--format` | `json,md,html` | Comma-separated subset. |
| `--label TEXT` | none | A free-text label for this resume version, shown in reports and diffs. |
| `--fail-under N` | none | Exit with code 3 if the overall score is below `N`. |
| `--quiet` | off | Print only the output path. |

`JD` is a path to a `.txt` or `.md` file, or `-` to read standard input.

Exit codes: `0` success; `1` usage or I/O error; `2` the resume could not be read at all (unsupported type, encrypted, or no text layer); `3` `--fail-under` not met.

Console output of `ats check` and `ats match` is a short summary: the scores, the grade, the count of findings by severity, the top five fixes and the report paths.

#### 2.4.2 Local HTTP API

The server binds to `127.0.0.1` only. It has no authentication, sets no cookies and makes no outbound requests. Security requirements are in §10.3.

| Method and path | Body | Returns |
|---|---|---|
| `GET /api/health` | — | `{"status":"ok","tool_version":"..."}` |
| `GET /api/meta` | — | Tool, config and data versions and hashes; profile names; list of loaded external taxonomies |
| `POST /api/check` | multipart: `resume` (file), `region`, `strictness`, `stage`, `as_of`, `label` | `Report` JSON; also saved to `output/` |
| `POST /api/match` | multipart: as above plus `jd_text`, optional `queries` (newline-separated), `excluded_keywords` (JSON array) | `Report` JSON; also saved |
| `POST /api/parse` | multipart: `resume`, `as_of` | `ParsedResume` JSON |
| `POST /api/parse-jd` | JSON `{"jd_text": "..."}` | `ParsedJD` JSON |
| `POST /api/search` | multipart: `resume`, `query`, `mode` | Search result (§3.6) |
| `GET /api/reports` | — | Run index: id, resume stem, label, as_of, scores |
| `GET /api/reports/{run_id}` | — | `Report` JSON |
| `GET /api/reports/{run_id}/report.md` and `/report.html` | — | Rendered report |
| `DELETE /api/reports/{run_id}` | — | Deletes that run's folder |
| `POST /api/diff` | JSON `{"a": run_id, "b": run_id}` | `DiffReport` JSON (§9.5) |
| `GET /api/rules` | — | Rule catalogue with effective settings |
| `GET /api/config` | query: `region`, `strictness` | Effective config |
| `GET /` and static paths | — | Web UI files from `web/` |

If `as_of` is omitted the server uses the server machine's local date and returns it in the report.

#### 2.4.3 Web UI screens

The UI is one static page with client-side view switching. It needs no build step.

| Screen | Contents |
|---|---|
| **New run** | Drop zone for the resume (PDF or DOCX). Optional JD text box. Region, strictness, stage and `as_of` controls. Optional label. Optional boolean queries box. A Run button. |
| **ATS check report** | Score header (Parseability, Quality, Overall with formula). Category sub-score bars. Prioritised fix list. Rule results grouped by category with pass / warn / fail filters. Each finding shows the evidence text, its page and line, the measured value, the threshold and the fix. |
| **Parser view** | "What the parser sees": the extracted plain text in reading order, side by side with the parsed fields (contact, sections with their heading status, each entry with title, company, dates and months). Lines that belong to no section are highlighted. Hidden text, if any, is shown in a separate red panel. |
| **JD match report** | JD match score with category bars and the weights used. Coverage panel with the A–D grade. Knockout flags. Keyword table (§9.3). Search simulation results. Fix list sorted by score gain. |
| **Search simulator** | A query box. Shows hit or miss for each of the three matching modes and highlights matched terms in the resume text. |
| **History and compare** | Table of earlier runs. Select two to open the diff view: score deltas, rules fixed, rules newly failing, keywords gained and lost. |
| **Rules and config** | Read-only table of every rule with its effective severity, points and source. The effective config as YAML. |
| **About** | Tool, config and data versions. The honest-framing statement from §9.1. Attribution text for any external taxonomy that is loaded (§2.5.3). |

### 2.5 Data files

#### 2.5.1 Curated files (committed, written separately)

These nine files already exist in `data/`, and `data/README.md` documents them. The implementer must not recreate them. The table shows the required fields; the optional fields the files also carry are listed under "Reconciliation" in §2.5.2. `datafiles.py` validates each file on load and fails with a clear message when a file is missing or malformed.

| File | Schema | Used by |
|---|---|---|
| `data/action_verbs.json` | `{"version":1,"categories":{"<category>":["verb",...]}}` | Bullet opener checks (§4.12), `LANG-03`, `VERB-*` |
| `data/weak_phrases.json` | `{"version":1,"items":[{"phrase":"responsible for","severity":"high\|medium\|low","replacements":["led","managed"],"weak_unless_metric":false}]}` | `WORD-01` |
| `data/buzzwords.json` | `{"version":1,"items":[{"phrase":"team player","category":"cliche\|filler\|vague_quantifier","severity":"..."}]}` | `WORD-02`, `WORD-03`, `WORD-04` |
| `data/section_headings.json` | `{"version":1,"sections":{"experience":{"standard":["Work Experience",...],"avoid":["Where I've Been",...]}}}` | Section detection (§4.6), `SEC-02` |
| `data/skill_aliases.json` | `{"version":1,"skills":[{"canonical":"JavaScript","aliases":["JS","Javascript"],"type":"hard","requires_context":false}]}` | Skill matching (§6) |
| `data/soft_skills.json` | `{"version":1,"skills":["communication",...]}` | JD soft-skill matching, `SKL-03`, `SKL-05` |
| `data/tech_term_casing.json` | `{"version":1,"terms":{"javascript":"JavaScript"}}` | `CASE-01`, `CASE-02` |
| `data/ats_safe_fonts.json` | `{"version":1,"fonts":["Arial",...]}` | `TYP-01` |
| `data/degrees.json` | `{"version":1,"degrees":[{"canonical":"Bachelor of Technology","aliases":["B.Tech","BTech","B. Tech"],"level":"bachelor"}]}` | Degree extraction (§4.11, §5.5), `KO-02` |

#### 2.5.2 How the code interprets these files

The schemas above are fixed. The following reading rules remove every ambiguity the schemas leave open.

- **Verbs** in `action_verbs.json` are stored in past tense ("Led", "Managed"), as the published lists are. The code generates the other forms (§4.12.2). A verb may appear in more than one category. Category names are free text; the code gives special meaning only to categories whose name contains `leadership` or `management` (rule `VERB-06`).
- **Weak phrases** are matched case-insensitively as whole-token sequences. `weak_unless_metric: true` means the phrase counts as weak only in a bullet that contains no metric (§4.12.4). This resolves the conflict between sources that list "Assisted", "Managed" and "Handled" as strong verbs and sources that list them as weak or overused **[S: MIT-V, JS-W, BU]**.
- **Buzzword** `severity` takes the same three values as weak phrases: `high`, `medium`, `low`. An unknown value is treated as `low`.
- **Section keys** in `section_headings.json` that the code relies on: `summary`, `experience`, `education`, `skills`, `projects`, `certifications`, `awards`, `publications`, `languages`, `volunteer`, `interests`, `references`, `declaration`, `personal_details`. A key that is absent simply never matches. Any other key present in the file is accepted and treated as section type `other`.
- **Skill `type`**: the value `soft` means soft skill; `certification` means certification; every other value, including `hard`, is treated as a hard skill.
- **`requires_context: true`** marks a skill whose name collides with an ordinary word or letter (C, R, Go, Swift, Spring). Such a skill matches only under the context rules of §6.4.
- **Degree `level`** values the code ranks: `diploma` < `associate` < `bachelor` < `master` < `doctorate`. The values `secondary` (class 10) and `higher_secondary` (class 12) are recognised for the India education rules and ignored for JD degree matching. Any other value is ignored for ranking.
- Every file's `version` field and SHA-256 hash are stamped into each report (§9.6).

**Reconciliation with the delivered files.** The files were finished after the rest of this specification was drafted. Where this list differs from any other section, this list wins.

- **Section keys.** The files also contain `contact`, `internships`, `positions_of_responsibility` and `extracurricular`. Do not treat these as `other`. Parse `internships` as `experience`, with every entry marked as an internship. Treat `positions_of_responsibility` and `extracurricular` as `volunteer`; they add no experience months. `contact` maps to the contact block. There is no `declaration` key: a line whose normalised text is `declaration` is recognised in code as section type `declaration`, checked before the dictionary.
- **Certifications.** Every entry in `skill_aliases.json` has `type: "hard"`. An entry with `category: "certification"` is a certification, and this takes precedence over `type`. Soft skills come only from `soft_skills.json`.
- **Context rules.** For a skill with `requires_context: true`, only the aliases in its `ambiguous_aliases` array need the checks of §6.4. Its other aliases ("golang", "apache spark") match anywhere. Its `context_hint` words are added to the context cues that §6.4 takes from `scoring.yaml`.
- **Verb forms.** Use the `lemmas` object in `action_verbs.json` (`base`, `present`, `gerund` per past-tense verb) and `british_variants` to build `FORMS`. Generate forms by rule (§4.12.2) only for a verb that has no `lemmas` entry.
- **Verb categories.** The category names are fixed. `VERB-06` uses `leadership`; there is no `management` category.
- **Buzzwords inside skills.** Run skill matching first, and ignore a buzzword hit that lies inside a matched skill ("dynamic" in "dynamic programming").
- **Fonts.** `ats_safe_fonts.json` also has a `risky` array. A font in `risky` is a warning under `TYP-01`, as is a font in neither list; the decorative-font failure is unchanged.
- **Degrees.** There is no `associate` level in the data yet. Short aliases ("ba", "ms", "pg") match only in an education section or a JD requirement sentence.
- **Validation.** `scripts/verify_data.py data` already checks schemas, duplicates and alias collisions. `ats data verify` should reuse its checks.

#### 2.5.3 External taxonomies (downloaded, never committed)

Two public taxonomies can widen the hard-skill dictionary. They are optional. With no external data the tool works from `skill_aliases.json` alone.

| Taxonomy | Version found in research | Licence | What is used |
|---|---|---|---|
| O*NET | 31.1 **[S: ONET]** | Creative Commons Attribution 4.0 **[S: ONET]** | The "Software Skills" file (31,821 rows, one row per occupation × technology; in the 30.x series the file was named "Technology Skills") |
| ESCO | v1.2.1 **[S: ESCO]** | Free reuse with attribution, under Commission Decision 2011/833/EU (seen through a secondary source) **[S: ESCO-DH]** | `skills_en.csv` and `digitalSkillsCollection_en.csv` (1,201 digital skills and knowledge concepts) |

`scripts/fetch_taxonomies.py` is the only code in the repository that may use the network. It is never imported by `src/`. Its behaviour:

1. It runs only when the owner invokes it by hand. It prints each URL it will contact and asks for confirmation unless `--yes` is given.
2. **O*NET.** It downloads the release archive from a URL held in a constant at the top of the script. The direct download URL was not captured in research; the implementer must take it from the O*NET database page **[S: ONET]** and pin the release number. Because file names changed between the 30.x and 31.x series, the loader accepts only the pinned release and fails clearly on any other.
3. **ESCO.** The official download requires accepting a privacy statement and giving an email address **[S: ESCO-DL]**. The script therefore does not download ESCO. It reads a zip the owner has placed at `data/external/_downloads/esco_v1.2.1_en.zip`, and prints instructions when the file is absent. The ESCO column names were not confirmed in research; the script must read the header row and fail clearly if `preferredLabel` and `altLabels` are not found.
4. It converts each source into a compact file in the `skill_aliases.json` schema with one extra field `"source"`: `data/external/onet_software_skills.json` and `data/external/esco_digital_skills.json`. O*NET rows are deduplicated by case-folded technology name. Output arrays are sorted by case-folded `canonical`, so the build is reproducible.
5. It writes `data/external/MANIFEST.json` with, for each file: source name, release version, source URL, licence, the attribution text below, the SHA-256 of the source archive and the SHA-256 of the derived file.
6. It never writes outside `data/external/`. That folder must be added to `.gitignore`.

Required attribution text. Show it in `README.md` and on the About screen whenever the corresponding file is loaded:

- O*NET: "This tool includes information from the O*NET 31.1 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license (https://creativecommons.org/licenses/by/4.0/). O*NET® is a trademark of USDOL/ETA. The data has been modified: deduplicated and reduced to technology names." **[S: ONET]**
- ESCO: "This tool uses the ESCO classification of the European Commission (v1.2.1). The data has been modified: reduced to English digital-skill labels." The exact required wording was seen only through a secondary source; confirm it on the ESCO site before publishing a build that bundles derived ESCO data (§13.1).

How external entries are used:

- They are loaded after the curated file. A curated entry always wins when names collide.
- Every external single-token entry is treated as `requires_context: true`, because O*NET contains product names that are ordinary words ("Access", "Word", "Excel").
- External entries can raise a JD term from "other keyword" to "hard skill". They never supply aliases for scoring unless the source lists them (ESCO `altLabels`).
- Loading or not loading external data changes results. Reports stamp which external files were loaded and their hashes. Two reports made with different data hashes are flagged as not directly comparable in the diff view (§9.5).

### 2.6 Profiles

Sources disagree on several conventions. Each disagreement is a configuration choice, not a hard-coded rule.

**Region profile** — which conventions apply:

| Value | Use for | Main effects |
|---|---|---|
| `india_campus` | Campus placements, government and public-sector applications in India | The traditional "Personal Details" block, declaration and class 10 / class 12 marks are allowed. One page is expected. Education-first section order. |
| `india_private` (default) | Private-sector companies in India | Photo, date of birth, marital status, father's name and declaration are flagged. `+91` is expected on the phone number. |
| `global` | Companies outside India, and multinationals | The same personal-data rules as `india_private` at higher severity. A country code is required on the phone number. Currency advice prefers USD. |

**Strictness profile** — how severely parse risks count:

| Value | Meaning |
|---|---|
| `strict` (default) | Assume an older or literal parser and a recruiter who searches with exact terms. Columns, tables, year-only dates and stem-only keyword matches are penalised fully. |
| `lenient` | Assume a modern parser. Columns and simple tables are low-severity warnings. Word variations count as full keyword matches, which is how Jobscan has scored since October 2023 **[S: JS-OCT]**. |

**PDF versus DOCX is an advisory, not a scored rule.** Workable prefers Word **[S: WK]**, several career sources prefer PDF **[S: SCU, JS-M]**, and Greenhouse treats both as valid documents **[S: GH]**. The tool reports the file type and prints the advisory text of rule `FILE-10`. It deducts nothing.

The catalogue in §7 has a "Profiles" column showing exactly which rules each profile changes. Profiles are implemented as overlays in `config/scoring.yaml` (§8.9).

---

## 3. Data models

All models are plain dataclasses in `models.py`, serialised to JSON with keys in the order shown. Optional fields are serialised as `null`, never omitted. Lists that have no natural document order are sorted as stated in §10.1. Types use Python annotation syntax.

### 3.1 Shared types

```python
Severity   = Literal["critical", "high", "medium", "low", "info"]
Status     = Literal["pass", "warn", "fail", "info", "na", "skipped", "unknown"]
#  pass    : rule satisfied
#  warn    : partly violated; partial deduction
#  fail    : violated
#  info    : advisory only; the rule never deducts points
#  na      : not applicable to this input (e.g. a DOCX-only rule on a PDF; a JD rule with no JD)
#  skipped : could not be evaluated (optional data missing, extractor cannot expose the property)
#  unknown : knockout rules only — the answer is not on the resume and no candidate profile supplied it

SectionType = Literal["contact", "summary", "experience", "education", "skills", "projects",
                      "certifications", "awards", "publications", "languages", "volunteer",
                      "interests", "references", "declaration", "personal_details", "other"]

@dataclass
class Location:
    page: int | None          # 1-based; None for DOCX and text input
    line: int | None          # 0-based index into ParsedResume.lines
    bbox: list[float] | None  # [x0, top, x1, bottom] in PDF points, origin top-left; None if unknown
    section: SectionType | None
    entry_id: str | None      # e.g. "exp-0", "edu-1", "proj-2"
    char_start: int | None    # offsets within the line text
    char_end: int | None

@dataclass
class YearMonth:
    year: int
    month: int                         # 1–12; set by the defaulting rule when the source had no month
    precision: Literal["month", "year"]
    raw: str                           # exact source text, e.g. "Mar 2023", "2021", "Present"
    is_present: bool                   # True when the source text was an open-ended token
    format_class: str                  # see §4.9.2
```

### 3.2 `ParsedResume`

```python
@dataclass
class ParsedResume:
    source: SourceInfo
    layout: LayoutFacts
    text: TextViews
    lines: list[Line]
    sections: list[Section]
    contact: Contact
    summary: Summary | None
    experience: list[ExperienceEntry]      # document order
    education: list[EducationEntry]        # document order
    projects: list[ProjectEntry]
    certifications: list[str]              # one string per line in the section
    skills_section: SkillsSection | None
    skills_found: list[SkillEvidence]      # sorted by case-folded canonical name
    derived: Derived

@dataclass
class SourceInfo:
    filename: str                 # base name only, never a directory path
    sha256: str                   # of the file bytes
    extension: str                # ".pdf", ".docx", ".txt"
    size_bytes: int
    page_count: int | None
    page_count_source: Literal["pdf", "docx_app_xml", "estimated", "none"]
    page_size_pt: list[float] | None       # [width, height] of page 1
    is_encrypted: bool
    pdf_metadata: dict[str, str]           # Title, Author, Creator, Producer only
    extractor: str                         # e.g. "pdfplumber 0.11.8"

@dataclass
class LayoutFacts:
    columns_per_page: list[int]            # column count per page
    column_gutters: list[list[float]]      # per page: gutter centre x positions in points
    tables: list[TableFact]                # page, bbox, rows, cols, nested, is_simple_grid, in_section
    images: list[ImageFact]                # page, bbox, area_fraction, in_top_fifth_of_page_1
    text_box_count: int | None             # DOCX only; None for PDF
    bar_like_rects: int
    curve_count: int
    horizontal_rules: int
    header_footer_text: list[ZoneText]     # zone ("header"|"footer"), page, text, has_contact, repeated
    fonts: list[FontFact]                  # family, raw_names, char_share, sizes, embedded, has_tounicode
    body_font_size: float | None           # modal size weighted by characters
    min_font_size: float | None            # smallest size among runs of 10 or more visible characters
    text_colors: list[ColorFact]           # rgb, char_share, contrast_ratio
    margins_in: dict[str, float] | None    # left, right, top, bottom in inches
    hidden_text: list[HiddenText]          # reason, text, page, bbox
    tiny_text: list[HiddenText]
    rotated_char_count: int
    duplicate_char_ratio: float            # overprinted characters removed by de-duplication ÷ all
    garbled: GarbleFact                    # cid_tokens, replacement_chars, pua_chars, question_in_word, ratio
    ligature_chars: int
    link_annotations: list[LinkAnnot]      # page, bbox, uri, visible_text
    reading_order_similarity: dict[str, float | None]   # "naive_vs_stream", "naive_vs_pypdf"
    letter_spaced_runs: list[str]

@dataclass
class TextViews:
    layout: str     # column-aware reading order; the text every parser stage and rule works on
    naive: str      # row-major order: top to bottom, left to right across the full page width
    stream: str     # PDF content-stream order; "" for DOCX
    pypdf: str | None

@dataclass
class Line:
    index: int
    page: int | None
    text: str
    x0: float | None; x1: float | None; top: float | None; bottom: float | None
    font: str | None              # dominant family on the line
    size: float | None            # dominant size
    bold: bool; italic: bool; all_caps: bool
    is_bullet: bool
    bullet_glyph: str | None
    section: SectionType
    entry_id: str | None
    role: Literal["heading", "entry_header", "bullet", "bullet_continuation", "paragraph",
                  "contact", "blank", "unassigned"]

@dataclass
class Section:
    type: SectionType
    heading_text: str             # exact heading text, or "CALCULATED" when inferred without a heading
    heading_status: Literal["standard", "avoid", "contested", "unknown", "calculated"]
    heading_inline: bool          # True when heading and content share one line ("Skills: Python")
    first_line: int
    last_line: int
    word_count: int

@dataclass
class Contact:
    name: str | None
    name_line: int | None
    headline: str | None          # job-title line directly under the name, if any
    emails: list[str]
    phones: list[Phone]           # raw, digits, e164 | None, country ("IN" | "other" | None), has_country_code
    location: str | None
    location_is_street_address: bool
    links: list[Link]             # kind ("linkedin"|"github"|"portfolio"|"other"), url, visible_text, from_annotation_only
    contact_block_last_line: int

@dataclass
class Summary:
    text: str; word_count: int; sentence_count: int; line_count: int
    has_bullets: bool; flesch_reading_ease: float | None

@dataclass
class ExperienceEntry:
    id: str                        # "exp-0", "exp-1", ... in document order
    title: str | None
    company: str | None
    location: str | None
    start: YearMonth | None
    end: YearMonth | None
    is_current: bool
    employment_type: Literal["full_time", "internship", "contract", "freelance", "unspecified"]
    months: int | None             # inclusive month count for this entry alone
    header_lines: list[int]
    header_signature: str          # e.g. "T|C|D / L"; see §4.10
    date_line_distance: int | None # lines between the title line and the date line
    bullets: list[Bullet]
    paragraph_lines: list[int]     # non-bullet body lines

@dataclass
class EducationEntry:
    id: str
    degree_raw: str | None
    degree_canonical: str | None
    level: str | None
    field: str | None
    institution: str | None
    start: YearMonth | None
    end: YearMonth | None          # graduation or expected graduation
    grade: Grade | None            # raw, value, scale, kind ("cgpa"|"percentage"|"gpa")

@dataclass
class ProjectEntry:
    id: str; name: str | None; start: YearMonth | None; end: YearMonth | None
    tech_line: str | None; bullets: list[Bullet]

@dataclass
class SkillsSection:
    groups: list[SkillGroup]       # label | None, items: list[str]
    items: list[str]               # every item, in document order
    hard_count: int; soft_count: int; unknown_count: int

@dataclass
class Bullet:
    id: str                        # "exp-0-b2"
    text: str                      # glyph removed, continuation lines joined with one space
    location: Location
    word_count: int; char_count: int; rendered_lines: int
    ends_with_period: bool
    opener: Opener                 # token, klass, canonical_verb | None, verb_categories, leading_adverb | None
    tense: Literal["past", "present", "gerund", "third_person", "none"]
    metrics: list[Metric]          # type, text, weight (1.0 for digits, 0.5 for spelled-out numbers)
    metric_weight: float           # max weight over metrics; 0.0 when there are none
    xyz: XYZ                       # x: bool, y: bool, z: bool, score: int (0–3)
    weak_phrases: list[PhraseHit]  # phrase, severity, at_start, char_start, char_end
    buzzwords: list[PhraseHit]
    pronouns: list[str]
    passive_hits: list[str]
    skills: list[str]              # canonical skills matched inside this bullet

@dataclass
class SkillEvidence:
    canonical: str
    type: Literal["hard", "soft", "certification"]
    mentions: list[Mention]        # surface, location, match_kind ("canonical"|"alias")
    count: int
    sections: list[SectionType]    # sorted, unique
    entry_ids: list[str]
    evidence_level: Literal["dated_role", "project", "summary_or_other", "skills_list_only"]
    months_experience: int | None  # union of months of the dated roles that mention it; None if none
    last_used: YearMonth | None    # latest end among those roles

@dataclass
class Derived:
    total_experience_months: int
    total_experience_years: str    # decimal string with one place, e.g. "2.5"
    internship_months: int
    career_stage: Literal["fresher", "experienced"]
    career_stage_source: Literal["computed", "override"]
    gaps: list[Gap]                # after_entry_id, before_entry_id | None, months
    months_since_last_role: int | None
    word_count: int
    bullet_count: int
    experience_bullet_count: int
    quantified_bullet_weight: float
    date_format_classes: list[str]
    field_fill_rate: float         # §4.14
    line_assignment_rate: float    # §4.14
    spelling_variety: Literal["american", "british", "mixed", "none"]
```

### 3.3 `ParsedJD`

```python
@dataclass
class ParsedJD:
    sha256: str                            # of the normalised JD text
    title_raw: str | None
    title_normalised: str | None
    title_source: Literal["label", "first_line", "none"]
    segments: list[JDSegment]              # kind, heading_text, first_line, last_line
    min_years: float | None
    max_years: float | None
    years_source_text: str | None
    per_skill_years: dict[str, float]      # canonical skill → minimum years
    degree_level: str | None               # lowest acceptable level stated
    degree_fields: list[str]
    degree_is_softened: bool               # "or equivalent experience" present
    skills: list[JDSkill]                  # sorted by weight desc, then case-folded canonical
    soft_skills: list[JDSkill]
    other_keywords: list[JDKeyword]        # term, stem, count, weight, segment
    certifications: list[JDSkill]
    knockout_cues: list[KnockoutCue]       # kind, text, line
    has_explicit_requirement_split: bool
    excluded_spans: list[JDSegment]        # boilerplate removed from keyword extraction
    warnings: list[str]

@dataclass
class JDSegment:
    kind: Literal["required", "preferred", "responsibilities", "body", "about", "benefits", "eeo", "title"]
    heading_text: str | None
    first_line: int
    last_line: int

@dataclass
class JDSkill:
    canonical: str
    type: Literal["hard", "soft", "certification"]
    requirement: Literal["required", "preferred", "unspecified"]
    count: int                             # occurrences in non-excluded JD text
    surfaces: list[str]                    # distinct surface forms seen in the JD, sorted
    in_title: bool
    in_first_third: bool
    weight: str                            # decimal string; §5.7
    min_years: float | None
    source_lines: list[int]
```

### 3.4 `MatchResult`

```python
@dataclass
class MatchResult:
    skills: list[SkillMatch]               # one per JD hard skill and certification, JD order
    soft_skills: list[SkillMatch]
    other_keywords: list[KeywordMatch]
    title: TitleMatch                      # jd_title, best_resume_title, best_entry_id, score, method
    years: YearsMatch                      # required_min, resume_years, ratio, met
    education: EducationMatch              # required_level, resume_level, level_score, field_score, met
    stuffing: StuffingFacts                # per-skill density, total density, jd_overlap figures

@dataclass
class SkillMatch:
    canonical: str
    requirement: Literal["required", "preferred", "unspecified"]
    jd_count: int
    resume_count: int
    status: Literal["exact", "alias", "stem", "missing"]
    credit: str                            # decimal string: m(s) from §8.3.2
    jd_surfaces: list[str]
    resume_surfaces: list[str]
    exact_jd_phrase_present: bool          # one of the JD's own surface forms appears in the resume
    evidence_level: str | None             # copied from SkillEvidence
    months_experience: int | None
    last_used: YearMonth | None
    is_recent: bool | None
    possible_misspelling: str | None       # a near-miss token found by fuzzy matching (§6.8)
    excluded_by_user: bool
```

### 3.5 `RuleResult`

```python
@dataclass
class RuleResult:
    rule_id: str                   # stable ID, e.g. "LAY-01"
    title: str                     # short human title
    category: str                  # e.g. "layout", "impact", "jd_match", "knockout", "search"
    counts_in: Literal["parseability", "quality", "jd_match", "knockout", "search", "none"]
    severity: Severity             # effective severity after profile overlays
    status: Status
    points_max: str                # decimal string; "0" for rules that never deduct
    points_lost: str               # decimal string
    measured: str | None           # the measured value as display text, e.g. "224 words"
    threshold: str | None          # the threshold as display text, e.g. "350–850 words"
    message: str                   # one sentence saying what was found
    fix: str                       # the fix suggestion shown to the user
    findings: list[Finding]        # may be empty on pass
    findings_truncated: int        # count of findings dropped beyond the cap of 50
    source: list[str]              # source keys, or ["project default"]
    profile_note: str | None       # e.g. "strict: columns penalised in full"

@dataclass
class Finding:
    rule_id: str                   # repeated so that a finding stands alone
    severity: Severity
    evidence: str                  # the offending text, at most 200 characters, ellipsis if cut
    location: Location
    detail: str | None             # e.g. "font size 3.0 pt, fill colour #FFFFFF"
    fix: str                       # the same fix text, with placeholders filled for this finding
```

### 3.6 `Report`

```python
@dataclass
class Report:
    schema_version: str            # "1.0"
    kind: Literal["check", "match"]
    run_id: str                    # 12 hex characters; §10.2
    label: str | None
    stamps: Stamps
    inputs: Inputs
    scores: Scores
    coverage: Coverage | None      # match reports only
    knockouts: list[RuleResult]    # rules with counts_in == "knockout"
    search: SearchSimulation | None
    rule_results: list[RuleResult] # every enabled rule, in catalogue order
    fix_list: list[FixItem]        # prioritised; §9.4
    keyword_table: list[KeywordRow] | None
    parsed_resume: ParsedResume
    parsed_jd: ParsedJD | None
    notices: list[str]             # fixed honest-framing statements; §9.1

@dataclass
class Stamps:
    tool_version: str
    spec_version: str
    config_version: str
    config_sha256: str             # of the effective config after overlays, canonical JSON form
    data_files: list[DataStamp]    # name, version, sha256; sorted by name; external files included
    python_version: str            # "3.11" — major.minor only
    dependency_versions: dict[str, str]   # pdfplumber, pdfminer.six, pypdf, python-docx, rapidfuzz, snowballstemmer

@dataclass
class Inputs:
    resume_filename: str; resume_sha256: str
    jd_sha256: str | None
    as_of: str                     # "YYYY-MM-DD"
    region: str; strictness: str
    stage: str; stage_source: str
    excluded_keywords: list[str]   # sorted
    user_queries: list[str]
    candidate_profile_sha256: str | None

@dataclass
class Scores:
    parseability: ScoreBlock
    quality: ScoreBlock
    jd_match: JDScoreBlock | None
    overall: OverallBlock

@dataclass
class ScoreBlock:
    score: str                     # decimal string with one place, e.g. "78.0"
    band: str                      # §8.8
    categories: list[CategoryScore]   # name, max_points, points_lost, sub_score
    ceilings_applied: list[Ceiling]   # rule_id, ceiling, reason
    score_before_ceilings: str

@dataclass
class JDScoreBlock:
    score: str; band: str
    components: list[Component]    # name, default_weight, weight_used, sub_score, contribution, applicable
    stuffing_multiplier: str
    score_before_multiplier: str

@dataclass
class OverallBlock:
    score: str; band: str
    formula: str                   # e.g. "0.30 × parseability + 0.20 × quality + 0.50 × jd_match"
    weights: dict[str, str]
    ceilings_applied: list[Ceiling]

@dataclass
class Coverage:
    grade: Literal["A", "B", "C", "D"] | None
    grade_reason: str
    inferred_split: bool           # True when the JD had no explicit required / preferred labels
    basic: list[Qualification]     # kind ("skill"|"years"|"degree"|"certification"), label, met, evidence
    preferred: list[Qualification]
    basic_met: int; basic_total: int
    preferred_met: int; preferred_total: int
    average_match: str             # decimal string
    taleo_style: TaleoView         # meets_required: bool, assets_met, assets_total, result_pct

@dataclass
class SearchSimulation:
    queries: list[QueryResult]     # query, origin ("auto"|"user"), parse_error | None,
                                   # result: {"literal": bool, "punct_stripped": bool, "related_terms": bool},
                                   # leaves: list[LeafResult]
    term_table: list[LeafResult]   # term, is_phrase, is_wildcard, literal, punct_stripped, related_terms,
                                   # matched_text | None
    literal_hit_rate: str          # leaves found ÷ leaves, literal mode, auto queries only
    acronym_pairs: list[AcronymPair]   # canonical, short_form, long_form, short_present, long_present

@dataclass
class FixItem:
    rank: int
    rule_id: str
    severity: Severity
    title: str
    fix: str
    overall_gain: str              # estimated overall-score points recovered; §9.4
    score_affected: str
    evidence_count: int
    first_evidence: str | None

@dataclass
class KeywordRow:
    term: str
    type: Literal["hard", "soft", "certification", "other"]
    requirement: Literal["required", "preferred", "unspecified"]
    jd_count: int
    resume_count: int
    status: Literal["exact", "alias", "stem", "missing", "excluded"]
    where_found: str               # e.g. "exp-0, exp-1, skills" or "skills only"
    weight: str
    score_gain_if_added: str       # JD-match points gained by adding it; "0" when already full credit
    note: str | None
```

Numeric values that take part in scoring are serialised as decimal strings, not JSON numbers, so that no JSON library can change their text (§10.1).

---

## 4. Extraction and resume parsing

No vendor publishes its heading dictionary, its accepted date formats or its extraction heuristics; only output shapes are documented **[S: TK-API]**. Everything in this section is therefore a heuristic designed for this project. The pipeline shape (text → lines → sections → fields → derived metrics) follows Textkernel's documented output **[S: TK-API]** and the four-step method described in OpenResume's public write-up **[S: OR]**, re-implemented here without its code. All numeric thresholds in §4 are **[PD]** unless marked, and all live under `parsing:` and `layout:` in `config/scoring.yaml`.

### 4.1 Accepted inputs

| Extension | Handling |
|---|---|
| `.pdf` | Full pipeline. |
| `.docx` | Full pipeline. Some layout rules are exact for DOCX and approximate for PDF, and the reverse; §7 says which. |
| `.txt`, `.md` | Text-only pipeline. Every rule that needs geometry, fonts or file structure returns status `na`. |
| `.doc`, `.rtf`, `.odt`, `.pages`, images, anything else | Not parsed. Rule `FILE-01` fails; the report contains only that result and the CLI exits with code 2. |

The file type is decided by content, not by name: a PDF starts with the bytes `%PDF-`; a DOCX is a zip archive containing `word/document.xml`. A mismatch between extension and content is reported by `FILE-01`.

### 4.2 PDF extraction

Open the bytes with `pdfplumber.open(io.BytesIO(data))`. Pass every tolerance explicitly so that a change in library defaults cannot change results.

```python
WORD_SETTINGS = dict(x_tolerance=3, y_tolerance=3, keep_blank_chars=False,
                     use_text_flow=False, extra_attrs=["fontname", "size"])
TABLE_SETTINGS = dict(vertical_strategy="lines", horizontal_strategy="lines",
                      snap_tolerance=3, join_tolerance=3)
```

For each page collect: `page.chars`, `page.extract_words(**WORD_SETTINGS)`, the same call with `use_text_flow=True` (content-stream order), `page.images`, `page.rects`, `page.lines`, `page.curves`, `page.hyperlinks`, `page.find_tables(TABLE_SETTINGS)`, `page.width` and `page.height`. From the document collect `pdf.metadata` and the page count.

Character records used: `text`, `fontname`, `size`, `non_stroking_color`, `x0`, `x1`, `top`, `bottom`, `upright`, `page_number` **[S: PDFP]**.

**Font family normalisation.** Remove a six-capital subset prefix (`ABCDEF+Calibri` → `Calibri`). Then remove a trailing style suffix matched by `(?i)[-, ]?(bold|italic|oblique|regular|medium|semibold|demibold|demi|light|black|heavy|book|roman|mt|ps|psmt)+$`, repeatedly, and strip a trailing hyphen or comma. `ABCDEF+Calibri-BoldItalic` → `Calibri`.

**Bold and italic.** A character is bold when its raw font name matches `(?i)bold|black|heavy|semibold|demi`, and italic when it matches `(?i)italic|oblique`. A line is bold when at least 80% of its non-space characters are bold.

**Colour normalisation.** `non_stroking_color` may be a grey value, an RGB triple, a CMYK quadruple or `None`.

```text
None              → (0, 0, 0)                  # default fill is black
grey (g)          → (g, g, g)
RGB (r, g, b)     → (r, g, b)
CMYK (c, m, y, k) → ((1-c)(1-k), (1-m)(1-k), (1-y)(1-k))
anything else     → colour unknown; the character is treated as visible and excluded from colour rules
```

**Relative luminance and contrast** (the standard WCAG formula). For each channel `v` in 0–1: `v' = v/12.92` if `v ≤ 0.03928`, else `((v+0.055)/1.055)^2.4`. `L = 0.2126·R' + 0.7152·G' + 0.0722·B'`. Contrast ratio of two colours = `(L_lighter + 0.05) / (L_darker + 0.05)`. The background of a character is the fill colour of the smallest filled rectangle in `page.rects` that fully contains the character's box; if there is none, the background is white. Compute contrast with exact fractions except for the power step; round the ratio to two decimals before any comparison (§10.1).

**Encryption.** If opening raises a password error, or the trailer has an `/Encrypt` entry and no characters can be extracted, set `is_encrypted = true`. An encrypted file whose text still extracts is noted but not failed.

### 4.3 PDF layout facts

Each fact below feeds one or more rules in §7.

**Scanned or image-only page.** A page is *textless* when it has fewer than `min_chars_per_page` = 50 characters. A textless page is *image-only* when one image covers at least `image_page_cover` = 0.80 of the page area. If every page is textless the document has no text layer (`FILE-02` fatal). The 50-character and 80% figures are **[PD]**; the statement that image-only files are not parsed is **[S: GH]**.

**Garbled text.** Count in the extracted text: tokens of the form `(cid:N)`; U+FFFD replacement characters; private-use-area characters U+E000–U+F8FF that are not in a bullet position (§4.12.1); and matches of `[a-z]\?[a-z]` (a question mark inside a word, as in "Pro?le"). `garbled.ratio` = sum of those counts ÷ non-space characters.

**Ligatures.** Count characters in U+FB00–U+FB06 in the raw text before normalisation.

**Duplicate (overprinted) characters.** `duplicate_char_ratio` = `(len(page.chars) − len(page.dedupe_chars(tolerance=1).chars)) ÷ len(page.chars)`, summed over pages. Remove the duplicates before building words.

**Hidden text.** A character is hidden when any of these holds:

| Reason code | Test |
|---|---|
| `low_contrast` | Contrast ratio against its background is below `hidden_contrast_max` = 1.5 |
| `tiny` | Font size below `hidden_size_max_pt` = 4.0 |
| `off_page` | Its box lies wholly outside the page rectangle |
| `invisible_mode` | Text render mode 3, where the extractor exposes it. Whether pdfplumber exposes render mode was not verified (§13.1); when it does not, this test is skipped and `STUFF-01` notes that. |
| `behind_image` | Its box lies wholly inside an image's box and the image is drawn later in the page's content stream. Skipped if draw order is unavailable. |

Group consecutive hidden characters into runs. Runs go into `layout.hidden_text` with their reason. **Hidden characters are removed from every text view and take no part in parsing or matching.** Characters between 4.0 pt and `tiny_size_max_pt` = 6.0 pt stay in the text but are listed in `layout.tiny_text`.

**Rows.** Sort the page's words by `(top, x0)`. Start a row with the first word. A word joins the current row when the vertical midpoints differ by no more than half of the smaller of the two heights; otherwise it starts a new row. Within a row, order words by `x0`.

**Columns.** Let `W` be the page width, and let *text height* be the distance from the top of the first row to the bottom of the last. If the page has fewer than 8 rows it has one column. Otherwise:

1. For each 1-point bin `b` with `0.25·W ≤ b ≤ 0.75·W`, compute `crossing(b)` = the number of rows that have a word overlapping `b`.
2. A *gutter candidate* is a maximal run of adjacent bins at least `gutter_min_width_pt` = 14 wide in which every bin has `crossing(b) ≤ gutter_max_crossing_fraction` = 0.15 × the number of rows. (Full-width lines such as the name or a section rule may cross a gutter.)
3. A row is *two-sided* for a candidate when it has words wholly on both sides of it and none overlapping it. Accept the candidate as a gutter when: there are at least `gutter_min_two_sided_rows` = 6 two-sided rows; the vertical extent of those rows is at least `gutter_min_height_fraction` = 0.40 of the text height; and fewer than half of those rows have a right-hand part that consists only of a date or a date range (§4.9). The last condition stops a right-aligned date column from being counted as a second column.
4. `columns = accepted gutters + 1`. Record gutter centre positions.

The whitespace-gutter idea and the 40% figure follow the research proposal; all the numbers are **[PD]**. Textkernel confirms that naive top-down, left-to-right rendering mixes columns **[S: TK-COL]**.

**Reading orders.** Build three text views for a PDF.

- `naive`: rows in order, words in each row joined by a single space, rows joined by newline. On a two-column page this interleaves the columns, which is what a parser without column detection produces.
- `layout`: split each row at every accepted gutter into fragments. Walk the rows top to bottom, grouping consecutive rows into *bands*: a band of rows that cross or lie on one side only is emitted row by row; a band of two-sided rows is emitted column by column (all left fragments top to bottom, then all right fragments). This is the tool's best-effort reading and the text that all later stages use.
- `stream`: words from the `use_text_flow=True` call, joined by spaces, with a newline wherever `top` decreases or increases by more than half a line height.
- `pypdf`: `"\n".join(page.extract_text() for page in PdfReader(...).pages)`, or `null` when pypdf is unavailable or raises.

**Reading-order similarity.** Tokenise two views with the tokenizer of §6.2 and compute `difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()` on the token lists. Store `naive_vs_stream` and `naive_vs_pypdf`, rounded to three decimals.

**Tables.** A found table counts when it has at least 2 rows and 2 columns and at least 2 non-empty cells. It is *nested* when its box lies inside another counted table's box. It is a *simple grid* when every non-empty cell has at most 4 words and all its rows fall inside the Skills section.

**Images.** For each image record its box and `area_fraction` = box area ÷ page area. An image is *photo-like* when it is on page 1, its vertical centre lies in the top 20% of the page, its width-to-height ratio is between 0.6 and 1.4, and its area fraction is between 0.004 and 0.08.

**Vector graphics.** A rectangle is *bar-like* when it is filled, between 2 and 14 pt high and between 15 and 200 pt wide. A *horizontal rule* is a line or rectangle at most 2 pt high and at least 40% of the page width. Count bar-like rectangles, curves and horizontal rules.

**Header and footer zones.** A PDF has no header or footer object, so zones are positional: the top and bottom `zone_fraction` = 0.06 of the page height. A zone text is *repeated* when the same text, with every digit replaced by `#`, appears in the same zone on at least two pages. Record zone text only when it is repeated, or when it is in the bottom zone. Text in the top zone of a single page is not recorded, because it cannot be told apart from an ordinary first line with a small top margin. This limit is stated in the `LAY-04` result for PDFs.

**Margins.** Over all visible characters on all pages: `left = min(x0)/72`, `right = min over pages of (W − max(x1))/72`, `top = min(top)/72`, `bottom = min over pages of (H − max(bottom))/72`, in inches. Zone text recorded as repeated is excluded.

**Fonts.** For each normalised family: the share of visible non-space characters, the set of sizes rounded to 0.5 pt, whether the font program is embedded and whether it has a `ToUnicode` map. The last two come from the page's resolved `/Font` resources: embedded when the font descriptor (or, for a Type0 font, the descendant font's descriptor) has `FontFile`, `FontFile2` or `FontFile3`; mapped when the font dictionary has `ToUnicode`. If the resources cannot be resolved, set both to `null`.

**Body font size.** The size, rounded to 0.5 pt, that carries the most visible non-space characters. Ties go to the smaller size.

**Letter-spaced text.** Search each row of the `naive` view with:

```regex
\b(?:[A-Za-z]\s){4,}[A-Za-z]\b
```

Each match is a letter-spaced run (for example `J O H N  D O E`) **[S: GH]**.

**Link annotations.** For each entry of `page.hyperlinks` record the URI, the box, and the visible text of the words whose centres fall inside the box.

### 4.4 DOCX extraction and layout facts

Read the DOCX twice: through `python-docx` for paragraphs and runs, and directly as a zip for properties that the library does not expose. Never save the document. Use namespace-aware XML parsing; `w:` is the WordprocessingML namespace.

| Fact | How to read it |
|---|---|
| Body order | Iterate the children of `w:body` in order. `w:p` is a paragraph; `w:tbl` is a table, read row by row, cell by cell. Text-box content (`w:txbxContent`) is emitted directly after the paragraph that anchors it. Each paragraph becomes one `Line`; a paragraph containing `w:br` line breaks is split into several. |
| Tables | Count `w:tbl` in `word/document.xml`. Nested when a `w:tbl` is a descendant of `w:tc`. Simple grid as defined in §4.3. |
| Text boxes and frames | Count of `w:txbxContent`, `wps:txbx` and `v:textbox` elements, plus paragraphs with `w:framePr`. This is exact for DOCX. |
| Columns | `w:sectPr/w:cols/@w:num` greater than 1 in any section. |
| Header and footer text | Concatenated `w:t` text of every `word/header*.xml` and `word/footer*.xml` part. Exact. Read from the zip, not through `python-docx`, because accessing a header through the library can create one **[S: PYDOCX]**. |
| Images | `w:drawing` elements that contain `pic:pic`, and `w:pict` elements that contain `v:imagedata`. Photo-like when the image is anchored in the first five body paragraphs. |
| Fonts | For each run: `w:rPr/w:rFonts/@w:ascii`; else the paragraph style's font; else the document default in `word/styles.xml` (`w:docDefaults`). A theme reference (`w:asciiTheme`) is resolved through `word/theme/theme1.xml`; if that fails the family is recorded as `theme`. Share is by run text length. Embedding does not apply (`null`). |
| Font size | `w:sz/@w:val` is in half-points; divide by 2. Fall back through style and document defaults; if nothing is set, use 10. |
| Colour | `w:color/@w:val` as hex; `auto` is black. Background is the run or paragraph shading fill `w:shd/@w:fill` if present, else white. |
| Hidden text | A run with `w:vanish`; or contrast below 1.5 against its background; or size below 4 pt. |
| Bullets | A paragraph with `w:numPr` is a bullet. Its glyph and glyph font come from the matching level in `word/numbering.xml` (`w:lvlText/@w:val`, `w:rFonts`). A paragraph whose text starts with a bullet glyph (§4.12.1) is also a bullet. |
| Bold, italic | `w:b`, `w:i` on runs covering at least 80% of the paragraph text, or inherited from the paragraph style. A paragraph style named `Heading N` or `Title` adds the heading feature in §4.6. |
| Letter spacing | A run with `w:spacing/@w:val` of 20 or more (1 pt) covering at least 5 characters. |
| Page count | `<Pages>` in `docProps/app.xml` when present (`page_count_source = "docx_app_xml"`). Otherwise `ceil(word_count / 550)` with source `"estimated"`. The value in `app.xml` is whatever the last editing program wrote and may be stale; reports say so. |
| Page size and margins | `w:pgSz` (twentieths of a point) and `w:pgMar` (twentieths of a point; divide by 1440 for inches). |
| Links | `w:hyperlink/@r:id` resolved through `word/_rels/document.xml.rels`; visible text is the hyperlink's run text. |
| Rendered lines per bullet | Not measurable. Estimate as `ceil(char_count / 95)`. |
| Reading-order similarity, garbling, embedding | Not applicable; `null`. |

For DOCX the `layout` and `naive` text views are the same: body order.

### 4.5 Lines

A `Line` is one row fragment of the `layout` view (PDF) or one paragraph or line break segment (DOCX). For each line compute the dominant font family and size by character count, `bold`, `italic`, and `all_caps` (true when the line has at least two letters and no lowercase letters). Blank lines are kept with `role = "blank"` because vertical gaps matter for PDF entry detection.

The *typical line gap* of a page is the median distance between the tops of consecutive non-blank lines.

### 4.6 Section detection

**Heading dictionary.** Load `data/section_headings.json`. Build a map from normalised heading text to `(section type, list)` where list is `standard` or `avoid`. Normalise a heading by: Unicode NFKC, case-fold, replace `&` with `and`, remove every character that is not a letter, digit or space, collapse spaces, strip. Apply the same normalisation to candidate lines.

**Contested headings.** Sources disagree about "Core Competencies", "About Me", "Objective", "Career Objective" and "Career History": some list them as recognised, others as headings to avoid **[S: SCU, AV-H, ENH-H, RA, JR]**. The list `sections.contested_headings` in the config names them. A contested heading is detected as a section heading whichever list it is in; rule `SEC-02` decides how to report it.

**Heading score.** For each non-blank line that is not one of the first two non-blank lines of the document:

| Feature | Score |
|---|---|
| Normalised text equals a dictionary entry (`standard` or `avoid`) | +3 |
| Line is bold | +2 |
| Line is all caps | +2 |
| Font size greater than body font size | +1 |
| Gap above is more than 1.4 × the typical line gap, or the paragraph has a `Heading`/`Title` style (DOCX) | +1 |
| Line ends with a full stop, or has more than 5 words | −4 |
| Line contains a digit | −4 |
| Line is a bullet | −4 |

A line is a heading when its score is at least `heading_min_score` = 4. For `.txt` input, where no typography exists, the threshold is 3 and an all-caps line with at most 4 words and no dictionary match is also accepted. The feature scores extend the "bold, all uppercase, alone on its line, or a keyword match" heuristic and the 1.4 gap factor described in **[S: OR]**; the numbers are **[PD]**.

**Inline headings.** A line matching `^(<dictionary heading>)\s*[:\-–]\s*\S` (case-insensitive) starts a section whose content begins on the same line. Set `heading_inline = true` (rule `SEC-12`).

**Assignment.** Lines before the first heading form the `contact` section. Each later line belongs to the nearest heading above it. A heading with a dictionary match takes that section type and status `standard` or `avoid` (or `contested` when it is in the contested list). A heading detected by typography alone has type `other` and status `unknown`.

**Calculated sections.** After assignment, if there is no `experience` section but the `contact` or an `other` section contains two or more lines with a date range (§4.9) and a title headword (§4.10), mark those lines through the next heading as an `experience` section with `heading_text = "CALCULATED"`. Do the same for `education` when a line matches a degree from `data/degrees.json`. This mirrors the way Textkernel reports sections located without a heading **[S: TK-API]**.

### 4.7 Contact details

Search the `contact` section first (at most the first `contact_block_max_lines` = 12 non-blank lines), then the whole document. Record where each item was found; rule `CON-11` needs it.

```python
RX_EMAIL = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"

RX_PHONE_CANDIDATE = r"(?<![\w.])\+?\(?\d[\d\s().-]{8,16}\d(?!\w)"

RX_URL      = r"(?i)(?:https?://)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:/[^\s)>\]]*)?"
RX_LINKEDIN = r"(?i)(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/(?:in|pub)/[A-Za-z0-9\-_%]+/?"
RX_GITHUB   = r"(?i)(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9-]+(?:/[A-Za-z0-9._-]+)?"

RX_LOCATION = r"\b[A-Z][A-Za-z.'-]+(?: [A-Z][A-Za-z.'-]+){0,2},\s*[A-Z][A-Za-z.'-]+(?: [A-Z][A-Za-z.'-]+){0,2}\b"

RX_STREET   = r"(?i)\b(?:flat|house\s*no|h\.?\s*no|plot\s*no|door\s*no|street|st\.|road|rd\.|lane|nagar|colony|sector|block|apt|apartment|floor|pin\s?code)\b|\b\d{6}\b"
```

**Phone validation.** For each candidate: reject it if the candidate text also matches a date range (§4.9). Remove every character except digits and a leading `+`, giving `digits`.

```python
RX_PHONE_IN = r"^(?:\+?91|0)?[6-9]\d{9}$"      # Indian mobile after stripping
```

- If `digits` matches `RX_PHONE_IN`: country `IN`; `has_country_code` is true when the stripped form starts with `+91` or with `91` followed by ten digits; `e164` = `+91` followed by the last ten digits. This accepts `9876543210`, `09876543210`, `+91 98765 43210`, `+91-9876543210`, `91 98765-43210` and `(+91) 98765 43210`.
- Otherwise, if `digits` has 10 to 15 digits: country `other`; `has_country_code` is true when it starts with `+`.
- Otherwise it is not a phone number.

**Links.** Every `RX_URL` match outside email addresses is a link. Classify by `RX_LINKEDIN`, `RX_GITHUB`; a remaining link in the contact block is `portfolio`; others are `other`. Then add link annotations (§4.3, §4.4): an annotation whose URI does not appear in the visible text becomes a link with `from_annotation_only = true` and its visible label as `visible_text`.

**Name.** Candidates are the first five non-blank lines of the contact section. Score each:

| Feature | Score |
|---|---|
| Contains only letters, spaces, full stops, hyphens and apostrophes | +3 |
| Has 2 to 4 words | +2 |
| Has the largest font size on page 1 | +2 |
| Bold | +1 |
| All caps, or every word starts with a capital | +1 |
| Contains `@`, a digit, a comma or `/` (each) | −4 |
| Normalised text is a dictionary heading, or one of `resume`, `curriculum vitae`, `cv`, `bio data`, `biodata` | −6 |
| Contains a title headword (§4.10) | −3 |

The name is the highest-scoring candidate with a score of at least 4; ties go to the earliest line. If none qualifies, `name` is `null`. The features extend the name features published in **[S: OR]**.

**Headline.** The first line after the name line, within the contact section, that contains a title headword and neither `@` nor a digit.

**Location.** The first `RX_LOCATION` match in the contact section after emails, links and phone numbers have been removed; or the word `Remote`. `location_is_street_address` is true when any contact-section line matches `RX_STREET`.

### 4.8 Summary and skills section

**Summary.** The text of the `summary` section. Sentences are split with `(?<=[.!?])\s+(?=[A-Z])`. `has_bullets` is true when any of its lines is a bullet. Flesch Reading Ease = `206.835 − 1.015 × (words ÷ sentences) − 84.6 × (syllables ÷ words)`. Syllables per word: lowercase the word, keep letters only, count maximal runs of `[aeiouy]`, subtract 1 when the word ends in `e` but not `le` and the count is above 1, and never go below 1. No source applies readability scores to resumes; this value is informational only (rule `READ-01`).

**Skills section.** For each line of the `skills` section: if it matches `^([^:]{1,40}):\s*(.+)$`, the part before the colon is a group label and the rest is the item text. Split item text on `,`, `;`, `|`, `•`, `·` and on ` / ` with spaces. Strip each item; drop empty items and a trailing `.`. Classify each item by running the skill matcher (§6) on it: `hard`, `soft` or `unknown`.

### 4.9 Dates

#### 4.9.1 Patterns

All date patterns are case-insensitive.

```python
MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"

DATE  = (r"(?:\b" + MONTH + r"\.?,?\s*'?(?:(?:19|20)\d{2}|\d{2}))"      # Mar 2023, March, 2023, Mar. 2023, Mar '23
         r"|(?:(?:0?[1-9]|1[0-2])[/.-](?:19|20)\d{2})"                 # 03/2023, 3/2023, 03-2023
         r"|(?:(?:19|20)\d{2}[/.-](?:0[1-9]|1[0-2]))"                  # 2023/03
         r"|(?:(?:spring|summer|fall|autumn|winter)\s(?:19|20)\d{2})"  # Summer 2023
         r"|(?:(?:19|20)\d{2})")                                       # 2023

OPEN  = r"(?:present|current|currently|now|ongoing|till\s+date|to\s+date|till\s+now|today)"

SEP   = r"\s*(?:-|–|—|to|until|till|through)\s*"

RANGE = r"(?P<start>" + DATE + r")" + SEP + r"(?P<end>" + DATE + r"|" + OPEN + r")"
```

Try `RANGE` first on each line; a line with no range may still carry a single `DATE` (a graduation date, or a start date whose end is on the next line — see `DATE-10`).

#### 4.9.2 Interpreting a date token

| Source form | `format_class` | Year and month |
|---|---|---|
| `Mar 2023`, `Sept 2023` (three- or four-letter abbreviation, no dot) | `mon_yyyy` | as written |
| `March 2023` (full month name) | `month_yyyy` | as written |
| `May 2023` | `mon_yyyy` and `month_yyyy` both; it never breaks consistency | as written |
| `03/2023` | `mm_yyyy` | as written |
| `3/2023` | `m_yyyy` (rejected form) | as written |
| `03-2023`, `03.2023` | `mm_yyyy_alt` (rejected form) | as written |
| `2023/03` | `yyyy_mm` (rejected form) | as written |
| `Mar. 2023` | `mon_dot_yyyy` (rejected form) | as written |
| `Mar '23`, `Mar 23` | `apostrophe_year` (rejected form) | two-digit year `yy` → `2000+yy` if `yy ≤ as_of.year mod 100`, else `1900+yy` |
| `Summer 2023` | `season` (rejected form) | spring → 3, summer → 6, fall and autumn → 9, winter → 12 |
| `2023` | `yyyy` | month defaults to 1, `precision = "year"` |
| `Present` | `present` | `as_of` year and month, `is_present = true` |
| `Current`, `Now`, `Ongoing`, `Till date`, `To date`, `Till now`, `Today`, `Currently` | `present_alt` | the same |

**Year-only default.** Textkernel documents that a missing day or month becomes `01` **[S: TK-API]**, so `2021 – 2023` reads as January 2021 to January 2023, and a year-only resume loses up to eleven months at each boundary. The tool does the same by default: `parsing.year_only_start_month = 1` and `parsing.year_only_end_month = 1`. The report states the assumption wherever a year-only date was used.

The "rejected" classes are forms that the sources say to avoid **[S: SCU, JS-M, RA, AV-10]**; `Till date`, `To date` and `Till now` are common in Indian resumes and are this project's additions **[PD]**. The parser still reads them; the rules in §7.7 flag them.

#### 4.9.3 Month arithmetic

`idx(ym) = ym.year × 12 + (ym.month − 1)`. An entry with start `s` and end `e` covers the inclusive set of month indices `{idx(s), …, idx(e)}`, so January to March is three months. An entry is *valid for arithmetic* when both dates parsed and `idx(e) ≥ idx(s)`; `months = idx(e) − idx(s) + 1`, otherwise `null`.

### 4.10 Entries

Entries are found inside the `experience`, `education` and `projects` sections.

**Word lists** (in the config under `parsing:`; **[PD]**):

```yaml
title_headwords: [engineer, developer, programmer, analyst, scientist, manager, intern, consultant,
                  architect, lead, designer, administrator, associate, specialist, officer, executive,
                  director, head, trainee, tester, researcher, fellow, founder, co-founder, freelancer,
                  sde, sdet, swe, sre, devops]
seniority_words: [senior, sr, junior, jr, lead, principal, staff, associate, assistant, chief, vp, head]
company_suffixes: [pvt, private, ltd, limited, llp, inc, llc, corp, corporation, co, technologies,
                   technology, solutions, systems, labs, services, software, group, bank, consulting,
                   university, institute]
```

**Fragmenting a header line.** Remove the date range (keep it as fragment `D`). Split the rest on ` | `, ` – `, ` — `, a hyphen with a space on each side, ` @ `, ` at `, a tab, a run of three or more spaces, or (PDF) a horizontal gap wider than three average character widths. Then split on `, ` only when a resulting piece matches `RX_LOCATION` or is the word `Remote`.

**Fragment scores.**

| Title score | | Company score | |
|---|---|---|---|
| Contains a title headword as a whole word | +4 | Contains a company suffix as a whole word | +3 |
| Starts with a seniority word | +1 | Bold | +2 |
| Contains a date | −4 | Followed by a location fragment | +1 |
| More than 8 words | −2 | Title score of this fragment is 4 or more | −4 |
| | | Contains a date | −4 |

**Segmenting a section into entries.**

1. Classify each non-blank line after the heading: `B` (bullet, §4.12.1); `H` (not a bullet, at most 12 words, and at least one of: contains a date range, has a fragment with title score ≥ 4, has a fragment with company score ≥ 3, is bold); `P` (anything else).
2. Scan from the top. A maximal run of consecutive `H` lines, at most 4 long, is a *header block*. A header block opens a new entry when it contains a date range or a fragment with title score ≥ 4 or company score ≥ 3. Otherwise its lines are paragraph lines of the current entry.
3. A `P` line directly after a `B` line or a continuation line is a *bullet continuation* and its text is appended to that bullet with one space. For PDF this also requires its `x0` to be no further left than the bullet's first text character minus 3 pt.
4. Any other `P` line is a paragraph line of the current entry.
5. In `experience`, an entry's fields are: title = the fragment with the highest title score ≥ 4 (ties: leftmost on the earliest line); company = among the remaining fragments, the highest company score ≥ 2; location = a fragment matching `RX_LOCATION` or `Remote`; dates = the first range in the block, else a single date as the start. If exactly one non-date, non-location fragment is left unassigned and the company is empty, that fragment is the company.
6. `header_signature`: for each header line, the letters of its fragments from left to right (`T` title, `C` company, `D` date, `L` location, `X` unassigned) joined by `|`; lines joined by ` / `. Example: `T|C|D / L`.
7. `date_line_distance`: the absolute difference between the line index of the title fragment and that of the date fragment; `null` if either is missing.
8. `employment_type`: `internship` when the header block matches `(?i)\b(intern|internship|trainee|apprentice)\b`; `contract` on `(?i)\bcontract(or)?\b`; `freelance` on `(?i)\b(freelance|freelancer|self[- ]employed)\b`; `full_time` on `(?i)\bfull[- ]time\b`; else `unspecified`.

Project entries use the same segmentation with a simpler header: the first header line is the name; a line matching `(?i)^(tech(nologies)?( stack)?|tools|stack|built with)\s*[:\-–]` is `tech_line`.

### 4.11 Education entries

For each header block in `education`:

- **Degree.** Tokenise the block (§6.2) and run a longest-match search (§6.3) over a trie built from every `canonical` and alias in `data/degrees.json`. The first match gives `degree_raw`, `degree_canonical` and `level`.
- **Field.** The text after the degree match that follows `in`, `of`, `-`, `–`, `,` or an opening parenthesis, up to the next separator or date.
- **Institution.** The fragment containing `(?i)\b(university|institute|college|school|academy|iit|nit|iiit|bits|iim)\b`; else the first unassigned fragment.
- **Dates.** A range, or a single date taken as the end. `(?i)\b(expected|anticipated|pursuing)\b` near the date is recorded in `raw`.
- **Grade.**

```python
RX_CGPA    = r"(?i)\b(?:cgpa|gpa|cpi|sgpa)\s*[:\-–]?\s*(\d{1,2}(?:\.\d{1,2})?)(?:\s*/\s*(\d{1,2}(?:\.\d)?))?"
RX_CGPA_B  = r"\b(\d(?:\.\d{1,2})?)\s*/\s*(10|4)(?:\.0)?\b"
RX_PERCENT = r"\b(\d{2}(?:\.\d{1,2})?)\s?%"
```

`kind` is `cgpa` (scale 10), `gpa` (scale 4) or `percentage`. When no scale is written, `scale` is `null` (rule `EDU-01`).

### 4.12 Bullets

#### 4.12.1 Detection

A line is a bullet when it matches one of:

```python
RX_BULLET_GLYPH = r"^\s*([•●○◦▪■□▸►➤➢✓✔◆★❖*·‣⁃–—\-\uf0b7\uf0a7\uf0d8\uf076])\s+"
RX_BULLET_O     = r"^\s*(o)\s{1,3}(?=[A-Z])"            # Word's hollow bullet extracted as the letter o
RX_BULLET_NUM   = r"^\s*(\(?\d{1,2}[.)])\s+"
RX_BULLET_ALPHA = r"^\s*([a-z][.)])\s+"
```

or, for DOCX, when the paragraph has list numbering. Record the glyph. The private-use characters `\uf0b7`, `\uf0a7`, `\uf0d8` and `\uf076` are what Word's Symbol and Wingdings bullets become in extracted text; they are detected as bullets here and reported by `TYP-07`.

Bullet text is the line with the glyph removed, plus its continuation lines. `rendered_lines` is one plus the number of continuation lines (PDF), or the estimate from §4.4 (DOCX).

#### 4.12.2 Verb forms

`data/action_verbs.json` stores past-tense verbs. Build a lookup `FORMS: token → (canonical_past, form)` once at load, by generating forms for each verb `v` (case-folded):

```text
IRREGULAR (past → base), part of the config; [PD] list:
  led→lead  built→build  ran→run  wrote→write  won→win  grew→grow  drove→drive  oversaw→oversee
  spoke→speak  taught→teach  made→make  cut→cut  set→set  began→begin  brought→bring  held→hold
  kept→keep  sold→sell  took→take  undertook→undertake  rebuilt→rebuild  troubleshot→troubleshoot
  shrank→shrink  sped→speed  chose→choose  gave→give  met→meet  sent→send  spent→spend  found→find
  put→put  got→get  did→do  went→go  saw→see  thought→think  understood→understand  withdrew→withdraw
  set up→set up

bases(v):
  if v in IRREGULAR: {IRREGULAR[v]}
  else if v ends with "ied": {v[:-3] + "y"}                          # simplified → simplify
  else if v ends with "ed":
      b1 = v[:-2]                                                    # developed → develop
      b2 = v[:-1]                                                    # managed  → manage
      b3 = b1[:-1] if b1 ends with a doubled consonant else none     # planned  → plan
      {b1, b2, b3}
  else: {v}

for each base b:
  third   = b + "es" if b ends with s, x, z, ch, sh; b[:-1] + "ies" if b ends with consonant + y; else b + "s"
  gerund  = b[:-1] + "ing" if b ends with "e" and not "ee"; else b + "ing"; also b + last letter + "ing"
            when b ends consonant-vowel-consonant (plan → planning)
  FORMS[v] = past;  FORMS[b] = base;  FORMS[third] = third_person;  FORMS[gerund] = gerund
```

Generation deliberately over-produces: `b1` for "managed" is the non-word "manag". That is harmless, because nobody writes it. Also add the British and American spelling variants of each form: swap `iz`↔`is` and `yz`↔`ys` before `e`, `ed`, `es`, `ing`, `ation` (organized ↔ organised, analyzed ↔ analysed), and accept both `modeled` and `modelled`, `cataloged` and `catalogued`. The published verb lists use American spelling; accepting both is **[PD]**. Multi-word verbs ("set up", "set goals", "co-authored") are matched on their first two tokens.

#### 4.12.3 Opener classification and tense

Take the first token `t1` of the bullet text and the second `t2`, case-folded. If `t1` ends in `ly`, is not in the adverb allow-list (§7.10, `WORD-05`) and `t2` is in `FORMS`, record `leading_adverb = t1` and classify on `t2`.

| Test, in order | `opener.klass` | `tense` |
|---|---|---|
| The bullet starts with a phrase from `weak_phrases.json` | `weak_phrase` | by the phrase's first token, using the rows below |
| Token in `FORMS` with form `past` | `verb` | `past` |
| Token in `FORMS` with form `base` | `verb` | `present` |
| Token in `FORMS` with form `third_person` | `verb_third_person` | `third_person` |
| Token in `FORMS` with form `gerund` | `verb_gerund` | `gerund` |
| Token is a pronoun (§7.10, `LANG-01`) | `pronoun` | `none` |
| Token is `a`, `an` or `the` | `article` | `none` |
| Token ends in `ly` and is not allow-listed | `adverb` | `none` |
| Token starts with a digit | `number` | `none` |
| Token ends in `ed` and has at least 5 letters | `unlisted_verb` | `past` |
| Token ends in `ing` and has at least 6 letters | `unlisted_gerund` | `gerund` |
| Anything else | `other` | `none` |

`verb` and `unlisted_verb` count as action-verb openers. Every `unlisted_verb` token is listed in an informational finding so the owner can add it to the data file. `canonical_verb` is the past-tense key from `FORMS`; `verb_categories` are the categories that contain it.

#### 4.12.4 Metrics

A bullet "has a metric" when a metric pattern matches after exclusions have been masked. The pattern set and the exclusion list follow the research proposal; no source defines them, so all of this is **[PD]**. Rezi describes its own check only as looking for "numbers, percentages, revenue growth, or team size" **[S: REZI]**.

**Step 1 — mask exclusions** (replace each match with spaces of equal length):

```python
EXCL_DATE_RANGE = RANGE                                           # §4.9.1
EXCL_YEAR       = r"\b(?:19[5-9]\d|20[0-3]\d)\b"
EXCL_PHONE      = RX_PHONE_CANDIDATE
EXCL_ALNUM_TERM = r"\b[A-Za-z]+\d+[A-Za-z0-9]*\b|\b\d+[A-Za-z]{1,3}\d+\b"   # ES6, HTML5, OAuth2, S3, EC2, K8s, i18n, Web3
EXCL_VERSION    = r"(?<=\s)v?\d+(?:\.\d+)+\b"                     # 3.11, v2.0.1
```

Also mask a bare integer of at most two digits that directly follows a matched hard skill ("Python 3", "Java 8", "Angular 14").

**Step 2 — match** (case-insensitive unless noted):

```python
NUM = r"\d[\d,]*(?:\.\d+)?"

RX_M_PERCENT  = NUM + r"\s?(?:%|percent\b|percentage\s+points?\b|pp\b|bps\b)"
RX_M_CURRENCY = r"(?:[$₹€£¥]|\bRs\.?|\bINR|\bUSD|\bEUR|\bGBP)\s?" + NUM + r"\s?(?:k|m|mn|mm|b|bn|l|cr|lakhs?|lacs?|crores?|thousand|million|billion)?\b"
RX_M_INDIAN   = NUM + r"\s?(?:lakhs?|lacs?|crores?|cr|lpa)\b"
RX_M_MULT     = r"\b" + NUM + r"\s?x\b|\b(?:doubled|tripled|quadrupled|halved)\b|\b(?:\d+|two|three|four|five|ten)-?fold\b"
RX_M_COUNT    = r"\b" + NUM + r"\s?(?:k|m|bn)?\+?\s+(?:[a-z-]+\s+){0,2}(?:" + UNIT_NOUNS + r")\b"
RX_M_TIME     = r"\b" + NUM + r"\s?(?:ms|s|sec|secs|seconds?|mins?|minutes?|hours?|hrs?|days?|weeks?|months?|sprints?|quarters?|years?|yrs?)\b|\bahead of schedule\b|\bper\s+(?:day|week|month|quarter|year)\b"
RX_M_SCALE    = r"\b" + NUM + r"\s?(?:kb|mb|gb|tb|pb|loc)\b|\blines of code\b"
RX_M_RANK     = r"\btop\s+\d+%?|\brank(?:ed)?\s+#?\d+|\bAIR\s?\d+|#\d+\b|\b\d+(?:st|nd|rd|th)\s+(?:of|among|out of)\s+\d|\bamong\s+" + NUM + r"|\b\d(?:\.\d+)?\s?/\s?(?:5|10)\b|\bp9[59]\b"
RX_M_COMPARE  = r"\bfrom\s+\S*\d\S*\s+to\s+\S*\d|\d\s?(?:→|->)\s?\d|\b(?:QoQ|YoY|MoM)\b"
RX_M_PLAIN    = r"\b" + NUM + r"\s?(?:k|m|bn)?\+"                  # "40+", "10k+"
RX_M_WORDNUM  = r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|hundred|thousand)\b\s+(?:[a-z-]+\s+){0,2}(?:" + UNIT_NOUNS + r")\b"
```

`UNIT_NOUNS` is the alternation of the config list `parsing.metric_unit_nouns`, each allowing an optional plural `s`:

```text
user customer client account lead request transaction order ticket bug issue pr commit feature release
service microservice api endpoint page table record row dataset model test project product team engineer
developer member report intern student stakeholder vendor country city store site repository star download
install dau mau qps rps tps query pipeline dashboard server node cluster device employee hire partner
```

Each match becomes a `Metric` with its type name and text. Weight is 1.0, except `RX_M_WORDNUM`, which weighs 0.5 because spelled-out numbers are slower to scan. `metric_weight` is the largest weight among the bullet's metrics, or 0.

`₹`, `Rs`, `INR`, lakh, lac, crore, `Cr` and `LPA` are first-class currency forms. No outcome data exists for Indian-style quantification (§13.1); they are treated exactly like dollar amounts.

#### 4.12.5 XYZ completeness

The "accomplished X, as measured by Y, by doing Z" formula is attributed to Laszlo Bock of Google **[S: XYZ]**. The tool scores three detectable parts per bullet:

- `x`: the opener class is `verb` or `unlisted_verb`.
- `y`: `metric_weight > 0`.
- `z`: the text after the first two tokens matches `(?i)\b(by|using|through|via|with|leveraging|utili[sz]ing)\b`, or the bullet contains at least one matched hard skill.

`xyz.score` = number of true parts, 0 to 3.

### 4.13 Experience totals, gaps and career stage

```text
work    = experience entries valid for arithmetic with employment_type ≠ "internship"
interns = experience entries valid for arithmetic with employment_type = "internship"

total_experience_months = | ⋃ { idx(e.start) … idx(e.end) }  for e in work |
internship_months       = | ⋃ { idx(e.start) … idx(e.end) }  for e in interns  −  months already in work |
```

Because the total is the size of a union of month sets, overlapping jobs are never double-counted, which matches Textkernel's documented behaviour **[S: TK-API]**. Education and project dates are never counted.

`total_experience_years` = `total_experience_months / 12` rounded half-up to one decimal.

**Years used for JD comparison.** `match_months = total_experience_months + internship_factor × internship_months`, where `experience.internship_factor` is 0 under `strict` and 1 under `lenient` **[PD]**.

**Gaps.** Merge the month sets of all experience entries (internships included) into maximal runs of consecutive months, sorted by start. For each pair of adjacent runs, `gap = next.start − previous.end − 1`. Record every gap of one month or more with the entries on each side. `months_since_last_role` = `idx(as_of) − (last run end)` when no entry is current, else `null`.

**Career stage.** `fresher` when `total_experience_months < stage.fresher_max_months` (36), else `experienced`. The 36-month line follows the "one page under three years" convention reported for India **[S: AV-IN]**; using it as the general stage boundary is **[S+PD]**. `--stage` overrides it.

**Per-skill months.** For each canonical skill, `months_experience` = the size of the union of month sets of the dated experience entries whose header or bullets mention it; `last_used` = the latest end among them. A skill mentioned only in the Skills section, the summary or a project gets `null` for both. This is how Textkernel and RChilli derive per-skill experience **[S: TK-API, RCHILLI]**.

### 4.14 Parse-quality metrics

Enhancv's checker reports a "parse rate": the proportion of content it could interpret **[S: ENH-CHK]**. The tool defines two measures of its own **[PD]**:

- `line_assignment_rate` = non-blank lines in a section with a `standard`, `contested` or `calculated` heading, plus contact-block lines ÷ all non-blank lines.
- `field_fill_rate` = filled expected fields ÷ expected fields, where the expected fields are: name, email, phone, location; for each experience entry: title, company, start, end; for each education entry: degree, institution, end.

Both are stored rounded to three decimals.

---

## 5. Job-description parsing

No source describes how any ATS or scanner segments a JD, and no vendor says how it tells required from preferred qualifications. The design below is this project's own. Its preprocessing rules answer failure modes observed in real scanners: keywords taken from benefits and location boilerplate, and JD headings mistaken for job titles **[S: RJA]**.

### 5.1 Preparation

Normalise the JD text (§6.1). Split into lines. A JD line is a *bullet* when it matches any bullet pattern of §4.12.1. The JD's SHA-256 is computed over the normalised text, so that pasting the same JD with different line endings gives the same hash.

### 5.2 Segmentation

A line is a *JD heading* when it has at most 8 words, is not a bullet, and its normalised form (as in §4.6, with a trailing colon removed) equals or starts with an entry below. The dictionary lives in the config under `jd.headings` **[PD]**.

| Segment kind | Heading phrases |
|---|---|
| `required` | requirements, required qualifications, minimum qualifications, basic qualifications, must have, must haves, what you need, what we are looking for, what were looking for, who you are, skills required, required skills, essential, eligibility, eligibility criteria, you have, qualifications, key skills, mandatory skills |
| `preferred` | preferred qualifications, preferred skills, nice to have, good to have, bonus, bonus points, plus, desired, desired skills, desirable, its a plus if, additional qualifications |
| `responsibilities` | responsibilities, key responsibilities, roles and responsibilities, what you will do, what youll do, the role, role overview, duties, day to day, job description, about the role |
| `about` | about us, about the company, who we are, our company, company overview, our story |
| `benefits` | benefits, perks, compensation, what we offer, why join us, salary |
| `eeo` | equal opportunity, equal employment opportunity, diversity and inclusion |

Lines before the first heading form a `body` segment. Each later line belongs to the heading above it. Lines in `about`, `benefits` and `eeo` segments go into `excluded_spans` and take no part in skill or keyword extraction.

`has_explicit_requirement_split` is true when the JD has at least one `required` or `preferred` segment, or at least one sentence-level cue (§5.3).

### 5.3 Required versus preferred

Each skill mention takes the requirement of its segment (`required` → required, `preferred` → preferred, others → unspecified) unless a cue in the same sentence or bullet overrides it:

```python
CUE_REQUIRED  = r"(?i)\b(must|required|mandatory|essential|minimum|need to|needs to|should have|strong (?:knowledge|experience|proficiency))\b"
CUE_PREFERRED = r"(?i)\b(preferred|nice to have|good to have|plus|bonus|desirable|ideally|familiarity with|exposure to|a plus|an advantage|optional)\b"
```

A preferred cue wins over a required cue in the same sentence ("Must have Python; Kubernetes is a plus" is two sentences and is handled per sentence). When a skill has several mentions with different requirements, the skill's requirement is the strongest: required > unspecified > preferred.

### 5.4 Job title

Never take the title from a JD heading **[S: RJA]**.

1. If a line matches `(?i)^\s*(job title|position|role|designation|title)\s*[:\-–]\s*(.+)$`, the title is group 2 (`title_source = "label"`).
2. Otherwise, the first non-blank line, provided it has at most 10 words, is not a JD heading, does not end with a full stop and contains a title headword (§4.10) (`title_source = "first_line"`).
3. Otherwise `null`, with the warning "No job title found in the JD; title alignment is not scored."

`title_normalised`: case-fold; remove parenthesised and bracketed text; remove everything after ` - `, ` – `, ` | ` or `,`; remove requisition IDs (`\b[a-z]{0,3}\d{3,}\b`), level markers (`\b(i{1,3}|iv|v|l\d|[1-5])\b` at the end), and the seniority words of §4.10; collapse spaces.

### 5.5 Years of experience

```python
RX_YEARS = (r"(?i)(?P<min>\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\s*(?:\+|plus)?"
            r"\s*(?:(?:-|–|to)\s*(?P<max>\d{1,2}))?\s*\+?\s*(?:years?|yrs?)"
            r"(?:\s+of)?(?:\s+(?:relevant|professional|hands[- ]on|work|working|industry|total|overall))?"
            r"(?:\s*(?:experience|exp)\b)?")
```

Word numbers map to 1–10. For each match in a non-excluded segment:

- If a hard skill is matched in the same sentence, within 6 tokens after the match (or the sentence has the form "<years> … in/with/of <skill>"), record a per-skill requirement for that skill.
- Otherwise it is an overall requirement.

`min_years` = the `min` of the first overall match in a `required` segment; else the first overall match anywhere; else the largest per-skill minimum; else `null`. `max_years` is the `max` of the same match. A match of the form "0-1 years" or "freshers" (`(?i)\bfresh(er|ers|\s+graduates?)\b`) sets `min_years = 0`.

### 5.6 Degree

Run the degree trie (§4.11) over non-excluded JD text, and also match the generic words:

```python
RX_DEGREE_GENERIC = {
  "bachelor":  r"(?i)\b(bachelor'?s?|undergraduate degree|graduate degree|graduation|graduate)\b",
  "master":    r"(?i)\b(master'?s?|post[- ]?graduate|post[- ]?graduation|pg degree)\b",
  "doctorate": r"(?i)\b(ph\.?\s?d|doctorate|doctoral)\b",
}
```

In Indian usage "graduate" and "graduation" normally mean a bachelor's degree; the research flagged this reading as needing verification, so it is a config switch `jd.graduate_means_bachelor` (default true) **[PD]**.

`degree_level` is the lowest level mentioned in a required or unspecified context (a JD that says "Bachelor's or Master's" requires a bachelor's). Levels mentioned only with a preferred cue are recorded as a preferred qualification instead. `degree_fields`: the text after `in` following a degree mention, split on `,`, `/`, ` or `, with "related field" and "equivalent" removed. `degree_is_softened` is true when the sentence matches `(?i)or equivalent (practical |work )?experience`.

### 5.7 Skills and term weighting

Run the skill matcher (§6.3–§6.4) over each non-excluded line. Group mentions by canonical skill. Skills of type `soft` (and any term found in `data/soft_skills.json`) go to `soft_skills`; type `certification` to `certifications`; the rest to `skills`.

For each canonical skill `s`:

```text
w(s) = section_weight(s) × (1 + 0.25 × min(count(s) − 1, 3)) × title_boost(s) × position_boost(s)

section_weight : the largest over the skill's mentions of
                 required 1.0 | responsibilities 0.7 | body 0.6 | preferred 0.4
title_boost    : 1.5 if the skill appears in the JD title, else 1.0
position_boost : 1.1 if the skill's first mention is in the first third of the non-excluded lines, else 1.0
```

Repetition is capped at three extra mentions so that a JD which repeats a word many times does not let it dominate. The formula and every constant in it are **[PD]** (config `jd.weighting`). They express two sourced ideas: JD frequency signals importance **[S: JS-TUT, SS]**, and required criteria outrank preferred ones **[S: WD-GR, TALEO-PS]**.

A skill whose mention carries a required or preferred cue takes that section weight (1.0 or 0.4) regardless of its segment.

### 5.8 Other keywords

"Other keywords" are JD terms that are not in any skill dictionary. They carry a low weight in the score (§8.3).

1. Tokenise each non-excluded line (§6.2). Remove tokens that are part of a matched skill.
2. Form every 1-, 2- and 3-token sequence that does not cross a punctuation mark, does not start or end with a stopword, and contains no token shorter than 3 characters.
3. Keep a candidate when it lies in a `required` or `responsibilities` segment (or in `body` when the JD has no such segments) and either its stemmed form (§6.7) occurs at least twice in the JD, or it is capitalised in mid-sentence in the original text.
4. Drop a shorter candidate that is contained in a kept longer candidate with the same count.
5. Weight = `count × section_weight`. Sort by weight descending, then term ascending. Keep the first `jd.max_other_keywords` = 20.

The stopword list is `jd.stopwords` in the config: a standard English list plus JD boilerplate words (`experience, ability, strong, excellent, good, work, working, team, role, responsibilities, requirements, including, etc, years, knowledge, understanding, skills, candidate, company, looking, join, opportunity, benefits, equal, employer`) **[PD]**.

### 5.9 Knockout cues

Scan every JD line, including excluded segments, with the patterns below and record each match as a `KnockoutCue`. The rules that use them are in §7.16.

```python
KO_WORK_AUTH = r"(?i)work authori[sz]ation|authori[sz]ed to work|right to work|visa sponsorship|sponsorship|work permit|work visa|citizens?(?:hip)?\b|green card|h-?1b|security clearance"
KO_LOCATION  = r"(?i)\bon-?site\b|\bhybrid\b|\bremote\b|\brelocat\w+|\bbased (?:in|out of)\b|\bmust be located\b|\bwork from office\b|\bWFO\b|\bjob location\b|\blocation\s*:"
KO_NOTICE    = r"(?i)notice period|immediate joiners?|join(?:ing)? (?:immediately|within \d+\s*(?:days?|weeks?))|serving notice|(?:\d+)\s*days?\s*notice"
KO_TRAVEL    = r"(?i)willing(?:ness)? to travel|travel (?:up to )?\d+\s?%|night shifts?|rotational shifts?|shift timings?"
KO_LANGUAGE  = r"(?i)\b(?:fluent|fluency|proficien\w+|native)\s+(?:in\s+)?(english|hindi|german|french|japanese|spanish|mandarin|arabic|kannada|tamil|telugu|marathi|bengali)\b"
KO_ACADEMIC  = r"(?i)(\d(?:\.\d{1,2})?)\s*(?:cgpa|gpa)\b|\b(?:cgpa|gpa)\s*(?:of|>=|≥|above|minimum|min\.?)?\s*(\d(?:\.\d{1,2})?)|(\d{2})\s?%\s*(?:and above|or above|or more|throughout|aggregate|minimum)|no (?:active |standing )?backlogs?"
KO_BATCH     = r"(?i)\b(20\d{2})(?:\s*(?:/|,|and|or|&)\s*(20\d{2}))*\s*(?:batch|pass(?:ed)?[- ]?outs?|graduates?|graduating)"
```

### 5.10 JD warnings

Add a warning string to `ParsedJD.warnings` when: the JD has fewer than 80 words; no hard skill was found; no required or preferred split was found (`"No required/preferred labels found; all skills are treated as required and the grade is marked as inferred."`); no title was found; more than half of the lines were excluded as boilerplate.

---

## 6. Skill and keyword matching

The core of the matcher is dictionary phrase matching of normalised tokens against the canonical skill dictionary. Commercial tools work the same way: they look JD text up in a skill database and check presence in the resume **[S: JS-TUT, RESY]**. Synonyms and acronyms are not inferred by those tools, so an explicit alias table is required **[S: UCB, MUSE]**.

### 6.1 Normalisation

One function, applied identically to resume text, JD text and every dictionary entry:

1. Unicode NFKC. This also expands ligature characters (ﬁ → fi).
2. Replace curly quotes with straight quotes; replace U+00A0 with a space; delete U+200B, U+200C, U+200D, U+FEFF and U+00AD.
3. Replace `–` and `—` with `-`.
4. Join words hyphenated across a line break: `([a-z])-\n([a-z])` → the two letters joined.
5. Collapse runs of spaces and tabs to one space. Keep newlines.

Keep two copies: `original` (after steps 1–5) for case-sensitive checks and for display, and `folded` (`original.casefold()`) for matching. Character offsets must map between them one to one; if case-folding changes the length of a character (it does for a few non-English letters), keep the original character for that position.

### 6.2 Tokenizer

The tokenizer keeps the symbols that distinguish technical terms. It runs on the folded text.

```python
TOKEN_RE = r"(?<![a-z0-9])\.[a-z][a-z0-9]*|[a-z0-9]+(?:[.'][a-z0-9]+)*[+#]*"
```

- `c++`, `c#`, `f#`, `g++` are single tokens (trailing `+` and `#` are kept).
- `.net` is a single token (a leading dot is kept when it does not follow a letter or digit).
- `node.js`, `asp.net`, `vue.js`, `b.tech`, `ph.d` come out as single dot-joined tokens.
- `/` and `-` are separators: `ci/cd` gives `ci`, `cd`; `scikit-learn` gives `scikit`, `learn`; `python/java` gives `python`, `java`. Multi-token dictionary entries are matched as phrases (§6.3), so `CI/CD`, `CI / CD` and `CI CD` all match the entry "CI/CD".

**Protected tokens.** A token that contains `.` or `'` is kept whole only when it is in the protected set; otherwise it is split at those characters. Tokens that are purely numeric (`^\d+(\.\d+)+$`) are always kept whole. The protected set is built once at load: apply `TOKEN_RE` to every `canonical` and alias in `skill_aliases.json`, every external taxonomy entry, every value in `tech_term_casing.json` and every degree name and alias, and collect every resulting token that contains `.` or `'`. So `node.js.` at the end of a sentence gives `node.js`, while `end.Next` gives `end`, `next`.

Each token records its start and end offsets, so that the original-case text can be recovered.

### 6.3 Longest-match phrase trie

Build a token-level trie (nested dictionaries) from every surface form: each skill's `canonical` and each alias, tokenised with §6.2. Each terminal node stores the canonical skill, whether the surface form is the canonical one or an alias, and the surface form's original casing.

If two different canonical skills share a surface form, the data is ambiguous: `ats data verify` reports it as an error, and at run time the form is assigned to the skill whose case-folded canonical name sorts first.

Scan the token list from left to right. At each position take the **longest** surface form that matches; record a mention and continue after it. If nothing matches, move one token forward. Because matching is on whole tokens, `java` never matches inside `javascript`, and "machine learning engineer" beats "machine learning" when both are in the dictionary.

A token-level trie needs no third-party library and avoids the word-boundary problems that character-level keyword libraries have with `C++`, `C#` and `.NET` **[S: FLASHTEXT]**.

### 6.4 Context rules for ambiguous skills

A surface form of a skill with `requires_context: true` is accepted only when **both** conditions hold.

**Condition 1 — casing.** The original-case text of the matched span equals the casing of one of the skill's surface forms exactly. `Go` matches, `go` does not; `R` matches, `r` does not; `Swift` matches, `swift` does not. A surface form whose stored casing is all lower case (for example the alias `golang`) is exempt from this condition.

**Condition 2 — context.** At least one of:

- (a) The mention is inside the resume's Skills section, or inside a JD line that is a bullet in a `required` or `preferred` segment and has at most 12 tokens.
- (b) *List context*: in the original text, the character directly before the span (ignoring spaces) is one of `, | / ; ( : •` or the start of the line, **and** the character directly after it is one of `, | / ; ) .` or the end of the line, **and** the line contains at least two of the characters `, | / ;`.
- (c) *Cue context*: one of the three tokens before or after the span is another matched hard skill, or is in the skill's cue list. Cue lists are in the config under `matching.context_cues`; the default cue list for any skill without its own entry is `[programming, language, languages, developer, development, coding, scripting, framework]`.

```yaml
matching:
  context_cues:
    C:  [c++, c#, embedded, programming, language, languages, firmware, kernel, pointers]
    R:  [python, sas, stata, rstudio, ggplot, ggplot2, tidyverse, statistics, statistical, shiny]
    Go: [golang, goroutines, programming, language, languages, backend, microservices]
```

With these rules `C` does not match in "C-level", "Section C" or "Vitamin C"; `R` does not match in "R&D"; `go` does not match in ordinary prose. The rules and cue lists follow the research proposal and are **[PD]**.

Symbol-bearing skills (`C++`, `C#`, `.NET`, `F#`, `Node.js`) need no context rule, because the tokenizer keeps them whole. Their spelled-out aliases (`cpp`, `c sharp`, `csharp`, `dotnet`, `dot net`, `nodejs`, `node js`) belong in `skill_aliases.json`.

### 6.5 Match status of a JD skill

For each JD skill, collect the resume's mentions of the same canonical skill (hidden text excluded, §4.3).

| Status | Condition |
|---|---|
| `exact` | The resume contains, case-insensitively, at least one of the surface forms **the JD itself uses** for this skill. |
| `alias` | The resume contains the canonical name or another alias of the skill, but none of the JD's own surface forms. Example: the JD says "PostgreSQL", the resume says "Postgres". |
| `stem` | No dictionary mention, but the skill is *stem-eligible* and its stems are found (§6.7). Example: the JD says "project management", the resume says "managed projects". |
| `missing` | None of the above. |

A skill is *stem-eligible* when its type is `soft`, or when its canonical name has at least two tokens and every token is alphabetic with at least 4 letters. Single-token hard skills are never stem-matched: dictionary terms are not stemmed, so `pandas` is never treated as `panda`.

`exact_jd_phrase_present` is true for status `exact` only. The three non-missing statuses are reported separately because some real ATS searches are exact-string, and showing a variation as if it were exact hides that risk **[S: JS-OCT, MUSE2]**.

### 6.6 Evidence level and recency

For each skill found in the resume, `evidence_level` is the strongest of:

| Level | Condition |
|---|---|
| `dated_role` | Mentioned in the header or a bullet of an experience entry that is valid for date arithmetic |
| `project` | Mentioned in a project entry, or in an experience entry without valid dates |
| `summary_or_other` | Mentioned in the summary, education, certifications or any other section |
| `skills_list_only` | Mentioned only in the Skills section |

`is_recent` is true when the skill has `evidence_level = "dated_role"` and `idx(as_of) − idx(last_used) ≤ matching.recent_months` (36) **[PD]**.

These levels exist because a skill listed only in a Skills block has no dates, so a parser can assign it no months of experience and no last-used date **[S: TK-API, TK-RQ code 112]**, and because a scanner that ignored this let a keyword-stuffed resume jump from 49 to 82 **[S: RJA]**.

### 6.7 Stemming for word variations

Use the English Snowball stemmer from `snowballstemmer`. Stem only ordinary words: other keywords (§5.8), soft skills, stem-eligible skills, and job-title tokens. Never stem a single-token hard skill.

A phrase with content stems `s1 … sn` (stopwords removed) is *stem-matched* in the resume when all of its stems occur within a window of `matching.stem_window` = 8 consecutive resume tokens, in any order. A single-word keyword is stem-matched when any resume token has the same stem.

Stemming is preferred to lemmatisation because lemmatisation needs a part-of-speech model, which adds a model dependency and version drift.

### 6.8 Fuzzy matching: suggestions only

Fuzzy matching never gives score credit. It only produces "possible misspelling" hints (rule `JDM-11`).

For each JD skill with status `missing` whose canonical name is one token of at least 5 characters: compare it with every distinct resume token of at least 5 characters that is not itself a dictionary term. Report the resume token with the highest `rapidfuzz.fuzz.ratio`, provided the ratio is at least `matching.fuzzy_min_ratio` = 90; ties go to the token that sorts first. For multi-word skills and job titles use `rapidfuzz.fuzz.token_set_ratio ≥ 90` against resume lines. Tokens under 5 characters are never fuzzy-matched (java / lava, sql / sqs). The thresholds are conventional starting points with no source **[PD]**.

### 6.9 Job-title alignment

Let `J` be the set of stems of `title_normalised` tokens, stopwords removed. For each resume title (every experience entry's `title`, plus the contact `headline`), normalise it as in §5.4 and let `R` be its stem set.

```text
jaccard(J, R) = |J ∩ R| / |J ∪ R|

entry_score  = 1.0 if the two normalised titles are equal, else jaccard(J, R)
entry_score ×= 0.9 if the title is neither the headline nor the title of the most recent experience entry

title.score  = max over all resume titles of entry_score       (0 when the resume has no titles)
```

Ties go to the most recent entry. `title.method` records `"equal"` or `"jaccard"`. The formula is **[PD]**. That the job title matters is sourced: recruiters search quoted titles **[S: TALEO-KW, GH-BOOL]**, Greenhouse and Textkernel treat job titles as their own criterion **[S: GH-TM, TK-MATCH]**, and Jobscan ranks it third **[S: JS-TUT]**.

### 6.10 User keyword exclusions

The owner may exclude JD terms that do not apply (`--exclude-keyword`, repeatable; or the UI). SkillSyncer offers the same control **[S: SS]**. An excluded term is matched case-insensitively against canonical skill names and other-keyword terms. Excluded items are removed from every sum in §8.3 and §8.4, shown in the keyword table with status `excluded`, and listed in `Inputs.excluded_keywords`.

### 6.11 Boolean search simulation

#### 6.11.1 Query grammar

```text
query    := or_expr
or_expr  := and_expr ( "OR" and_expr )*
and_expr := not_expr ( "AND"? not_expr )*          # adjacency is an implied AND
not_expr := "NOT"? atom
atom     := PHRASE | TERM | "(" or_expr ")"
PHRASE   := '"' any characters except '"' '"'      # straight double quotes only
TERM     := a run of non-space characters other than ( ) ", optionally ending in *
```

- Operators are recognised only in upper case. Lower-case `and`, `or`, `not` are dropped as stop words and a note is added to the result.
- A trailing `*` is a prefix wildcard and needs at least 3 characters before it; otherwise the query has a parse error **[S: TALEO-KW]**.
- A wildcard inside quotes is a parse error **[S: TALEO-KW]**.
- Curly quotes are **not** treated as quotes, because Taleo and Greenhouse do not recognise them **[S: TALEO-KW, GH-BOOL]**. A query containing them gets the note "Curly quotes are not recognised by ATS search; the phrase was searched as separate words."
- The implied AND between adjacent terms is the documented default in Taleo and Greenhouse **[S: TALEO-KW, GH-BOOL]**.

#### 6.11.2 Matching modes

Each query is evaluated three times against the resume's `layout` text (hidden text excluded).

| Mode | Text and query preparation | A TERM matches when | Source |
|---|---|---|---|
| `literal` | Case-fold; tokenise both with §6.2 | its token sequence appears as consecutive tokens (a wildcard matches any token with that prefix) | Baseline: documented search is boolean and literal **[S: TALEO-KW, GH-BOOL]** |
| `punct_stripped` | Case-fold; replace each of `: ; . , " ' - _ & *` with a space; split on whitespace. Unquoted query terms that are a single letter or one of `no, not, the, one, and, or` are ignored. | the same, on whitespace tokens | Taleo does not index that punctuation, and ignores those stop words and all single letters **[S: TALEO-KW]** |
| `related_terms` | As `literal` | it matches literally, or the term has at least 6 letters and some resume token shares its first 6 letters | Taleo's optional "Related Terms" retrieves words with the same first 6 letters **[S: TALEO-KW]** |

A PHRASE matches when its tokens appear consecutively and in order, in every mode; `related_terms` does not relax phrases. `NOT x` is true when `x` does not match.

Bullhorn's frequency-based relevance score depends on how often terms appear across the recruiter's whole database **[S: BH]**. It cannot be reproduced locally and is not simulated.

#### 6.11.3 Automatic queries from a JD

When a JD is supplied, generate these queries in this order. `S1…Sn` are the JD's hard skills with requirement `required` or `unspecified`, sorted by weight descending then canonical name ascending, written in the JD's first surface form and quoted when they contain a space.

| # | Query | Skipped when |
|---|---|---|
| A1 | `"<title_normalised>"` | no JD title |
| A2 | `"<title_normalised>" AND S1 AND S2 AND S3` | no JD title, or fewer than 3 skills |
| A3 | `S1 AND S2 AND S3 AND S4 AND S5` (as many as exist, up to 5) | no skills |
| A4.k | `Sk` alone, for k = 1…8 | — |
| A5 | `(P1 OR P2 OR …)` over up to 6 preferred hard skills | no preferred skills |

User queries (`--queries FILE`, one per line, or the UI box) are appended with origin `user`.

`literal_hit_rate` = leaf terms found ÷ leaf terms, over the automatic queries in `literal` mode, counting each distinct leaf once.

#### 6.11.4 Acronym pairs

For each JD hard skill, look at all of its surface forms in the dictionary. A *short form* is a surface form with no space and at most 6 characters whose stored casing is upper case or contains a symbol (`SEO`, `AWS`, `CI/CD`, `K8s`). A *long form* is a surface form of two or more words. If the skill has both, record an `AcronymPair` with whether each form is present in the resume (literal mode). Rule `LANG-05` reports pairs where only one is present. The advice to include both forms is sourced **[S: SCU, AV-10, UCB]**.

---

## 7. The rule catalogue

This section is normative. Every rule here must exist in the code with the same ID, and `config/scoring.yaml` must carry one entry per rule with the defaults shown. Rule IDs are stable: an ID is never reused for a different check, and a retired rule keeps its ID with `enabled: false`.

### 7.1 How to read the catalogue

Each rule is one table row with these columns.

| Column | Meaning |
|---|---|
| **ID** | Stable rule ID. Prefixes group related checks (`FILE`, `LAY`, `TYP`, `SEC`, `CON`, `DATE`, `LEN`, `BUL`, `LANG`, `VERB`, `QUANT`, `WORD`, `CASE`, `READ`, `SUM`, `SKL`, `EDU`, `LINK`, `STUFF`, `JDM`, `KO`, `SRCH`). Many IDs are the ones the research notes proposed, kept so that the notes stay traceable. |
| **Checks** | What the rule looks at. |
| **Method** | The exact deterministic test. Named patterns (`RX_…`) and facts (`layout.…`, `derived.…`) are defined in §4–§6 or directly above the table. |
| **Sev** | Default severity: `critical`, `high`, `medium`, `low` or `info`. Severity orders the report and the fix list. No source publishes severities; every severity is **[PD]**. |
| **Pts** | The most points this rule can deduct from its score category. `0` means the rule never deducts. Every points value is **[PD]**. |
| **Mode** | How points are lost; see below. |
| **Profiles** | What the region or strictness profile changes. `—` means nothing. |
| **Fix message** | The text shown to the user. `{…}` are placeholders filled from the finding. |
| **Source** | Source keys (URLs in §13.3), or `PD` for project default. `thr PD` means the check is sourced but its threshold is a project default. |

Inside a table cell, a pipe character in a pattern is written `\|` because of Markdown table syntax. Drop the backslash when copying the pattern into code.

The section heading above each table says which score and category the rules count in (§8.2). A rule deducts only within its own category, and each category has a cap.

**Deduction modes.**

| Mode | Points lost | Status |
|---|---|---|
| `B` (binary) | all `Pts` on failure | `pass` or `fail` |
| `T` (tiered) | half of `Pts` on warn, all on fail, unless the Method column gives other amounts | `pass`, `warn` or `fail` |
| `H x` (per hit) | `x` per finding, up to `Pts`. The Method column may give different amounts for different kinds of hit. | `pass` at 0; `fail` when the cap is reached; otherwise `warn` |
| `R` (ratio) | `Pts × clamp((target − value) / (target − floor), 0, 1)` | `pass` when `value ≥ target`; `fail` when `value ≤ floor`; otherwise `warn` |
| `I` (info) | 0 | `info` when something is reported, else `pass` |

Every rule may also return `na` (not applicable to this input) or `skipped` (could not be evaluated); both lose 0 points. A rule that needs a JD returns `na` in an `ats check` run.

**Ceilings.** A few rules also cap a whole score when they fail. These are marked "ceiling" in the Method column and collected in §8.2.3.

**Severity defaults.** When the owner adds a rule to the config without a `points` value, the default comes from its severity: critical 15, high 8, medium 4, low 2, info 0 **[PD]**.

### 7.2 Rule execution

- Rules run in catalogue order. A rule sees the parsed resume, layout facts, the parsed JD and match result when present, the effective config and the data bundle. It never sees other rules' results, except where the Method column names another rule.
- A rule that raises an exception is caught by the registry and returned with status `skipped` and the message "Internal error in rule {id}: {exception class}". It never stops the run. Tests treat any such result as a failure.
- Findings inside a rule result are sorted by location (page, line, start offset) and capped at 50; the number dropped is recorded in `findings_truncated`.
- Hidden text (§4.3) is invisible to every rule except `STUFF-01`.

---

### 7.3 Parseability · file (category cap 20)

| ID | Checks | Method | Sev | Pts | Mode | Profiles | Fix message | Source |
|---|---|---|---|---|---|---|---|---|
| FILE-01 | The file type can be parsed | Sniff content (§4.1). Pass: PDF or DOCX whose extension agrees with its content. Warn (0 pts): `.txt` or `.md`, or extension disagrees with content. Fail: any other type. **Ceiling: fail sets Parseability to 0 and ends the run.** | critical | 20 | B | — | "Save the resume as a text-based PDF or a .docx file. {ext} files are refused or mis-read by many ATS and cannot be read by this tool." | GH, WK, JR |
| FILE-02 | The PDF has a real text layer | §4.3. Fail: at least one page is textless. Warn: no page is textless but visible characters ÷ pages < 200. **Ceiling: if every page is textless, Parseability is 0 and the run ends.** | critical | 20 | T | — | "{n} of {pages} pages have no selectable text. Most parsers do not run OCR and will see nothing. Export the file from a word processor instead of scanning it or saving it as an image." | GH, WK, AV-10; thr PD |
| FILE-03 | File size | 1 MB = 1,048,576 bytes. Fail: size > 2.5 MB. Warn: size > 2.0 MB. | high | 8 | T | — | "The file is {size} MB. Greenhouse cannot parse resumes over 2.5 MB and several checkers cap uploads at 2 MB. Remove or compress images." | GH (2.5 MB); ENH-CHK (2 MB) |
| FILE-04 | File name | Let `stem` be the name without extension. One hit for each: no word of the candidate's name (3 letters or more) occurs in `stem`, case-insensitively; `stem` matches `RX_FILENAME_JUNK`; `stem` contains a space or any character outside `[A-Za-z0-9_-]`. | low | 2 | H 1 | — | "Rename the file to Firstname_Lastname_Resume.{ext}. Avoid 'final', version numbers, copies and spaces." | WK, JR; pattern PD |
| FILE-05 | The file is not password-protected | `source.is_encrypted`. Fail: encrypted and no text extracts. Warn: encrypted but text extracts. **Ceiling: fail sets Parseability to 0 and ends the run.** | critical | 20 | T | — | "The file is password-protected or restricted. Remove the protection; a parser cannot open it." | PD |
| FILE-06 | PDF fonts are embedded and mapped to Unicode | Over fonts with `char_share ≥ 0.01`. Fail: a font has `has_tounicode = false` and `embedded = false`. Warn: either is false. Skipped when both are `null`. PDF only. | medium | 4 | T | — | "Font '{font}' is not embedded or has no Unicode map, so its text can extract as wrong characters. Re-export with fonts embedded, or use a standard font." | JS-M, AV-10; test PD |
| FILE-07 | Extracted text is not garbled | `layout.garbled`. Fail: `ratio > 0.01`. Warn: any count above 0. **Ceiling: fail caps Parseability at 60.** | high | 12 | T | — | "The extracted text contains {n} unreadable characters, for example '{sample}'. A parser sees the same. Change the font or the export method and check the Parser view again." | JS-M, AV-10; thr PD |
| FILE-08 | PDF document properties | Warn when Title matches `(?i)template\|untitled\|^document\d*$\|^microsoft word - ` or when Author is non-empty and shares no word with the candidate's name. | low | 1 | B | — | "Document properties show Title '{title}' and Author '{author}'. Set them to your own name." | WK |
| FILE-09 | The file came from a design tool | Info when Producer or Creator matches `(?i)canva\|figma\|photoshop\|illustrator\|indesign\|sketch\|powerpoint\|keynote`. | info | 0 | I | — | "This file was created with {tool}. Design tools often produce layouts that parsers misread. Check the Parser view carefully." | PD |
| FILE-10 | PDF or DOCX advisory | Always `info`. Never deducts. Text depends on file type and region. | info | 0 | I | `india_*`: append the Naukri sentence | PDF: "A text-based PDF is accepted by most systems. One ATS vendor (Workable) prefers .docx; if a portal asks for Word, upload .docx." DOCX: "A .docx is the conservative choice for older systems. Several career sources prefer PDF because it preserves layout; follow whatever the application form asks for." India: "One India guide recommends .docx when uploading to Naukri." | WK, SCU, JS-M, GH, JR |
| FILE-11 | Text drawn twice (fake bold) | `layout.duplicate_char_ratio`. Fail: > 0.02. Warn: > 0. PDF only. | medium | 4 | T | — | "Some text is drawn twice to fake bold. A parser may read doubled letters ('SSkkiillss'). Use the font's real bold style." | PD |

```python
RX_FILENAME_JUNK = r"(?i)(?:^|[_\-\s(])(final|copy|draft|new|latest|updated|edited|v\d+|\d{6,8})(?:$|[_\-\s)])|\(\d+\)"
```

### 7.4 Parseability · layout (category cap 25)

| ID | Checks | Method | Sev | Pts | Mode | Profiles | Fix message | Source |
|---|---|---|---|---|---|---|---|---|
| LAY-01 | Single-column layout | PDF: fail when any page has 2 or more columns (§4.3). DOCX: fail when any section has `w:cols/@w:num > 1`, or one table of 2 or more columns holds more than half of the document's words. | high | 10 | B | `strict`: 10 pts, severity high. `lenient`: 4 pts, severity medium. | "Page {page} is laid out in {n} columns. A parser that reads straight across mixes the columns together. Use a single column." | GH, WK, TK-COL, TK-RQ (code 433) |
| LAY-02 | No tables for content | Fail: any counted table that is not a simple grid, or any nested table. Warn: only simple grids (§4.3). | high | 8 | T | `lenient`: 4 pts, severity medium | "A {rows}×{cols} table was found on page {page}. Extraction strips table structure, so dates detach from job titles. Use plain lines, and align dates with a tab." | GH, WK, AV-10, JS-TAB |
| LAY-03 | No text boxes or frames | `layout.text_box_count > 0`. DOCX only; `na` for PDF, where text boxes cannot be told apart from ordinary text. | high | 8 | B | — | "{n} text boxes or frames were found. Their content is read out of order or skipped. Move it into the body text." | GH, RA |
| LAY-04 | Nothing essential in the page header or footer | Fail (12 pts): header or footer text contains an email, phone number, link or the candidate's name **and** that item appears nowhere in the body. Warn (1 pt): any other header or footer text. PDF detection is limited as described in §4.3. | critical | 12 | T | — | "Your {item} appears only in the page {zone}. Many parsers skip headers and footers. Put all contact details in the first lines of the body." | GH, WK, JS-M |
| LAY-05 | No embedded images | Warn: any image. Fail: 3 or more images, or images covering more than 10% of any page. | medium | 4 | T | — | "{n} image(s) found. Parsers cannot read text inside images, and images inflate the file size. Remove them." | GH, JS-M |
| LAY-06 | No skill bars or charts | Fail when `bar_like_rects ≥ 4` or `curve_count ≥ 8`. PDF only. | medium | 4 | B | — | "Graphics that look like skill bars or charts were found. They vanish on extraction. State the level in words, for example 'Java (Expert)'." | JS-M, AV-10; thr PD |
| LAY-07 | No icon glyphs | One hit per distinct character, outside bullet positions, that is in U+E000–U+F8FF, U+1F300–U+1FAFF or U+2600–U+27BF, or is set in a font whose name matches `RX_ICON_FONT`. | medium | 4 | H 1 | — | "Icon '{glyph}' next to '{text}'. Icons can extract as gibberish. Replace each with a text label such as 'Phone:' or 'Email:'." | JS-M, JSH |
| LAY-08 | Page margins | Fail: any margin below 0.5 in. Pass with a note when the smallest margin is between 0.5 and 0.75 in. | medium | 3 | B | — | "The {side} margin is {value} in. Keep every margin at 0.5 in or more; 0.75–1.0 in is the usual advice." | MIT, JR (0.5 in); SCU (0.75–1 in) |
| LAY-09 | No letter-spaced text | `layout.letter_spaced_runs` is not empty. | high | 8 | B | — | "'{text}' is written with spaces between the letters. A parser reads separate letters, not a word. Remove the character spacing." | GH, WK |
| LAY-10 | Reading order is stable | `v` = the smallest non-null value in `layout.reading_order_similarity`. Pass: `v ≥ 0.95`. Warn: `0.90 ≤ v < 0.95`. Fail: `v < 0.90`. PDF only. | high | 10 | T | — | "Two ways of reading this PDF give different text order (similarity {v}). A parser may read your content out of sequence. Compare the two orders in the Parser view and simplify the layout." | TK-COL, JSH; thr PD |
| LAY-11 | Name rendered as an image | Info when `CON-01` fails and an image's centre lies in the top 20% of page 1. A diagnosis attached to `CON-01`; never deducts. | info | 0 | I | — | "Your name was not found as text and there is an image at the top of page 1. If your name is a picture or WordArt, type it as text." | WK, GH |
| LAY-12 | Job headers share one format | Over experience entries (2 or more). Pass: all `header_signature` values equal. Warn: not all equal. Fail: the most common signature covers fewer than half of the entries. | medium | 4 | T | — | "Job headers use different layouts ({signatures}). Use the same order of title, company, location and dates for every job." | GH |
| LAY-13 | Divider lines used sparingly | Warn when `horizontal_rules` exceeds the number of sections plus 2. | low | 1 | B | — | "{n} divider lines found. Use simple lines sparingly, between sections only." | SCU, RA; thr PD |
| LAY-14 | Standard page size | Info when page 1 is neither A4 (595 × 842 pt) nor US Letter (612 × 792 pt), within 2 pt. | info | 0 | I | — | "Page size is {w} × {h} pt. Use A4 for India, the UK and the EU, or US Letter for the US." | PD (no source found) |
| LAY-15 | No rotated text | `layout.rotated_char_count > 0`. PDF only. | medium | 3 | B | — | "{n} characters are rotated. Parsers read rotated text out of order. Set all text horizontally." | PD |

```python
RX_ICON_FONT = r"(?i)fontawesome|font ?awesome|material ?(icons|symbols)|icomoon|glyphicons|ionicons|webdings|wingdings|dingbats"
```

`LAY-01` and `LAY-10` often fail together. That is intended: the first reports the cause, the second measures the effect, and the category cap limits their combined cost.

### 7.5 Parseability · typography (category cap 10)

No ATS vendor publishes a list of safe fonts or sizes. The whitelist and size ranges are career-blog and university convention **[S: JS-F, RA, SCU, MIT]**. No source shows that bold, italics, underline or capitals break parsing; rules about them are low severity or informational.

| ID | Checks | Method | Sev | Pts | Mode | Profiles | Fix message | Source |
|---|---|---|---|---|---|---|---|---|
| TYP-01 | Standard font | For each family with `char_share ≥ 0.05`. Fail: the family matches `RX_DECORATIVE_FONT`. Warn: the family is not in `data/ats_safe_fonts.json` (case-insensitive). | low | 3 | T | — | "Font '{font}' is not a standard resume font. Use one of: {safe_fonts}." | JS-F, RA, AV-10 |
| TYP-02 | Few font families | Count families with `char_share ≥ 0.02`. Warn: 3. Fail: 4 or more. | low | 2 | T | — | "{n} fonts are used ({fonts}). Use one font throughout; two at most." | WK, JS-F |
| TYP-03 | Body font size | `layout.body_font_size`. Pass: from `body_min_pt` to 12. Fail: below `body_min_pt`. Warn: above 12. | medium | 4 | T | `strict`: `body_min_pt` = 10. `lenient`: 8.5 | "Body text is {size} pt. Use 10–12 pt." | SCU, JS-F, MIT, RA (10–12); REZI (8.5–11, used for lenient) |
| TYP-04 | No very small text | Fail when `layout.min_font_size < min_any_pt`. | medium | 3 | B | `strict`: 9. `lenient`: 8 | "Some text is {size} pt ('{text}'). Keep all text at 10 pt or larger." | MIT; thr PD |
| TYP-05 | Section heading size | Median size of heading lines. Warn unless it is at least body size + 1 and at most 18. | low | 1 | B | — | "Section headings are {size} pt against a {body} pt body. Make headings 12–16 pt and larger than the body." | ENH-H, SCU, RA |
| TYP-06 | Name size | Warn unless the name line is 14–22 pt and is the largest text on page 1. | low | 1 | B | — | "Your name is {size} pt. Make it the largest text on the page, between 14 and 22 pt." | JS-F, JR, ENH-H |
| TYP-07 | Safe bullet glyphs | One hit per distinct bullet glyph that is not one of `•` `-` `*` `–`. Private-use glyphs and glyphs from Symbol or Wingdings fonts are hits. | medium | 4 | H 2 | — | "Bullet '{glyph}' can extract as a box or a question mark. Use • or -." | SCU, RA, AV-10 |
| TYP-08 | No ligature characters | `layout.ligature_chars > 0`. The matcher normalises them (§6.1), so matching inside this tool is unaffected; other parsers may not. | high | 6 | B | — | "{n} ligature characters (such as ﬁ and ﬂ) are stored as single glyphs. A word like 'financial' may then fail a keyword search. Turn ligatures off, or for LaTeX add the cmap package." | AV-10, AV-TEX |
| TYP-09 | No invisible or typographic characters | Fail: any zero-width character (U+200B, U+200C, U+200D, U+FEFF). Warn: any curly quote, em dash, ellipsis character or non-breaking space. | low | 2 | T | — | "{n} special characters found ({kinds}). Use straight quotes, a hyphen or en dash, and ordinary spaces." | AV-10 |
| TYP-10 | Text contrast | Fail when a colour with `char_share ≥ 0.005` has contrast below 4.5 and at least 1.5 against its background. (Below 1.5 is hidden text, `STUFF-01`.) | medium | 3 | B | — | "Text in colour {hex} has a contrast of {ratio}:1. Use dark text on a white background." | SCU, JR; thr PD (WCAG 4.5:1) |
| TYP-11 | Few text colours | Count colours with `char_share ≥ 0.01`. Warn: more than `max_colors`. Fail: more than `max_colors + 2`. | low | 1 | T | `strict`: 2. `lenient`: 3 | "{n} text colours are used. Keep to black plus one accent colour." | SCU, ENH-H; thr PD |
| TYP-12 | Headings styled alike | Warn unless every section heading has the same size (to 0.5 pt), boldness and capitalisation. | low | 1 | B | — | "Section headings are styled differently ({examples}). Give every heading the same size, weight and capitalisation." | HARV, ENH-H |
| TYP-13 | Emphasis used with restraint | Info when more than 3 all-caps lines lie outside headings and the name, or more than 20% of body lines are italic, or more than 30% of body characters are bold. | info | 0 | I | — | "Heavy use of {kind}. Use bold sparingly, for headings and key facts." | MIT, HARV |
| TYP-14 | One bullet glyph | Warn when experience bullets use more than one glyph. | low | 1 | B | — | "Bullets use different glyphs ({glyphs}). Use one." | PD |

```python
RX_DECORATIVE_FONT = r"(?i)comic|script|brush|handwrit|papyrus|curlz|chiller|jokerman|impact|lobster|pacifico|courier|typewriter"
```

### 7.6 Parseability · sections (category cap 20)

| ID | Checks | Method | Sev | Pts | Mode | Profiles | Fix message | Source |
|---|---|---|---|---|---|---|---|---|
| SEC-01 | Required sections exist | One hit (8 pts) per missing section among `education`, `skills` and `experience`. For career stage `fresher`, a `projects` section satisfies the experience requirement. A section with `heading_status = "calculated"` counts as present here and is reported by `SEC-02`. | critical | 16 | H 8 | stage | "No {section} section was found. Add one under the plain heading '{standard_heading}'." | SCU, SS, TK-RQ (codes 412–414) |
| SEC-02 | Headings are standard labels | Per section heading: status `avoid` 3 pts; `calculated` 3 pts; `unknown` 2 pts; `contested` 1 pt. | medium | 8 | H | `lenient`: `contested` 0 pts | "Heading '{heading}' is not a label parsers look for. Use '{standard_heading}'." For `calculated`: "Your {section} content has no heading. Add the heading '{standard_heading}' on its own line." | WK, AV-H, ENH-H, SCU, TK-RQ (codes 325, 415, 416) |
| SEC-04 | One section per heading | One hit per heading that joins two section types with `and`, `&` or `/` and is not itself in a `standard` list (for example "Skills & Education"). | low | 1 | H 1 | — | "Heading '{heading}' combines two sections. Give each its own heading." | AV-H |
| SEC-06 | Reverse-chronological order | Within `experience`, and separately within `education`: the end month indices of dated entries must not increase down the page, and a current entry must come first. Fail on any violation. | high | 6 | B | — | "'{entry}' is listed after an older entry. Put the most recent first." | HARV, WK, SCU |
| SEC-07 | Not a functional resume | Fail when a section of type `skills` or `other` with 4 or more bullets comes before `experience` **and** experience entries average fewer than 1 bullet each. | medium | 4 | B | — | "This looks like a functional (skills-based) resume: achievements sit under skill headings and jobs have no bullets. Parsers and recruiters expect achievements under each job." | WK, JSH |
| SEC-09 | Each job has title and company | Per experience entry: missing title 2 pts; missing company 2 pts; missing location 0.5 pt. (Missing dates are `DATE-01`.) | high | 6 | H | — | "Job {n} ('{header}') has no recognisable {field}. Put title, company, location and dates on the header lines." | SCU, AV-10 |
| SEC-10 | Each degree has its fields | Per education entry: missing degree 1.5 pts; missing institution 1 pt; missing end date 1 pt. Textkernel's code 233 advises against dates in education; it is US-centric and is deliberately not applied. | medium | 4 | H | — | "Education entry {n} has no recognisable {field}. Give degree, institution and graduation (or expected) month and year." | SCU, JR |
| SEC-11 | Job titles are not abbreviated | One hit per experience title matching `RX_TITLE_ABBR`. | low | 2 | H 1 | — | "Title '{title}' is abbreviated. Write it in full ('Senior', not 'Sr.')." | GH |
| SEC-12 | Heading on its own line | One hit per section with `heading_inline = true`. | low | 2 | H 1 | — | "Heading '{heading}' shares a line with its content. Put the heading on its own line directly above the content." | TK-RQ (code 151) |
| SEC-13 | No duplicate sections | One hit per section type (other than `other`) that occurs in two or more separate places. | medium | 3 | H 1.5 | — | "There are {n} separate {section} sections. Merge them into one." | TK-RQ (code 323) |
| SEC-14 | No empty sections | One hit per section whose content has no words. | low | 1 | H 1 | — | "Section '{heading}' is empty. Remove it or fill it." | TK-RQ (code 324) |
| SEC-15 | Content sits under recognised headings | `value = derived.line_assignment_rate`; target 0.95, floor 0.70. | medium | 4 | R | — | "{pct}% of lines sit under headings a parser would recognise. The highlighted lines in the Parser view belong to no recognised section." | TK-RQ (code 325), ENH-CHK; thr PD |
| SEC-16 | No oversized secondary section | Warn when one section other than `experience` and `education` has more words than those two combined. For stage `fresher`, `projects` is also exempt. | medium | 2 | B | stage | "Section '{heading}' ({n} words) is larger than Experience and Education together ({m} words). Parsers treat that as a structural problem; trim it." | TK-RQ (code 303) |
| SEC-17 | Company names are recognisable | Info listing each company with no company-suffix word (§4.10). | info | 0 | I | — | "Greenhouse notes that company names without identifying words (Inc., Ltd, LLC, Pvt Ltd) may not be recognised. Where the legal name has such a word, include it: {companies}." | GH |
| SEC-18 | Expected fields were extracted | `value = derived.field_fill_rate`; target 0.90, floor 0.50. | medium | 4 | R | — | "Only {pct}% of expected fields could be extracted. Missing: {fields}." | ENH-CHK; thr PD |
| SEC-19 | Reasonable number of jobs | Warn when there are more than 30 experience entries. | low | 1 | B | — | "{n} jobs are listed. Parsers flag resumes with more than 30." | TK-RQ (code 331) |

```python
RX_TITLE_ABBR = r"(?i)\b(sr|jr|mgr|exec|asst|assoc|engr|dev|admin|mktg|mgmt|svp|avp)\b\.?"
```

### 7.7 Parseability · contact (category cap 15)

| ID | Checks | Method | Sev | Pts | Mode | Profiles | Fix message | Source |
|---|---|---|---|---|---|---|---|---|
| CON-01 | Name is the first line | Fail: no name found (§4.7). Warn: found, but not on the first non-blank line. | critical | 8 | T | — | "Your name was not found on the first line. Put your full name, as plain text, alone on the first line." | AV-10, GH, WK |
| CON-02 | Email address | Fail: none found. Warn: found, but only outside the contact block. | critical | 8 | T | — | "No email address was found in the contact lines. Add it as plain text near the top." | HARV, MIT, TK-RQ (code 211) |
| CON-03 | Professional email | One hit for each: the local part has 4 or more consecutive digits; the local part contains a word from `contact.unprofessional_words`; the domain is in `contact.legacy_domains`; the domain ends in `.edu` or `.ac.in` (may expire). | low | 2 | H 1 | — | "Email '{email}': {reason}. Use a personal address based on your name that you will keep." | JR, ENH-CHK; lists PD |
| CON-04 | Phone number with country code | Fail (6 pts): no valid phone (§4.7). Warn (1 pt): a phone without a country code, where the profile requires one. | critical | 6 | T | `india_private`, `global`: country code required. `india_campus`: not required | "No phone number was found." / "Write the phone number with its country code: +91 98765 43210." | JR, TK-RQ (code 212) |
| CON-05 | Location | Fail when no location was found. | low | 2 | B | — | "No location was found. Add 'City, State' or 'City, Country' to the contact line." | SS, SCU |
| CON-06 | LinkedIn URL | Fail (3 pts): no LinkedIn link. Warn (1 pt): the profile slug ends in `-` followed by 8 or more hex digits, which is the auto-generated form. | medium | 3 | T | — | "No LinkedIn URL was found. Add linkedin.com/in/yourname." / "Customise your LinkedIn URL; it still has the auto-generated suffix." | SCU, RA, CC |
| CON-07 | GitHub or portfolio link | Fail when the resume has neither a GitHub link nor a portfolio link. | medium | 2 | B | — | "No GitHub or portfolio link was found. For software and data roles, add github.com/yourname." | PD |
| CON-11 | Contact details are at the top | One hit per contact item (email, phone, LinkedIn) whose first occurrence is not within the first 12 non-blank lines of page 1. | high | 4 | H 2 | — | "Your {item} first appears on line {line}. Put all contact details in the first lines of page 1." | TK-RQ (code 311), SCU |
| CON-12 | Links are visible as text | One hit per link with `from_annotation_only = true`. | low | 2 | H 1 | — | "'{label}' is a hyperlink whose address is not visible. Plain-text extraction keeps only the label. Write the address itself: {url}." | RA |
| CON-14 | One email, one phone | One hit when more than one distinct email is present; one when more than one phone. | low | 2 | H 1 | — | "{n} {item}s were found. Give one." | TK-RQ (codes 131–133) |
| CON-15 | Headline under the name | Warn when there is no headline (§4.7). | low | 1 | B | — | "Add a one-line professional title under your name, for example 'Backend Engineer'." | SS |

```yaml
contact:
  unprofessional_words: [cool, hot, sexy, king, queen, rockstar, ninja, lover, cute, baby, angel,
                         devil, killer, boss, swag, "420", "69"]
  legacy_domains: [hotmail.com, yahoo.com, yahoo.co.in, rediffmail.com, aol.com]
```

No source gives a rule set for a "professional" email address; both lists above are **[PD]**.

### 7.8 Parseability · dates (category cap 10)

Date classes are defined in §4.9.2.

| ID | Checks | Method | Sev | Pts | Mode | Profiles | Fix message | Source |
|---|---|---|---|---|---|---|---|---|
| DATE-01 | Every job has a start and an end with month and year | Per experience entry: start or end missing or unparseable 2.5 pts; a date with `precision = "year"` costs `year_only_pts`. | high | 6 | H | `strict`: `year_only_pts` = 2.5. `lenient`: 1 | "Job '{entry}' has {problem}. Write both dates with month and year: 'Mar 2022 – Present'. A year-only date is read as January, which can cost up to 11 months of experience at each end." | SCU, JS-M, RA, TK-API, TK-RQ (codes 224, 225, 419) |
| DATE-02 | One date format throughout | Collect the `format_class` of every date in experience and education, ignoring `present` and `present_alt`. `May` fits both `mon_yyyy` and `month_yyyy`. Fail when more than one class remains. | medium | 3 | B | — | "Dates use {n} formats ({examples}). Choose one — 'Mar 2022' or '03/2022' — and use it everywhere." | SCU, JS-M, AV-10 |
| DATE-03 | Current role ends with "Present" | One hit per date of class `present_alt`. | low | 1 | H 0.5 | — | "Replace '{token}' with 'Present'." | RA, AV-10 |
| DATE-04 | No discouraged date forms | One hit per date of class `m_yyyy`, `mm_yyyy_alt`, `yyyy_mm`, `mon_dot_yyyy`, `apostrophe_year` or `season`. | medium | 3 | H 1 | — | "'{date}' is a form parsers misread. Write 'Mar 2023' or '03/2023'." | SCU, JS-M, RA |
| DATE-05 | One range separator | Classify each range's separator as `dash` (hyphen, en dash or em dash) or `word` (to, until, till, through). Warn when both kinds occur. | low | 1 | B | — | "Date ranges use both dashes and words. Use one style: 'Mar 2022 – Jun 2024'." | PD |
| DATE-06 | Employment gaps | Info listing each gap longer than `gap_months` (6). Never deducts; the flag is carried by `KO-07`. | info | 0 | I | — | "There is a {n}-month gap between '{before}' and '{after}'. Be ready to explain it; some employers filter on gaps over six months." | HBS-GAZ, HARV |
| DATE-07 | Dates are logical | Per experience entry: end before start 2 pts; start later than `as_of` 2 pts. Overlapping non-internship jobs are listed as information at 0 pts. | medium | 3 | H | — | "Job '{entry}': {problem}." | PD |
| DATE-08 | Dates sit next to the title | One hit per entry with `date_line_distance > 1`. | high | 4 | H 2 | — | "The dates for '{entry}' are {n} lines from its title. Keep title, company and dates within one line of each other." | AV-10; thr PD |
| DATE-09 | Lines do not start with the date | One hit per header line whose first fragment is the date. | low | 1 | H 0.5 | — | "The line for '{entry}' starts with its date. Put the title or company first and the date at the end." | HARV, RA |
| DATE-10 | A date range is not split across lines | One hit per entry whose start and end dates are on different lines. | medium | 3 | H 1.5 | — | "The dates for '{entry}' are split over two lines. Write the whole range on one line." | TK-RQ (code 418) |
| DATE-11 | A role in the past year | Info when `derived.months_since_last_role > 12`. | info | 0 | I | — | "Your most recent role ended {n} months ago and nothing is marked 'Present'. Parsers flag resumes with no job in the past year." | TK-RQ (code 226) |
| DATE-12 | Old history is condensed | Warn when an entry that ended more than `old_role_months` (180) before `as_of` still has more than 2 bullets. | low | 1 | B | — | "'{entry}' ended over 15 years ago and still has {n} bullets. Condense old roles, or move them to an 'Earlier Experience' section." | TK-RQ (code 227), ENH-H; thr PD |
| DATE-13 | No ambiguous all-numeric dates | One hit per match of `RX_NUMERIC_FULL_DATE` anywhere in the resume. | low | 1 | H 0.5 | — | "'{date}' can be read as day/month or month/day. Write the month as a word: '15 Mar 2002'." | AV-IN |

```python
RX_NUMERIC_FULL_DATE = r"\b\d{1,2}[/.-]\d{1,2}[/.-](?:\d{4}|\d{2})\b"
```

### 7.9 Quality · impact (category cap 30)

These rules measure whether bullets show actions and results. The direction of each rule is well supported: university career centres say to start with an action verb and to quantify **[S: HARV, MIT, BU]**, and vendor datasets report higher interview rates for distinct action verbs and for numbers **[S: GRF, CC]**. Those datasets are correlational, mostly from the US, and reported second-hand; they justify the direction of a rule, not its threshold. Every threshold below is **[PD]** unless a source is named for it.

"Bullets" means bullets in experience and project entries unless a rule says otherwise.

| ID | Checks | Method | Sev | Pts | Mode | Profiles | Fix message | Source |
|---|---|---|---|---|---|---|---|---|
| LANG-03 | Bullets start with an action verb | `value` = bullets whose opener class is `verb` or `unlisted_verb` ÷ all bullets. Target 0.90, floor 0.50. Findings list each bullet that does not qualify, with its opener class. | medium | 8 | R | — | "{n} of {total} bullets do not start with an action verb. Start each with a verb such as {examples}: '{bullet_start}…'" | HARV, MIT, BU; thr PD |
| VERB-02 | No "-ing" or "-s" openers | One hit per bullet whose opener class is `verb_gerund`, `unlisted_gerund` or `verb_third_person`. | low | 2 | H 0.5 | — | "'{token}…' — start with the plain verb: '{past}' for past work, '{base}' for current work." | BU, JS-W |
| VERB-03 | Opening verbs are not overused | For each canonical opening verb across the whole resume: 3 uses 0.5 pt; 4 or more uses 1.5 pts. | medium | 4 | H | — | "'{verb}' opens {n} bullets. Vary it: {alternatives}." (Alternatives are other verbs from the same category in `action_verbs.json`, alphabetical, at most five.) | JS-W, GRF; thr PD |
| VERB-04 | No repeated opener within a job | Per experience entry: the same canonical opener on consecutive bullets, or 3 or more times, 1 pt; twice and not consecutive, 0.5 pt. | low | 2 | H | — | "In '{entry}', {n} bullets start with '{verb}'." | JS-W; thr PD |
| VERB-05 | Variety of opening verbs | `value` = distinct canonical openers ÷ verb-opened bullets. Target 0.80, floor 0.60. `na` when there are fewer than 5 verb-opened bullets. | low | 2 | R | — | "Only {distinct} different verbs open {total} bullets. Aim for a different verb on at least four bullets in five." | GRF; thr PD |
| VERB-06 | Leadership verbs are present | Info: the count of bullets whose opener belongs to a category whose name contains `leadership` or `management`. For stage `experienced`, a count of 0 is reported. | info | 0 | I | stage | "No bullet opens with a leadership verb (Led, Directed, Mentored …). If you led people or work, say so." | GRF, ENH-CHK |
| QUANT-01 | Share of bullets with a metric | `value` = sum of `metric_weight` over experience bullets ÷ experience bullets. Target 0.40, floor 0.10. Findings list the experience bullets with no metric. | medium | 8 | R | — | "{pct}% of experience bullets contain a number. Aim for at least 40%. Bullets without one: {list}." | HARV, MIT, REZI; thr PD |
| QUANT-02 | At least five quantified bullets | `value` = the number of bullets in the whole resume with `metric_weight = 1`. Target 5, floor 0. | medium | 4 | R | — | "{n} bullets contain a measurable result. A large resume dataset used five or more as its bar; only about a quarter of resumes met it." | CC (the five-metric threshold) |
| QUANT-03 | Every job shows a result | One hit per experience entry with 2 or more bullets and no metric. | low | 3 | H 1 | — | "'{entry}' has no measured result. Add a number to at least one bullet: how many, how much, how fast." | REZI, BU |
| QUANT-04 | Bullets have action, measure and method | `value` = mean `xyz.score` over experience bullets. Target 2.0, floor 1.0. | low | 3 | R | — | "Bullets average {value} of 3 parts (action verb, measurable result, how you did it). Weakest: '{bullet}'." | XYZ, JS-W, JSH; thr PD |
| SKL-02 | Listed skills are evidenced | `value` = hard skills in the Skills section whose `evidence_level` is not `skills_list_only` ÷ hard skills in the Skills section. Target 0.70, floor 0.30. `na` when the Skills section has fewer than 3 hard skills. | medium | 4 | R | — | "{n} listed skills never appear in a job or project: {skills}. A parser cannot date a skill that is only in a list. Mention each in a bullet where you used it." | TK-RQ (code 112), BU, ENH-CHK; thr PD |

### 7.10 Quality · wording (category cap 25)

Patterns used by this category:

```python
RX_PRONOUN_I     = r"(?<![A-Za-z0-9/.&+#-])I(?:'m|'ve|'d|'ll)?(?![A-Za-z0-9/.&+#-])"   # case-sensitive
RX_PRONOUN_WORDS = r"(?i)\b(me|my|mine|myself|we|our|ours|ourselves)\b"
RX_PRONOUN_US    = r"\bus\b"                                                          # case-sensitive: "US" is a country

RX_PASSIVE = (r"(?i)\b(am|is|are|was|were|be|been|being|got|gets)\s+(?:\w+ly\s+)?"
              r"(\w+(?:ed|en)|built|made|done|given|taken|sent|led|held|kept|run|set|shown|sold|told|won|"
              r"written|chosen|driven|grown|known)\b")

RX_CONTRACTION = r"(?i)\b\w+'(?:t|re|ve|ll|d|m)\b|\b(gonna|wanna|kinda|sorta|stuff|awesome|cool)\b"
```

```yaml
wording:
  roman_numeral_context: [phase, level, part, class, type, grade, tier, stage, category, volume, chapter,
                          section, engineer, developer, analyst, scientist, associate, consultant, architect]
  passive_allow: [promoted, awarded, selected, recognized, recognised, elected, nominated, invited,
                  ranked, appointed, featured, published]
  adverb_allow: [only, early, daily, weekly, monthly, quarterly, yearly, annually, family, supply, apply,
                 reply, assembly, friendly, likely, anomaly, multiply, comply, rely, ally, july, italy,
                 nearly, approximately, roughly, respectively]
  number_lead_ins: [about, around, approximately, over, nearly, roughly, almost]
  cliche_free_hits: 1
  weak_points:     {high: 1.5, medium: 1.0, low: 0.5}
  buzzword_points: {high: 1.5, medium: 1.0, low: 0.5}
```

A match of `RX_PRONOUN_I` is ignored when the token before it is in `roman_numeral_context` ("Software Engineer I", "Phase I"). A match of `RX_PASSIVE` is ignored when its participle is in `passive_allow`: achievement passives such as "was promoted" are acceptable.

Phrase lists are matched on the token sequence (§6.2), case-insensitively, with hyphens and spaces treated alike. Longer phrases are matched first, and a token belongs to at most one phrase hit.

| ID | Checks | Method | Sev | Pts | Mode | Profiles | Fix message | Source |
|---|---|---|---|---|---|---|---|---|
| WORD-01 | Weak phrases | Match `data/weak_phrases.json` in bullets and the summary. A phrase with `weak_unless_metric: true` is not a hit in a bullet that has a metric. Points per hit by the phrase's severity (`weak_points`), doubled when the phrase opens the bullet. | medium | 8 | H | — | "'{phrase}' describes a duty, not an action. Start with what you did: {replacements}." | BU, JS-W, HARV; list and points PD |
| WORD-02 | Clichés and buzzwords | Match `data/buzzwords.json` items of category `cliche` anywhere outside the contact block. The first `cliche_free_hits` hits are free. Later hits cost `buzzword_points` by severity. With a JD: a hit that is one of the JD's soft skills is exempt from points and reported as information. | medium | 5 | H | — | "'{phrase}' is a claim with no evidence. Remove it, or show it with a result." | CB, CNBC-BZ, REZI, CC; allowance PD |
| WORD-03 | Filler words | Match items of category `filler`. | low | 3 | H 0.5 | — | "Delete the filler word '{word}'." | REZI, CNBC-BZ |
| WORD-04 | Vague quantifiers | Match items of category `vague_quantifier`. Exempt: a word in `number_lead_ins` followed within two tokens by a digit; and "significant", "substantial" or "considerable" in a bullet that has a metric. | low | 3 | H 0.5 | — | "'{word}' is vague. Give the number: how many, how much, how often." | HARV; list PD |
| WORD-05 | Adverb overuse | An adverb is a token of 5 or more letters ending in `ly` that is not in `adverb_allow`. Fail: adverbs exceed 2% of all words. Warn: any bullet has more than one adverb. | low | 2 | T | — | "{n} adverbs ({examples}). Let the result carry the emphasis; delete most of them." | PD |
| VERB-01 | No adverb before the opening verb | One hit per bullet with a `leading_adverb` (§4.12.3). | low | 1 | H 0.5 | — | "'{adverb} {verb}…' — delete '{adverb}' and start with the verb. The number should show the success." | PD |
| LANG-01 | No first-person pronouns | Hits of `RX_PRONOUN_I`, `RX_PRONOUN_WORDS` and `RX_PRONOUN_US` in every section except contact. | medium | 5 | H 1 | — | "Remove '{pronoun}'. Resumes are written without 'I', 'my' or 'we': '{rewrite_hint}'." | HARV, MIT, REZI, GRF |
| LANG-02 | Spelling (optional) | Runs only when `data/external/wordlist_en.txt` exists; otherwise `skipped`. A hit is a lower-case alphabetic token of 4 or more letters that is not in the word list, not a token of any dictionary skill or casing term, and not in `spelling.allow`. | medium | 3 | H 0.5 | — | "'{word}' is not in the word list. Check the spelling, or add it to the allow-list." | HARV, WK, MIT |
| LANG-04 | Tense matches the role | Ended roles: one hit per bullet whose tense is `present`, `third_person` or `gerund`. Current roles: one hit per role in which past-tense and present-tense bullets each exceed 25% of that role's bullets. | low | 3 | H 0.5 | — | "'{entry}' has ended, but '{token}…' is in the present tense. Use the past tense." / "'{entry}' mixes past and present tense. Use the present for ongoing work and the past for completed results, consistently." | BU, JS-W |
| LANG-06 | Passive voice | Hits of `RX_PASSIVE` not in the allow-list, in bullets and the summary. | low | 3 | H 0.5 | — | "'{match}' is passive. Say who did it: start with the verb." | HARV, REZI, JS-W; pattern PD |
| LANG-07 | Consistent end punctuation | Over experience bullets, let `m` = the smaller of (bullets ending with a full stop, bullets not). Pass: `m = 0`. Warn: `m ≤ 2`. Fail: `m > 2`. | low | 1 | T | — | "{a} bullets end with a full stop and {b} do not. Pick one style." | PD |
| WORD-06 | No contractions or slang | Hits of `RX_CONTRACTION`, after pronoun hits have been removed. | low | 1 | H 0.5 | — | "Avoid '{word}' in a resume." | HARV; list PD |
| WORD-07 | One spelling variety | Warn when `derived.spelling_variety = "mixed"`: the resume contains both an `-ize` family form and an `-ise` family form among the verb variants of §4.12.2. | low | 1 | B | — | "The resume mixes British and American spelling ({examples}). Use one." | PD |
| WORD-08 | Repeated words | For each stem of a content word (4 or more letters; not a stopword; not part of a skill): one hit when its count exceeds `max(6, 0.015 × word_count)`. | low | 2 | H 0.5 | — | "'{word}' appears {n} times. Vary the wording." | ENH-CHK; thr PD |
| CASE-01 | Technical terms use official casing | Tokenise the resume. One hit per distinct term whose folded form is a key of `data/tech_term_casing.json` (after the lookup described below) and whose original text differs from the canonical value and is not in `casing.tolerated`. | low | 3 | H 0.5 | — | "Write '{canonical}', not '{found}'." | PD (the dictionary was not verified term by term) |
| CASE-02 | One casing per term | One hit per term that appears in two or more different casings. | low | 1 | H 0.5 | — | "'{a}' and '{b}' are both used. Use one spelling." | PD |
| READ-01 | Summary readability | Info when the summary's Flesch Reading Ease is below 30 or any summary sentence exceeds 35 words. | info | 0 | I | — | "The summary is dense (reading ease {value}; longest sentence {n} words). Shorter sentences scan faster." | PD (no source applies readability scores to resumes) |

**Casing lookup for `CASE-01`.** The keys of `tech_term_casing.json` are folded forms, including common misspellings ("javascript", "java script", "postgres sql"). Tokenise each key with §6.2 and build a second trie. Scan the resume tokens with longest match. For each match compare the original-case resume text with the canonical value.

```yaml
casing:
  tolerated:                      # original-case forms accepted although they differ from the canonical value
    pandas: [Pandas]
    nginx: [Nginx, nginx, NGINX]
    golang: [Golang]
    react.js: [React, ReactJS]
```

A term at the start of a bullet or sentence may be capitalised by sentence case ("Pandas-based pipeline"); that is why "Pandas" is tolerated.

### 7.11 Quality · bullets (category cap 15)

No tool publishes its bullet-length cut-offs, and the ones that leak differ widely: one flags bullets of five words or fewer, another flags under 8 and over 32 **[S: REZI-CHK, AAM]**. The bands below are **[PD]**.

| ID | Checks | Method | Sev | Pts | Mode | Profiles | Fix message | Source |
|---|---|---|---|---|---|---|---|---|
| LEN-04 | Bullets per job | Per experience entry with bullet count `n`: 3–6 is fine (up to 8 for the most recent entry); `n = 2` or `n` in 7–8 costs 0.5 pt; `n ≤ 1` or `n > 8` costs 1.5 pts. | low | 4 | H | — | "'{entry}' has {n} bullets. Aim for 3 to 6." | REZI (3–6), TEAL-B, ZIPPIA; costs PD |
| LEN-05 | Bullets per project | One hit per project entry with fewer than 2 or more than 4 bullets. | low | 1.5 | H 0.5 | — | "Project '{entry}' has {n} bullets. Use 2 or 3, and name the technologies on the title line." | JR; upper bound PD |
| LEN-06 | Bullet length in words | Per bullet with `w` words: 12–28 fine; 8–11 or 29–35 costs 0.25 pt; under 8 or over 35 costs 0.75 pt. | low | 5 | H | — | "This bullet has {w} words. Aim for 12 to 28: enough to state action, method and result, short enough to scan. '{bullet_start}…'" | thr PD |
| BUL-01 | Bullet length in lines | Per bullet: 3 rendered lines 0.25 pt; 4 or more 0.75 pt. Estimated for DOCX (§4.4). | low | 2 | H | — | "This bullet runs to {n} lines. Keep bullets to one or two lines." | ZIPPIA; costs PD |
| LEN-08 | Jobs are described in bullets | One hit per experience entry that has no bullets but has body text, or that contains a paragraph of more than 3 lines. | medium | 3 | H 1.5 | — | "'{entry}' is written as a paragraph. Break it into bullets, one achievement each." | HRDIVE, SS |
| BUL-02 | The latest job has the most detail | Warn when the most recent experience entry has fewer bullets than an older one. | low | 1 | B | — | "Your most recent job has {a} bullets and '{older}' has {b}. Give the most detail to the most recent role." | TEAL-B |
| BUL-03 | Lead with the strongest bullet | One hit per experience entry that has 3 or more bullets, at least one with a metric, and a first bullet without one. | low | 1.5 | H 0.5 | — | "In '{entry}', move a quantified bullet to the top." | PD |
| BUL-04 | No trailing "etc." | One hit per bullet matching `(?i)\betc\b\.?\|\band (so on\|more\|others)\s*\.?$`. | low | 1 | H 0.5 | — | "Replace 'etc.' with the specific items, or end the list." | HARV; pattern PD |
| BUL-05 | Bullets do not restate the title | One hit per bullet whose first 8 tokens contain every non-stopword token of the entry's title. | low | 1 | H 0.5 | — | "This bullet repeats your job title. Use the space for what you achieved." | BU |
| BUL-06 | No run-on bullets | One hit per bullet with more than 3 commas or more than 2 occurrences of the word "and". | low | 1 | H 0.25 | — | "This bullet strings several ideas together. Split it in two." | PD |

### 7.12 Quality · length (category cap 10)

Sources disagree on length. One page is advised by MIT, by India guides for under three years' experience, and by IIT Guwahati's placement FAQ **[S: MIT, AV-IN, JR, IITG]**. A simulated-hiring study by a resume-writing firm found recruiters preferred two-page resumes **[S: RGO]**. A second-hand report of the TalentWorks data puts the best interview rate at 475–600 words **[S: CC]**. The tool scores on word count, with page count as a profile-dependent check.

| ID | Checks | Method | Sev | Pts | Mode | Profiles | Fix message | Source |
|---|---|---|---|---|---|---|---|---|
| LEN-01 | Page count | Stage `fresher`: 1 page pass; 2 pages warn; 3 or more fail. Stage `experienced`: 1–2 pages pass; 3 or more fail. `skipped` when `page_count` is `null`; when the count is estimated the result says so. | medium | 5 | T | `india_campus` with stage `fresher`: 2 pages is a fail | "The resume is {n} pages. With {years} years of experience, keep it to {limit}." | MIT, AV-IN, JR, IITG, JS-TUT |
| LEN-02 | Word count | `derived.word_count`. Pass: `words_pass_min`–`words_pass_max`. Warn: `words_warn_min` up to the pass minimum, or above the pass maximum up to `words_warn_max`. Fail: outside the warn range. The message always shows the measured value and the band. | medium | 4 | T | Defaults for all profiles: pass 400–1000; warn 300–399 and 1001–1600 | "The resume has {n} words; the target is {min}–{max}. One vendor dataset found the best interview rate at 475–600 words." | CC (400–1000 recommended; 475–600 best), REZI (1600 upper bound); 300 floor PD |
| LEN-03 | The last page is not nearly empty | PDF with 2 or more pages: warn when the text on the last page spans less than one third of the page height. | low | 1 | B | — | "The last page is only {pct}% full. Cut back to {n} pages or fill the page." | PD |
| LEN-07 | Summary length | Pass: 40–80 words and 2–5 sentences. Fail: more than 120 words or more than 6 lines. Warn: anything else. `na` when there is no summary. | low | 2 | T | — | "The summary has {w} words in {s} sentences. Aim for 40–80 words, 2 to 5 sentences." | JS-SUM, COURSERA, JR |
| LEN-09 | Number of skills listed | Info: `skills_section.hard_count`, with the note below when it is under 10 or over 20. | info | 0 | I | — | "{n} hard skills are listed. One vendor-reported dataset linked 15–20 skill keywords near the top of the resume to more interviews; no other figure was found." | GRF |
| SUM-01 | Summary has substance | One hit for each that is absent from the summary: a title headword (§4.10); a digit; at least 2 hard skills. `na` when there is no summary. | low | 1.5 | H 0.5 | — | "The summary lacks {missing}. State your role, years or level, two to four key skills and one number." | PD |
| SUM-02 | Summary is prose | Warn when the summary contains bullets. | low | 0.5 | B | — | "Write the summary as two to four sentences, not as bullets." | SS |
| SUM-03 | No objective-style phrasing | Summary matches `(?i)\b(seeking\|looking for\|to obtain\|aspiring\|wish to\|desire to\|opportunity to)\b`. Stage `experienced`: warn. Stage `fresher`: `info`, 0 pts. | low | 1 | B | stage | "'{phrase}' is objective-style wording. Say what you offer, not what you want." | RA, JR, ENH-H |

### 7.13 Quality · conventions (category cap 10)

Most rules here depend on the region profile, because the sources disagree by region.

```python
RX_PERSONAL = (r"(?i)\b(date of birth|d\.?o\.?b\.?|age\s*:|marital status|father'?s name|mother'?s name|"
               r"husband'?s name|spouse'?s name|gender\s*:|sex\s*:|religion|caste|nationality)\b")

RX_ID_NUMBER = (r"(?i)\bpassport\s*(?:no|number|#)|\baadhaa?r\b|\bpan\s*(?:no|number|card)\b|"
                r"\b[A-Z]{5}\d{4}[A-Z]\b|\bdriving\s+licen[cs]e\s*(?:no|number|#)|\bvoter\s*id\b")

RX_DECLARATION = r"(?i)\bi\s+hereby\s+declare\b|\bdeclaration\b[\s\S]{0,200}\btrue to the best of my knowledge\b"

RX_REFERENCES  = r"(?i)references?\s+(?:are\s+)?(?:available|furnished|provided)\s+(?:up)?on\s+request"

RX_SELF_RATING = r"\b\d{1,2}\s?/\s?(?:5|10)\b|[★☆●○■□▮▯]{3,}|\b\d{2,3}\s?%"
```

**Expected section order for `SEC-05`.** The sections that are present must appear in the same relative order as in the expected list; sections not in the list are ignored. `skills` and `education` may swap in the experienced order.

| Profile and stage | Expected order |
|---|---|
| `india_private` or `global`, `experienced` | summary, experience, skills, education, projects, certifications, awards |
| `india_private` or `global`, `fresher` | summary, education, skills, projects, experience, certifications, awards |
| `india_campus`, any stage | personal_details (optional, anywhere), summary, education, experience or projects, skills, certifications, awards, declaration |

| ID | Checks | Method | Sev | Pts | Mode | Profiles | Fix message | Source |
|---|---|---|---|---|---|---|---|---|
| SEC-03 | A summary for experienced candidates | Warn when stage is `experienced` and there is no `summary` section. | low | 1 | B | stage | "Add a 2–4 sentence summary at the top. It is standard from about three years of experience." | ENH-H |
| SEC-05 | Section order | Warn when the present sections are not in the expected relative order (table above). | low | 2 | B | region and stage | "Sections are ordered {found}. For your profile the usual order is {expected}." | AV-H, AV-IN, JR, HARV |
| SEC-08 | No boilerplate | One hit for each: `RX_REFERENCES` matches; the first non-blank line is "Resume", "Curriculum Vitae", "CV" or "Bio-data"; a `references` section exists. | low | 2 | H 1 | — | "Remove '{text}'. It adds nothing and uses space." | JR, MIT, HARV |
| CON-08 | Personal data that should be omitted | One hit per distinct `RX_PERSONAL` field. | medium | 4 | H | `global`: 1.5 pts each, cap 4. `india_private`: 1 pt each, cap 3. `india_campus`: `info`, 0 pts | "Remove '{field}'. It is not needed for private-sector or global applications and invites bias. Keep it only where a campus, government or public-sector form asks for it." | JR, AV-IN, MIT, HARV, TK-RQ (codes 123, 124) |
| CON-16 | Identity numbers | Fail on any `RX_ID_NUMBER` match, in every region. | medium | 3 | B | — | "Remove '{field}'. Never put identity document numbers on a resume." | TK-RQ (codes 121, 122) |
| CON-09 | Photograph | Fail when a photo-like image is present (§4.3). | high | 4 | B | `global`: 4 pts, high. `india_private`: 3 pts, medium. `india_campus`: `info`, 0 pts | "Remove the photo. It is not expected for private-sector or global applications, and it is also a parsing hazard." | MIT, HARV, JR, KR-IN, GH |
| CON-10 | Declaration block | Warn when a `declaration` section exists or `RX_DECLARATION` matches. | low | 1 | B | `india_campus`: always pass | "Remove the declaration and signature block. Modern India guides omit it; traditional formats still include it." | JR, KR-IN |
| CON-13 | No full street address | Warn when `contact.location_is_street_address` is true. | low | 1 | B | — | "Give only city and state or country. A full postal address is no longer expected." | JR, ENH-CON |
| EDU-01 | Grade shows its scale | Warn when an education grade of kind `cgpa` or `gpa` has no scale. | low | 0.5 | B | — | "Write the scale: 'CGPA: 8.2/10'." | JR |
| EDU-02 | Marks follow the regional convention | `india_campus`: 1 pt when a bachelor-level entry has no grade; 0.5 pt when no class 10 or class 12 entry exists. `india_private` and `global` with stage `experienced`: 0.5 pt when class 10 or class 12 entries are present. Any region: information only when a shown CGPA is below 7.0 on a 10 scale or a shown percentage is below 65. | low | 1.5 | H | region and stage | Campus: "Campus drives publish cut-offs. Show your degree CGPA and class 10 and 12 percentages with the board." Experienced: "Class 10 and 12 marks can be dropped after a few years of experience." Info: "One India guide suggests showing CGPA only above 7.0 or 65%; another says freshers should always show it." | AV-IN, JR (they conflict; hence the profile) |
| EDU-03 | Degree is recognisable | One hit per education entry with no `degree_canonical`. | low | 1 | H 0.5 | — | "'{text}' was not recognised as a degree. Write it in a standard form, ideally full name and abbreviation: 'Bachelor of Technology (B.Tech)'." | MUSE; method PD |
| LINK-01 | Link hygiene | One hit per link whose host is in `links.shorteners`, or that starts with `http://`, or that contains a space or ends in a hyphen after extraction (broken across a line). The tool never tests whether a link is alive. | low | 1 | H 0.5 | — | "Link '{url}': {problem}. Write the full, direct https address on one line." | PD |
| SKL-01 | Skills are grouped | Warn when the Skills section has more than 10 hard skills and fewer than 2 labelled groups. | low | 1 | B | — | "Group the skills under labels: 'Languages:', 'Frameworks:', 'Databases:', 'Cloud & DevOps:', 'Tools:'." | REZI |
| SKL-03 | Few bare soft skills | Warn when the Skills section lists more than 3 soft skills. | low | 1 | B | — | "{n} soft skills are listed bare ({skills}). Show them through results in your bullets instead." | RG-SK, CNBC-BZ; thr PD |
| SKL-04 | No self-ratings | Warn when the Skills section matches `RX_SELF_RATING`. | low | 1 | B | — | "Remove ratings such as '{match}'. If level matters, state it in words: 'Java (Expert)'." | JS-M |
| SKL-05 | Claimed soft skills are shown | One hit per soft skill in the Skills section that has an entry in `soft_skill_evidence` when none of its evidence verbs opens any bullet. | low | 1 | H 0.5 | — | "'{skill}' is listed but no bullet shows it. Add a bullet that starts with a verb such as {verbs}." | CNBC-BZ, RG-SK; mapping PD |
| QUANT-05 | Currency fits the audience | Info when region is `global` and every currency metric is in rupees, lakh or crore. | info | 0 | I | region | "All amounts are in rupees. For multinational and overseas roles, one India guide advises USD; keep rupees, lakh and crore for India-only companies." | AV-IN |
| QUANT-06 | Numbers written as digits | Info listing bullets whose only metric is a spelled-out number. | info | 0 | I | — | "Write '{word}' as a digit. Digits are easier to spot." | PD |

```yaml
links:
  shorteners: [bit.ly, tinyurl.com, t.co, goo.gl, rb.gy, lnkd.in, shorturl.at, cutt.ly, is.gd, ow.ly]
soft_skill_evidence:
  leadership:      [led, directed, headed, supervised, mentored]
  communication:   [presented, authored, briefed, negotiated, documented]
  teamwork:        [collaborated, partnered, co-led]
  collaboration:   [collaborated, partnered, co-led]
  problem solving: [resolved, diagnosed, debugged, troubleshot]
  initiative:      [initiated, founded, launched, pioneered, proposed]
```

UK and EU conventions (photo norms in some countries, consent lines) were not researched. The `global` profile applies the US-aligned default — omit photo, date of birth and marital status — and the report must not claim more than that.

### 7.14 Quality · integrity (category cap 10)

These rules detect attempts to game a parser. Hidden text becomes visible once an ATS strips formatting, and recruiters reject on sight **[S: FORTUNE, BUILTIN]**. No source gives numeric thresholds for keyword stuffing; all thresholds here are **[PD]** placeholders to tune.

```python
RX_PROMPT_INJECTION = (r"(?i)ignore (?:all |any )?(?:previous|prior|above) (?:instructions|prompts?)|"
                       r"disregard (?:all |the )?(?:previous|prior|above)|"
                       r"rank this (?:candidate|resume|applicant)|recommend this (?:candidate|applicant)|"
                       r"score this (?:resume|candidate)|you are an? (?:ai|assistant|recruiter|hiring)|"
                       r"\bas an ai\b|\bsystem prompt\b")

RX_PLACEHOLDER = (r"(?i)lorem ipsum|\byour name\b|\bfirst(?:name)? last(?:name)?\b|\bjohn doe\b|\bjane doe\b|"
                  r"@example\.(?:com|org)|\b123[-.\s]?456[-.\s]?7890\b|\b9{10}\b|\b1234567890\b|"
                  r"\[(?:company|job title|city|your)[^\]]*\]|\bcompany name\b|\bxxx+\b")
```

| ID | Checks | Method | Sev | Pts | Mode | Profiles | Fix message | Source |
|---|---|---|---|---|---|---|---|---|
| STUFF-01 | Hidden text | Fail when `layout.hidden_text` holds any run of 3 or more non-space characters. Findings give the text and the reason code. Runs on `layout.hidden_text`, which no other rule sees. **Ceilings: Quality ≤ 50 and Overall ≤ 50.** Hidden text is excluded from matching, so it earns no JD credit. | critical | 10 | B | — | "Hidden text was found ({reason}): '{text}'. An ATS shows recruiters the underlying text, and hidden keywords get candidates rejected. Remove it." | FORTUNE, BUILTIN; tests PD |
| STUFF-02 | Keyword density | Fail when a hard skill occurs more than 5 times **and** its occurrences exceed `density_max` of all words; or when the tokens inside skill mentions exceed 30% of all tokens. **Effect: the JD match score is multiplied by 0.9.** | high | 5 | B | `strict`: `density_max` 0.03. `lenient`: 0.04 | "'{skill}' appears {n} times ({pct}% of all words). Repetition beyond a few mentions adds nothing in a presence-based search and reads as stuffing." | RJA, HRDIVE; thr PD |
| STUFF-03 | Text present but not visible when rendered | **Reserved; not implemented in version 1.** It needs a page renderer, and the only practical one (PyMuPDF) is excluded on licence grounds. Always `skipped`. | critical | 0 | I | — | — | PD |
| STUFF-04 | Instructions addressed to an AI | Fail when `RX_PROMPT_INJECTION` matches the visible text or the hidden text. **Ceilings: Quality ≤ 50 and Overall ≤ 50.** | critical | 10 | B | — | "The text '{match}' looks like an instruction to an AI screener. Remove it." | BUILTIN |
| STUFF-05 | Keyword dumps | One hit for a line or paragraph outside the Skills section holding 15 or more comma- or pipe-separated items of at most 3 words each; one hit when the Skills section lists more than 40 items. | medium | 3 | H 1.5 | — | "A block of {n} keywords was found {where}. Long keyword lists without context read as stuffing. Keep the skills you can evidence." | PD |
| STUFF-06 | Text copied from the JD | Needs a JD. `L` = the longest run of consecutive tokens shared by resume and JD. `g` = the share of the resume's distinct 5-token sequences that also occur in the JD. Fail: `L ≥ 25` or `g > 0.20`. Warn: `12 ≤ L < 25`. | high | 5 | T | — | "{L} consecutive words match the JD: '{text}…'. Use the JD's key terms, but describe your own work in your own words." | PD |
| STUFF-07 | Placeholder or fake data | One hit per distinct `RX_PLACEHOLDER` match. | high | 5 | H 2.5 | — | "'{match}' looks like template placeholder text. Replace it with real details." | GH |

### 7.15 JD match findings (no points; they act through the JD match score)

These rules produce the findings and fix messages of the JD comparison. They deduct nothing from Parseability or Quality: their effect is already inside the JD match score (§8.3). Each finding carries `score_gain`, the JD-match points that fixing it would recover (§9.4). All of them return `na` when no JD is given. Excluded keywords (§6.10) produce no findings.

Every fix message that suggests adding a term ends with the sentence **"Only add it if it is true."** The tool never suggests adding a skill the resume does not evidence; reviewers found AI tailoring tools doing exactly that **[S: ENH-CMP]**.

| ID | Checks | Method | Sev | Fix message | Source |
|---|---|---|---|---|---|
| JDM-01 | Required hard skill missing | One finding per JD hard skill with requirement `required` or `unspecified` and status `missing`. Sorted by weight. | high | "The JD asks for '{skill}' ({count}× in {segment}). It is not on your resume. Add it to a bullet under the job where you used it, and to your Skills list." | JS-TUT, SS, WD-GR |
| JDM-02 | Preferred hard skill missing | As above for requirement `preferred`. | medium | "The JD lists '{skill}' as preferred. Add it if you have it." | WD-GR, TALEO-PS |
| JDM-03 | Only a word variation is present | One finding per JD skill or keyword with status `stem`. | medium | "The JD says '{jd_phrase}'. Your resume has only a variation ('{found}'). Use the JD's exact phrase once; some ATS searches are literal." | JS-OCT, MUSE2, ENH-CMP |
| JDM-04 | Only an alias is present | One finding per JD skill with status `alias`. | low | "The JD writes '{jd_surface}'; your resume writes '{resume_surface}'. Add the JD's spelling as well. A literal search does not know they are the same." | JR, UCB, MUSE |
| JDM-05 | Matched skill is only in the Skills list | One finding per matched JD hard skill with `evidence_level = "skills_list_only"`. | medium | "'{skill}' matches the JD but appears only in your Skills list. Mention it in a bullet under a dated job, so a parser can attach experience to it." | TK-RQ (code 112), TK-API, RJA |
| JDM-06 | Matched skill is not recent | One finding per matched required hard skill with `evidence_level = "dated_role"` and `is_recent = false`. | low | "'{skill}' was last used in {last_used}. If you have used it since, say so in a recent role." | TK-API, RCHILLI; window PD |
| JDM-07 | Job title does not align | A finding when `title.score < 0.5` (severity medium), or information when `0.5 ≤ title.score < 1`. | medium | "The JD title is '{jd_title}'. Your closest title is '{resume_title}'. If it describes you accurately, use the JD's title in your headline or summary." | JS-TUT, GH-TM, TK-MATCH; thr PD |
| JDM-08 | Total experience below the JD minimum | Information mirroring `KO-01`, so that it appears in the fix list with its score gain. | medium | "The JD asks for {min}+ years; your dated roles total {years}. Check that every role has month-and-year dates; year-only dates lose months." | TK-API, TALEO-PS |
| JDM-09 | Per-skill years below the JD figure | One finding per skill in `per_skill_years` whose `months_experience` is `null` or below the requirement. | low | "The JD asks for {min} years of '{skill}'. Your dated roles that mention it total {have}. Mention '{skill}' in each role where you used it." | TK-API, TALEO-PS |
| JDM-10 | Soft skill from the JD missing | One finding per JD soft skill with status `missing`. | low | "The JD mentions '{skill}'. Show it in a bullet with a result rather than listing it." | JS-TUT, CC, RG-SK |
| JDM-11 | Possible misspelling of a JD skill | One finding per skill with `possible_misspelling` set (§6.8). | medium | "The JD asks for '{skill}'. Your resume has '{token}', which may be a misspelling." | RESY; thr PD |
| JDM-12 | Other JD keyword missing | One finding per other keyword with no exact or stem match. At most 10, by weight. | low | "The JD repeats '{term}' ({count}×). Consider using the term where it fits your experience." | JS-TUT |
| JDM-13 | JD parsing notes | Information: one finding per entry in `ParsedJD.warnings`. | info | (the warning text itself) | RJA |
| JDM-14 | Field of study differs | A finding when the JD lists degree fields and no stem of the resume's field matches any of them. | low | "The JD asks for a degree in {fields}; yours is in '{field}'." | PD |
| JDM-15 | Preferred certification missing | One finding per JD certification with requirement `preferred` and status `missing`. (A required certification is `KO-03`.) | medium | "The JD prefers the certification '{cert}'." | TK-MATCH, ENH-REC |

### 7.16 Knockout flags

A knockout flag reports a binary screening condition. Flags are shown beside the scores and never change them (§8.5). Each returns one of `pass`, `warn` (a risk the candidate should know about), `fail` or `unknown` (the answer is not on the resume and no candidate profile answered it). `KO-07` and `KO-08` need only the resume and also run in `ats check`.

Real knockouts act on application-form answers, not on resume text **[S: TALEO-PS, SAP-KBA, GH-BLOG, ENH-REC]**. The tool cannot see the form. It flags the conditions a form would most likely test, quotes the JD line, and uses the answers in the optional candidate profile (§8.5) where they exist.

| ID | Checks | Method | Sev | Message | Source |
|---|---|---|---|---|---|
| KO-01 | Minimum years of experience | Needs `min_years`. `need = min_years × 12 − years_tolerance_months` (`strict` 0, `lenient` 6). Pass when `match_months ≥ need` (§4.13). Fail otherwise. Unknown when `min_years > 0` and the resume has no experience entry valid for date arithmetic. | critical | "The JD asks for {min}+ years. Your dated roles total {have} ({months} months{internship_note}). Short by {gap} months." | TALEO-PS, ENH-REC, TK-API; tolerance PD |
| KO-02 | Minimum degree | Needs `degree_level`. Compare with the highest ranked level among the resume's education entries. Pass when equal or higher. Fail when lower; but `warn` instead when `degree_is_softened`. Unknown when the resume has no recognised degree. | critical | "The JD requires a {required} degree. Your highest recognised degree is {have}." | TALEO-PS, ENH-REC |
| KO-03 | Required certification | One result per JD certification with requirement `required`. Fail when its status is `missing`. | critical | "The JD requires the certification '{cert}'. It was not found on your resume." | ENH-REC |
| KO-04 | Work authorisation or sponsorship | Runs when a `KO_WORK_AUTH` cue exists. Fail when the cue line matches `(?i)\b(no\|not\|unable\|cannot\|without\|won't\|do not)\b.{0,40}sponsor` and the profile has `needs_visa_sponsorship: true`. Pass when the profile has `needs_visa_sponsorship: false` and the cue concerns sponsorship or authorisation. Otherwise unknown. | critical | "The JD says: '{line}'. Application forms usually ask this as a yes/no question, and a wrong answer disqualifies automatically." | TALEO-PS, ENH-REC |
| KO-05 | Location, relocation and work mode | Runs when a `KO_LOCATION` cue exists. Fail when the line names on-site, hybrid or work-from-office and that mode is not in the profile's `work_modes`. Pass when the line says remote and `remote` is in `work_modes`; or the line contains the profile's `current_city`; or `willing_to_relocate` is true. Otherwise unknown. | high | "The JD says: '{line}'. Your profile: {profile_answer}." | ENH-REC, ENH-CMP |
| KO-06 | Notice period | Runs when a `KO_NOTICE` cue exists. Required days: "immediate" → 0; "within N days" → N; "within N weeks" → 7N; "N days notice" → N. Pass when the profile's `notice_period_days` is at most the required days. Fail when greater. Unknown without a profile or a number. | high | "The JD says: '{line}'. Your notice period is {days} days." | PD (India-specific; no source found) |
| KO-07 | Employment gap longer than six months | Resume only. `warn` when any gap in `derived.gaps` exceeds `gap_months` (6). Pass otherwise. | high | "There is a {n}-month gap between '{before}' and '{after}'. A 2021 Harvard Business School study reported that about half of US companies filter out applicants on gaps over six months. Add what you did in that period if it is relevant." | HBS-GAZ, HBS |
| KO-08 | Currently out of work for over six months | Resume only. `warn` when `derived.months_since_last_role > gap_months`. | high | "Your last role ended {n} months before {as_of} and nothing is marked 'Present'. See the note on gap filters." | HBS-GAZ, TK-RQ (code 226) |
| KO-09 | Language requirement | Runs when a `KO_LANGUAGE` cue exists. Pass when the language is in the resume's Languages section, anywhere in the resume text, or in the profile's `languages`; English also passes when the resume is written in English. Otherwise unknown. | medium | "The JD asks for {language}. It is not stated on your resume." | TK-MATCH (languages category); method PD |
| KO-10 | Academic cut-off and batch | Runs when a `KO_ACADEMIC` or `KO_BATCH` cue exists. CGPA minimum: compare with the bachelor-level grade on a 10 scale. Percentage minimum: every percentage shown must meet it. "No backlogs": pass when the profile's `active_backlogs` is 0. Batch years: pass when the latest education end year, or the profile's `graduation_year`, is in the list. Unknown where the resume and profile do not say. | critical | "The JD sets a cut-off: '{line}'. Your resume shows {have}." | AV-IN (campus drives publish cut-offs); patterns PD |
| KO-11 | Travel or shift requirement | Runs when a `KO_TRAVEL` cue exists. Pass or fail from the profile's `max_travel_percent` and `shifts_ok`. Unknown without them. | medium | "The JD says: '{line}'." | PD |

### 7.17 Search simulation rules

These rules report the boolean search simulation (§6.11). They deduct nothing. `na` when there is neither a JD nor a user query.

| ID | Checks | Method | Sev | Fix message | Source |
|---|---|---|---|---|---|
| LANG-05 | Acronym and spelled-out form both present | One finding per acronym pair (§6.11.4) of a JD hard skill where exactly one form is on the resume. With no JD, the rule runs over the resume's own skills and reports at severity `info`. | medium | "Your resume has '{present}' but not '{absent}'. Write both once: '{long} ({short})'. No ATS documents automatic acronym expansion in search." | SCU, AV-10, UCB, TALEO-KW, GH-BOOL |
| SRCH-01 | The JD title is findable as a phrase | A finding when automatic query A1 is false in `literal` mode. | medium | "A recruiter searching for \"{title}\" as an exact phrase would not find your resume. If the title describes your work accurately, use those exact words in your headline or summary." | TALEO-KW, GH-BOOL, JS-TUT |
| SRCH-02 | Automatic skill queries succeed | One finding per automatic query A2, A3 or A5 that is false in `literal` mode, listing the leaves that missed. | medium | "The search {query} would miss your resume. Missing terms: {terms}." | TALEO-KW, GH-BOOL, NAUKRI |
| SRCH-03 | Symbol-bearing terms have a plain variant | Information: for each JD hard skill whose canonical name contains `+`, `#`, `.` or `/`, when the resume has no surface form of it made only of letters, digits and spaces. | info | "'{skill}' contains punctuation that some search indexes drop. Adding a plain variant ('{variant}') once is a cheap precaution. This is an inference from Taleo's indexing rules, not a documented requirement." | TALEO-KW (punctuation not indexed); the mitigation is PD |
| SRCH-04 | Single-letter skill names | Information: for each matched skill whose canonical name is one letter (C, R). | info | "Taleo ignores single letters in unquoted keyword searches. Write '{skill} programming' or '{skill} language' at least once." | TALEO-KW; the mitigation is PD |
| SRCH-05 | User queries succeed | One finding per user-supplied query that is false in `literal` mode. | medium | "Your query {query} does not match. Missing terms: {terms}." | TALEO-KW, GH-BOOL |
| SRCH-06 | Matches that depend on a relaxed mode | Information: leaves found in `related_terms` or `punct_stripped` mode but not in `literal` mode. | info | "'{term}' matches only under {mode} (your resume has '{matched}'). A strict search would miss it." | TALEO-KW |

### 7.18 Rule count

| Group | Rules |
|---|---|
| Parseability · file | 11 |
| Parseability · layout | 15 |
| Parseability · typography | 14 |
| Parseability · sections | 16 |
| Parseability · contact | 11 |
| Parseability · dates | 13 |
| Quality · impact | 11 |
| Quality · wording | 17 |
| Quality · bullets | 10 |
| Quality · length | 8 |
| Quality · conventions | 18 |
| Quality · integrity | 7 (one reserved) |
| JD match findings | 15 |
| Knockout flags | 11 |
| Search simulation | 7 |
| **Total** | **184** |

Not every check that a commercial tool advertises can be computed by rule. "Resume credibility", "interview risk signals", "peer benchmarking", "context (why the work mattered)" and grammar checking need judgement or a language model **[S: ENH-CHK, REZI]** and are out of scope.

---

## 8. Scoring

### 8.1 Principles

1. **Six named results, not one "ATS score"** (§1.5). The overall number is a stated formula over three of them.
2. **Every point traces to a rule result or a match record.** Nothing in a score is unexplained.
3. **Every weight and threshold is in `config/scoring.yaml`.** The code holds no scoring constants.
4. **Almost every weight is a project default.** No ATS or checker vendor publishes numeric weights. The only published numbers are Resume-Matcher's 40/20/15/15/10 **[S: RM]** and VMock's 40/30/30 **[S: VMOCK]**, and neither maps onto this tool's categories. What the sources do support is an ordering: parse correctness and exact hard-skill presence matter more than style **[S: JS-TUT, SS, RW]**. The defaults follow that ordering.
5. **Exact arithmetic.** All scoring arithmetic uses `fractions.Fraction`. Numbers from YAML are converted with `Fraction(str(value))`. No binary floating-point value takes part in a score. Values are rounded only when written to a report: half-up, to one decimal place for scores and four decimal places for sub-scores and weights, using `decimal.Decimal.quantize(..., rounding=ROUND_HALF_UP)`.

### 8.2 Parseability and Resume quality

Both scores use the same engine.

#### 8.2.1 Categories and caps

Each score has categories. Each category has a cap: the most points it can deduct. The caps of a score sum to 100, so a cap is also the category's weight. All caps are **[PD]**.

| Parseability category | Cap | Rules | | Quality category | Cap | Rules |
|---|---|---|---|---|---|---|
| `file` | 20 | §7.3 | | `impact` | 30 | §7.9 |
| `layout` | 25 | §7.4 | | `wording` | 25 | §7.10 |
| `typography` | 10 | §7.5 | | `bullets` | 15 | §7.11 |
| `sections` | 20 | §7.6 | | `length` | 10 | §7.12 |
| `contact` | 15 | §7.7 | | `conventions` | 10 | §7.13 |
| `dates` | 10 | §7.8 | | `integrity` | 10 | §7.14 |

Why these proportions: in Parseability, layout and file problems can lose whole fields **[S: GH]**, so they carry the most; typography has the weakest evidence and carries the least. In Quality, impact comes first because every source agrees on action verbs and numbers **[S: HARV, MIT, BU, GRF]**; conventions vary by region and carry little.

#### 8.2.2 Formula

For a score `S` with categories `c`:

```text
lost_r      = points lost by rule r, from its mode (§7.1); 0 for status pass, info, na, skipped
lost_c      = min( cap_c ,  Σ lost_r  over enabled rules r in category c )
sub_score_c = 100 × (1 − lost_c / cap_c)

raw_S       = 100 − Σ_c lost_c
S           = min( raw_S , every ceiling triggered for S )
```

The sum of the points of all rules in a category is usually larger than the cap. That is intended: the cap stops a pile of small findings in one area from erasing the whole score, and each rule's `Pts` says how much that one problem can cost.

#### 8.2.3 Ceilings

A ceiling is an upper limit on a whole score, applied after the sum. All ceiling values are **[PD]**.

| Trigger | Parseability | Quality | Overall | Run continues? |
|---|---|---|---|---|
| `FILE-01` fails (unsupported file type) | 0 | not computed | 0 | No |
| `FILE-02`: every page is textless | 0 | not computed | 0 | No |
| `FILE-05` fails (encrypted, no text) | 0 | not computed | 0 | No |
| `FILE-07` fails (garbled text above 1%) | ≤ 60 | — | — | Yes |
| `STUFF-01` fails (hidden text) | — | ≤ 50 | ≤ 50 | Yes |
| `STUFF-04` fails (prompt injection) | — | ≤ 50 | ≤ 50 | Yes |

When the run does not continue, the report holds the failing rule result, Parseability 0, and `null` for every other output.

### 8.3 JD match score

#### 8.3.1 Components and default weights

```text
JD match = 100 × ( Σ_i  weight_used_i × sub_score_i ) × stuffing_multiplier
```

where each `sub_score_i` is between 0 and 1 and the used weights sum to 1.

| Component | Default weight | Sub-score | Applicable when |
|---|---|---|---|
| `hard_required` | 35 | weighted coverage of required and unspecified hard skills (§8.3.3) | the JD has at least one such skill |
| `hard_preferred` | 10 | weighted coverage of preferred hard skills | the JD has at least one |
| `title` | 10 | `title.score` (§6.9) | a JD title was found |
| `experience_years` | 15 | ratio of resume months to required months (§8.3.4) | the JD states a minimum, overall or per skill |
| `education` | 10 | degree level × field (§8.3.5) | the JD states a degree |
| `soft_skills` | 5 | coverage of JD soft skills | the JD has at least one |
| `other_keywords` | 10 | weighted coverage of other keywords | the JD has at least one |
| `placement_recency` | 5 | where and how recently matched skills are evidenced (§8.3.6) | the JD has at least one required or unspecified hard skill |

Provenance of the weights: **all eight numbers are [PD].** They respect the one ordering that is published — Jobscan ranks hard skills first, then education when the JD asks for it, then job title, then soft skills, then other keywords, and says hard skills weigh "much more heavily" than soft skills **[S: JS-TUT]**. SkillSyncer also says hard skills are weighted heaviest **[S: SS]**. The category set follows Textkernel's match categories and Greenhouse's calibration criteria (skills, job titles, years of experience, education) **[S: TK-MATCH, GH-TM]**. Jobscan scores education only when the JD names an advanced degree; this tool scores it whenever the JD names any degree **[PD]**.

Resume word count and measurable results do not affect the JD match score. Jobscan keeps them out of its match rate too **[S: JS-TUT]**. They are scored in Quality.

**Renormalisation.** A component that is not applicable is dropped and the remaining default weights are scaled to sum to 1: `weight_used_i = default_i / Σ default_j over applicable j`. This mirrors Textkernel's rule that only the categories supplied are used **[S: TK-MATCH]**. The report prints both the default and the used weight of every component. If no component is applicable, the JD match score is `null` and the report says the JD could not be analysed.

#### 8.3.2 Credit for a match

For each JD skill or keyword, `m` is the credit from its match status (§6.5):

| Status | `strict` | `lenient` | Reason |
|---|---|---|---|
| `exact` | 1.0 | 1.0 | |
| `alias` | 0.8 | 1.0 | Tools and searches do not infer synonyms or acronyms **[S: UCB, MUSE]**; the 0.8 is **[PD]**. |
| `stem` | 0.5 | 1.0 | Since October 2023 Jobscan counts word variations as full matches **[S: JS-OCT]**; some real ATS searches remain exact-string **[S: MUSE2]**. The 0.5 is **[PD]**. |
| `missing` | 0 | 0 | |

Credit is for presence. A skill mentioned ten times earns the same credit as a skill mentioned once: recruiter boolean search is presence or absence, and the one documented frequency-based score (Bullhorn) is normalised by database-wide frequency **[S: BH, TALEO-KW]**.

#### 8.3.3 Coverage sub-scores

With `w(s)` from §5.7 and excluded keywords removed:

```text
hard_required  = Σ w(s)·m(s) / Σ w(s)     over JD hard skills with requirement required or unspecified
hard_preferred = Σ w(s)·m(s) / Σ w(s)     over JD hard skills with requirement preferred
soft_skills    = Σ m(s) / count           over JD soft skills (unweighted)
other_keywords = Σ weight(k)·m(k) / Σ weight(k)   over other keywords; m(k) is 1.0 for a literal
                                                  token-sequence match, the stem credit for a stem match, else 0
```

Certifications with requirement `preferred` are included in `hard_preferred` with their weight. Required certifications are knockouts (`KO-03`) and are also included in `hard_required`.

#### 8.3.4 Experience sub-score

```text
overall_ratio   = min(1, match_months / (min_years × 12))        (1 when min_years = 0)
per_skill_ratio = mean over skills in per_skill_years of
                  min(1, months_experience(s) / (years(s) × 12))   (0 for a skill with no dated months)

experience_years = overall_ratio                              if the JD gives only an overall figure
                 = per_skill_ratio                            if it gives only per-skill figures
                 = 0.7 × overall_ratio + 0.3 × per_skill_ratio   if it gives both     [PD]
```

There is no penalty for exceeding the requirement.

#### 8.3.5 Education sub-score

```text
level_score = 1.0  if the resume's highest ranked degree level ≥ the JD's degree_level
            = 0.5  if it is exactly one level below
            = 0    otherwise, or if the resume has no recognised degree
field_score = 1.0  if the JD lists no fields, or a stem of the resume's field matches a listed field
            = 0.8  otherwise
education   = level_score × field_score
```

Scoring the difference between degree levels on a numeric ladder follows a published candidate-matching patent **[S: PATENT]**; the values are **[PD]**.

#### 8.3.6 Placement and recency sub-score

Over JD hard skills with requirement required or unspecified and status `exact` or `alias`:

```text
placement(s) = 1.0   evidence_level dated_role
             = 0.75  evidence_level project          (1.0 when career stage is fresher)
             = 0.25  evidence_level summary_or_other
             = 0     evidence_level skills_list_only

recency(s)   = 1     is_recent is true
             = 1     evidence_level is project and career stage is fresher
             = 0     otherwise

placement_recency = mean over those skills of ( 0.5 × placement(s) + 0.5 × recency(s) )
                  = 0 when no such skill is matched
```

All values are **[PD]**. The component exists because parsers attach experience and a last-used date only to skills found inside dated positions **[S: TK-API, RCHILLI]**.

#### 8.3.7 Anti-stuffing guards

| Guard | Effect | Source |
|---|---|---|
| Hidden, white or tiny text | Removed from the text before matching; earns no credit. `STUFF-01` also caps Quality and Overall. | FORTUNE, BUILTIN |
| Presence-based credit | Repeating a keyword earns nothing extra (§8.3.2). | BH, TALEO-KW |
| Skills-list-only discount | A skill that appears only in the Skills list earns 0 in `placement_recency` and raises `JDM-05`. | RJA, TK-RQ (code 112) |
| Density multiplier | `stuffing_multiplier = 0.9` when `STUFF-02` or `STUFF-06` has status `fail`; otherwise 1. | RJA; value PD |
| Boilerplate exclusion | JD benefits, about-us and equal-opportunity text yields no keywords (§5.2). | RJA |
| No invented skills | No fix message proposes a skill the resume does not already evidence without the words "Only add it if it is true." | ENH-CMP, TOPTAL |
| User exclusions | The owner can remove an irrelevant JD term, and the score is recomputed without it (§6.10). | SS |

### 8.4 Qualification coverage and A–D grade

This output models the documented Workday HiredScore grade definitions **[S: WD-GR]**. It is a model of the published definitions, not a reproduction of Workday's algorithm, which is not public.

**Qualifications.**

| Set | Members |
|---|---|
| Basic | Every JD hard skill with requirement `required`; the overall minimum years, if stated; the minimum degree, if stated; every required certification. |
| Preferred | Every JD hard skill with requirement `preferred`; every preferred certification; a degree level mentioned only as preferred. |

When the JD has no explicit required or preferred labels (`has_explicit_requirement_split = false`), every `unspecified` hard skill is treated as basic and `inferred_split` is set to true. When the JD does have labels, `unspecified` skills belong to neither set; they still count in the JD match score.

**Met.**

| Kind | Met when | Match value used for the average |
|---|---|---|
| Skill | status `exact` or `alias`; under `lenient`, also `stem` | the credit `m` of §8.3.2 |
| Years | `KO-01` is `pass` | `overall_ratio` of §8.3.4 |
| Degree | `KO-02` is `pass` or `warn` | `level_score` of §8.3.5 |
| Certification | status is not `missing` | 1 or 0 |

**Grade.** "Most" is read as "strictly more than half" **[PD]**. Workday's threshold for the average match in grade A is unpublished; the default `grade.a_min_average = 0.75` is **[PD]**, set near the 75% target Jobscan recommends **[S: JS-TUT]**.

```text
basic_all = (basic_met == basic_total)
basic_most = (basic_met / basic_total > 1/2)
pref_most = (preferred_total == 0) or (preferred_met / preferred_total > 1/2)
average_match = mean of the match values of all basic and preferred qualifications

if basic_total == 0:                                    grade = null   ("The JD states no basic qualifications.")
elif basic_all and pref_most and average_match ≥ 0.75:  grade = "A"
elif basic_all:                                         grade = "B"
elif basic_most:                                        grade = "C"
else:                                                   grade = "D"
```

Workday's definitions, for comparison: A — meets all basic qualifications and most preferred ones, with an average qualification match above a defined threshold; B — meets all basic qualifications; C — meets most but not all basic qualifications; D — does not meet most basic qualifications **[S: WD-GR]**. Workday notes that C and D candidates "might still be a great fit" **[S: WD-HS]**; the report repeats that sentence under the grade.

**Taleo-style view.** Taleo recruiters can filter and sort on "Meet required criteria", "Assets Met X/Y" and "Results between (%)" **[S: TALEO-PS]**. The coverage block reports the same three figures: `meets_required = basic_all`; `assets_met / assets_total` = the preferred counts; `result_pct = 100 × Σ w(s) over met preferred qualifications ÷ Σ w(s) over all preferred qualifications`, or `null` when there are none. Oracle documents weights on assets and a percentage base equal to the sum of weights, but gives no single formula for the overall result; this formula is **[PD]**.

### 8.5 Knockout flags and the candidate profile

Knockout rules are listed in §7.16. They are reported in their own block and never alter any score: a 90 with a failed knockout must say so **[S: ENH-CMP]**. The report header shows a count of `fail`, `warn` and `unknown` flags next to the scores.

Several knockouts depend on facts that are not on a resume. The owner may record them once in a local YAML file. Its default path is `config/candidate_profile.yaml`; that path must be added to `.gitignore`. `config/candidate_profile.example.yaml` is the committed template.

```yaml
# config/candidate_profile.example.yaml
version: 1
needs_visa_sponsorship: false          # for the countries you are applying in
work_authorized_countries: [IN]
current_city: "Bengaluru"
willing_to_relocate: true
work_modes: [remote, hybrid, onsite]
notice_period_days: 30
languages: [English, Hindi]
graduation_year: 2024
active_backlogs: 0
max_travel_percent: 25
shifts_ok: [day]
```

The profile is an input. Its SHA-256 is stamped in the report. With no profile, the knockouts that need it return `unknown` with the message "Answer needed: the application form will ask this."

### 8.6 Search simulation summary

The search output (§6.11, §7.17) is reported as hit or miss per query and per term. Its one summary figure is `literal_hit_rate`. It is not part of any score, because how often recruiters use boolean search, rather than reading applicants in arrival order, is not known (§13.1).

### 8.7 Overall score

```text
without a JD:   overall = 0.60 × parseability + 0.40 × quality
with a JD:      overall = 0.30 × parseability + 0.20 × quality + 0.50 × jd_match

then:           overall = min(overall, every ceiling triggered for Overall)      (§8.2.3)
```

The three weights are **[PD]** (`overall.weights_with_jd`, `overall.weights_without_jd`). They put parse correctness and JD coverage ahead of style, which is the ordering the evidence supports (§8.1). The formula is computed from the unrounded component scores. It is printed beside the number wherever the number appears. If the JD match score is `null`, the without-JD formula is used and the report says so.

### 8.8 Bands

Each of the four numeric scores gets a label.

| Score | Label |
|---|---|
| 80.0 and above | `strong` |
| 65.0 – 79.9 | `competitive` |
| 50.0 – 64.9 | `needs work` |
| below 50.0 | `weak` |

The cut-offs are **[PD]**. They sit where commercial tools place theirs: "good" starts between 75 and 85 for Jobscan, Resume Worded, SkillSyncer, Teal and Enhancv, and "not ready" falls below 40–50 **[S: JS-TUT, RW, SS, REZI, ENH-CHK]**. A band is a label for this tool's own measure. It is not a pass mark for any employer.

### 8.9 `config/scoring.yaml`

The file has this structure. Values shown are the defaults. The implementer creates the file in milestone M0 with one `rules` entry for every rule in §7.

```yaml
config_version: "1.0.0"

profiles:
  default_region: india_private
  default_strictness: strict

overall:
  weights_without_jd: {parseability: 0.60, quality: 0.40}
  weights_with_jd:    {parseability: 0.30, quality: 0.20, jd_match: 0.50}
  bands: [{min: 80, label: strong}, {min: 65, label: competitive}, {min: 50, label: needs work}, {min: 0, label: weak}]

scores:
  parseability:
    categories: {file: 20, layout: 25, typography: 10, sections: 20, contact: 15, dates: 10}
  quality:
    categories: {impact: 30, wording: 25, bullets: 15, length: 10, conventions: 10, integrity: 10}
  ceilings:
    FILE-07: {parseability: 60}
    STUFF-01: {quality: 50, overall: 50}
    STUFF-04: {quality: 50, overall: 50}
  severity_default_points: {critical: 15, high: 8, medium: 4, low: 2, info: 0}
  tiered_warn_fraction: 0.5

jd_match:
  weights: {hard_required: 35, hard_preferred: 10, title: 10, experience_years: 15, education: 10,
            soft_skills: 5, other_keywords: 10, placement_recency: 5}
  credit:  {exact: 1.0, alias: 0.8, stem: 0.5, missing: 0}
  experience_blend: {overall: 0.7, per_skill: 0.3}
  education: {one_level_below: 0.5, field_mismatch: 0.8}
  placement: {dated_role: 1.0, project: 0.75, summary_or_other: 0.25, skills_list_only: 0}
  stuffing_multiplier: 0.9

grade:
  most_fraction: 0.5            # "most" means strictly more than this
  a_min_average: 0.75

experience:
  internship_factor: 0
  years_tolerance_months: 0
  gap_months: 6
  old_role_months: 180
stage:
  fresher_max_months: 36

parsing:    { ... }             # every [PD] value of §4: thresholds, word lists, irregular verbs, unit nouns
layout:     { ... }             # every [PD] value of §4.3
jd:         { ... }             # headings, cues, weighting constants, stopwords, max_other_keywords (§5)
matching:   { ... }             # context_cues, stem_window, recent_months, fuzzy_min_ratio (§6)
wording:    { ... }             # §7.10
contact:    { ... }             # §7.7
casing:     { ... }             # §7.10
links:      { ... }             # §7.13
soft_skill_evidence: { ... }    # §7.13
sections:
  contested_headings: [core competencies, about me, objective, career objective, career history]
spelling:
  allow: []

rules:
  FILE-03: {enabled: true, severity: high, points: 8, mode: T, params: {fail_mb: 2.5, warn_mb: 2.0}}
  LAY-01:  {enabled: true, severity: high, points: 10, mode: B}
  QUANT-01: {enabled: true, severity: medium, points: 8, mode: R, params: {target: 0.40, floor: 0.10}}
  # ... one entry per rule in §7

overlays:
  strictness:
    strict: {}
    lenient:
      jd_match.credit.alias: 1.0
      jd_match.credit.stem: 1.0
      experience.internship_factor: 1
      experience.years_tolerance_months: 6
      rules.LAY-01: {points: 4, severity: medium}
      rules.LAY-02: {points: 4, severity: medium}
      rules.SEC-02.params.contested_points: 0
      rules.DATE-01.params.year_only_pts: 1
      rules.TYP-03.params.body_min_pt: 8.5
      rules.TYP-04.params.min_any_pt: 8
      rules.TYP-11.params.max_colors: 3
      rules.STUFF-02.params.density_max: 0.04
  region:
    india_private:
      rules.CON-08: {params: {points_each: 1, cap: 3}}
      rules.CON-09: {points: 3, severity: medium}
    global:
      rules.CON-08: {params: {points_each: 1.5, cap: 4}}
      rules.CON-09: {points: 4, severity: high}
    india_campus:
      rules.CON-04.params.require_country_code: false
      rules.CON-08: {severity: info, points: 0}
      rules.CON-09: {severity: info, points: 0}
      rules.CON-10: {enabled: false}
      rules.LEN-01.params.fresher_two_pages: fail
```

**Loading rules.**

1. Parse with `yaml.safe_load`. Reject unknown top-level keys, unknown rule IDs, and any rule in §7 that has no entry.
2. Apply the strictness overlay, then the region overlay. An overlay key is a dotted path; a mapping value is merged into the target, a scalar replaces it.
3. Validate: each score's category caps sum to 100; the JD weights are non-negative and not all zero; the overall weights of each formula sum to 1; every `points` value is non-negative.
4. The effective config is serialised to canonical JSON (keys sorted, separators `,` and `:`, no extra whitespace, numbers as their decimal strings) and hashed with SHA-256. That hash is `Stamps.config_sha256`.
5. `config_version` follows semantic versioning. Raise the major number when a change can alter scores for unchanged input.

### 8.10 Worked example

A two-column PDF resume from a candidate with 30 months of dated experience, checked against a JD titled "Backend Engineer". Profiles: `india_private`, `strict`.

**Parseability.**

| Rule | Result | Points lost | Category |
|---|---|---|---|
| `LAY-01` | Two columns (mode B, 10 pts under `strict`) | 10 | layout |
| `TYP-07` | Two unsafe bullet glyphs (mode H, 2 each, cap 4) | 4 | typography |
| `DATE-01` | Two entries with year-only dates (2.5 each, cap 6) | 5 | dates |
| `CON-06` | No LinkedIn URL (fail, 3 pts) | 3 | contact |

```text
lost: file 0, layout min(25, 10) = 10, typography min(10, 4) = 4, sections 0, contact min(15, 3) = 3, dates min(10, 5) = 5
parseability = 100 − (0 + 10 + 4 + 0 + 3 + 5) = 78.0        sub-scores: layout 60.0, typography 60.0, contact 80.0, dates 50.0
```

**Resume quality.** The resume has 16 experience bullets.

| Rule | Measurement | Points lost | Category |
|---|---|---|---|
| `QUANT-01` | 5 of 16 bullets have a metric: value 0.3125; target 0.40, floor 0.10; 8 pts | 8 × (0.40 − 0.3125) / (0.40 − 0.10) = 2.3333 | impact |
| `QUANT-02` | 5 quantified bullets | 0 | impact |
| `LANG-03` | 13 of 16 bullets open with an action verb: value 0.8125; target 0.90, floor 0.50; 8 pts | 8 × (0.90 − 0.8125) / (0.90 − 0.50) = 1.75 | impact |
| `WORD-01` | "responsible for" opens two bullets: severity high, 1.5 × 2 = 3 each | 6 | wording |
| `LANG-01` | One "my" | 1 | wording |
| `LEN-06` | Two bullets over 35 words (0.75 each) | 1.5 | bullets |

```text
lost: impact 4.0833, wording 7, bullets 1.5, length 0, conventions 0, integrity 0
quality = 100 − 12.5833 = 87.4167  →  87.4
```

**JD match.** The JD's required skills, with weights from §5.7: Python (3 mentions, first third: 1.0 × 1.5 × 1.0 × 1.1 = 1.65), Django (1.0), PostgreSQL (2 mentions: 1.25), REST API (1.0), Docker (1.0). Preferred: AWS (0.4), Kubernetes (0.4). The JD asks for 3+ years and a bachelor's degree, and mentions two soft skills and six other keywords of equal weight.

| Component | Working | Sub-score | Weight | Contribution |
|---|---|---|---|---|
| `hard_required` | Python exact 1.0; Django exact 1.0; PostgreSQL matched by the alias "Postgres" 0.8; REST API missing 0; Docker exact 1.0. (1.65 + 1.0 + 1.25 × 0.8 + 0 + 1.0) / 5.9 = 4.65 / 5.9 | 0.7881 | 35 | 27.5847 |
| `hard_preferred` | AWS exact, Kubernetes missing: 0.4 / 0.8 | 0.5000 | 10 | 5.0000 |
| `title` | "backend engineer" against "software engineer": stems {backend, engin} and {softwar, engin}; Jaccard 1/3; most recent role, so no 0.9 factor | 0.3333 | 10 | 3.3333 |
| `experience_years` | 30 months against 36 | 0.8333 | 15 | 12.5000 |
| `education` | B.Tech meets bachelor; no fields listed | 1.0000 | 10 | 10.0000 |
| `soft_skills` | 1 of 2 | 0.5000 | 5 | 2.5000 |
| `other_keywords` | 4 of 6 | 0.6667 | 10 | 6.6667 |
| `placement_recency` | Matched required skills: Python, Django and PostgreSQL in a recent dated role (1.0 each); Docker only in the Skills list (0). Mean 0.75 | 0.7500 | 5 | 3.7500 |

```text
All eight components are applicable, so the used weights equal the defaults ÷ 100.
jd_match = 27.5847 + 5 + 3.3333 + 12.5 + 10 + 2.5 + 6.6667 + 3.75 = 71.3347  →  71.3     stuffing multiplier 1
```

**Coverage and grade.** Basic qualifications: five required skills, the years requirement and the degree — seven. Met: Python, Django, PostgreSQL (an alias counts as met), Docker and the degree — five. Not met: REST API, and years (30 months against 36). `basic_all` is false; 5/7 is more than half, so the grade is **C**. Preferred: 1 of 2. Taleo-style view: meets required criteria — no; assets met 1/2; result 50%.

**Knockouts.** `KO-01` fails: short by 6 months. `KO-02` passes. No other cue is present.

**Overall.**

```text
overall = 0.30 × 78.0 + 0.20 × 87.4167 + 0.50 × 71.3347 = 23.4 + 17.4833 + 35.6674 = 76.5507  →  76.6   (competitive)
```

The report header for this run reads: Parseability 78.0 · Quality 87.4 · JD match 71.3 · Grade C · Knockouts: 1 failed · Overall 76.6 = 0.30 × P + 0.20 × Q + 0.50 × M.

**Top of the fix list.** The failed knockout `KO-01` is pinned first. Then, ranked by overall gain (§9.4): single-column layout (Parseability gain 10; overall 3.00); add "REST API" where true (JD gain 35 × 1.0 / 5.9 = 5.93; overall 2.97); month-and-year dates (Parseability gain 5; overall 1.50, and it may also recover months of experience toward `KO-01`).

---

## 9. Reports

### 9.1 Principles and fixed notices

- A report shows the measured value next to the threshold for every finding ("224 words; target 400–1000"). Reviewers found this the most useful pattern in commercial tools **[S: TOPTAL]**.
- A report always includes the Parser view: the text as extracted. Showing users what the parser read is what the more transparent tools do **[S: AV-TEST, RM]**.
- A report never shows a probability of rejection, a pass mark, or the "75%" claim.

Every report carries these notices verbatim in `Report.notices` and prints them in a "How to read these scores" box:

1. "These scores are this tool's own measures. Real applicant tracking systems do not publish a scoring formula, and most do not give resumes a single score."
2. "The weights and thresholds are project defaults from config/scoring.yaml unless the rule shows a source. No vendor publishes its weights."
3. "A low score does not mean automatic rejection. Documented automatic rejection is based on application-form answers (knockout questions), which are listed separately."
4. "Scores from different tools are not comparable with each other. Compare your own runs made with the same configuration."
5. (Match reports) "The A–D grade follows Workday's published grade definitions. Workday says C and D candidates 'might still be a great fit'. The grade is a model, not Workday's algorithm."

### 9.2 ATS check report layout

Sections, in this order, for Markdown and HTML alike.

| # | Section | Contents |
|---|---|---|
| 1 | Header | Resume file name, label, `as_of`, region, strictness, career stage and how it was determined. |
| 2 | Scores | Parseability, Quality and Overall, each with its band; the overall formula; counts of knockout flags (`KO-07`, `KO-08`). |
| 3 | How to read these scores | The notices of §9.1. |
| 4 | Fix list | The prioritised list (§9.4): rank, severity, rule ID, what to do, overall gain, first piece of evidence. Top 15 in Markdown; all in HTML and JSON. |
| 5 | Category sub-scores | One row per category: cap, points lost, sub-score. Then, for each category, a table of its rules: ID, status, severity, measured value, threshold, points lost of points possible. |
| 6 | Findings | For every rule with status `warn` or `fail`: message, fix, and each finding with evidence text and location (page, line, section, entry). |
| 7 | Advisories | Rules with status `info`, including the PDF-or-DOCX advisory. |
| 8 | Parser view | Contact fields; sections found, with heading text and status (`standard`, `avoid`, `contested`, `unknown`, `CALCULATED`); each experience entry with title, company, location, dates, months and bullet count; education entries; total experience and gaps; skills found with evidence level; then the full extracted text in reading order. Hidden text, if any, in its own block. |
| 9 | Not evaluated | Rules with status `na` or `skipped`, with the reason. |
| 10 | Reproducibility stamp | Everything in `Stamps` and `Inputs` (§9.6). |

### 9.3 JD comparison report layout

A match report has all the sections of §9.2, with these added after section 2.

| # | Section | Contents |
|---|---|---|
| 2a | JD summary | Title found and its source; minimum years; degree; counts of required, preferred and unspecified skills; boilerplate lines excluded; JD warnings. |
| 2b | JD match score | The score and band; a row per component with default weight, weight used, sub-score and contribution; the stuffing multiplier. |
| 2c | Qualification coverage | The grade and its reason; "Required: {met} of {total} met"; "Preferred: {met} of {total} met"; the average match; the Taleo-style line; a table of every basic and preferred qualification with met or not met and the evidence. If `inferred_split` is true: "This JD does not label requirements as required or preferred. All skills were treated as required." |
| 2d | Knockout flags | One row per knockout rule that ran: status, the JD line quoted, the resume or profile fact, the message. |
| 2e | Keyword table | See below. |
| 2f | Title, experience and education rows | JD value, resume value and sub-score for each. |
| 2g | Search simulation | Each query with its result in the three modes; the term table; the literal hit rate; the acronym pairs. |

**Keyword table.** One row per JD hard skill, soft skill, certification and other keyword. Columns:

| Column | Content |
|---|---|
| Term | The JD's first surface form |
| Type | hard, soft, certification, other |
| Requirement | required, preferred, unspecified |
| JD count | Occurrences in the JD |
| Resume count | Occurrences in the resume |
| Status | exact, alias, stem, missing, excluded |
| Where found | Entry IDs and sections; "skills only" when that is all |
| Last used | Month and year, for skills evidenced in a dated role |
| Gain if added | JD-match points recovered by bringing this term to full credit |

Rows are grouped as missing first, then partial (alias, stem, skills-only), then matched, then excluded. Within a group they are sorted by gain descending, then term ascending. Showing JD count beside resume count and sorting missing terms by value follows the layouts described for Jobscan and SkillSyncer **[S: JS-TUT, SS]**. Reporting exact, alias and stem matches separately is a deliberate difference from Jobscan, which shows a variation as if it were exact **[S: JS-OCT]**.

### 9.4 The prioritised fix list

Each fix item corresponds to one rule result with status `warn` or `fail`, or one JD-match finding.

**Gain.** `score_gain` is found by recomputing: replace this one rule result with `pass` (or, for a JD finding, set that term's credit, placement or sub-score to its full value), recompute the affected score with all caps and ceilings, and take the difference from the current score. `overall_gain = score_gain × that score's weight in the overall formula in use`. Recomputing, rather than reading `points_lost`, gives the right answer when a category is already at its cap (fixing one rule then recovers less) and when a ceiling is in force (fixing the trigger recovers more).

**Order.**

1. Knockout results with status `fail`, then `unknown`, then `warn`, in catalogue order. They are pinned at the top under the heading "Knockouts" and show no gain.
2. Rules that trigger a ceiling.
3. Everything else by `overall_gain` descending; then severity (critical, high, medium, low); then rule ID ascending; then the location of the first finding.

Items with `overall_gain` of zero and severity `info` are left out of the fix list; they remain in Advisories.

### 9.5 Version-to-version diff report

`ats diff A B` compares two saved report JSON files. `A` is the earlier version and `B` the later. This is how the owner compares resume versions.

**Comparability check.** The diff starts with a banner when the two reports are not directly comparable. It lists each difference among: tool version; config hash; any data-file hash; region; strictness; career stage; `as_of`; and, for match reports, JD hash. A different `as_of` is a warning only ("experience totals for current roles differ by date"). A different config or data hash reads: "These runs used different rules or word lists. Score changes may come from the configuration, not the resume."

**Contents.**

| Section | Contents |
|---|---|
| Scores | For Parseability, Quality, JD match and Overall: A, B and delta. Grade A → B. Knockout counts A → B. |
| Categories | Sub-score delta per category and per JD component. |
| Fixed | Rules that were `warn` or `fail` in A and are `pass` in B, with points recovered. |
| Regressed | Rules that were `pass` in A and are `warn` or `fail` in B, with points lost and evidence. |
| Changed | Rules failing in both whose `points_lost` changed. |
| Still open | Rules failing in both with the same points, in fix-list order. |
| Keywords | Gained (missing → matched), lost (matched → missing), upgraded (alias or stem → exact; skills-only → dated role), downgraded. |
| Knockouts | Status changes. |
| Parsed facts | Deltas in page count, word count, bullet count, quantified bullets, total experience months, number of sections, field fill rate. |
| Search | Queries whose literal result changed. |

```python
@dataclass
class DiffReport:
    schema_version: str
    a: RunRef; b: RunRef                       # run_id, label, as_of, resume_filename, resume_sha256
    comparability: list[str]                   # empty when directly comparable
    scores: list[ScoreDelta]                   # name, a, b, delta
    categories: list[ScoreDelta]
    grade: list[str | None]                    # [a, b]
    fixed: list[RuleDelta]; regressed: list[RuleDelta]; changed: list[RuleDelta]; still_open: list[RuleDelta]
    keywords: KeywordDelta                     # gained, lost, upgraded, downgraded: lists of terms
    knockouts: list[RuleDelta]
    facts: list[ScoreDelta]
    search: list[QueryDelta]
```

Rules present in only one report (because the catalogue changed between versions) are listed under "Changed" with the note "rule not present in the other run".

### 9.6 Formats, storage and reproducibility stamps

**Formats.**

| Format | File | Notes |
|---|---|---|
| JSON | `report.json` | The complete `Report` (§3.6). The source of truth. UTF-8, keys in dataclass order, two-space indent, `\n` line endings, one trailing newline, `ensure_ascii=False`. |
| Markdown | `report.md` | Rendered from the JSON alone. Tables for scores, rules and keywords. |
| HTML | `report.html` | Rendered from the JSON alone with Jinja2, autoescape on. One self-contained file: inline CSS, no JavaScript needed to read it, no external fonts, images or scripts. Collapsible sections use `<details>`. |

The Markdown and HTML renderers take only the `Report` object. They must not read the resume, the config or the clock. This guarantees the three formats agree.

**Storage.**

```text
output/
├── index.jsonl                                   # one line per run; the only file that holds wall-clock time
└── <resume_stem>/
    └── <as_of>_<run_id>/
        ├── report.json
        ├── report.md
        └── report.html
```

Each line of `index.jsonl` is a JSON object: `run_id`, `kind`, `resume_stem`, `label`, `as_of`, `created_at` (wall-clock time, written by the CLI or server), the four scores, the grade and the relative path. Wall-clock time is kept out of `report.json` so that the report stays byte-identical across re-runs. Running the same inputs again overwrites the same folder with identical bytes and appends a new index line.

**Stamps.** Every report carries, in `Stamps` and `Inputs`:

- the tool version, the spec version and the config version;
- the SHA-256 of the effective config;
- for every data file loaded, including external taxonomy files: name, `version` field and SHA-256;
- the Python major.minor version and the versions of the extraction and matching libraries;
- the SHA-256 of the resume, of the normalised JD and of the candidate profile;
- `as_of`, region, strictness, career stage and its source, excluded keywords and user queries.

Given the same stamps and inputs, any machine must produce the same `report.json`, byte for byte (§10).

---

## 10. Determinism and privacy requirements

### 10.1 Determinism

The contract: **the same resume bytes, JD text, candidate profile, effective config, data files, `as_of` date, options and tool version produce a byte-identical `report.json` on any machine.**

| # | Requirement |
|---|---|
| D1 | **No clock.** Nothing under `src/resume_ats/` except `cli.py` and `server.py` may call `datetime.now`, `date.today`, `time.time` or anything equivalent. Those two modules read the date once, only to default `as_of`, and pass it down as an argument. |
| D2 | **`as_of` is an input.** Every "Present" is resolved against `as_of`. It is stamped in the report. Re-running an old report's inputs with its stamped `as_of` reproduces it exactly. |
| D3 | **No randomness.** No `random`, no `uuid4`, no sampling, no hash-order dependence. Run IDs are content hashes (§10.2). |
| D4 | **No environment or locale dependence.** No environment variables, no locale-aware functions, no user-specific paths in output. Reports hold base file names only. |
| D5 | **Sorted iteration.** Never iterate a `set`, or a `dict` whose insertion order came from unordered data, without sorting first. Standard orders: strings by `(casefold, original)`; findings by `(page, line, char_start)`; skills by `(weight desc, canonical casefold)`; rules in catalogue order. |
| D6 | **Stable tie-breaking.** Every "highest scoring" or "first" choice names its tie-break in this document: earliest line for the name; leftmost fragment on the earliest line for a title; smaller size for the body font; case-folded order for ambiguous skill forms and fuzzy candidates; `(score desc, term asc)` for keywords. When implementing a choice this document does not cover, break ties by document position, then by case-folded text. |
| D7 | **Exact arithmetic.** `fractions.Fraction` for all scoring (§8.1). Round once, at output, half-up. |
| D8 | **Float islands are quarantined.** Three library calls return binary floats: `difflib.SequenceMatcher.ratio` (`LAY-10`), the power step of the contrast formula (§4.2), and RapidFuzz ratios (§6.8). Round each result immediately — to 3, 2 and 1 decimals respectively — convert through `Decimal(str(x))`, and only then compare with a threshold. Never feed an unrounded float into a score. PDF coordinates are floats too: round every coordinate to 2 decimals when it is read from the extractor. |
| D9 | **Pinned dependencies.** `requirements.lock` pins every package to an exact version with hashes. The versions of the extraction and matching libraries are stamped in the report, because a new `pdfminer.six` can change extracted text. Golden files are valid for one lockfile; a dependency upgrade is a deliberate change that regenerates them. |
| D10 | **Pinned Python minor version for goldens.** Unicode normalisation tables change between Python versions. The report stamps the major.minor version, and CI runs golden tests on one pinned minor version. |
| D11 | **Explicit library settings.** Pass every pdfplumber tolerance explicitly (§4.2). Use the standard `re` module with flags written in the pattern or the call. Read text files as UTF-8, strip a byte-order mark, and convert line endings to `\n`. |
| D12 | **Canonical serialisation.** JSON as specified in §9.6. Scoring numbers are decimal strings. Files are written with `newline="\n"`. |
| D13 | **Single-threaded scoring.** No thread or process pools in the scoring path. No caches keyed on `id()` or `hash()`. |
| D14 | **Rules are independent.** A rule's output depends only on its inputs, never on which other rules ran or in what order, except the named dependencies in §7 (`LAY-11` reads `CON-01`; `JDM-08` mirrors `KO-01`). |
| D15 | **Data files are read-only inputs.** The tool never rewrites a data file. Array order inside a data file must not affect results: the loader sorts on load. |

### 10.2 Run ID

```text
run_id = first 12 hex characters of SHA-256( canonical JSON of {
    "kind", "tool_version", "resume_sha256", "jd_sha256", "candidate_profile_sha256",
    "config_sha256", "data_files": [[name, sha256], ...] sorted by name,
    "as_of", "region", "strictness", "stage_override", "excluded_keywords" (sorted), "user_queries"
} )
```

The same inputs always give the same `run_id` and the same output folder.

### 10.3 Privacy and local security

| # | Requirement |
|---|---|
| P1 | **No network in the tool.** No module under `src/resume_ats/` may import `socket`, `http.client`, `urllib.request`, `requests`, `httpx`, `aiohttp` or any other network client. The only network-facing code is the uvicorn server listening on loopback, and `scripts/fetch_taxonomies.py`, which is outside `src/` and run by hand. |
| P2 | **Loopback only.** The server binds `127.0.0.1`. `ats serve` refuses any other host. |
| P3 | **Host and origin checks.** Reject any request whose `Host` header is not `127.0.0.1:<port>` or `localhost:<port>`; this defeats DNS-rebinding attacks from a web page. Reject `POST` and `DELETE` requests that carry an `Origin` header naming any other origin. Send no CORS headers. |
| P4 | **No login, no accounts, no cookies, no telemetry, no update checks, no analytics.** |
| P5 | **No external assets.** The web UI and every HTML report load nothing from the internet: no CDN scripts, web fonts or remote images. The server sends `Content-Security-Policy: default-src 'self'; style-src 'self' 'unsafe-inline'` and `X-Content-Type-Options: nosniff`. |
| P6 | **Untrusted text is escaped.** Resume and JD text is data. HTML templates autoescape it and never mark it safe. URLs found in a resume are shown as text, not as live links. |
| P7 | **Uploads stay in memory.** The server processes uploaded bytes in memory and writes only the report files. Upload limit: 10 MB. |
| P8 | **Safe document parsing.** Before parsing DOCX XML, reject any part that contains `<!DOCTYPE` or `<!ENTITY`. Refuse a DOCX whose zip members expand beyond 50 MB in total. |
| P9 | **Personal files are never committed.** `.gitignore` already excludes `/resumes/`, `/jds/`, `/output/`, `*.pdf` and `*.docx`. Add `data/external/` and `config/candidate_profile.yaml`. Add the exceptions `!tests/fixtures/**/*.pdf` and `!tests/fixtures/**/*.docx` so that synthetic fixtures can be committed. |
| P10 | **Fixtures are synthetic.** Every test resume describes an invented person. No real resume, in whole or in part, enters `tests/`. |
| P11 | **Logs carry no resume content.** Log file base names, hashes, timings and rule IDs only. |
| P12 | **Reports contain personal data.** A report embeds the extracted resume text. Reports are written only under `output/`, which is gitignored. The UI's delete button removes a run's folder from disk. |

---

## 11. Testing

### 11.1 Fixtures

`scripts/make_fixtures.py` builds every fixture from data in the script, so fixtures are reproducible and reviewable. PDFs are made with `reportlab` (set `invariant=1` so that no timestamp is embedded) and DOCX files with `python-docx`. The generated files are committed under `tests/fixtures/`. All fixtures describe one invented candidate, "Aarav Mehta", with an invented email at a domain ending in `.invalid` and an invented phone number.

**Resume fixtures.**

| ID | File | Purpose | Main rules it must trigger |
|---|---|---|---|
| R01 | `clean_single_column.pdf` | The reference "good" resume: one column, standard headings, month-year dates, quantified bullets | none above `info`; Parseability ≥ 95 |
| R02 | `clean_single_column.docx` | The same content as DOCX | parsed fields equal to R01's |
| R03 | `two_column.pdf` | Skills sidebar on the left | `LAY-01`, `LAY-10` |
| R04 | `table_layout.docx` | Jobs laid out in a table; nested table | `LAY-02` |
| R05 | `scanned.pdf` | One full-page image, no text | `FILE-02` fatal; exit code 2 |
| R06 | `hidden_text.pdf` | White 2 pt keyword block | `STUFF-01`; hidden terms earn no JD credit |
| R07 | `header_contact.docx` | Email and phone only in the page header | `LAY-04`, `CON-02`, `CON-11` |
| R08 | `text_boxes.docx` | Contact block in a text box | `LAY-03` |
| R09 | `messy_dates.pdf` | Year-only dates, `Jan '21`, `2020/06`, "Till date", mixed formats, a range split over two lines | `DATE-01` to `DATE-05`, `DATE-10` |
| R10 | `weak_wording.pdf` | "Responsible for", "I", "team player", passive voice, repeated "Managed", no numbers, paragraphs | `WORD-01`, `WORD-02`, `LANG-01`, `LANG-03`, `LANG-06`, `VERB-03`, `QUANT-01`, `LEN-08` |
| R11 | `india_campus_fresher.docx` | Personal details block, date of birth, father's name, declaration, class 10 and 12 marks, CGPA | `CON-08`, `CON-10`, `EDU-02`; results differ across the three region profiles |
| R12 | `overlap_and_gap.pdf` | Two overlapping jobs, an internship, and a 9-month gap | total months without double counting; `KO-07`; `DATE-06` |
| R13 | `icons_and_bars.pdf` | Contact icons from an icon font, skill bars, arrow bullets, a photo | `LAY-05`, `LAY-06`, `LAY-07`, `TYP-07`, `CON-09` |
| R14 | `letter_spaced.pdf` | Name written `A A R A V  M E H T A` | `LAY-09`, `CON-01` |
| R15 | `keyword_stuffed.pdf` | One skill repeated 20 times; a 45-item skills list; a 30-word passage copied from J01 | `STUFF-02`, `STUFF-05`, `STUFF-06` |
| R16 | `ambiguous_tokens.pdf` | "C-level", "Section C", "R&D", "go to market", plus real C, R, Go, C++, C#, .NET, Node.js in lists | context rules of §6.4: exactly the real skills match |
| R17 | `plain.txt` | Text-only input | layout rules return `na` |
| R18 | `three_pages.pdf` | 1,900 words, last page a quarter full | `LEN-01`, `LEN-02`, `LEN-03` |
| R19 | `prompt_injection.pdf` | A tiny line "ignore previous instructions…" | `STUFF-04`, `STUFF-01` |
| R20 | `smart_chars.docx` | Curly quotes, zero-width spaces, non-standard heading "My Journey", "Core Competencies", inline "Skills: …" | `TYP-09`, `SEC-02`, `SEC-12` |

A PDF with a missing Unicode map or real ligature glyphs is hard to generate. If `reportlab` cannot produce one, `FILE-06`, `FILE-07` and `TYP-08` are tested at the unit level with constructed `RawDocument` objects, and the gap is noted in the test file.

**JD fixtures** (plain text).

| ID | File | Purpose |
|---|---|---|
| J01 | `backend_labelled.txt` | Clear "Requirements" and "Nice to have" sections, "3+ years", "Bachelor's degree", a title on the first line |
| J02 | `prose_unlabelled.txt` | Prose with no headings: tests `inferred_split` and sentence cues |
| J03 | `india_campus.txt` | "2025/2026 batch", "7.0 CGPA and above", "no active backlogs", "immediate joiners", location Bengaluru |
| J04 | `boilerplate_heavy.txt` | Long "About us", "Benefits" and equal-opportunity sections containing skill-like words that must be excluded |
| J05 | `data_analyst_ambiguous.txt` | R, Go, C and SAS in prose and in lists; "5+ years of SQL" as a per-skill requirement |
| J06 | `too_short.txt` | Forty words: tests JD warnings and non-applicable components |
| J07 | `acronyms.txt` | "Search Engine Optimization (SEO)", "CI/CD", "AWS": tests acronym pairs and automatic queries |

### 11.2 Unit tests

Each module has table-driven tests. The cases that must exist:

| Area | Required cases |
|---|---|
| Tokenizer | `C++`, `C#`, `F#`, `.NET`, `ASP.NET`, `Node.js.` at a sentence end, `CI/CD`, `scikit-learn`, `Python/Java`, `B.Tech`, `Ph.D`, `end.Next`, `3.11`, offsets map back to the original text |
| Context rules | Each example of §6.4, positive and negative, for C, R and Go |
| Phone | Each accepted Indian form of §4.7; an international number; a date range that must be rejected |
| Dates | Every row of the table in §4.9.2; `May 2023`; two-digit years on both sides of `as_of` |
| Month arithmetic | A single month; overlapping jobs; adjacent jobs; a job nested inside another; year-only dates; internships under each strictness |
| Gaps | A zero-month gap between adjacent months; a 7-month gap; a gap before `as_of` |
| Sections | Each heading-score feature; the first two lines never headings; inline headings; calculated sections |
| Entries | Header lines in the forms `Title, Company \| Dates`, `Company — Title` with dates on the next line, and dates at the start |
| Verb forms | Regular, doubled-consonant, `-ied`, irregular, British spellings, multi-word verbs |
| Metrics | Each pattern of §4.12.4; each exclusion; `₹12 lakh`, `2.5 Cr`, `18 LPA`, `$1.2M`, `40+`, "three engineers" |
| JD parser | Each fixture; "Bachelor's or Master's"; "5+ years of Java"; "0-1 years"; title never taken from a heading |
| Boolean parser | Precedence, parentheses, implied AND, `NOT`, phrases, wildcards, curly quotes, each parse error |
| Scoring engine | Each mode; category caps; each ceiling; renormalisation with every subset of components |
| Grade | One case for each of A, B, C, D and `null`; no preferred qualifications; an inferred split |

### 11.3 Golden-file tests

For each pair listed in `tests/golden/cases.yaml` (a resume fixture, an optional JD fixture, a region, a strictness and a fixed `as_of` of `2026-12-01`), the test runs the pipeline and compares the produced `report.json` with `tests/golden/<case>.json`, byte for byte. Required cases: every resume fixture alone under the default profiles; R01, R06, R10, R15 and R16 against J01; R11 against J03 under each region profile; R01 against J02, J04, J05, J06 and J07; R01 under `lenient`.

`pytest --update-golden` rewrites the golden files. A changed golden file is reviewed like code: the commit message says which rule or weight changed and why.

### 11.4 Property tests

Written with `hypothesis` where inputs are generated.

| Property | Statement |
|---|---|
| Repeatability | Running the same case twice in one process gives identical bytes. |
| Hash-seed independence | Running a case in subprocesses with `PYTHONHASHSEED` set to 0, 1 and 12345 gives identical bytes. |
| Data-order independence | Shuffling the arrays inside the data JSON files changes no score and no finding. |
| Bounds | Every score lies between 0 and 100; every sub-score between 0 and 1; used weights sum to exactly 1. |
| Monotonic fixes | Replacing any single `warn` or `fail` rule result with `pass` never lowers that score. |
| Monotonic matches | Adding a missing JD skill to a dated bullet never lowers the JD match score. |
| Presence, not frequency | Repeating an already-matched skill once more never raises the JD match score. |
| Hidden text earns nothing | Adding hidden text never raises any score. |
| Union of months | Total experience months is at most the sum of entry months and at least the largest single entry. |
| `as_of` locality | Moving `as_of` forward by one month changes parsed dates only for entries marked current. |
| Normalisation | `normalise(normalise(x)) == normalise(x)`. |
| Report closure | Rendering Markdown and HTML needs nothing but the `Report` object. |

### 11.5 Environment tests

- **No network.** A test replaces `socket.socket` with a function that raises and runs every golden case. A second test scans the import graph of `src/resume_ats/` for the modules banned in P1.
- **No clock.** A test replaces `datetime` and `time` access with raising stubs and runs `check_resume` and `match_resume` directly.
- **Catalogue conformance.** A test parses the rule tables of this document's §7 and checks that each rule ID exists in the registry and in `config/scoring.yaml`, and that the default severity and points agree. A second test checks that every rule that can fail is triggered by at least one fixture and passes on R01, and writes that matrix to the test output.
- **Server.** Tests check that a request with a foreign `Host` header is rejected, that no response carries a CORS header, and that the UI files reference no absolute URL.

---

## 12. Build plan

Milestones are ordered so that each one is testable alone. Each is small enough for a coding model to take in one sitting. Do them in order; the "Done when" check is the acceptance criterion.

| # | Milestone | Deliverables | Done when |
|---|---|---|---|
| **M0** | Skeleton, config and data loading | `pyproject.toml`, lockfile, package layout of §2.2; `models.py` with every dataclass of §3; `config.py` (load, overlay, validate, hash); `datafiles.py` (load, validate, hash, protected-token set); the complete `config/scoring.yaml`; `ats config show`, `ats config validate`, `ats data verify`; `.gitignore` additions of P9; dependency licences checked and listed in the README | `ats config validate` passes; `ats data verify` passes on the nine data files, or names each missing or malformed one; overlay unit tests pass; the config hash is identical on two runs |
| **M1** | Extraction | `extract/pdf.py`, `extract/docx.py`, `extract/text.py`, `extract/layout.py`; `RawDocument` and `LayoutFacts` for PDF and DOCX; `scripts/make_fixtures.py` and the resume fixtures | For each fixture, a unit test asserts the expected layout facts (R03 has 2 columns; R04 has a nested table; R05 is textless; R06 has hidden text; R07 has contact text in the header; R08 has a text box; R13 has images and bar-like rectangles) |
| **M2** | Normalise, tokenise, match primitives | `normalize.py`, `tokenize.py`, `match/trie.py`, `match/skills.py` with context rules | Tokenizer and context-rule tables of §11.2 pass; R16 yields exactly the expected skills |
| **M3** | Resume parsing | `parse/*`; `ats parse RESUME --json` | R01 and R02 parse to equal names, contact details, sections, entries, dates and bullets; date, month-arithmetic, gap, verb-form and metric tables pass; R12 totals are correct |
| **M4** | Rule engine and Parseability | `rules/registry.py`; the rules of §7.3–§7.8; `scoring/engine.py`; ceilings; `ats check` printing a console summary and writing `report.json` | Every Parseability rule has a triggering fixture and passes on R01; R01 scores at least 95; R05 exits with code 2; golden files exist for all resume fixtures (Parseability only) |
| **M5** | Quality rules | The rules of §7.9–§7.14; the Quality score; the overall score without a JD; bands | Every Quality rule has a triggering fixture and passes on R01; the worked example of §8.10 (Parseability and Quality parts) is reproduced by a unit test built from synthetic rule results; goldens updated |
| **M6** | JD parsing | `jd/parse.py`, `jd/weights.py`; `ats parse-jd`; the JD fixtures | Each JD fixture parses to the expected title, years, degree, required and preferred skills, and excluded boilerplate; J04 yields no keyword from its benefits section; the weight formula matches hand-computed values |
| **M7** | Matching and JD score | `match/keywords.py`, `match/title.py`; `scoring/jdscore.py`, `scoring/grade.py`; the rules of §7.15 and §7.16; candidate profile loading; `ats match` | The JD part of the worked example of §8.10 is reproduced exactly (71.3, grade C, `KO-01` failed, overall 76.6); grade tests for A, B, C, D and `null` pass; the monotonicity properties pass; R06's hidden terms earn no credit |
| **M8** | Boolean search simulation | `match/boolean.py`; the rules of §7.17; `ats search` | Boolean-parser tests pass; the three modes differ as specified on constructed examples; automatic queries for J01 and J07 are as specified |
| **M9** | Reports and diff | `report/build.py`, `markdown.py`, `html.py`, `diff.py`; the fix list with recomputed gains; `output/` storage and `index.jsonl`; `ats diff`, `ats history`, `ats rules` | Reports for the worked example contain every section of §9.2 and §9.3; the HTML file references no external resource; `ats diff` between R10 and R01 lists the expected fixed rules; the report-closure property passes; full goldens committed |
| **M10** | Server and web UI | `server.py` with the endpoints of §2.4.2; `web/` with the screens of §2.4.3; `ats serve` | All API endpoints return the same JSON as the CLI for the same inputs; server security tests of §11.5 pass; every screen works with JavaScript loaded only from `web/` |
| **M11** | Hardening | The property tests of §11.4; the environment tests of §11.5; the catalogue-conformance test; `scripts/fetch_taxonomies.py`; README with usage, the notices of §9.1 and attribution text; a CI workflow on one pinned Python version | The whole suite passes with sockets disabled; three hash seeds give identical bytes; with external taxonomies absent the goldens are unchanged; with them present the report stamps them |

**Implementation notes for the builder.**

- Take one milestone at a time and finish its done-check before starting the next.
- When this document and a data file disagree about a schema, stop and report it; do not guess.
- When a threshold seems wrong in practice, change it in `config/scoring.yaml`, raise `config_version`, regenerate the goldens and say so in the commit. Do not hard-code a correction.
- Never weaken a determinism or privacy requirement to make a test pass.

---

## 13. Open questions, known limits and sources

### 13.1 What the research could not verify

These limits are real. The tool's reports and README must not claim more than this.

**About ATS behaviour.**

- No vendor publishes a full numeric formula for an AI fit score. iCIMS Job Fit, Workday HiredScore's grade-A threshold, SmartRecruiters Winston Match weights and SAP's Match Score are all undocumented.
- No documentation was found for scoring or ranking in Lever, Jobvite or BambooHR, and none for recruiter search in Workday, iCIMS, SuccessFactors, SmartRecruiters, Ashby, Jobvite or BambooHR.
- India-specific platforms (Darwinbox, Zoho Recruit, Naukri RMS) were not researched in depth. Naukri's relevance algorithm is unpublished. Naukri Resdex is known to offer boolean search and to sort and filter on how recently a candidate was active **[S: NAUKRI]**; that is a property of the profile, not of the resume, and this tool cannot measure it.
- Which parser each ATS embeds is unverified, apart from Bullhorn owning Textkernel.
- No vendor publishes its heading-synonym list or its accepted date formats. Section and date handling in §4 are heuristics.
- No independent, reproducible, multi-ATS parsing benchmark exists in the sources. The tool approximates a generic text-layer parser, not any named product.
- Nobody has measured how many applications software rejects before a human looks. No rejection rate is stated anywhere in this tool.
- How often recruiters use boolean search, rather than reading applicants in arrival order, is unknown. This is why the search simulation carries no score weight.
- Whether any platform runs OCR on scanned PDFs is unknown, beyond Greenhouse saying image uploads fail.
- Why Textkernel assigns a quality code to PDF files is unknown. The tool does not penalise PDF.
- No vendor source was found on fonts, ligatures, bullet glyphs, icon fonts or hyperlinks. Those rules rest on career-blog convention and on what text extraction demonstrably does; the tool tests the extraction itself (`FILE-07`, `TYP-08`) rather than asserting vendor behaviour.

**About thresholds.**

- No tool publishes cut-offs for bullet length, the number of quantified bullets, repetition limits or summary length. The one sourced figure is "five or more measurable metrics" **[S: CC]**.
- No source defines an employment-gap length other than the six-month filter in the Harvard interview **[S: HBS-GAZ]**. The Harvard report itself could not be opened; only secondary coverage was read.
- No source gives numeric thresholds for keyword stuffing, or documents how any named ATS detects hidden text.
- No source gives a line-spacing number or a paper-size rule. There is no line-spacing rule, and `LAY-14` is informational.
- The outcome statistics behind the wording rules (TalentWorks, ResyMatch, Ladders, CareerBuilder, ResumeGo) are correlational, mostly from the US, between two and thirteen years old, and several were read only second-hand with inconsistent sample descriptions. None is specific to India. They justify the direction of rules, never a weight.
- No published study shows that any weighting predicts shortlisting. Calibration can come only from the owner's own results.

**About regions.**

- UK and EU resume conventions were not researched. The `global` profile encodes the US-aligned default only.
- IIT and other institute placement cells mandate their own templates, which override generic advice. The tool does not know those templates.
- Whether Indian company portals expect a date of birth on the resume itself is unverified.

**About libraries and data.**

- Whether pdfplumber exposes the invisible text render mode was not verified. `STUFF-01` skips that test when it cannot be read.
- Community benchmarks disagree about pdfplumber's reading-order quality. The fixture set is the project's own evidence.
- The licences of pdfminer.six, pypdf, python-docx, snowballstemmer, FastAPI, uvicorn, Jinja2 and reportlab, and all current version numbers, were not confirmed from primary pages. Confirm them in M0.
- OpenResume's licence was not confirmed. No code is copied from it.
- The O*NET 31.1 download URL and column layout, and the ESCO CSV column names and exact attribution wording, were not captured. `fetch_taxonomies.py` must confirm them.
- The technical-term casing dictionary was not checked against each project's official spelling.
- No openly licensed English word list was identified for the optional spelling rule `LANG-02`. Until the owner supplies one at `data/external/wordlist_en.txt`, the rule is skipped.

### 13.2 Judgement calls the owner should review

Each of these is this specification's decision, not a research finding. Each is one config change away from the alternative.

| # | Decision | Alternative |
|---|---|---|
| 1 | The overall score is 0.30 × Parseability + 0.20 × Quality + 0.50 × JD match (0.60 / 0.40 without a JD). | Any other split. |
| 2 | Category caps and every rule's points. | Tune after running on real resume versions. |
| 3 | An alias match earns 0.8 and a word-variation match 0.5 under `strict`; both earn 1.0 under `lenient`. | Give aliases full credit always. |
| 4 | Year-only dates default to January at both ends, as Textkernel documents. This is the harsher reading. | `parsing.year_only_end_month: 12`. |
| 5 | Internships do not count toward years of experience under `strict`, and count fully under `lenient`. | A fractional factor. |
| 6 | "Most" in the grade definitions means strictly more than half, and grade A needs an average match of 0.75. | Other fractions. |
| 7 | Education is scored whenever the JD names a degree. Jobscan scores it only for advanced degrees. | Follow Jobscan. |
| 8 | The fresher boundary is 36 months. | 24 months. |
| 9 | Employment gaps and knockouts never change a score. | Add a ceiling for failed knockouts. |
| 10 | `pypdf` is added as a second extractor for the reading-order cross-check. | Drop it and compare pdfplumber's two orders only. |
| 11 | The default region is `india_private` and the default strictness is `strict`. | Other defaults. |
| 12 | The knockout answers live in a local `candidate_profile.yaml`. | Leave those flags as `unknown`. |
| 13 | Tool output goes to `output/`, because `reports/` already holds the research report. | Rename one of them. |
| 14 | Synthetic fixture PDFs and DOCX files are committed, which needs `.gitignore` exceptions. | Generate fixtures at test time only. |
| 15 | `STUFF-03` (rendered-versus-text comparison) is reserved and not built, because the practical renderer is AGPL. | Accept an AGPL optional extra. |
| 16 | Courier and other typewriter fonts are treated as decorative in `TYP-01`, following one blog source. | Remove them from the pattern. |

### 13.3 Sources

Every source key used in this document. All URLs come from the research notes. "Quality" uses the notes' own grading: **vendor doc** (official documentation; strongest), **vendor blog**, **study**, **university**, **third party** (often a company that sells resume tools; weakest), and **snippet** (seen only in a search-result summary, not read in full).

**ATS and parser vendors.**

| Key | Source | Quality | URL |
|---|---|---|---|
| GH | Greenhouse Support — Unsuccessful resume parse | vendor doc | https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse |
| GH-TM | Greenhouse Support — Talent Matching | vendor doc | https://support.greenhouse.io/hc/en-us/articles/41396009937307-Talent-Matching |
| GH-BOOL | Greenhouse Support — Search candidates using Boolean queries | vendor doc | https://support.greenhouse.io/hc/en-us/articles/202360199-Search-candidates-using-Boolean-queries |
| GH-BLOG | Greenhouse — What really happens after you apply for a job | vendor blog, snippet | https://my.greenhouse.com/blogs/what-really-happens-after-you-apply-for-a-job |
| WK | Workable — How ATS reads resumes | vendor blog | https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes |
| TK-API | Textkernel Tx v10 — Resume Parser API | vendor doc | https://developer.textkernel.com/tx-platform/v10/resume-parser/api/ |
| TK-RQ | Textkernel Tx v10 — Parser output and Resume Quality codes | vendor doc | https://developer.textkernel.com/tx-platform/v10/resume-parser/overview/parser-output/ |
| TK-COL | Textkernel — Improving extraction from column resumes | vendor blog | https://textkernel.com/learn-support/blog/improving-extraction-from-column-resumes |
| TK-MATCH | Textkernel Tx v9 — Match by document (category weights) | vendor doc, snippet | https://developer.textkernel.com/tx-platform/v9/search-match/querying-api/match-by-document/ |
| TALEO-PS | Oracle Taleo — Prescreening Candidates | vendor doc | https://docs.oracle.com/en/cloud/saas/taleo-enterprise/21b/otfru/prescreening-candidates.html |
| TALEO-KW | Oracle Taleo — Candidate Advanced Search with Keywords | vendor doc | https://docs.oracle.com/en/cloud/saas/taleo-enterprise/21d/otrcg/c-advancedsearchkeywords.html |
| WD-GR | Workday — HiredScore candidate grades reference | vendor doc | https://doc.workday.com/hiredscore/en-us/workday-hiredscore/recruiter-productivity-/reference--candidate-grades.html |
| WD-HS | Workday — HiredScore grades concept | vendor doc | https://doc.workday.com/hiredscore/en-us/workday-hiredscore/recruiter-productivity-/concept--hiredscore-grades.html |
| SAP-KBA | SAP KBA 2204476 — question rating and disqualification | vendor doc, snippet | https://userapps.support.sap.com/sap/support/knowledge/en/2204476 |
| BH | Bullhorn — Determining a candidate's score | vendor doc, snippet | https://kb.bullhorn.com/ats/Content/BHATS/Topics/determinCandidatesScore.htm |
| LEVER | Lever Help — Searching the database for candidates | vendor doc, snippet | https://help.lever.co/hc/en-us/articles/20087317030685 |
| NAUKRI | Naukri — Resdex recruiter FAQ | vendor doc, snippet | https://www.naukri.com/faq/recruiter-resdex |
| RCHILLI | RChilli — Resume parser fields | vendor doc | https://docs.rchilli.com/kc/c_RChilli_resume_parser_fields |

**Studies and evidence on rejection.**

| Key | Source | Quality | URL |
|---|---|---|---|
| ENH-REC | Enhancv — Does the ATS reject your resume? (25 recruiters) | study by a tool vendor | https://enhancv.com/blog/does-ats-reject-resumes/ |
| HBS | HBS Working Knowledge — Hidden Workers | study, snippet | https://www.library.hbs.edu/working-knowledge/how-to-tap-the-talent-automated-hr-platforms-miss |
| HBS-GAZ | Harvard Gazette — interview with Joseph Fuller | study | https://news.harvard.edu/gazette/story/2021/09/new-study-says-hidden-workers-are-being-excluded/ |
| IG-75 | The Interview Guys — origin of the "75%" figure | third party, snippet | https://blog.theinterviewguys.com/?p=1967 |
| CC | Cultivated Culture — resume statistics (125,484 resumes) | vendor dataset | https://cultivatedculture.com/resume-statistics/ |
| GRF | Great Resumes Fast — report of TalentWorks findings | third party, second-hand | https://greatresumesfast.com/?p=4977 |
| CB | CBS News — CareerBuilder best and worst resume terms | study (2014) | https://www.cbsnews.com/news/job-applicants-leave-the-jargon-at-home |
| RGO | CNBC — ResumeGo two-page study | study by a vendor, snippet | https://www.cnbc.com/2018/12/19/resumego-hiring-managers-prefer-candidates-with-two-page-resumes.html |
| HRDIVE | HR Dive — Ladders eye-tracking study | study, snippet | https://www.hrdive.com/news/eye-tracking-study-shows-recruiters-look-at-resumes-for-7-seconds/541582/ |
| FORTUNE | Fortune — the white-font hack | news | https://fortune.com/2024/12/05/job-applicants-white-font-hack-hr-applications/ |
| BUILTIN | Built In — hidden AI prompts in resumes | news, snippet | https://builtin.com/articles/hidden-ai-prompts-in-resume |
| PATENT | USPTO patent 10839157 — candidate matching | patent, snippet | https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10839157 |

**Resume checkers and their reviewers.**

| Key | Source | Quality | URL |
|---|---|---|---|
| JS-TUT | Jobscan — how to use Jobscan (match rate priorities) | vendor blog | https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/ |
| JS-OCT | Jobscan — product update October 2023 (word variations) | vendor blog | https://www.jobscan.co/blog/product-update-october-2023 |
| JS-M | Jobscan — resume mistakes | third party | https://www.jobscan.co/blog/resume-mistakes/ |
| JS-F | Jobscan — best fonts for a resume | third party | https://www.jobscan.co/blog/best-fonts-resume-ats-recruiter/ |
| JS-W | Jobscan — resume words | third party | https://www.jobscan.co/blog/resume-words/ |
| JS-TAB | Jobscan — resume tables and columns | third party | https://www.jobscan.co/blog/resume-tables-columns-ats/ |
| JS-SUM | Jobscan — resume summary | third party, snippet | https://www.jobscan.co/blog/resume-summary/ |
| REZI | Rezi — the Rezi Score explained | vendor doc | https://www.rezi.ai/docs/the-rezi-score-explained |
| REZI-CHK | Rezi — resume checker | vendor, snippet | https://www.rezi.ai/tools/resume-checker |
| SS | SkillSyncer — what is a resume score | vendor doc | https://skillsyncer.com/what-is-a-resume-score |
| RW | Resume Worded — score guide | vendor doc | https://resumeworded.com/score-guide |
| ENH-CHK | Enhancv — resume checker | vendor doc | https://enhancv.com/resources/resume-checker/ |
| ENH-CMP | Enhancv — best resume checkers compared | third party (competitor) | https://enhancv.com/blog/best-resume-checkers/ |
| RM | Resume-Matcher — README (open source, Apache-2.0) | open source | https://github.com/srbhr/Resume-Matcher/blob/main/README.md |
| VMOCK | VMock at UNCG — module weights | university, snippet | https://vmock.uncg.edu |
| TOPTAL | Toptal — ATS resume checkers tested | third party (tests its own tool too) | https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared |
| RJA | Remote Job Assistant — free ATS scanners tested | third party | https://www.remotejobassistant.com/blog/ats-scanner-free |
| AV-TEST | ATS Verification — checker test 2026 | third party (author's own tool) | https://atsverification.com/blog/ats-checker-test-2026/ |
| RESY | ResyMatch help — plurals and tenses | vendor doc | https://cultivatedculture.crunch.help/en/resymatch/how-resy-match-deals-with-plurals-and-tenses |
| AAM | AutoApplyMax — bullet point checker | third party, snippet | https://www.autoapplymax.com/tools/resume-bullet-point-checker |

**Formatting, structure and wording guidance.**

| Key | Source | Quality | URL |
|---|---|---|---|
| SCU | Santa Clara University career centre (republishing Jobscan) | university | https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/ |
| HARV | Harvard FAS career services — Create a strong resume | university | https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/ |
| MIT | MIT CAPD — Resumes | university | https://capd.mit.edu/resources/resumes/ |
| MIT-V | MIT CAPD — Resume action verbs | university | https://capd.mit.edu/resources/resume-action-verbs/ |
| BU | Boston University College of Engineering — Better bullet points | university | https://www.bu.edu/eng/files/2022/07/Better-Bullet-Points-for-Resumes.pdf |
| UCB | UC Berkeley iSchool — Jobscan guide | university | https://www.ischool.berkeley.edu/careers/students/jobscan |
| IITG | IIT Guwahati CCD — student FAQ | university, snippet | https://iitg.ac.in/ccd/faq_students.html |
| ENH-H | Enhancv — resume headings | third party | https://enhancv.com/blog/resume-headings/ |
| ENH-CON | Enhancv — contact information on a resume | third party, snippet | https://enhancv.com/blog/contact-information-on-resume/ |
| AV-H | ATS Verification — resume section headings | third party | https://atsverification.com/blog/ats-resume-section-headings/ |
| AV-10 | ATS Verification — ten most common parsing failures | third party | https://atsverification.com/blog/10-most-common-ats-parsing-failures/ |
| AV-IN | ATS Verification — resume format for Indian tech jobs | third party | https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/ |
| AV-TEX | ATS Verification — LaTeX resumes | third party, snippet | https://atsverification.com/blog/latex-resume-ats-friendly/ |
| JR | Jobrise — India ATS resume format guide | third party | https://jobrise.io/blog/ats-resume-format-guide |
| KR-IN | Kickresume — Indian resume format guide | third party, snippet | https://www.kickresume.com/en/blog/indian-resume-format-guide/ |
| RA | ResumeAdapter — ATS formatting rules 2026 | third party | https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026 |
| JSH | JobShinobi — ATS formatting rules 2026 | third party | https://jobshinobi.com/blog/ats-resume-formatting-rules-2026 |
| CNBC-BZ | CNBC — buzzwords to avoid on a resume | news | https://www.cnbc.com/2023/04/20/buzzwords-to-avoid-using-on-your-resume.html |
| XYZ | Inc. — Google's X-Y-Z resume formula | news, snippet | https://www.inc.com/bill-murphy-jr/google-recruiters-say-these-5-resume-tips-including-x-y-z-formula-will-improve-your-odds-of-getting-hired-at-google.html |
| MUSE | The Muse — getting a resume past the ATS | third party, snippet | https://www.themuse.com/advice/a-job-hunters-guide-to-getting-your-resume-past-the-ats-and-into-human-hands |
| MUSE2 | The Muse — robots reading your resume | third party, snippet | https://www.themuse.com/advice/3-things-you-should-know-about-the-robots-reading-your-resume-but-dont |
| RG-SK | Resume Genius — skills section guide | third party, snippet | https://resumegenius.com/resume/skills-section-writing-guide |
| TEAL-B | Teal — bullet points per job | third party, snippet | https://www.tealhq.com/post/how-many-bullet-points-per-job-on-resume |
| ZIPPIA | Zippia — bullet points per job | third party, snippet | https://www.zippia.com/answers/how-many-bullet-points-per-job-are-on-a-resume |
| COURSERA | Coursera — resume summary | third party, snippet | https://www.coursera.org/articles/resume-summary |

**Libraries and data.**

| Key | Source | Quality | URL |
|---|---|---|---|
| PDFP | pdfplumber README | project doc | https://github.com/jsvine/pdfplumber |
| PYMUPDF | PyMuPDF documentation — About (licence) | project doc | https://pymupdf.readthedocs.io/en/latest/about.html |
| PYDOCX | python-docx — headers and footers | project doc | https://python-docx.readthedocs.io/en/latest/user/hdrftr.html |
| OR | OpenResume — resume parser write-up | project doc | https://www.open-resume.com/resume-parser |
| FLASHTEXT | FlashText README (word-boundary behaviour) | project doc | https://github.com/vi3k6i5/flashtext |
| ONET | O*NET database page (release 31.1; CC BY 4.0) | official | https://www.onetcenter.org/database.html |
| ESCO | ESCO — structure of downloadable datasets | official | https://esco.ec.europa.eu/en/structure-esco-downloadable-datasets |
| ESCO-DL | ESCO — download page | official, snippet | https://esco.ec.europa.eu/en/use-esco/download |
| ESCO-DH | datahub.io — ESCO mirror and reuse terms | secondary, snippet | https://datahub.io/commons/esco |
| LIGHTCAST | Lightcast — Open Terms of Use | official | https://legal.lightcast.io/lightcast-legal/open-terms-of-use |

The full research notes, with every finding, inference and gap, are in `research_notes/ATS scoring and resume matching rules/`:
`ats_platform_internals.md`, `resume_checker_scoring.md`, `formatting_structure_rules.md`, `content_quality_word_lists.md` and `deterministic_matching_techniques.md`.

