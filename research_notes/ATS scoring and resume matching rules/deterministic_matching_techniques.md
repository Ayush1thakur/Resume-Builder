# Deterministic techniques and open resources for resume parsing and resume-vs-JD matching (as of Dec 2026)

Reading guide for the report writer:
- "Cited Findings" are facts taken from a fetched page or a search-result summary. Items marked *(search summary)* came from a search-result digest, not from reading the page itself, and deserve a re-check before being stated as hard fact.
- "Inferences" hold my engineering recommendations, regexes, formulas and default weights. These are design proposals from general knowledge, NOT sourced facts. They are written to be directly implementable.
- Version numbers move fast. Every version below should be re-verified with `pip index versions <pkg>` / `npm view <pkg> version` at build time.

---

## 1. Text extraction: PDF and DOCX libraries (Python and Node/TypeScript), and programmatic layout/risk detection

### Takeaway
For Python, pdfplumber (MIT, built on pdfminer.six) is the best permissively licensed choice because it exposes per-character font name, size, fill colour and coordinates, which is exactly what the ATS "formatting risk" checks need; PyMuPDF is faster and more capable but is AGPL/commercial. For Node/TypeScript, pdfjs-dist (or the unpdf wrapper, MIT) for PDF and mammoth (BSD-2-Clause) for DOCX is the standard pairing; OpenResume's parser is built on pdf.js text items.

### Cited Findings

PDF, Python
- pdfplumber is MIT licensed, supports Python 3.10–3.14, and is built on `pdfminer.six` for parsing and layout analysis. — [pdfplumber README](https://github.com/jsvine/pdfplumber)
- pdfplumber `char` objects expose `fontname`, `size`, `non_stroking_color` (fill colour), `stroking_color`, `x0`, `x1`, `top`, `bottom`, `doctop`, `width`, `height`, `upright`, `matrix`, `page_number`, `text`; `mcid` and `tag` are experimental. — [pdfplumber README](https://github.com/jsvine/pdfplumber)
- pdfplumber `page.images` exposes `srcsize`, `colorspace`, `bits`, `stream`, `imagemask`, `name`; `page.rects` and `page.lines` expose positions, `linewidth` and stroke/fill colours. — [pdfplumber README](https://github.com/jsvine/pdfplumber)
- pdfplumber `extract_words(extra_attrs=[...])` groups only characters sharing those attributes (e.g. `fontname`, `size`) and returns them on each word; `use_text_flow=True` follows the PDF's underlying character order instead of x/y sorting. — [pdfplumber README](https://github.com/jsvine/pdfplumber)
- pdfplumber `extract_text(layout=True)` is experimental and tries to mirror visual layout. — [pdfplumber README](https://github.com/jsvine/pdfplumber)
- pdfplumber table finding takes `vertical_strategy` / `horizontal_strategy` of `"lines"`, `"lines_strict"`, `"text"` or `"explicit"`, with `snap_tolerance` / `join_tolerance`. — [pdfplumber README](https://github.com/jsvine/pdfplumber)
- pdfplumber offers `crop(bbox)`, `within_bbox(bbox)`, `outside_bbox(bbox)`, and `dedupe_chars(tolerance=1, extra_attrs=("fontname","size"))` to remove duplicated (overprinted) characters. — [pdfplumber README](https://github.com/jsvine/pdfplumber)
- pdfplumber `pdf.metadata` returns the Info-trailer dictionary (CreationDate, ModDate, Producer, etc.). — [pdfplumber README](https://github.com/jsvine/pdfplumber)
- PyMuPDF and MuPDF are "available under both, open-source AGPL and commercial license agreements"; commercial licensing is via Artifex. — [PyMuPDF docs, About](https://pymupdf.readthedocs.io/en/latest/about.html)
- PyMuPDF extracts text, Markdown and tables, renders pages, has a Tesseract OCR API, and opens PDF, XPS, EPUB, and also DOCX/XLSX/PPTX. — [PyMuPDF docs, About](https://pymupdf.readthedocs.io/en/latest/about.html)
- PyMuPDF's own benchmark (8 PDFs, 7,031 pages) reports text extraction in 8.01 s for PyMuPDF versus 101.64 s for PyPDF2 and 227.27 s for PDFMiner (vendor benchmark; label-to-value pairing was inferred from page order). — [PyMuPDF docs, About](https://pymupdf.readthedocs.io/en/latest/about.html)
- The PyMuPDF docs page says "This documentation covers PyMuPDF 2.3"; a community benchmark tested PyMuPDF 1.26.5. These version statements conflict and the current release number is unverified. — [PyMuPDF docs](https://pymupdf.readthedocs.io/en/latest/about.html); contradicted by [pdf-extraction-benchmark](https://github.com/justin-aj/pdf-extraction-benchmark) *(search summary)*
- A community benchmark covering PyMuPDF 1.26.5, pdfplumber 0.11.8, pypdf 6.11.0 and pdfminer.six found pypdf matches PyMuPDF on text accuracy but has no table extraction, found pdfminer.six the most stable but slow, and recommended a fallback chain PyMuPDF → pdfplumber → pypdf → pdfminer.six. — [pdf-extraction-benchmark](https://github.com/justin-aj/pdf-extraction-benchmark) *(search summary)*
- The same benchmark reports pdfplumber failed reading order on every dataset it tested; other comparisons praise pdfplumber for inspectable coordinates and tables (one claims 88% table accuracy vs 62% for PyMuPDF). Sources conflict. — [pdf-extraction-benchmark](https://github.com/justin-aj/pdf-extraction-benchmark); contradicted by [dev.to table comparison](https://dev.to/martin_pdfexcel/tabula-vs-camelot-vs-pdfplumber-in-2026-which-python-library-actually-wins-22kn) *(both search summaries)*
- pypdf and pdfplumber are described as MIT/BSD with no commercial fees. — [itechguides comparison](https://www.itechguides.com/7-python-pdf-extractors-compared-which-one-should-you-use-in-2026/) *(search summary)*

DOCX, Python
- python-docx documentation is at version 1.2.0. Header text is reached separately from the body via `document.sections[i].header.paragraphs` (footers analogous); `header.is_linked_to_previous` is `True` when the section inherits the previous header, and merely accessing header content can create a header definition and flip the flag. — [python-docx headers/footers](https://python-docx.readthedocs.io/en/latest/user/hdrftr.html)

PDF and DOCX, Node/TypeScript
- unpdf is an MIT-licensed wrapper around PDF.js that works in Node, edge runtimes and browsers; versions up to 1.9.1 are listed. — [unpdf GitHub](https://github.com/unjs/unpdf), [Socket listing](https://socket.dev/npm/package/unpdf/overview/1.9.1) *(search summary)*
- unpdf's docs warn that the default `pdfjs-dist` entry targets current browsers and can fail or warn on Node, so a legacy/serverless build may be needed. — [unpdf GitHub](https://github.com/unjs/unpdf) *(search summary)*
- pdf-parse is the simplest plain-text option (about 2M weekly downloads) but struggles on complex layouts; pdfjs-dist is the heavyweight option suited to documents where placement matters. — [pkgpulse comparison](https://www.pkgpulse.com/guides/unpdf-vs-pdf-parse-vs-pdfjs-dist-pdf-2026), [Strapi roundup](https://strapi.io/blog/7-best-javascript-pdf-parsing-libraries-nodejs-2025) *(search summaries)*
- None of unpdf, pdf-parse or pdfjs-dist does OCR; scanned image-only PDFs return empty strings. — [pkgpulse comparison](https://www.pkgpulse.com/guides/unpdf-vs-pdf-parse-vs-pdfjs-dist-pdf-2026) *(search summary)*
- mammoth.js is BSD-2-Clause; newest release mentioned is 1.13.0. `extractRawText` returns plain text with each paragraph followed by two newlines and ignores formatting. `convertToHtml` maps styles to semantic HTML (e.g. "Heading 1" → `h1`). — [mammoth.js README](https://github.com/mwilliamson/mammoth.js)
- mammoth handles tables (formatting ignored, cell text kept) and text boxes (contents emitted as a separate paragraph after the containing paragraph). The README does not mention headers/footers. — [mammoth.js README](https://github.com/mwilliamson/mammoth.js)
- OpenResume's parser reads pdf.js text items, each carrying text, x/y position (origin bottom-left), a bold flag and a new-line flag. — [OpenResume parser write-up](https://www.open-resume.com/resume-parser)

### Inferences
Recommended picks (design judgment):
- Python: **pdfplumber** as primary (MIT; rich char metadata), **pypdf** (BSD-style) as a second, independent extractor for a "does a naive parser read this in the right order?" cross-check, **python-docx** for DOCX. Avoid PyMuPDF unless the user accepts AGPL. For a private, single-user local tool that is never distributed, AGPL obligations are unlikely to bite, but the repo is public on GitHub, so linking PyMuPDF would effectively force AGPL on the project. Flag this to the user rather than deciding silently.
- Node/TS: **pdfjs-dist** legacy build (Apache-2.0 per my knowledge, unverified here) or **unpdf**; **mammoth** for DOCX.
- All are pure Python or ship wheels / pure JS, so Windows is unproblematic. pdfplumber, pypdf, pdfminer.six and python-docx are pure Python.

Deterministic detection recipes (pdfplumber terms; all thresholds are proposed defaults to make configurable):
- **Page count**: `len(pdf.pages)`. Flag > 2.
- **Scanned / image-only PDF**: per page, `len(page.chars) == 0` (or extracted text < ~50 chars) AND `page.images` contains an image covering ≥ 80% of page area. If all pages match → "no text layer; an ATS without OCR sees nothing". Do not OCR by default (OCR adds a heavy, less reproducible dependency); offer Tesseract as optional.
- **Garbled text layer / bad font encoding**: ratio of `(cid:NN)` tokens or U+FFFD / private-use-area codepoints to total characters > 1–2%.
- **Multi-column layout**: extract words; build a histogram of word x-coverage over the page width (e.g. 1-pt bins) for the body region; a vertical empty gutter ≥ ~12–18 pt wide, sitting between 25% and 75% of page width, spanning ≥ 40–50% of text-bearing height, with ≥ N lines on both sides → multi-column. Report column count = gutters + 1. Secondary check: compare reading order from `extract_text()` (position-sorted) with `use_text_flow=True` (content-stream order) and with pypdf output; large divergence (e.g. normalised token-sequence similarity < 0.9) → "reading order is parser-dependent".
- **Tables**: `page.find_tables()` with `"lines"` strategy; a table with ≥ 2 rows and ≥ 2 columns containing text → flag. Run `"text"` strategy only as a weak signal (it over-triggers on aligned date columns).
- **Images / icons / graphics**: `len(page.images)`; many `page.rects`/`page.curves` with fill colour can indicate skill bars/charts. Flag contact icons when an image sits within a few points of an email/phone line.
- **Text in header/footer zone**: PDF has no header concept, so define zones as top ~5–8% and bottom ~5–8% of page height; flag if email/phone/name are found only inside these zones. For DOCX it is exact: read `section.header`/`section.footer` paragraphs and check whether contact regexes match there but not in the body (read with care because access may create a header definition; never save the document).
- **Fonts**: `Counter(c["fontname"] for c in chars)`; strip the 6-letter subset prefix (`ABCDEF+Calibri` → `Calibri`). Report font families, count, and share of characters per font. Body font size = modal `size`; flag body < 10 pt or > 12 pt, and more than 2–3 families.
- **Hidden / white text**: chars whose `non_stroking_color` is white or near-white (normalise grey `(1,)`, RGB `(1,1,1)`, CMYK `(0,0,0,0)`; treat ≥ 0.95 luminance as white) on a page without a dark background rect beneath them; also text render mode 3 (invisible) where available. Report the hidden strings: this is the classic keyword-stuffing trick and should be a hard warning.
- **Tiny text**: chars with `size < 4–5 pt`; report count and content.
- **Duplicate/overprinted text** (fake bold): compare `len(page.chars)` with `len(page.dedupe_chars().chars)`.
- **Bold detection**: fontname contains `Bold`, `Black`, `Heavy`, `Semibold`, `Demi` (OpenResume relies on a bold flag from pdf.js font names in the same way).
- **Metadata**: `pdf.metadata["Producer"]`/`Creator` reveal the generator (Word, LaTeX, Canva, Chrome). Canva/Figma/Photoshop producers correlate with layout risk; surface as informational only.
- **DOCX specifics**: python-docx `document.paragraphs` yields body paragraphs only; tables must be walked via `document.tables` (or by iterating body elements in order) and text boxes live in drawing XML that python-docx does not surface, so detect them by searching `document.element.xml` for `w:txbxContent`. (From my knowledge of python-docx; the fetched page did not confirm it. Verify in a unit test.) Count of tables, presence of text boxes, columns (`w:cols w:num>1` in section properties), and images (`w:drawing`/`pic:pic`) are all readable from the XML deterministically.

### Gaps
- Exact current versions of pdfplumber, pdfminer.six, pypdf, PyMuPDF, docx2txt and pdfjs-dist were not confirmed from primary pages; the PyMuPDF docs' "2.3" claim conflicts with the 1.26.x numbering seen elsewhere.
- Licences of pdfminer.six, pypdf, python-docx, docx2txt and pdfjs-dist were not confirmed from primary sources in this session (my recollection: MIT, BSD-3-Clause, MIT, MIT, Apache-2.0 respectively).
- docx2txt was not researched; I found nothing on its maintenance status.
- No independent, reproducible accuracy benchmark specific to resumes was found; the community benchmarks conflict on pdfplumber's reading-order quality. The build should include its own fixture set of resumes (single-column, two-column, table-based, Canva export, scanned).
- Whether pdfplumber reliably exposes text render mode (invisible text, Tr=3) was not verified.

---

## 2. Resume parsing heuristics and open-source parsers worth copying

### Takeaway
The best-documented deterministic resume parser is OpenResume's four-step pipeline (text items → lines → sections → attributes via additive feature scoring); it is fully rule-based and can be ported directly. Section detection should combine typography (bold, all-caps, single item on the line) with a synonym dictionary, and attributes should be extracted with regex plus per-feature scores rather than single hard rules.

### Cited Findings
- OpenResume's parser has four steps: (1) read text items from the PDF with pdf.js, (2) group text items into lines, (3) group lines into sections, (4) extract attributes from sections. — [OpenResume parser](https://www.open-resume.com/resume-parser)
- Line grouping: adjacent text items are merged when their horizontal distance is less than the average character width, where average character width = total width of all text items ÷ total character count, excluding bold text and new-line elements. — [OpenResume parser](https://www.open-resume.com/resume-parser)
- Section-title main heuristic: a line is a section title if it is the only text item on the line, it is bold, and its letters are all uppercase. Fallback: keyword match against common section words. Each line belongs to the closest section title above it; the profile (contact) section has no title. — [OpenResume parser](https://www.open-resume.com/resume-parser)
- In OpenResume's source, section keywords are primary `experience`, `education`, `project`, `skill` and secondary `job`, `course`, `extracurricular`, `objective`, `summary`, `award`, `honor`, `project`. The keyword fallback fires only if the line has at most 2 words (ignoring `&`), contains only letters/spaces/ampersands, starts with an uppercase letter, and contains a keyword as a case-insensitive substring. The first two lines of the document are never section titles. — [open-resume source, group-lines-into-sections.ts](https://raw.githubusercontent.com/xitanggg/open-resume/main/src/app/lib/parse-resume-from-pdf/group-lines-into-sections.ts)
- Attribute extraction uses a feature scoring system: each attribute has feature sets (matching function + positive or negative score); a text item's score is the sum over matched features; the highest-scoring item wins. — [OpenResume parser](https://www.open-resume.com/resume-parser)
- Name feature scores: only letters/spaces/periods +3; bold +2; all uppercase +2; contains `@` −4; contains a digit −4; contains a comma −4; contains `/` −4. — [OpenResume parser](https://www.open-resume.com/resume-parser)
- OpenResume core regexes: name `/^[a-zA-Z\s\.]+$/`; email `/\S+@\S+\.\S+/`; phone `/\(?\d{3}\)?[\s-]?\d{3}[\s-]?\d{4}/`; location `/[A-Z][a-zA-Z\s]+, [A-Z]{2}/`; URL `/\S+\.[a-z]+\/\S+/`; GPA `/[0-4]\.\d{1,2}/`; year `/(?:19|20)\d{2}/`. — [OpenResume parser](https://www.open-resume.com/resume-parser)
- Other OpenResume attributes are keyword-based: school (College, University, School…), degree (Associate, Bachelor, Master…), date (year, month, season or "Present"), job title (Analyst, Engineer, Intern…); company = bold, or does not match job title or date. — [OpenResume parser](https://www.open-resume.com/resume-parser)
- Subsections (individual jobs/degrees): a new subsection starts when the vertical gap between two lines exceeds 1.4 × the typical line gap; fallback is a bolded text item. — [OpenResume parser](https://www.open-resume.com/resume-parser)
- SkillNER is a rule-based module for extracting skills from job postings and resumes; it is built on spaCy (`en_core_web_lg`) with `SkillExtractor(nlp, SKILL_DB, PhraseMatcher)`, its default SKILL_DB was built from the EMSI skills database, and the code is MIT. — [SkillNER GitHub](https://github.com/AnasAito/SkillNER), [PyPI skillNer](https://pypi.org/project/skillNer/) *(search summary)*
- Resume-Matcher (srbhr) is Apache-2.0. Older versions used spaCy/NLTK keyword extraction plus FastEmbed vector similarity; the current repo has moved to a newer stack with optional local LLMs via Ollama. — [Resume-Matcher GitHub](https://github.com/srbhr/resume-matcher), [dev.to author post](https://www.Dev.to/srbhr/creating-a-game-changer-in-job-search-an-open-source-ats-resume-matcher-31g9), [gitee README mirror](https://gitee.com/xz21/Resume-Matcher) *(search summaries)*

### Inferences
Everything below is proposed implementation detail (not sourced).

Section header synonym dictionary (normalise line: lowercase, strip punctuation/colons, collapse spaces; exact or startswith match; line ≤ 4 words):
- `summary`: summary, professional summary, career summary, executive summary, profile, professional profile, about, about me, objective, career objective, overview
- `experience`: experience, work experience, professional experience, employment, employment history, work history, career history, relevant experience, internships, internship experience, industry experience
- `education`: education, academic background, academics, academic qualifications, educational qualifications, qualifications, scholastic record
- `skills`: skills, technical skills, key skills, core competencies, competencies, areas of expertise, technologies, tech stack, tools, skills & tools, skill set
- `projects`: projects, personal projects, academic projects, key projects, selected projects
- `certifications`: certifications, certificates, licenses, licenses & certifications, courses, training
- `achievements`: achievements, awards, honors, honours, accomplishments, awards & honors
- `publications`, `languages`, `volunteering` (volunteer experience, extracurricular activities, positions of responsibility, leadership), `interests` (hobbies), `references`, `declaration` (common in Indian resumes), `personal details` (personal information; often holds DOB/marital status in Indian resumes and can be flagged as unnecessary)
- Scoring for "is header": +3 dictionary match; +2 bold; +2 all caps; +1 font size > body modal size; +1 line alone with larger gap above; −4 ends with period or > 5 words; −4 contains digits. Header if score ≥ 4. Report "non-standard header" when a header is detected by typography but is not in the dictionary (this is itself an ATS risk finding).

Contact regexes (Python `re`, case-insensitive where noted):
- Email: `[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}`
- Phone candidate: `(?<![\w.])\+?\(?\d[\d\s().-]{8,16}\d(?!\w)`; then strip everything but digits and a leading `+` and validate.
  - India mobile after stripping: `^(?:\+?91|0)?[6-9]\d{9}$` → covers `9876543210`, `09876543210`, `+91 98765 43210`, `+91-9876543210`, `91 98765-43210`, `(+91) 98765 43210`.
  - Generic international: 10–15 digits total, optional leading `+`. Reject candidates that parse as a date range or contain two 4-digit years.
- URL: `(?:https?://)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:/[^\s)>\]]*)?`
- LinkedIn: `(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/(?:in|pub)/[A-Za-z0-9\-_%]+/?`
- GitHub: `(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9-]+(?:/[A-Za-z0-9._-]+)?`
- Also check PDF link annotations: a visible label "LinkedIn" with the URL only in the hyperlink is not readable by plain-text ATS extraction; flag it.

Date-range parsing:
- `MONTH = (?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)`
- `DATE = (?:MONTH\.?,?\s*'?(?:\d{4}|\d{2})) | (?:(?:0?[1-9]|1[0-2])[/.-](?:19|20)\d{2}) | (?:(?:19|20)\d{2})`
- `OPEN = present|current|currently|now|ongoing|till date|to date|till now`
- `RANGE = (DATE)\s*(?:-|–|—|to|until|till|through)\s*(DATE|OPEN)`
- Rules: year-only start → January; year-only end → December (state the assumption in the report); two-digit year `'21` → 2021 if ≤ current year % 100 else 19xx; "Present" → the run date, which must be an explicit input parameter (`--as-of YYYY-MM-DD`) so results are reproducible; reject end < start; reject future starts.
- Total experience = length in months of the **union** of intervals from the Experience section only (merge overlaps so concurrent jobs are not double counted); years = months/12 rounded to 1 decimal. Exclude education intervals; optionally count internships at a configurable factor.
- Gaps: sort merged intervals; gap = next.start − prev.end; flag gaps > 6 months (configurable); also gap between last end and as-of date if no "Present" role.
- Date-format consistency check: flag when several formats are mixed (e.g. `Jan 2021` and `03/2022`), and flag roles without parseable dates.

Bullets: line starts with `[•●○◦▪■□▸►➤➢✓✔◆*·‣⁃–—-]\s+` or `\(?\d{1,2}[.)]\s+` or `[a-z][.)]\s+`. Also record the glyph: non-standard glyphs from symbol fonts often extract as `(cid:…)` or private-use codepoints; flag those. Per bullet compute: word count, starts with action verb (dictionary), contains a metric (`\d+(?:[.,]\d+)?\s?(?:%|x|k|m|bn|cr|lakh|lpa|\+)?` or currency symbols `₹$€£`), first-person pronoun use, passive/weak openers ("responsible for", "worked on", "helped").

Job title / company heuristics (within one experience subsection, first 1–3 lines):
- Title score: +4 contains a title headword (engineer, developer, analyst, manager, intern, consultant, architect, lead, designer, scientist, administrator, associate, specialist, officer, executive, director, head, trainee…); +1 seniority prefix (senior, sr, junior, jr, lead, principal, staff, associate); −4 contains date; −2 > 8 words.
- Company score: +2 bold; +3 contains suffix (pvt, ltd, limited, llp, inc, llc, corp, technologies, solutions, systems, labs, services, group, bank); +1 followed by a location pattern; −4 matches title or date.
- Lines often pack several fields: split on ` | `, ` – `, ` — `, ` @ `, ` at `, `,` and tabs / large x-gaps before scoring.

Parsers to study/copy: OpenResume (TypeScript; best documented), pyresparser and similar spaCy-based parsers (older; depend on spaCy NER models, less deterministic across model versions), SkillNER (phrase matching against a skills DB), Resume-Matcher (older keyword pipeline).

### Gaps
- OpenResume's write-up does not publish feature tables for email, phone, location, URL, school, degree, GPA, date, job title, company or project beyond the core regexes; those live in the `extract-resume-from-sections` source folder, which was not read.
- OpenResume's licence was not confirmed in this session (I recall AGPL-3.0, which would matter if code is copied rather than re-implemented; verify before copying any source).
- pyresparser, "resume-parser" packages and Affinda's docs were not fetched; I found no reliable current information on their maintenance status in this session.
- No source was found for an authoritative list of Indian resume section headings or phone formats; the lists above are from general knowledge.

---

## 3. Job-description parsing

### Takeaway
I found no authoritative published specification for deterministic JD segmentation; published tools describe priorities, not algorithms. A header-dictionary plus cue-phrase approach (required vs preferred), with regex extraction of years and degree, is the practical deterministic design.

### Cited Findings
- Jobscan ranks match factors in priority order: hard skills first, then education level (only when the JD asks for an advanced degree), job title, soft skills, other keywords; word count and measurable results do not affect its match rate. — [Jobscan tutorial](https://www.jobscan.co/jobscan-tutorial) *(search summary)*
- Jobscan says it weights hard skills much more heavily than soft skills and one-word keywords. — [Jobscan tutorial](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/) *(search summary)*
- A patent on candidate matching describes assigning numeric values to a list of degrees and scoring the difference between the candidate's highest degree and the queried degree. — [USPTO patent 10839157](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10839157) *(search summary)*

### Inferences
Proposed deterministic JD parser (not sourced):
- **Segment** by header lines (short line, ends with colon or is title/upper case, followed by bullets). Header dictionary:
  - `required`: requirements, required qualifications, minimum qualifications, basic qualifications, must have, must-haves, what you need, what we're looking for, who you are, skills required, essential, eligibility, you have
  - `preferred`: preferred qualifications, nice to have, good to have, bonus, bonus points, plus, desired, preferred skills, desirable, it's a plus if
  - `responsibilities`: responsibilities, what you'll do, what you will do, the role, role overview, duties, key responsibilities, day to day, job description
  - `about`/`benefits`/`eeo`: about us, about the company, who we are, benefits, perks, compensation, what we offer, equal opportunity → weight 0 (excluded from keywords so boilerplate does not pollute scoring).
- **Sentence-level overrides** inside any section: cue words `must`, `required`, `mandatory`, `essential`, `minimum`, `need to` → required; `preferred`, `nice to have`, `good to have`, `plus`, `bonus`, `desirable`, `ideally`, `familiarity with`, `exposure to` → preferred.
- **Years of experience**: `(\d{1,2})\s*(?:\+|plus)?\s*(?:-|–|to)?\s*(\d{1,2})?\s*\+?\s*(?:years?|yrs?)(?:\s+of)?(?:\s+(?:relevant|professional|hands[- ]on|work|industry))?\s*(?:experience|exp)?`; capture min and optional max; also word numbers (one…ten); also attach to the nearest skill in the same sentence ("5+ years of Java") to produce per-skill year requirements. Overall requirement = the figure in the sentence mentioning "experience" without a specific skill, else the maximum of the minimums.
- **Degree**: ordered ladder `{diploma:1, associate:2, bachelor:3, master:4, doctorate:5}` with patterns: `b\.?\s?tech|b\.?\s?e\b|b\.?\s?sc|bca|bba|b\.?\s?com|bachelor'?s?|undergraduate degree|graduate degree(India usage: verify)` → 3; `m\.?\s?tech|m\.?\s?e\b|m\.?\s?sc|mca|mba|m\.?\s?s\b|master'?s?|post[- ]?graduate|pgdm` → 4; `ph\.?\s?d|doctorate|doctoral` → 5. Capture fields of study after "in" ("in Computer Science, Engineering or related field"). Detect "or equivalent experience" as a softener.
- **Job title**: first non-empty line, or the line after `Job Title:`/`Position:`/`Role:`; normalise by removing seniority, levels (I, II, III, L4), req IDs, location and parentheticals; keep both raw and normalised.
- **Hard vs soft skills**: classify by taxonomy membership (section 4), not by ML. Anything matched in the tech/tools taxonomy is hard; a curated soft-skill list (communication, leadership, teamwork, collaboration, problem solving, adaptability, stakeholder management, time management, mentoring, ownership…) is soft.
- **Term weighting** (per canonical skill `s`):
  `w(s) = section_weight × (1 + 0.25 × min(count(s) − 1, 3)) × title_boost × position_boost`
  with `section_weight`: required 1.0, responsibilities 0.7, unlabelled body 0.6, preferred 0.4, about/benefits 0; `title_boost` 1.5 if the skill appears in the job title; `position_boost` 1.1 if it is in the first third of the JD. Cap repetition so a JD that repeats a word 12 times does not dominate. Normalise weights to sum to 1 within hard skills.
- Output a JD model: `{title, title_normalised, min_years, max_years, per_skill_years, degree_level, degree_fields, required_skills[], preferred_skills[], soft_skills[], other_keywords[], excluded_boilerplate_spans}` with every item carrying its source span for explainability.

### Gaps
- No primary source describing how commercial ATS (Workday, Greenhouse, Taleo, iCIMS) or scanners segment JDs was found in this session; the weights above are proposed defaults, not published values.
- Jobscan publishes no numeric weights; a third-party blog offering percentage ranges could not be verified and was excluded. — noted in [search results](https://resumeoptimizerpro.com/blog/the-science-behind-scoring-algorithms)
- I found no labelled open dataset of JDs with required/preferred annotations to validate the segmenter against.

---

## 4. Skill taxonomies and datasets that can be bundled offline

### Takeaway
O*NET (CC BY 4.0) and ESCO (free reuse with attribution) are the two safely bundleable taxonomies; O*NET's Software Skills file is the best source of concrete tool/technology names and ESCO supplies alternative labels and a 1,201-item digital-skills collection. Lightcast Open Skills is the largest (34–35k skills) but is API-first with non-commercial terms and unclear bundling rights, so treat it as optional and user-supplied; a hand-curated synonym/acronym map is unavoidable.

### Cited Findings
O*NET
- The current release is the O*NET 31.1 Database (site updated 15 Dec 2026), downloadable as Excel, CSV, JSON, SQL (MySQL/PostgreSQL/MariaDB, SQL Server, Oracle) and RDF. — [O*NET database page](https://www.onetcenter.org/database.html)
- The O*NET database files are licensed under Creative Commons Attribution 4.0 International; attribution must credit the "O*NET 31.1 Database" by the U.S. Department of Labor, Employment and Training Administration, link the licence and note modifications; "O*NET® is a trademark of USDOL/ETA". — [O*NET database page](https://www.onetcenter.org/database.html)
- Relevant 31.1 files: Software Skills (31,821 rows; covers hot and in-demand technologies), Essential Skills (18,200 rows), Transferable Skills (45,500 rows), Job Titles (54,295 rows), Sample of Reported Titles (8,189 rows). — [O*NET database page](https://www.onetcenter.org/database.html)
- In the 30.x series the equivalent file was called Technology Skills (32,773 rows in 30.2) with a "Hot Technology" flag (frequently included across all employer job postings) and an "In Demand" flag (frequent for a particular occupation). File names changed between 30.x and 31.x, so the loader must be version-pinned. — [O*NET 30.2 Technology Skills dictionary](https://www.onetcenter.org/dictionary/30.2/text/technology_skills.html), [O*NET 31.1 Software Skills](https://www.onetcenter.org/dictionary/31.1/json/software_skills.html) *(search summary)*

ESCO
- Current version is ESCO v1.2.1 (last updated 10 Dec 2025). The download is 19 files in CSV or ODS per language, including `skills`, `skillsHierarchy`, `skillGroups`, `skillSkillRelations`, `broaderRelationsSkillPillar`, `occupations`, `occupationSkillRelations`, `ISCOGroups`, `digitalSkillsCollection`, `digCompSkillsCollection`, `transversalSkillsCollection`, `languageSkillsCollection`, `greenSkillsCollection`, `researchSkillsCollection`. — [Structure of ESCO downloadable datasets](https://esco.ec.europa.eu/en/structure-esco-downloadable-datasets)
- `digitalSkillsCollection` contains 1,201 skills and knowledge concepts labelled as digital. — [Structure of ESCO downloadable datasets](https://esco.ec.europa.eu/en/structure-esco-downloadable-datasets)
- ESCO v1.2 has 3,039 occupations and 13,939 skills/competences/knowledge concepts (another source says about 13,890). — [ESCO v1.2 launch deck](https://esco.ec.europa.eu/system/files/2024-05/V1.2%20Launch%20-%20ESCO%20SEC%20combined%20-%20final%20clean.pdf); slightly contradicted by [Dublin Core metadata page](https://msi.dublincore.org/standards/esco) *(search summaries)*
- ESCO is downloadable free of charge in 28 languages; the official download flow requires accepting a privacy statement and entering an email address to receive a link. — [ESCO download page](https://esco.ec.europa.eu/en/use-esco/download) *(search summary)*
- Under Commission reuse decision 2011/833/EU, ESCO may be used and reused for any purpose free of charge, with attribution and a note if data was changed. A mirror of v1.2.1 exists on datahub.io. — [datahub.io ESCO](https://datahub.io/commons/esco) *(search summary; secondary source)*

Lightcast (formerly EMSI) Open Skills
- Lightcast describes an open taxonomy of 34,000+ (elsewhere 35,000+, older pages 32–33k) skills derived from job postings, profiles and resumes. — [Lightcast blog](https://lightcast.io/resources/blog/open-skills-taxonomy), [Lightcast skills library](https://lightcast.io/open-skills) *(search summary)*
- Each skill is typed as specialized skill, common skill or certification, and has a category and subcategory; a new library version is released monthly (the blog says every two weeks). Lightcast offers an API rather than a static download because lists go out of date; API access is "on a contract basis". — [Lightcast Open Skills FAQ](https://lightcast.io/open-skills/faqs)
- Lightcast's Open Terms of Use allow copying, redistributing and transforming the datasets for non-commercial purposes with prominent attribution and a link to the licence; commercial use needs a written contract; Lightcast may suspend access at any time. The terms are internally inconsistent about inclusion in paid proprietary products. — [Lightcast Open Terms of Use](https://legal.lightcast.io/lightcast-legal/open-terms-of-use)

Other lists
- SkillNER's bundled SKILL_DB is derived from the EMSI skills database; the code is MIT but the data's redistribution terms trace back to Lightcast. — [SkillNER GitHub](https://github.com/AnasAito/SkillNER) *(search summary)*
- `zauberware/skill-set-json` is a small MIT-licensed JSON skill list from 2018; `duyet/skill2vec-dataset` is MIT-licensed skill data mined from job descriptions (CSV.gz). — [skill-set-json](https://awesome.ecosyste.ms/projects/github.com%2Fzauberware%2Fskill-set-json), [skill2vec-dataset](https://awesome.ecosyste.ms/projects/github.com%2Fduyet%2Fskill2vec-dataset) *(search summaries)*
- Hugging Face hosts skill-annotated datasets such as `jjzha/skillspan` and `TechWolf/SkillMatch-1K`, useful for evaluation rather than as a taxonomy. — [skillspan](https://huggingface.co/datasets/jjzha/skillspan), [SkillMatch-1K](https://huggingface.co/datasets/TechWolf/SkillMatch-1K) *(search summaries; licences not checked)*
- Stack Overflow user content is CC BY-SA (2.5/3.0/4.0 by date); in 2024 Stack Exchange restricted access to its data dumps with terms critics say conflict with CC BY-SA. — [Stack Overflow blog](https://stackoverflow.blog/2009/06/04/stack-overflow-creative-commons-data-dump/), [Archive Team wiki](https://wiki.archiveteam.org/index.php/Stack_Exchange), [DevClass](https://www.devclass.com/development/2024/07/30/stack-exchange-restricts-access-to-dump-of-user-contributed-data-critics-complain-this-contradicts-license/1625192) *(search summaries)*
- A search found no single, large, clearly licensed JSON tech-skills list with synonyms. — [search over GitHub/HF skill lists](https://github.com/AnasAito/SkillNER) *(search summary; negative result)*

### Inferences
Recommended bundle (design judgment):
1. **O*NET 31.1 Software Skills** → canonical tool/technology names with hot/in-demand flags (CC BY 4.0; add the attribution string to README/About). Dedupe by lowercased name: 31,821 rows collapse to far fewer unique technologies because the file is occupation × technology.
2. **ESCO v1.2.1 `skills_en.csv` + `digitalSkillsCollection_en.csv`** → preferred labels plus alternative labels as synonym seeds; ESCO's labels are verbose phrases ("use spreadsheets software"), so they suit knowledge/competence matching more than tool-name matching. Because the official download requires an email, ship a build script that reads a locally placed zip, or use the datahub.io mirror, and commit only the derived compact JSON with attribution.
3. **Project-owned curated files** (the real differentiator; versioned in the repo):
   - `skills_core.json`: about 1.5–3k tech and business skills with fields `{id, canonical, aliases[], type: hard|soft|cert|tool|language, category, match_mode: exact|case_sensitive|token, parents[]}`.
   - `aliases.json` acronym/synonym map, for example: js↔javascript; ts↔typescript; k8s↔kubernetes; ml↔machine learning; dl↔deep learning; ai↔artificial intelligence; nlp↔natural language processing; aws↔amazon web services; gcp↔google cloud platform/google cloud; ci/cd↔continuous integration/continuous delivery/continuous deployment; oop↔object oriented programming; dsa↔data structures and algorithms; rdbms↔relational database; postgres↔postgresql; mongo↔mongodb; node/nodejs/node.js; react/reactjs/react.js; vue/vuejs/vue.js; next/nextjs/next.js; golang↔go; c sharp↔c#; cpp↔c++; dotnet↔.net; tf↔tensorflow (ambiguous with terraform: require context); sklearn↔scikit-learn; rest/restful api; ui/ux; qa↔quality assurance; sdlc; etl; bi↔business intelligence; seo; crm; erp; pmp; csm; itil.
   - `implies.json` (hierarchy for partial credit): react → javascript, frontend; django → python; spring boot → java; postgresql/mysql → sql; kubernetes → containers; aws ec2 → aws. Use only for a clearly labelled "related/implied" partial credit (for example 0.5), never as a full match, because real ATS keyword filters are literal.
   - `soft_skills.txt`, `action_verbs.txt`, `weak_phrases.txt`, `buzzwords.txt`, `degree_patterns.json`, `title_headwords.txt`.
4. **Optional, user-supplied**: Lightcast Open Skills. Its terms allow non-commercial redistribution with attribution, but access is by API/contract and the terms are inconsistent, so do not commit it to the public GitHub repo; provide an importer for a file the user obtains.
5. Stack Overflow tags and tag synonyms would be an excellent alias source (CC BY-SA requires share-alike on the derived file), but dump access terms changed in 2024; treat as optional and keep any derived file under CC BY-SA in a separate directory.

Store taxonomy version and SHA-256 of each data file in every report so a score can be reproduced exactly.

### Gaps
- Column names of ESCO `skills_en.csv` (e.g. `conceptUri`, `preferredLabel`, `altLabels`, `hiddenLabels`, `skillType`, `reuseLevel`) could not be confirmed from an official page; check the header row after download.
- The exact legal text of the ESCO reuse terms was only seen via a secondary mirror.
- Whether Lightcast still permits a no-contract download of the full Open Skills list in 2026 is unclear; the FAQ now says API access is on a contract basis.
- O*NET's column layout for the 31.1 Software Skills file and the direct download URL were not captured.
- LinkedIn's skills list is not openly licensed as far as I know; I found no reliable source for a redistributable copy.
- No count of unique technologies in O*NET after deduplication was found.

---

## 5. Deterministic keyword extraction and matching algorithms

### Takeaway
The core of a reproducible matcher is dictionary phrase matching (trie/Aho-Corasick) of normalised text against a canonical skill taxonomy, with custom token-boundary rules for symbol-bearing terms; TF-IDF/BM25 and fuzzy matching are secondary signals. FlashText (MIT) and pyahocorasick (BSD-3-Clause) both implement this, but FlashText's fixed `[A-Za-z0-9_]` word-character rule mishandles terms like `C++`, `C#` and `.NET` unless boundaries are customised.

### Cited Findings
- FlashText is MIT licensed, based on Aho-Corasick and a trie dictionary; any character outside `[A-Za-z0-9_]` is a word boundary, adjustable via `add_non_word_boundary()`. API: `KeywordProcessor(case_sensitive=...)`, `add_keyword(unclean, clean)`, `extract_keywords(text, span_info=True)` returning `(keyword, start, end)`. — [FlashText README](https://github.com/vi3k6i5/flashtext)
- FlashText boundary pitfalls documented in its README: after adding `/` as a non-word-boundary, `Big Apple` is no longer found in `Big Apple/Bay Area`; `_` is a word character so `java_2e` is one token. The repo shows 59 open issues and 19 open PRs with no listed releases. — [FlashText README](https://github.com/vi3k6i5/flashtext)
- pyahocorasick is BSD-3-Clause, implemented in C, finds many keys in one pass, works as a dict-like trie, supports pickling, targets Python 3.9+, and supports 64-bit Linux, macOS and Windows; its README says pre-built wheels "should be available on PyPI at some point", so a C compiler may be needed. API: `Automaton()`, `add_word(key, value)`, `make_automaton()`, `iter(haystack)` yielding `(end_index, value)`. — [pyahocorasick README](https://github.com/WojciechMula/pyahocorasick)
- RapidFuzz is MIT licensed (chosen so users avoid GPL); version 3.14.6 is listed. `fuzz.token_set_ratio` compares unique and common words and returns 100 when one string's tokens are a subset of the other's; `score_cutoff` makes scores below the cutoff return 0. — [RapidFuzz GitHub](https://github.com/rapidfuzz/RapidFuzz), [RapidFuzz fuzz docs](https://rapidfuzz.github.io/RapidFuzz/Usage/fuzz.html), [package index](https://simple-repository.app.cern.ch/project/rapidfuzz) *(search summaries)*
- SkillNER matches skills with spaCy's PhraseMatcher over a skills database. — [SkillNER GitHub](https://github.com/AnasAito/SkillNER) *(search summary)*
- Okapi BM25 is described in the resume-ranking literature as one of the most accurate bag-of-words scoring methods and a standard baseline. — [arXiv 1611.04931](https://arxiv.org/pdf/1611.04931) *(search summary)*
- A Brunel University paper argues TF-IDF with cosine similarity offers transparency, interpretability and reduced ethical risk compared with pre-trained LLMs, and contrasts keyword-overlap ratio with TF-IDF cosine. — [Brunel repository paper](https://bura.brunel.ac.uk/bitstream/2438/32657/1/FullText.pdf) *(search summary)*

### Inferences
Proposed deterministic pipeline (not sourced; standard IR practice):

1. **Normalise** (same function for resume, JD and taxonomy): Unicode NFKC; replace ligatures (ﬁ→fi), smart quotes, non-breaking spaces, zero-width characters; de-hyphenate line-break hyphens (`develop-\nment` → `development`); lowercase a working copy but keep the original for case-sensitive checks; map `–—` to `-`; collapse whitespace.
2. **Tokenise** with a regex that keeps tech symbols: `[a-z0-9]+(?:[.+#'/-][a-z0-9+#]+)*[+#]*|\.[a-z][a-z0-9]+` so `c++`, `c#`, `f#`, `.net`, `node.js`, `asp.net`, `ci/cd`, `pl/sql`, `t-sql`, `scikit-learn`, `objective-c` survive as single tokens. Strip a trailing sentence period from a token unless the token is in the taxonomy (`node.js.` → `node.js`).
3. **Phrase match against the taxonomy** over the token sequence: build a token-level trie (dict of dicts) of every canonical name and alias, tokenised with the same tokenizer; scan left to right taking the **longest match** (so `machine learning engineer` beats `machine learning`, `java` does not fire inside `javascript` because matching is on whole tokens). A token-level trie is about 40 lines, has no dependencies, and avoids all word-boundary bugs; it is my recommendation over FlashText or pyahocorasick. Complexity is O(n × max phrase length).
4. **Ambiguous short terms** get `match_mode` rules:
   - `C`: match only the standalone token `c` when (a) it is inside a Skills section or a delimiter-separated list (neighbours are commas, pipes, slashes, bullets), or (b) it is adjacent to `c++`, `c#`, `embedded`, `programming`, `language`. Never match `c` from `C-level`, `Section C`, `Vitamin C`.
   - `R`: same list-context rule; or neighbours include `python`, `sas`, `stata`, `rstudio`, `ggplot`, `statistics`.
   - `Go`: case-sensitive `Go` in list context, or `golang` anywhere; never lowercase `go` in prose.
   - `C++`, `C#`, `.NET`, `F#`, `Node.js`: safe as whole tokens once the tokenizer keeps the symbols; add aliases `cpp`, `c sharp`, `csharp`, `dotnet`, `dot net`, `nodejs`, `node js`.
   - Case-sensitive acronyms that collide with words: `IT`, `AI` (fine), `SAP`, `SAS`, `REST`, `SPA`, `ADO`, `Swift`, `Rust`, `Spring`, `Express`, `Ruby`, `Dart`, `Chef`, `Puppet`, `Hive`, `Pig`, `Spark`, `Flask`, `Ant`: require original-case match (capitalised or all caps) or list context.
5. **Morphology for non-taxonomy keywords**: Snowball (Porter2) English stemming for matching generic terms (`managed`/`managing`/`management` share a stem); lemmatisation needs a POS model (spaCy/WordNet), which adds a model dependency and version drift, so prefer stemming. Never stem taxonomy terms. Report both "exact form present" and "stem-only match" because many ATS keyword searches are literal (e.g. JD says `project management`, resume says `managed projects` → stem/partial match, flagged as "use the exact phrase").
6. **Stopwords**: a fixed, versioned list in the repo (start from a standard English list of ~180–320 words and add JD boilerplate: `experience, ability, strong, excellent, good, work, working, team, role, responsibilities, requirements, including, etc, years, knowledge, understanding, skills, candidate, company, looking, join, opportunity, benefits, equal, employer`).
7. **Residual keyword extraction** (terms not in the taxonomy): candidate 1–3-grams that contain no stopword at the edges, appear in required/responsibility sections, and are either repeated ≥ 2 times or capitalised mid-sentence (proper-noun tools). Rank by TF × section weight. RAKE (stopword-delimited phrases scored by degree/frequency), YAKE (statistical, single-document features) and TextRank (graph ranking over co-occurrence) are all deterministic given fixed tie-breaking; they are useful only for this residual step and should be labelled "other keywords" with low weight. Always break ties by (score desc, term asc) to guarantee stable output.
8. **Similarity measures** (formulas):
   - Coverage (primary): `Σ w(s)·m(s) / Σ w(s)` over JD skills, where `m(s)` ∈ {1 exact/alias, 0.5 implied/stem-only, 0 missing}.
   - Jaccard: `|R ∩ J| / |R ∪ J|` on canonical skill sets (penalises long resumes; use as a diagnostic only).
   - TF-IDF cosine: `tfidf(t,d) = (1 + ln tf) · ln((N+1)/(df+1)) + 1` then cosine. With only two documents IDF is meaningless, so ship a small fixed background IDF table built once from a JD corpus (or from the taxonomy's hot-technology frequencies) and version it.
   - BM25: `Σ_t IDF(t) · tf·(k1+1) / (tf + k1·(1 − b + b·|D|/avgdl))`, `k1 = 1.2–1.5`, `b = 0.75`, with a fixed `avgdl` (e.g. 500 tokens) and the same background IDF. BM25's saturation is a built-in defence against keyword stuffing.
9. **Fuzzy matching** only for typo detection and near-miss suggestions, never for scoring credit by default: RapidFuzz `fuzz.ratio ≥ 90` for single tokens of length ≥ 5, or Damerau-Levenshtein distance ≤ 1 for length 5–8 and ≤ 2 for longer; `token_set_ratio ≥ 90` for multi-word phrases and job titles. Disable fuzzy for tokens under 5 characters (java vs lava; sql vs sqs). Surface as "possible misspelling: `Kubernets` → `Kubernetes`".
10. **Determinism hygiene**: sort all sets before iteration/serialisation; no reliance on dict/hash ordering across processes (`PYTHONHASHSEED` irrelevant if you sort); round floats at the end only (e.g. 1 decimal); pin dependency versions with a lockfile; embed data-file hashes and tool version in the report; "today" is an explicit input.

### Gaps
- No primary source with recommended fuzzy-match thresholds for skill matching was found; the thresholds above are conventional starting points to tune on fixtures.
- FlashText maintenance status (last release date) could not be determined; the repository appears stale based on open-issue counts only.
- pyahocorasick's current version and whether Windows wheels are now published were not confirmed.
- No citable benchmark comparing RAKE/YAKE/TextRank specifically on job descriptions was found in this session.
- BM25/TF-IDF formulas above are standard textbook forms written from memory, not fetched from a source.

---

## 6. Scoring design: combining components into one explainable score

### Takeaway
No vendor publishes numeric weights; Jobscan publishes only a priority order (hard skills > education when an advanced degree is required > job title > soft skills > other keywords) and a 75% target. Academic and patent sources support a weighted sum of component sub-scores (skill match ratio, degree-level difference, experience) with user-adjustable weights, which is the natural explainable design.

### Cited Findings
- Jobscan's priority order: hard skills, education level (only when the JD includes an advanced degree), job title, soft skills, other keywords; resume word count and measurable results are not part of the match rate. — [Jobscan tutorial](https://www.jobscan.co/jobscan-tutorial) *(search summary)*
- Jobscan recommends a match rate of 75% or higher and notes many users succeed at 65%. — [Jobscan](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/), [Jobscan resume matcher page](https://jobscan.co/resume-matcher) *(search summary)*
- An archived 2023 Jobscan tutorial said "predicted skills" do not affect the match rate. — [archived Jobscan tutorial](https://webcf.waybackmachine.org/web/20230324082656/https://www.jobscan.co/jobscan-tutorial) *(search summary)*
- JobHam (arXiv 2303.17930) combines TF-IDF with skill-level scoring; the match ratio is the proportion of the JD's skills found in the CV, and the final score multiplies the scored skill value by that ratio. — [arXiv 2303.17930](https://arxiv.org/pdf/2303.17930) *(search summary)*
- A candidate-matching patent scores education by mapping degrees to numeric values and using the difference between the candidate's highest degree and the required degree, and scores experience by relevance of industry and company size. — [USPTO 10839157](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10839157) *(search summary)*
- Smart-Hiring (arXiv 2511.02537) combines rule-based heuristics with embeddings and exposes extracted entities and matching rationales for inspection. — [arXiv 2511.02537](https://arxiv.org/abs/2511.02537v1) *(search summary)*
- A 2026 ACL demo system uses user-adjustable weights across skill fit, experience and other factors, with explanations generated from pre-computed scores. — [ACL 2026 demo](https://aclanthology.org/2026.acl-demo.52.pdf) *(search summary)*
- BM25 is the usual lexical baseline in resume-ranking papers. — [arXiv 1611.04931](https://arxiv.org/pdf/1611.04931) *(search summary)*

### Inferences
Proposed scoring model (design proposal; weights are defaults in a versioned `scoring.yaml`, not published values):

Two separate scores, never blended:
- **A. ATS Parseability/Format score** (resume only; "will a parser read me correctly?").
- **B. JD Match score** (resume vs one JD).

**B. JD Match = Σ weight_i × subscore_i (each subscore in 0–1), × stuffing_penalty, reported 0–100.**

| Component | Default weight | Subscore definition |
|---|---|---|
| Hard skills, required | 35 | `Σ w(s)·m(s) / Σ w(s)` over required hard skills; `m`: 1.0 exact/alias match; 0.5 implied (child skill present) or stem-only |
| Hard skills, preferred | 10 | same over preferred skills |
| Job title alignment | 10 | 1.0 if normalised JD title equals any resume title or headline; else max over resume titles of token-set Jaccard on stemmed title tokens (seniority words removed); ×0.9 if only an older role matches |
| Years of experience | 15 | `min(1, resume_years / jd_min_years)`; 1.0 if JD states none; optional mild over-qualification note, no penalty by default; per-skill years when JD gives them |
| Education | 10 | degree ladder: 1.0 if resume level ≥ required; 0.5 if one level below; 0 otherwise; ×1.0 if field matches a listed field or "related field" unspecified, ×0.8 if field mismatch; 1.0 if JD states no requirement |
| Soft skills | 5 | simple coverage of JD soft skills |
| Other keywords | 10 | weighted coverage of residual JD keywords (stem match allowed), or BM25 normalised by the JD's self-score |
| Placement and recency | 5 | for matched required skills: share that appear in Experience bullets (not only in the Skills list) and share that appear in a role ending within the last 3 years |

- If a component is not applicable (JD has no degree or years requirement), drop it and renormalise the remaining weights; print the renormalised weights.
- **Knock-out flags** reported next to the score, not folded into it: missing required degree, years below minimum, a required certification absent, work-authorisation or location phrases in the JD. Real ATS screening questions are binary, so a 90% score with a failed knock-out must say so.
- **Keyword frequency**: credit saturates. `freq_credit = min(count, 3)/3` used only inside placement, so 1 mention = match, 2–3 = "well evidenced", beyond 3 adds nothing.
- **Stuffing and gaming defences** (deterministic):
  - hidden/white/tiny text detected → excluded from matching and hard warning;
  - keyword density: any single skill > 3–4% of resume tokens, or total matched-skill tokens > 25–30% of tokens → `stuffing_penalty` 0.9 and warning;
  - skills present only in the Skills list with zero occurrences in Experience/Projects → flagged "unevidenced";
  - verbatim JD copying: longest common token substring with the JD ≥ 25 tokens, or 5-gram overlap > 20% → warning;
  - a Skills section listing > ~40 items → warning.
- **Explainability contract**: every point traces to evidence. Output JSON: `{score, weights_used, components:[{name, weight, subscore, contribution, evidence:[{jd_term, jd_span, status: exact|alias|stem|implied|missing, resume_spans[], section}]}], knockouts[], warnings[], suggestions[], versions:{tool, taxonomy_sha256, scoring_config_sha256, as_of_date}}`. Suggestions are generated from rules ("Add exact phrase `X` (appears in Requirements ×3) to an Experience bullet where true"), sorted by lost contribution descending.
- **Reproducibility**: identical inputs + identical versions + identical `as_of_date` ⇒ byte-identical JSON. Add a golden-file test suite of resume/JD pairs.
- **Honest framing for the user**: this score is the tool's own transparent definition. Real ATS products mostly store, parse and let recruiters search/filter; no public evidence gives their weights, so the score should be presented as "keyword and criteria coverage", not a prediction of any vendor's ranking. Bands (proposal): ≥ 80 strong, 65–79 competitive, 50–64 needs tailoring, < 50 weak, loosely anchored on Jobscan's 75% guidance.

**A. Parseability score (0–100), deduction-based** (proposed): start at 100; text layer missing −100 (fatal); garbled encoding −40; contact info missing from body text or only in header/footer −15; multi-column −10; tables holding core content −10; text boxes −10; missing standard sections (Experience, Education, Skills) −10 each; non-standard headings −5 each (cap −10); unparseable or inconsistent dates −5 to −10; images/icons/charts −5; > 2 pages −5; exotic fonts or body size < 10 pt −5; non-standard bullet glyphs extracting as garbage −5; hidden text −30; file is not PDF/DOCX or filename has odd characters −2. Each deduction lists page, bbox and the offending text.

### Gaps
- No vendor (Jobscan, Resume Worded, Teal, SkillSyncer, or any ATS) publishes numeric component weights; a third-party blog's percentages could not be verified. All weights above are proposals and should be exposed as configuration.
- The papers and patent above were seen only through search summaries, not read in full; exact formulas should be checked before being quoted in the final report.
- I found no public study validating that any particular weighting predicts recruiter shortlisting; calibration would have to come from the user's own application outcomes.
- Thresholds for stuffing detection (density percentages, n-gram overlap) are my proposals; no citable source was found.

---

## 7. Optional local static embeddings: determinism and added value

### Takeaway
Model2Vec (MIT) provides static embeddings computed by token-vector lookup and aggregation with no transformer forward pass and no torch dependency, which makes it the lightest offline semantic option; treat any embedding signal as optional, separately reported, and excluded from the core score. Determinism of such models was not confirmed by any source and must be established by test.

### Cited Findings
- Model2Vec is MIT licensed; static models look up a vector per token instead of running a transformer, with encoding described as "a token lookup and a sum" (Rust backend, model2vec-rs); the base package needs numpy and tokenizers, with no torch or transformers. — [Model2Vec README](https://github.com/MinishLab/model2vec)
- The README currently lists models such as blink-8M (7.7M parameters, about 30 MB on disk), blink-code-16M, blink-multilingual-64M and shimmer (76k parameters, under 1 MB), and claims up to 30,000× the CPU speed of transformer embeddings. — [Model2Vec README](https://github.com/MinishLab/model2vec)
- The earlier `minishlab/potion-base-8M` model is MIT licensed with about 7.5M parameters. — [potion-base-8M model card](https://huggingface.co/minishlab/potion-base-8M) *(search summary)*
- model2vec 0.10.0 package metadata lists dependencies jinja2, joblib, numpy, safetensors, tokenizers, tqdm and huggingface-hub. — [package index](https://simple-repository.app.cern.ch/project/model2vec) *(search summary)*
- The README's only comparison with all-MiniLM-L6-v2 is for fine-tuned classifiers (within 1 point across 26 datasets, about 300× faster); no MTEB comparison is on the page. — [Model2Vec README](https://github.com/MinishLab/model2vec)
- Resume-Matcher's earlier versions used FastEmbed vector similarity alongside keyword extraction. — [gitee README mirror](https://gitee.com/xz21/Resume-Matcher) *(search summary)*
- No source found states that Model2Vec encoding is deterministic. — [search over Model2Vec docs](https://github.com/MinishLab/model2vec) *(negative result)*

### Inferences
- A static embedding is a fixed lookup table plus mean/sum pooling, so given fixed weights and tokenizer it should be reproducible on one machine; cross-machine floating-point summation order (BLAS/SIMD) can change the last few bits. Mitigation: round similarities to 3 decimals before any thresholding, pin model file hash and library version, load from a local path with network access disabled (`HF_HUB_OFFLINE=1`), and never let the embedding alter the core score.
- Transformer sentence-encoders (sentence-transformers, FastEmbed/ONNX) on CPU are also practically reproducible on a fixed machine and library version but drift across hardware, thread counts and ONNX/torch versions, and add 90 MB–1 GB+ of dependencies; not recommended for the core.
- What embeddings add: catching paraphrases the taxonomy misses (`built data pipelines` ↔ `ETL development`), and ranking which resume bullet best evidences a JD responsibility. What they cost: scores users cannot audit, and false "matches" that a literal ATS keyword search would not credit.
- Recommendation: ship v1 purely lexical. Add an optional `--semantic` flag later that produces a separate "semantic similarity (informational)" panel and "possibly related phrasing" hints per JD responsibility (top-1 bullet above a 0.6–0.7 cosine threshold, tuned on fixtures), clearly marked as not part of the score.

### Gaps
- Bit-level determinism of Model2Vec or sentence-transformers across machines was not documented in any source found; verify empirically.
- Loading Model2Vec from a local directory fully offline was not confirmed on the README page (it shows `from_pretrained` from the hub).
- No benchmark of static embeddings on resume–JD matching was found.
- Model naming appears to have changed (potion → blink/shimmer); current recommended model and its MTEB score were not verified.

---

## 8. Recommended architecture and tech stack for a single-user local tool

### Takeaway
No external source prescribes an architecture; on the evidence about libraries, Python has the stronger deterministic document-analysis stack (pdfplumber's per-character font/colour/geometry access), while TypeScript has the best-documented open parser to port (OpenResume on pdf.js). A Python core library with a CLI and a thin local web UI is the lower-risk choice for the format-analysis requirements.

### Cited Findings
- pdfplumber (MIT, Python 3.10–3.14) exposes per-character font, size, colour and coordinates, images, rects, lines and table finding in one library. — [pdfplumber README](https://github.com/jsvine/pdfplumber)
- OpenResume's deterministic parser is implemented in TypeScript on top of pdf.js text items (text, x/y, bold, new-line). — [OpenResume parser](https://www.open-resume.com/resume-parser), [open-resume source](https://raw.githubusercontent.com/xitanggg/open-resume/main/src/app/lib/parse-resume-from-pdf/group-lines-into-sections.ts)
- unpdf/pdfjs-dist need care on Node because the default pdfjs-dist entry targets browsers. — [unpdf GitHub](https://github.com/unjs/unpdf) *(search summary)*
- mammoth.js (BSD-2-Clause) covers DOCX to text/HTML in Node, including tables and text boxes. — [mammoth.js README](https://github.com/mwilliamson/mammoth.js)
- RapidFuzz (MIT) and pyahocorasick (BSD-3-Clause) are available for Python; pyahocorasick may need a C compiler on install. — [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz), [pyahocorasick](https://github.com/WojciechMula/pyahocorasick)
- O*NET data ships as CSV/JSON under CC BY 4.0 and ESCO as CSV, so both can be pre-processed into bundled JSON for either stack. — [O*NET database](https://www.onetcenter.org/database.html), [ESCO dataset structure](https://esco.ec.europa.eu/en/structure-esco-downloadable-datasets)

### Inferences
Option A (recommended): **Python core + CLI + FastAPI + static local web UI**
- Layout: `core/` (pure functions: `extract` → `layout_checks` → `parse_resume` → `parse_jd` → `match` → `score` → `report`), `data/` (taxonomy JSON, alias maps, word lists, `scoring.yaml`, each hashed), `cli.py` (`ats check resume.pdf`, `ats match resume.pdf jd.txt --as-of 2026-12-24 --json out.json`), `server.py` (FastAPI bound to `127.0.0.1` only, no auth, no telemetry, no outbound calls), `web/` (single static HTML/JS page or small Vite app: drag-drop resume, paste JD, show score breakdown, evidence highlights, side-by-side report comparison), `reports/` (JSON + HTML per run, enabling the user's stated wish to compare reports over time), `tests/fixtures/` (golden resumes/JDs and expected JSON).
- Dependencies: pdfplumber, pypdf, python-docx, rapidfuzz, snowballstemmer (or NLTK's Snowball), pyyaml, fastapi, uvicorn. All pip-installable on Windows without a compiler. Use `uv` or `pip-tools` with a lockfile.
- Pros: best layout/font/hidden-text introspection; simplest deterministic numerics; easy golden tests; CLI makes it scriptable by other AI coding agents. Cons: user must have Python; two languages if the UI grows.

Option B: **Pure TypeScript (Next.js or Vite + Node/Express, or fully in-browser)**
- pdfjs-dist/unpdf + mammoth + a ported OpenResume line/section algorithm; matching and scoring in TS; data as JSON. Could run entirely in the browser with no server, which is the strongest "local, no login" story and is one `npm run dev`.
- Pros: single language, one-command start, can reuse OpenResume's approach directly, zero file upload. Cons: pdf.js gives text items with font name and transform but fill colour (white text), table lines and drawing objects are harder to reach (requires walking the operator list); fewer ready-made NLP utilities (stemmers exist, e.g. via `natural` or `snowball-stemmers`); Node/pdf.js build quirks.

Option C: Python CLI only (no UI) as milestone 1, then add the UI. Lowest effort, fully testable, and the JSON report is the stable contract for any later front end.

Cross-cutting requirements for the build spec:
- No network calls at runtime; all datasets vendored; server binds to localhost; no accounts, cookies or analytics.
- Config-driven rules (`scoring.yaml`, word lists) so the user can tune "their definition" without code changes; every report embeds config and data hashes.
- Deterministic by construction: explicit `as_of` date, sorted iteration, pinned versions, golden-file tests in CI.
- Licence hygiene for the public GitHub repo: MIT/BSD/Apache dependencies only by default; O*NET attribution text and ESCO credit line in README and the UI's About panel; PyMuPDF (AGPL) and Lightcast data only as opt-in extras not committed to the repo.

### Gaps
- No external comparison of these architectures for this use case exists in the sources; the recommendation is engineering judgment.
- Whether pdf.js exposes enough (fill colour, render mode) for hidden-text detection without operator-list parsing was not verified.
- Licences/current versions of FastAPI, uvicorn, snowballstemmer, pdfjs-dist and Next.js were not checked in this session.
