# ATS-Friendly Resume Formatting, Structure and Parseability Rules (as of Dec 2026)

**Reading guide for the report writer / spec builder**

- "Cited Findings" = what a source actually says (URL attached). "Inferences" = my derived, machine-checkable rule (rule ID, check, threshold, severity). Severity levels are **my own proposal** (no source publishes severities): `CRITICAL` (content may be lost / unparseable), `HIGH` (fields likely mis-mapped), `MEDIUM` (convention broken, likely ranking/recruiter penalty), `LOW` (polish).
- Source quality: only three sources are primary ATS/parser vendors — Greenhouse support doc, Workable's parser article, Textkernel's engineering blog. University career centres (Harvard, MIT, SCU, IIT Guwahati) are credible on convention. Everything else (Jobscan, Enhancv, atsverification, jobrise, resumeadapter, etc.) is vendor/career-blog advice that sells tools; treat their numbers as convention, not measurement. No ATS vendor publishes a formal formatting spec.
- Items marked "(search snippet)" were seen only in a search-result summary, not in a fully fetched page; lower confidence.

Source key used below:
- [GH] Greenhouse support, "Unsuccessful resume parse": https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse
- [WK] Workable, "How ATS reads resumes": https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes
- [TK] Textkernel, "Improving extraction from column resumes": https://textkernel.com/learn-support/blog/improving-extraction-from-column-resumes
- [SCU] Santa Clara Univ. career centre (republishing Jobscan): https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/
- [JS-M] Jobscan resume mistakes: https://www.jobscan.co/blog/resume-mistakes/
- [JS-F] Jobscan fonts: https://www.jobscan.co/blog/best-fonts-resume-ats-recruiter/
- [ENH] Enhancv headings: https://enhancv.com/blog/resume-headings/
- [AV-H] atsverification headings: https://atsverification.com/blog/ats-resume-section-headings/
- [AV-10] atsverification 10 parsing failures: https://atsverification.com/blog/10-most-common-ats-parsing-failures/
- [AV-IN] atsverification Indian tech resume: https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/
- [JR] jobrise India ATS guide: https://jobrise.io/blog/ats-resume-format-guide
- [RA] resumeadapter 2026 rules: https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026
- [JSH] jobshinobi 2026 rules: https://jobshinobi.com/blog/ats-resume-formatting-rules-2026
- [HARV] Harvard FAS career services: https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/
- [MIT] MIT CAPD resumes: https://capd.mit.edu/resources/resumes/

---

## 1. File: format, text layer, size, naming, fonts embedded, protection

### Takeaway
Either a text-based PDF (exported from a word processor, never scanned) or a .docx is acceptable; sources genuinely disagree on which is "safer", so the checker should accept both and hard-fail only image-only/unextractable files. The only primary-source size limit found is Greenhouse's 2.5 MB.

### Cited Findings
- Greenhouse "can't parse resumes larger than 2.5MB"; "The resume file is too large" is listed as a parse-failure cause. — [GH](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse)
- Greenhouse parse failure cause: "Resumes that are uploaded as an image, rather than a document (such as a .docx or .pdf)". — [GH](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse)
- Workable (ATS vendor) prefers Word: "Submit your CV in a text format preferably .doc or .docx"; if PDF, "make sure you export it from your word processor"; "don't scan your CV into an image". — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes)
- Opposite position: "Prioritize PDF. Some systems accept .docx, but most prefer PDF"; ensure PDF "is not image-based"; follow the application's stated format. — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/)
- Jobscan: "a PDF is the safest way to preserve your layout while remaining readable"; use .doc only if the posting asks. — [JS-M](https://www.jobscan.co/blog/resume-mistakes/)
- resumeadapter: PDF "90% of the time"; DOCX only for very old portals, when Word is requested, or when emailing a recruiter; "Never use 'Image PDF' (scanned document)"; test = if you can't highlight text, ATS can't read it. — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026)
- "Most parsers don't run optical character recognition (OCR), they only extract the text layer." Image-PDF detection: can highlight individual words = text-based; only rectangular regions = image-based. — [AV-10](https://atsverification.com/blog/10-most-common-ats-parsing-failures/)
- India: use text-based PDF or simple .docx; avoid scanned PDFs, images, .pages; if portal says "PDF or Word" choose PDF; but for Naukri upload .docx "for better parsing". Named mappings: TCS (Taleo), Infosys (SuccessFactors), Wipro (Workday) — unverified blog claim. — [JR](https://jobrise.io/blog/ats-resume-format-guide)
- File naming: "Put your name in the filename of your CV". — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes). Pattern "Firstname_Lastname_Resume.pdf"; avoid "Resume_final_v3 (2).pdf". — [JR](https://jobrise.io/blog/ats-resume-format-guide)
- Metadata: "Write your document on your own computer so that your metadata is correctly set." — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes)
- Fonts not embedded/standard can cause parsing failures, e.g. "Profile" becoming "Pro?le". — [JS-M](https://www.jobscan.co/blog/resume-mistakes/)
- Self-tests recommended: (a) copy/paste into a plain-text editor — fail = scrambled order, missing lines, weird characters, repeated chunks; (b) Ctrl+F for a known keyword in the PDF — not found ⇒ likely image-based; (c) upload to a portal and check autofill mapping. — [JSH](https://jobshinobi.com/blog/ats-resume-formatting-rules-2026)
- Running `pdftotext resume.pdf -` approximates what a parser receives (search snippet). — [atsverification LaTeX article](https://atsverification.com/blog/latex-resume-ats-friendly/)
- (search snippet, secondhand, unverified) Lever upload cap 10 MB; Lever parser accepts Word/PDF/RTF/text but not JPG/PNG; blog advice ranges "<1 MB", "<5 MB", "<500 KB for iCIMS"; Taleo most often flagged for weak PDF handling. — [resumegeni ATS guide](https://resumegeni.com/blog/ats-system-guide), [hireflow](https://hireflow.net/blog/pdf-vs-docx-for-ats)

### Inferences (derived checkable rules)
| ID | Check (deterministic) | Threshold | Severity | Basis |
|---|---|---|---|---|
| FILE-01 | Extension/MIME in allowed set | `.pdf`, `.docx` pass; `.doc`, `.rtf`, `.txt` warn; `.jpg/.png/.pages/.odt` fail | CRITICAL | GH, WK, JR |
| FILE-02 | PDF has extractable text layer | extracted chars per page ≥ ~200 (my threshold) and extracted-text/page-count not ≈ 0; else "image/scanned PDF" | CRITICAL | GH, AV-10, RA |
| FILE-03 | File size | ≤ 2.5 MB pass (Greenhouse hard limit); >2.5 MB fail; >1 MB warn (blog advice) | HIGH / LOW | GH |
| FILE-04 | Filename | regex `^[A-Za-z]+[_-][A-Za-z]+([_-][A-Za-z0-9]+)*[_-](Resume|CV)\.(pdf|docx)$`; flag `final`, `v\d`, `copy`, `\(\d\)`, spaces, and absence of candidate name | LOW | WK, JR |
| FILE-05 | PDF not encrypted/password-protected (`/Encrypt` present, or text extraction denied) | must be unencrypted | CRITICAL | inference — no source found; unextractable = same outcome as image PDF |
| FILE-06 | All PDF fonts embedded and have ToUnicode CMap | 100% of fonts | HIGH | JS-M ("Pro?le"), AV-10 |
| FILE-07 | Round-trip text sanity: extracted text contains no U+FFFD, `□`, `(cid:NN)`, or `?` inside words (`[a-z]\?[a-z]`) | 0 occurrences | HIGH | JS-M, AV-10 |
| FILE-08 | PDF document metadata Title/Author not a template name or other person | warn | LOW | WK |
- PDF-vs-DOCX should be a **configurable advisory**, not a scored rule: primary vendors conflict (Workable prefers Word; Greenhouse treats both as "documents"), blogs lean PDF.

### Gaps
- No official current file-size/format documentation found for Workday, iCIMS, Taleo, SuccessFactors, Lever (only secondhand blog claims). No source found on password-protected PDFs or on PDF/A, tagged-PDF requirements.
- Claims of per-ATS parse-score differences between PDF and DOCX come from blogs with undisclosed methodology; not used.

---

## 2. Layout: columns, tables, text boxes, headers/footers, graphics, margins, spacing, reading order

### Takeaway
Single column, no layout tables/text boxes, nothing essential in page header/footer, no images/icons/skill bars — these are the best-supported rules, confirmed by Greenhouse's own failure list. Columns are the main area of disagreement: Textkernel says its parser handles them (but with measurable error rates), so "columns" should be a HIGH warning rather than an automatic fail.

### Cited Findings
- Greenhouse formatting causes of unsuccessful parse (verbatim): "A resume with spaces between the letters."; "Resumes that include graphics, photos, or word art"; "Complex resumes with tables, headers, and footers"; "Resumes with the name and contact information in the header, footer, or text box"; "Resumes that have a columned layout"; "Resumes without clear sections and differing formats throughout each section"; "Company names that don't include identifying words such as Inc., Co., LTD, or LLC."; "Resumes with incomplete job titles. For example, Sr. Account Exec instead of Senior Account Executive". — [GH](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse)
- Workable: headers and footers "often get interspersed with the main body of text"; "Don't use tables and columns as the ordering of sentences may not be what you expect"; "Don't fiddle with character spacing"; "Don't use WordArt"; a name pasted as a banner image is garbled after extraction; keep two versions if you need a designed CV. — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes)
- Textkernel: "at least 15% of CV documents use a column layout" (elsewhere ~10–15%); naive top-down/left-right rendering means "the information from different sections of the CV is mixed together" and "problems compound very quickly". Their ML upgrade raised correct column-gap decisions from 60% to 82% (all visual gaps 82%→91%), well-rendered CVs from 62% to 90% (~700 CVs), contact-info fill rates +4–10% absolute (12,000+ CVs). — [TK](https://textkernel.com/learn-support/blog/improving-extraction-from-column-resumes)
- Counter-position: two columns acceptable only if built with native "Columns" formatting, not tables/text boxes; forbidden: floating text boxes, sidebars in images, nested tables, invisible layout tables (use tab stops). Lever "generally reported as more tolerant" (undocumented); Taleo/iCIMS undocumented → default to one column. — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026)
- Mechanisms: two-column → parser reads row by row, columns interleave (symptom: job titles next to skills from another role). Tables → "Text extraction usually strips table structure", dates detach from titles; a simple skills grid survived in their test, layout tables did not. Headers/footers → some parsers skip as boilerplate, others read; a running-header email was extracted once per page. Fix for alignment: tabs or pipes, e.g. "Senior Analyst, Caterpillar | March 2019 – July 2025". — [AV-10](https://atsverification.com/blog/10-most-common-ats-parsing-failures/)
- Jobscan: headers/footers/text boxes — "Many ATS parsers ignore these layers entirely"; Ctrl+A test (text not highlighted with the body is likely unreadable); "Multi-column layouts often scramble the reading order"; tables used to align dates are an error; "charts or images (like skill level bar graphs) are unreadable"; icons can parse as "gibberish or '[NULL]'"; replace icons with text labels ("Phone:"), write "Java (Expert)" not a bar. — [JS-M](https://www.jobscan.co/blog/resume-mistakes/)
- Avoid "icons (☎ ✉ 🔗), headers/footers, and fancy centering"; two-column skills sidebar labelled "risky". — [JSH](https://jobshinobi.com/blog/ats-resume-formatting-rules-2026)
- Skill circles/progress bars are images and vanish (Skills section absent from parser output). — [AV-10](https://atsverification.com/blog/10-most-common-ats-parsing-failures/)
- Margins: "1-inch margins on all sides", reducible to 0.75 in. — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/); "leave at least half inch margins on all sides" — [MIT](https://capd.mit.edu/resources/resumes/); 0.5–1 inch — [JR](https://jobrise.io/blog/ats-resume-format-guide); Jobscan says down to 0.5 in. "won't impact ATS readability" (search snippet) — [Jobscan templates](https://jobscan.co/blog/20-ats-friendly-resume-templates/)
- Horizontal lines: use sparingly between sections; simple lines not shaped dividers. — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/), [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026)
- White space: leave clear white space between sections. — [ENH](https://enhancv.com/blog/resume-headings/); balance white space — [HARV](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/)

### Inferences (derived checkable rules)
| ID | Check | Threshold | Severity | Basis |
|---|---|---|---|---|
| LAY-01 | Column count (PDF: cluster text-block x-origins / detect vertical whitespace gutter spanning >40% page height; DOCX: `w:cols@w:num`>1) | 1 column pass; ≥2 warn | HIGH | GH, WK, TK |
| LAY-02 | Tables (DOCX `w:tbl`; PDF ruled grids / pdfplumber `find_tables`) | 0 pass; nested tables fail; a single simple skills grid = LOW warn | HIGH | GH, WK, AV-10 |
| LAY-03 | Text boxes / floating frames (DOCX `w:txbxContent`, `wps:txbx`, `v:textbox`, `w:framePr`) | 0 | HIGH | GH, RA |
| LAY-04 | Header/footer contains text (DOCX `header*.xml`/`footer*.xml` non-empty; PDF text in top/bottom ~0.5 in repeated per page) | none; if email/phone/name regex matches there → CRITICAL, other text (page numbers) → LOW | CRITICAL/LOW | GH, WK, JS-M |
| LAY-05 | Embedded images (DOCX `w:drawing`/`pic:pic`; PDF image XObjects) | 0; any image → warn; photo-sized image near top → HIGH | HIGH | GH, JS-M |
| LAY-06 | Vector graphics suggestive of skill bars/charts (many filled rects/arcs outside of horizontal rules) | 0 | MEDIUM | JS-M, AV-10 |
| LAY-07 | Icon glyphs / emoji / Private-Use-Area codepoints (U+E000–F8FF, icon fonts FontAwesome/Material) | 0 | MEDIUM | JS-M, JSH |
| LAY-08 | Margins | ≥0.5 in all sides pass; <0.5 fail; 0.5–0.75 info; ideal 0.75–1.0 | MEDIUM | SCU, MIT, JR |
| LAY-09 | Letter-spaced text ("J O H N  D O E"): regex `\b(?:[A-Za-z]\s){4,}[A-Za-z]\b` in extracted text | 0 | HIGH | GH, WK |
| LAY-10 | Reading-order test: extracted text order must keep each role's title/company/dates within N lines (e.g. ≤3) and section headings in a monotonic sequence; compare raw stream order vs. layout-sorted order (edit distance) | mismatch ratio < ~5% (my threshold) | HIGH | TK, JSH copy-paste test |
| LAY-11 | WordArt / text rendered as image (name banner) — name not found in first ~5 extracted lines | name must be extractable | CRITICAL | WK, GH |
| LAY-12 | Section consistency: every entry within a section uses the same field order/format | consistent | MEDIUM | GH ("differing formats throughout each section") |

### Gaps
- Line spacing: **no reliable source found** with a number (commonly repeated "1.0–1.15" could not be sourced in this research). Treat any threshold as convention only.
- Paper size (A4 for India/UK/EU vs US Letter) — no source retrieved.
- No vendor quantifies how often headers/footers are dropped (a widely repeated "25% of the time" Jobscan statistic was **not** found in the current Jobscan page).

---

## 3. Typography: fonts, sizes, bullets, special characters, ligatures, emphasis, colour

### Takeaway
Use one standard, widely installed font; body 10–12 pt (never <10), headings ~12–16 pt, name ~14–22 pt; bullets limited to `•`, `-`, `*`; avoid decorative glyphs and anything that breaks the PDF text layer (ligatures without ToUnicode maps).

### Cited Findings
- Font whitelist (union across sources): Calibri, Cambria, Georgia, Helvetica, Arial, Times New Roman, Garamond, Palatino, Tahoma, Verdana — [JS-F](https://www.jobscan.co/blog/best-fonts-resume-ats-recruiter/); plus Roboto, Open Sans — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026).
- Fonts to avoid: script/cursive, decorative/display, Comic Sans, overly condensed fonts, fonts not installed on common systems — [JS-F](https://www.jobscan.co/blog/best-fonts-resume-ats-recruiter/); custom downloaded, typewriter and script fonts — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026); higher-risk named fonts Avenir, Montserrat, Proxima Nova, Poppins — [AV-10](https://atsverification.com/blog/10-most-common-ats-parsing-failures/).
- "Use one standard font throughout the CV". — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes); Jobscan: two or more fonts "could confuse the ATS" (search snippet) — [JS-F](https://www.jobscan.co/blog/best-fonts-resume-ats-recruiter/)
- Sizes: body 10–12 pt, headings 14–16 pt — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/); name 18–22 pt, headings 14–16, body 10–12 — [JS-F](https://www.jobscan.co/blog/best-fonts-resume-ats-recruiter/); body 10–12, headers 14–18 — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026); with 10 pt body, headings ≥12 pt and name ≥14 pt — [ENH](https://enhancv.com/blog/resume-headings/); nothing under 10 pt, name 14–16 pt — [JR](https://jobrise.io/blog/ats-resume-format-guide); "no size smaller than 10pt", "conservative font" — [MIT](https://capd.mit.edu/resources/resumes/); India tech: Calibri/Arial at 10.5–11 pt — [AV-IN](https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/).
- Bullets: use "• or -"; avoid "non-standard bullet points" — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/); safe `•`, `-`, `*`; arrow bullets (➢) "usually fine" but dots safer — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026); unsafe named: ✔ ► ◆ ★, arrows → ➤, em-dash —, curly quotes; symptom: boxes, `??`, `□`; use hyphen or en-dash (–) and straight quotes — [AV-10](https://atsverification.com/blog/10-most-common-ats-parsing-failures/).
- Ligatures: fi/fl/ff stored as single glyphs without a ToUnicode map extract as one special char or drop letters ("of?ce"; "financial" no longer matches a search). LaTeX fix: `cmap` package or disable ligatures. — [AV-10](https://atsverification.com/blog/10-most-common-ats-parsing-failures/), [atsverification LaTeX](https://atsverification.com/blog/latex-resume-ats-friendly/)
- A user report of "ti" being omitted everywhere by an ATS though the PDF looked fine (font missing from PDF; Aptos via Print-to-PDF). — [Adobe community](https://community.adobe.com/t5/acrobat-discussions/pdf-missing-specific-letters-when-using-adobe-print-to-pdf-printer-and-aptos-font/td-p/14841992) (search snippet)
- Emphasis: "Use bold text sparingly to highlight key information or section headings" — [MIT](https://capd.mit.edu/resources/resumes/); consistent use of spacing, underlining, italics, bold, capitalisation — [HARV](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/); headings bold, consistent capitalisation, don't mix bold with underline — [ENH](https://enhancv.com/blog/resume-headings/).
- Colour: minimal, high contrast text/background — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/); subtle dark blue/grey acceptable — [ENH](https://enhancv.com/blog/resume-headings/); avoid light text and gradients — [JR](https://jobrise.io/blog/ats-resume-format-guide).

### Inferences (derived checkable rules)
| ID | Check | Threshold | Severity |
|---|---|---|---|
| TYP-01 | Font family ∈ whitelist {Arial, Calibri, Cambria, Garamond, Georgia, Helvetica, Palatino, Tahoma, Times New Roman, Verdana, Roboto, Open Sans} (strip subset prefix `ABCDEF+`, weight suffixes) | pass; else warn; script/decorative/Comic Sans/icon font → MEDIUM | LOW–MEDIUM |
| TYP-02 | Distinct font families | 1 ideal, 2 allowed (warn at ≥3) | LOW |
| TYP-03 | Body font size (modal size of text) | 10–12 pt pass; <10 fail; >12 warn | MEDIUM |
| TYP-04 | Min font size anywhere | ≥ 10 pt (hard floor suggestion 9 pt = fail) | MEDIUM |
| TYP-05 | Section heading size | ≥ body+1 pt and ≤ 18 pt (sources: 12–18) | LOW |
| TYP-06 | Name size | 14–22 pt and the largest text on page 1 | LOW |
| TYP-07 | Bullet glyph ∈ {`•` U+2022, `-` U+002D, `*` U+002A, `–` U+2013}; flag ✔ ✓ ► ➢ ➤ ◆ ★ ■ → ❖ and Wingdings/Symbol-font bullets | 0 unsafe | MEDIUM |
| TYP-08 | Ligature codepoints U+FB00–FB06 (ﬀ ﬁ ﬂ ﬃ ﬄ ﬅ ﬆ) in extracted text | 0 (auto-normalise with NFKC for matching, but flag) | HIGH |
| TYP-09 | Smart punctuation: curly quotes U+2018/2019/201C/201D, em dash U+2014, ellipsis U+2026, non-breaking/zero-width spaces U+00A0/200B/FEFF | warn; zero-width chars → MEDIUM | LOW |
| TYP-10 | Text colour contrast vs background (WCAG ratio) | ≥ 4.5:1; near-white text → see STUFF-01 | MEDIUM |
| TYP-11 | Number of distinct text colours | ≤ 2 (black + one accent) | LOW |
| TYP-12 | Heading style consistency (same size/weight/case for all section headings) | 100% | LOW |
| TYP-13 | Full-line ALL CAPS outside headings/name; underline on non-link text; italic body paragraphs | warn | LOW (inference; no direct source on caps/italics parse risk) |

### Gaps
- No source found giving evidence that bold/italic/underline/ALL-CAPS themselves break parsing; guidance is about consistency and restraint only.
- No vendor-published list of "safe" fonts exists; lists are blog convention.

---

## 4. Sections: recognised headings, synonyms, headings to avoid, required vs optional, order, format type

### Takeaway
Parsers segment by conventional headings; use the plainest label ("Summary", "Experience", "Education", "Skills", "Projects", "Certifications"), one heading per line, each section separately, reverse-chronological within sections. Order: experienced → Summary, Experience, Skills/Education; freshers → Education first, then Skills, Projects, Internships.

### Cited Findings
- Workable: "Use typical names for section titles like 'Education', 'Work Experience', 'Personal Details' etc."; "Stick to a chronological resume format, not a functional one". — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes)
- Greenhouse: "Resumes without clear sections and differing formats throughout each section" cause failed parses. — [GH](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse)
- Safest + recognised synonyms: Summary (Professional Summary, Profile); Experience (Professional Experience, Work History, Employment History); Education (Academic Background, Education & Qualifications); Skills (Technical Skills, Core Competencies, Core Expertise); Certifications (Licenses & Certifications); Projects (Selected Projects); Languages. — [AV-H](https://atsverification.com/blog/ats-resume-section-headings/)
- Enhancv alternates — Summary/Objective: Career Objective, Professional Objective, Objective Statement, Career Goals, Profile, Professional Summary, Career Summary, Summary of Qualifications, Executive Summary, Professional Highlights. Experience: Work Experience, Professional Experience, Employment History, Internship Experience, Relevant Experience, Project Experience, Consulting Experience, Leadership Experience, Earlier Experience, Prior Experience. Skills: Skills, Core Competencies, Areas of Expertise, Technical Skills, Tech Stack, Tools & Technologies. Education: Academic Background, Education & Training, Education & Certifications. Certifications: Certifications & Licenses, Licenses & Credentials, Professional Certifications, Training & Certifications. Projects: Relevant Projects, Key Projects, Research Projects, Academic Projects. Volunteer: Volunteer Work, Volunteer Experience, Community Involvement, Pro Bono Experience. Awards: Awards & Recognitions, Awards & Honors, Achievements, Recognitions, Professional Awards. Languages: Language Proficiency, Language Fluency. Publications: Research & Publications, Published Work, Articles & Papers. — [ENH](https://enhancv.com/blog/resume-headings/)
- resumeadapter: Contact (Contact, Contact Info); Summary (Summary, Professional Summary, Profile, About Me; "Objective" is outdated); Experience (Experience, Work Experience, Professional Experience); Education (Education, Academic Background, Education & Certifications); Skills (Skills, Technical Skills, Core Competencies, Technologies). — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026)
- University list also includes Activities, Leadership, Volunteer Experience (search snippet). — [Univ. at Buffalo](https://management.buffalo.edu/career-resource-center/students/preparation/tools/correspondence/resume/electronic.html)
- **Conflicts on specific labels:** "Core Competencies" is listed as an *incorrect* custom heading by SCU/Jobscan — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/) — but as recognised by [AV-H](https://atsverification.com/blog/ats-resume-section-headings/), [ENH](https://enhancv.com/blog/resume-headings/), [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026). "About Me" is accepted by [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026) but listed to avoid by [ENH](https://enhancv.com/blog/resume-headings/). "Career History" is flagged as creative by [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026). "Objective": outdated per RA and excluded per [JR](https://jobrise.io/blog/ats-resume-format-guide), but listed as valid entry-level heading by ENH.
- Headings to avoid (union): "Professional Journey", "Learning Achievements" — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/); "My Journey", "The Toolkit" — [JS-M](https://www.jobscan.co/blog/resume-mistakes/); "A Little About Me", "My Story", "Snapshot", "Where I've Made an Impact", "Career Highlights Reel", "Learning", "Where I Studied", "Knowledge Base", "What I'm Good At", "Toolbox", "Superpowers", "Badges", "Achievements Unlocked", "Things I've Built", "Passion Projects", "Ways I Communicate" — [AV-H](https://atsverification.com/blog/ats-resume-section-headings/); "What I Bring to the Table", "My Career Journey", "My Professional Journey", "About me", "My Achievements" — [ENH](https://enhancv.com/blog/resume-headings/); "My Career Story" — [AV-10](https://atsverification.com/blog/10-most-common-ats-parsing-failures/).
- Heading formatting: plain text (not in images/text boxes), own line, styled identically, no icons on the heading line, one section per heading (don't combine). Single test: creative-heading version of identical resume "was flagged for missing standard section headers and dropped to 95/A" from 100/A (the vendor's own scanner — weak evidence). — [AV-H](https://atsverification.com/blog/ats-resume-section-headings/)
- Required content per section: contact (name, phone, email, LinkedIn); summary/objective; work experience reverse-chronological with job titles, company names, locations, dates; education with degrees, institutions, graduation dates; skills; certifications. — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/)
- Order: experienced = Summary, Experience, Education, Skills; recent graduates may put Education above Experience — [AV-H](https://atsverification.com/blog/ats-resume-section-headings/). Headings ordered by importance; entries reverse chronological — [HARV](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/).
- India: traditional (0–3 yrs) = Header, Personal Details, Professional Summary, Education, Internships/Projects or Experience, Technical Skills, Certifications, Achievements. Global = Header, Professional Summary, Experience, Skills, Education, Projects, Certifications. — [AV-IN](https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/). Fresher template = Contact, Professional Summary (2–3 lines), Education, Technical Skills, Projects, Internships, Achievements — [JR](https://jobrise.io/blog/ats-resume-format-guide).
- Format type: reverse-chronological is the default; career changers may use hybrid but must keep a chronological Experience section — [JSH](https://jobshinobi.com/blog/ats-resume-formatting-rules-2026); functional discouraged — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes).
- "summaries are the standard for professionals with three or more years of experience"; 10+ years → optional "Earlier Experience" section. — [ENH](https://enhancv.com/blog/resume-headings/)
- Don't title the document "Curriculum Vitae"; drop "References available on request" — [JR](https://jobrise.io/blog/ats-resume-format-guide), [MIT](https://capd.mit.edu/resources/resumes/), [HARV](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/).
- Indian "Declaration" line ("The information stated above is true to the best of my knowledge and belief" + signature/date/place) is still described as standard by traditional Indian-format guides (search snippet) — [Kickresume India guide](https://www.kickresume.com/en/blog/indian-resume-format-guide/); modern India ATS guides omit it entirely — [JR](https://jobrise.io/blog/ats-resume-format-guide).

### Inferences (derived checkable rules)
**Heading dictionary for the detector** (case-insensitive, strip trailing `:`; match whole line ≤ 5 words). Tier A = safest, Tier B = recognised synonym (pass with note), sourced from the lists above:
- `summary`: A: Summary, Professional Summary · B: Profile, Professional Profile, Career Summary, Summary of Qualifications, Executive Summary, Objective, Career Objective, About Me (warn)
- `experience`: A: Experience, Work Experience, Professional Experience · B: Work History, Employment History, Relevant Experience, Internship Experience, Internships, Career History (warn)
- `education`: A: Education · B: Academic Background, Education & Qualifications, Education & Training, Academic Qualifications
- `skills`: A: Skills, Technical Skills · B: Core Competencies, Areas of Expertise, Technologies, Tools & Technologies, Tech Stack, Core Expertise
- `projects`: A: Projects · B: Selected Projects, Key Projects, Relevant Projects, Academic Projects, Research Projects, Personal Projects
- `certifications`: A: Certifications · B: Licenses & Certifications, Certifications & Licenses, Professional Certifications, Training & Certifications
- `awards`: A: Awards, Achievements · B: Awards & Honors, Awards & Recognitions, Honors, Recognitions
- `publications`: A: Publications · B: Research & Publications, Published Work, Articles & Papers
- `languages`: A: Languages · B: Language Proficiency
- `volunteer`: A: Volunteer Experience · B: Volunteer Work, Volunteering, Community Involvement, Leadership, Activities, Leadership & Activities, Extracurricular Activities, Positions of Responsibility (India campus term — my addition, see IIT Madras note in §9)
- Entries not appearing in a cited list above (Professional Profile, Internships, Academic Qualifications, Personal Projects, Honors, Volunteering, Extracurricular Activities) are **my unsourced additions** from general knowledge.

| ID | Check | Threshold | Severity |
|---|---|---|---|
| SEC-01 | Required sections present: contact block, Experience (or Projects/Internships for freshers), Education, Skills | all | CRITICAL |
| SEC-02 | Each detected heading maps to dictionary Tier A/B | unmapped heading → warn; blacklist phrase (regex `\b(my|journey|story|toolbox|superpowers|about me|what i|where i|things i)\b`) → MEDIUM | MEDIUM |
| SEC-03 | Summary present if experience ≥ 3 yrs | recommended | LOW |
| SEC-04 | Combined headings ("Skills & Education") | 0 | LOW |
| SEC-05 | Section order profile: `experienced` = Summary → Experience → (Skills|Education) → Projects → Certifications; `fresher` = Summary → Education → Skills → Projects → Internships/Experience → Achievements | deviation = warn | LOW |
| SEC-06 | Reverse-chronological order within Experience and Education (parsed end dates non-increasing; "Present" first) | strict | HIGH |
| SEC-07 | Functional format detection: Skills-category blocks with bullets precede an Experience section whose entries have no bullets | warn | MEDIUM |
| SEC-08 | Forbidden boilerplate: `references available (up)?on request`, title line `curriculum vitae|resume|bio-?data` | 0 | LOW |
| SEC-09 | Each experience entry has 4 fields: title, company, location, date range | all four; missing dates → HIGH, missing location → LOW | HIGH/LOW |
| SEC-10 | Education entry has degree, institution, graduation (or expected) date | all | MEDIUM |
| SEC-11 | Job titles not abbreviated (`\b(Sr|Jr|Mgr|Exec|Asst|Assoc|Engr|Dev)\.?\b`) | 0 | LOW (GH) |

### Gaps
- No ATS vendor publishes its actual heading dictionary; all synonym lists are third-party. The disagreement over "Core Competencies"/"About Me"/"Objective" cannot be resolved from sources.
- No source gives a definitive entry line order (title-first vs company-first); sources only require the four fields be present and consistent and "dates stay near roles".

---

## 5. Contact info and regional (India / US / UK-EU) differences

### Takeaway
Required: full name, phone (with country code), professional email, city+state/country, LinkedIn; GitHub/portfolio for tech. Omit photo, DOB, marital status, father's name, full street address for private-sector/global applications — India's traditional "Personal Details" block survives mainly for campus, government and PSU hiring.

### Cited Findings
- Must-have: full name, phone number, email address, LinkedIn profile, placed in the body (not header/footer). — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/)
- Missing email or phone is a "top mistake" — [HARV](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/); "Even a resume without a single typo is worthless if you forget to include your contact information." — [MIT](https://capd.mit.edu/resources/resumes/)
- Name on the first line of the body. — [AV-10](https://atsverification.com/blog/10-most-common-ats-parsing-failures/)
- India include: full name, phone with +91 (e.g. "+91 98765 43210"), professional email, customised LinkedIn URL, city and state. India exclude: photograph, date of birth, father's name, marital status, full address, expiring college email. — [JR](https://jobrise.io/blog/ats-resume-format-guide)
- India traditional block may include DOB written out ("15 Mar 2002", to avoid US-style misreading), languages, nationality if relevant, optional passport-style photo in the body (not header) only if a form asks; for global roles omit photo, DOB, marital status, father's name, and 10th/12th percentages after a few years. Marital status and father's name "still seen" but not needed unless requested. — [AV-IN](https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/)
- Remove father's name, DOB, age "unless a government or PSU job explicitly requires them" (search snippet). — [jobrise fresher mistakes](https://jobrise.io/blog/resume-mistakes-freshers-india)
- Photo in India: acceptable but optional; leave off for MNCs/modern roles (search snippet). — [Kickresume India guide](https://www.kickresume.com/en/blog/indian-resume-format-guide/)
- US: leave out age, religion, health, marital status; photos "generally not preferred for U.S. resumes"; no salary history; no references. — [MIT](https://capd.mit.edu/resources/resumes/). Harvard don'ts: pictures, age or gender, references. — [HARV](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/)
- Address: full mailing address no longer required; city + state/country is enough (search snippets). — [Enhancv contact info](https://enhancv.com/blog/contact-information-on-resume/), [Zety](https://www.zety.com/blog/resume-contact-information)
- Use a personal mobile and personal email, never current employer's (search snippet). — [Zety](https://www.zety.com/blog/resume-contact-information)
- LinkedIn: short customised URL `linkedin.com/in/yourname`; show full URL text rather than "Click Here" hyperlinks. — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026)
- Replace contact icons with text labels "Phone:", "Email:". — [JS-M](https://www.jobscan.co/blog/resume-mistakes/), [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026)
- Workable (EU-based vendor) still lists "Personal Details" as a typical section title and says to "Use a date format appropriate to the country you are applying in". — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes)

### Inferences (derived checkable rules)
| ID | Check | Pattern / threshold | Severity |
|---|---|---|---|
| CON-01 | Name is first non-empty line of extracted body text, 2–4 tokens, not "Resume"/"Curriculum Vitae" | required | CRITICAL |
| CON-02 | Email present | `[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}` exactly 1 (≥1) in first ~10 lines | CRITICAL |
| CON-03 | Email professionalism | local part contains name tokens; flag digits ≥4 in a row, words (`cool|hot|sexy|king|queen|rockstar|ninja|lover|cute|420|69`), legacy domains (`hotmail|yahoo|rediffmail|aol`) as LOW; college domain (`.edu|.ac.in`) warn "may expire"; current-employer domain warn | LOW–MEDIUM |
| CON-04 | Phone present with country code | India: `(\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}`; require `+91` for global profile; generic E.164 `\+\d{1,3}[\s-]?\d[\d\s-]{7,13}`; exactly one number | CRITICAL (missing) / LOW (no country code) |
| CON-05 | Location = City, State/Country; flag full street address (`\b\d{1,4}[,/ -]`, `flat|house no|h\.no|street|road|nagar|sector|apt|pin ?code|\b\d{6}\b`) | city-level only | LOW |
| CON-06 | LinkedIn URL | `linkedin\.com/in/[A-Za-z0-9-]{3,100}`; flag auto-generated suffix `-[0-9a-f]{8,}$` (not customised) | MEDIUM (missing) / LOW |
| CON-07 | GitHub / portfolio for software/data roles | `github\.com/[A-Za-z0-9-]+` | MEDIUM for tech profile (my inference; sources only list LinkedIn as required) |
| CON-08 | Sensitive personal data | regex for `date of birth|d\.?o\.?b|age\s*:|marital status|father'?s name|mother'?s name|gender|sex\s*:|religion|caste|nationality|passport no|aadhaar|pan\s*(no|number)` | region profile: US/UK/EU/global → MEDIUM each; India-traditional/PSU profile → info only |
| CON-09 | Photo present (image near top of page 1) | region: US/UK/global/India-private → HIGH (also a parse hazard, LAY-05); only acceptable when explicitly requested | HIGH |
| CON-10 | Declaration / signature / place-date block | `\bdeclaration\b`, `i hereby declare` → LOW warn for private/global; allowed for India-traditional profile | LOW |
| CON-11 | Contact in body, not header/footer/text box/table; labels are text not icons | see LAY-04 | CRITICAL |
| CON-12 | Hyperlinks: visible anchor text must be the URL itself (link annotation whose text ∉ URL pattern → warn) | 0 hidden-only links | LOW |

### Gaps
- UK/EU specifics (e.g. Germany/France photo conventions, UK "CV" 2-page norm, GDPR consent lines) were **not** sourced in this research; only US and India are evidenced. A report writer should not state UK/EU rules from these notes beyond "omit DOB/photo/marital status is the US-aligned global default".
- No source gives an explicit professional-email rule set; CON-03 word lists are my construction.
- Whether Indian ATS configurations (TCS/Infosys portals) expect DOB was asserted by one low-reliability snippet only — unverified. Those portals collect DOB in form fields, not from the resume (my inference).

---

## 6. Dates and job-entry structure

### Takeaway
Every role needs month + year for start and end, in one format used throughout: `MM/YYYY` or `Mon YYYY`/`Month YYYY`, with "Present" for current roles. Avoid year-only, apostrophe years, seasons, and dotted month abbreviations.

### Cited Findings
- 'Use "MM/YYYY or 'Month Year' formats consistently."' Correct: "Jun 2020 - Present", "06/2020 - Present". Incorrect: "Jun. 2020 - Present", "2020/06 - Present". — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/)
- "Use clear formats like MM/YYYY or Month YYYY"; apostrophe years (Jan '21) can confuse ATS; dates without months (2021 – 2023) flagged; months two digits (01/2021); same format throughout. — [JS-M](https://www.jobscan.co/blog/resume-mistakes/)
- Safe: `03/2023 – Present`, `March 2023 – Present`, `Mar 2023 – Present`. Avoid year-only, `'23`, seasons ("Summer 2023"), vague terms "Ongoing"/"Current". Put dates on the right-hand side, separate from the job title. — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026)
- Mixed formats and "Now" vs "Present" cause partial parsing → blank years-of-experience field or disordered timeline. — [AV-10](https://atsverification.com/blog/10-most-common-ats-parsing-failures/)
- Conflict: Workable says "make sure you include dates in full (day, month and year)" and use the country-appropriate format. — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes) (all other sources say month+year).
- Harvard: don't start each line with a date; avoid timeline gaps such as "a missing summer". — [HARV](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/)
- Entry fields: job titles, company names, locations, dates. — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/). Keep title/company/date on one line with pipes/tabs: "Senior Analyst, Caterpillar | March 2019 – July 2025". — [AV-10](https://atsverification.com/blog/10-most-common-ats-parsing-failures/)
- "Use typical names for job titles and avoid fancy embellishments". — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes)
- India education: "Graduated: June 2025 | CGPA: 8.2/10"; internships "June 2025 – August 2025". — [JR](https://jobrise.io/blog/ats-resume-format-guide)

### Inferences (derived checkable rules)
Accepted date-token regexes:
- `MMYYYY`: `\b(0[1-9]|1[0-2])/(19|20)\d{2}\b`
- `MonYYYY`: `\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s(19|20)\d{2}\b`
- `MonthYYYY`: `\b(January|February|March|April|May|June|July|August|September|October|November|December)\s(19|20)\d{2}\b`
- Range: `<date>\s?[-–]\s?(<date>|Present)`
- Rejected: `'\d{2}\b` (apostrophe year); `\b(Spring|Summer|Fall|Autumn|Winter)\s\d{4}`; `\b(19|20)\d{2}\s?[-–]\s?((19|20)\d{2}|Present)` with no month; `\b(19|20)\d{2}/(0[1-9]|1[0-2])\b`; `(Jan|Feb|…)\.\s`; single-digit month `\b[1-9]/(19|20)\d{2}`; end tokens `Now|Current|Ongoing|Till date|Till now|To date` (the last three are my additions — common in Indian resumes).

| ID | Check | Threshold | Severity |
|---|---|---|---|
| DATE-01 | Every experience entry has start and end with month+year | 100% | HIGH |
| DATE-02 | One date format class across the document | 1 class | MEDIUM |
| DATE-03 | Current role end token is exactly `Present` | exact | LOW |
| DATE-04 | No rejected patterns | 0 | MEDIUM |
| DATE-05 | Range separator consistent (hyphen or en dash; not "to" mixed) | 1 style | LOW |
| DATE-06 | Employment gap between consecutive roles | > 6 months → info (my threshold; Harvard only says avoid gaps) | LOW |
| DATE-07 | No future start dates; end ≥ start; no overlapping full-time roles unless flagged | logical | MEDIUM |
| DATE-08 | Date appears on the same line as, or within 1 line of, title/company in extracted text | required | HIGH |
| DATE-09 | Line does not begin with the date | warn | LOW |

### Gaps
- No source defines a gap-length threshold. No source addresses DD/MM/YYYY vs MM/DD/YYYY ambiguity beyond "write DOB with month name" (AV-IN).

---

## 7. Length: pages, words, bullets, summary, skills

### Takeaway
One page for freshers/<3 years, two pages max otherwise (three reads as padded); the one-vs-two-page debate is real and better framed as word count (~350–850 words; interview rates reported to fall off past ~600). Bullets: 3–5 per role (2–3 per project), 1–2 lines each; summary 2–5 sentences / 40–80 words.

### Cited Findings
- "Stick to one page, unless you have extensive experience or an advanced degree." — [MIT](https://capd.mit.edu/resources/resumes/)
- India: one page under 3 years' experience, two pages otherwise; "Three pages reads as padded." — [AV-IN](https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/). Freshers (0–2 yrs) one page "strongly recommended"; experienced two max; three+ is a failure. — [JR](https://jobrise.io/blog/ats-resume-format-guide)
- IIT Guwahati: students must follow the official IITG format; "single page resumes are preferred" (search snippet). — [IITG CCD FAQ](https://iitg.ac.in/ccd/faq_students.html). IIT Kanpur accepts "one/two page resumes" on its portal (search snippet). — [IITK SPO](https://spo.iitk.ac.in/students)
- Counter-evidence for two pages: ResumeGo 2018 simulated-hiring study — recruiters 2.3× as likely to prefer two-page resumes; time spent 4 min 5 s on two-page vs 2 min 24 s on one-page; one-page resumes in the study were 350–500 words, two-page 700–850 words (search snippets). — [CNBC](https://www.cnbc.com/2018/12/19/resumego-hiring-managers-prefer-candidates-with-two-page-resumes.html), [HuffPost](https://www.huffpost.com/entry/how-many-pages-should-your-resume-be_n_5c2617d0e4b08aaf7a8fa986)
- Counter-counter: TalentWorks analysis — interview rates rise with word count until "sharply dropping around the 600 mark" (search snippet, secondary). — [Fast Company](https://www.fastcompany.com/90271521/are-one-page-or-two-page-resumes-better). Dice database average résumé = 574 words (search snippet). — [Dice](https://www.dice.com/career-advice/two-page-one-page-resume-okay-tech-recruiters). Jobscan: entry-level candidates in the shortest-resume quartile got interviews at 17.9% vs 2.8% for longest; "a matter of word count, not page number" (search snippet). — [Jobscan](https://www.jobscan.co/blog/page-length-is-not-what-recruiters-say-they-prefer/)
- Bullets per role: 3–5 typical; 4–5 for recent high-impact roles, 1–3 for older ones (search snippet) — [Teal](https://www.tealhq.com/post/how-many-bullet-points-per-job-on-resume); 3–6 — [Zippia](https://www.zippia.com/answers/how-many-bullet-points-per-job-are-on-a-resume); fewer than two looks incomplete — [Kickresume](https://www.kickresume.com/en/blog/how-many-bullet-points-per-job-on-resume/); 1–2 lines per bullet — Zippia (all search snippets).
- Projects: 2–3 bullets per project; technologies on the title line. — [JR](https://jobrise.io/blog/ats-resume-format-guide)
- Summary: 2–3 lines (India fresher) — [JR](https://jobrise.io/blog/ats-resume-format-guide); two to five sentences — [Coursera](https://www.coursera.org/articles/resume-summary); 40–80 words — [Jobscan summary](https://www.jobscan.co/blog/resume-summary/); max 4 lines plus bullets — [Stanford GSB](https://www.gsb.stanford.edu/alumni/career-resources/job-search/resumes-cover-letters) (last three are search snippets).
- Skills count: only data point is descriptive — typical resume lists 5 skills and 3 prior roles (search snippet). — [Kickresume statistics](https://www.kickresume.com/it/premi/resume-statistics-structure/)
- Resumes need not use complete sentences; start with a strong action verb. — [MIT](https://capd.mit.edu/resources/resumes/)

### Inferences (derived checkable rules)
| ID | Check | Threshold | Severity |
|---|---|---|---|
| LEN-01 | Page count by experience (computed from dates) | <3 yrs: 1 page (2 = warn); 3–10+ yrs: 1–2 pages; ≥3 pages = fail (non-academic) | MEDIUM |
| LEN-02 | Total word count | 1-page: 350–600 target; 2-page: 600–850; <300 = thin (warn); >1000 = fail | MEDIUM (bands blend ResumeGo ranges + TalentWorks 600 drop-off) |
| LEN-03 | Last page fill | last page ≥ ~1/3 full (my threshold, no source) | LOW |
| LEN-04 | Bullets per role | 3–5 ideal; 2–6 acceptable; <2 or >6 warn; most recent role ≥ older roles | LOW |
| LEN-05 | Bullets per project | 2–3 | LOW |
| LEN-06 | Bullet length | 1–2 rendered lines; proxy 8–30 words / ≤ ~200 chars (proxy numbers are mine; sources give only "1–2 lines") | LOW |
| LEN-07 | Summary length | 2–5 sentences, 40–80 words, ≤ 4 lines | LOW |
| LEN-08 | Experience described in bullets, not paragraphs (paragraph > 3 lines under a role → warn) | — | LOW |
| LEN-09 | Skills count | info only; suggest 8–20 for tech (my heuristic; no sourced number) | INFO |

### Gaps
- No sourced character/word count per bullet; no sourced prescriptive skill count; no rigorous (non-vendor, real-outcome) study on length. ResumeGo is a simulated study by a resume-writing firm; TalentWorks figure is secondhand.
- IIT/IIM placement-cell rule PDFs were not fetched (only snippets); each institute mandates its own template, which overrides generic rules for campus placements.

---

## 8. Other mechanical checks: language, acronyms, hyperlinks, hidden text / keyword stuffing

### Takeaway
Mechanical language rules (no first-person pronouns, action-verb bullets, tense by role currency, spell out acronyms once, zero spelling errors) are well supported by university sources. White/hidden-text stuffing is detectable trivially because parsers strip formatting; a local checker can and should flag it.

### Cited Findings
- No personal pronouns ("I", "We"); no abbreviations; no narrative style; no slang; active not passive; specific; fact-based "(quantify and qualify)"; top mistakes include spelling/grammar errors and passive language. — [HARV](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/)
- Avoid first person (I, me, my); start descriptions with a strong action verb; quantify; describe accomplishments not duties; proofread and have others proofread. — [MIT](https://capd.mit.edu/resources/resumes/)
- Tense: present tense for current responsibilities, past tense for past roles (search snippets). — [UVU Writing Center](https://www.uvu.edu/writingcenter/handouts/resumes.html), [Grammarly](https://www.grammarly.com/blog/resume-writing-tips/)
- Acronyms: "Include both long-form and acronym versions of keywords", e.g. "Search Engine Optimization (SEO)". — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/). "many searches are still literal, and acronyms are an easy miss"; spell out once then use short form. — [AV-10](https://atsverification.com/blog/10-most-common-ats-parsing-failures/)
- "Only use common and well known abbreviations such as CTO, MBA etc…"; "Use a spellchecker." — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes)
- Avoid "Responsible for…"; start with Built, Developed, Implemented, Automated; copy exact JD wording for skills ("Microsoft Excel" not "MS Office"); only list skills you can discuss. — [JR](https://jobrise.io/blog/ats-resume-format-guide)
- Bullet content formula: action + scope + tools + impact. — [JSH](https://jobshinobi.com/blog/ats-resume-formatting-rules-2026)
- India: include CGPA/percentage only if > 7.0 CGPA or 65% — [JR](https://jobrise.io/blog/ats-resume-format-guide); conflicting: freshers should include degree CGPA plus 10th/12th percentages with board name because campus drives publish cut-offs — [AV-IN](https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/). Use INR lakhs/crores for India-only companies, USD for MNCs. Keep Naukri/LinkedIn/resume numbers identical. — [AV-IN](https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/)
- Hyperlinks: show full URL text rather than "Click Here". — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026)
- Hidden text: applicants paste JD keywords in tiny white text; ManpowerGroup's Tomas Chamorro-Premuzic told the Washington Post it works ("Does it work? Yeah.") and "might contribute 10% or 15% of the variability"; HR commentators say companies are savvy and it can get candidates blacklisted. — [Fortune](https://fortune.com/2024/12/05/job-applicants-white-font-hack-hr-applications/)
- Detection mechanism: ATS strips formatting and shows the underlying text, so white text becomes visible to the recruiter (search snippet). — [Built In](https://builtin.com/articles/hidden-ai-prompts-in-resume); recruiters reject on sight (search snippet) — [PennWest career blog](https://career.pennwest.edu/blog/2022/11/02/i-had-to-reject-the-application-this-recruiter-shared-why-white-wording-isnt-the-resume-hack-people-think-it-is/)
- Unverified blog figures: ManpowerGroup detects hidden text in ~10% of scanned resumes; Greenhouse found ~1% contain white-text messages; 41% of job seekers hide text; "75% rejected by ATS" traced to a 2012 sales pitch (search snippet; could not confirm against primary reporting). — [The Interview Guys](https://blog.theinterviewguys.com/job-seekers-are-hiding-secret-text-in-their-resumes/)
- Greenhouse also lists "Fake resumes" ("contains fake or poorly disguised data") as a parse-failure class. — [GH](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse)
- Context stat: "99.7% of recruiters use an ATS to filter candidates" (Jobscan survey of 384 recruiters — vendor survey). — [JS-M](https://www.jobscan.co/blog/resume-mistakes/)

### Inferences (derived checkable rules)
| ID | Check | Pattern / threshold | Severity |
|---|---|---|---|
| LANG-01 | First-person pronouns | `\b(I|me|my|mine|myself|we|our|us)\b` (case-sensitive `I`) = 0 | MEDIUM |
| LANG-02 | Spelling errors (dictionary + tech-term allowlist) | 0; each error LOW, ≥3 MEDIUM | MEDIUM |
| LANG-03 | Bullet starts with action verb (first token ∈ verb list; not `Responsible for|Worked on|Helped|Duties included|Tasked with`) | ≥ 90% of bullets | MEDIUM |
| LANG-04 | Tense: bullets under a role ending `Present` start with present-tense or past-tense verb consistently; ended roles → past tense (`-ed`/irregular list) | 100% in ended roles | LOW |
| LANG-05 | Acronym expansion: for each acronym in a curated map (SEO, API, CI/CD, ETL, NLP, AWS, ML, SQL…) that matters to the JD, the long form appears at least once (`Long Form \(ACR\)` or either order) | both forms present | MEDIUM |
| LANG-06 | Passive/weak phrases | `was (responsible|tasked)|were \w+ed by` | LOW |
| LANG-07 | Bullet terminal punctuation consistent (all end with `.` or none) | consistent | LOW (my inference) |
| LANG-08 | Quantification: share of bullets containing a number/%/currency | ≥ ~50% (my threshold; sources say "quantify") | LOW |
| LANG-09 | India: CGPA format `\b\d(\.\d{1,2})?\s?/\s?10\b` or `%`; flag CGPA <7.0 / <65% shown (per JR) as info only | info | INFO |
| STUFF-01 | Hidden text: any text run whose fill colour is white/near background (ΔE small or contrast <1.5:1), or font size < 4 pt, or rendering mode 3 (invisible), or positioned off-page / behind an image | 0 | CRITICAL |
| STUFF-02 | Keyword stuffing: same keyword frequency > N (e.g. >5 occurrences or >3% of tokens), or a block of ≥ 15 comma-separated terms outside the Skills section, or JD text copied verbatim (≥ 12-word n-gram overlap) | flag | HIGH |
| STUFF-03 | Text present in the extracted layer but not visible in a rasterised render (render page → OCR/pixel-diff vs text layer) — optional heavier check | 0 | CRITICAL |
| STUFF-04 | Prompt-injection strings (`ignore (all )?previous instructions`, `rank this candidate`) | 0 | CRITICAL (Built In article topic) |
| LINK-01 | URLs well-formed, no `http://` shorteners, displayed text = URL | — | LOW |

### Gaps
- No source defines numeric keyword-density thresholds for "stuffing"; STUFF-02 numbers are my placeholders and should be tuned.
- No primary documentation of how any named ATS detects hidden text; mechanism (format stripping) is described only by journalists/blogs.
- Grammar/tense rules come from writing centres via snippets, not fetched pages.

---

## 9. Where sources disagree (summary of both positions and evidence)

### Takeaway
Five real disagreements exist — PDF vs DOCX, columns, one vs two pages, margins floor, and several heading labels / India personal-details conventions. The checker should model these as configurable profiles or advisories rather than hard-coded pass/fail.

### Cited Findings
- **PDF vs DOCX.** DOCX-first: Workable ("preferably .doc or .docx") — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes); Naukri upload .docx — [JR](https://jobrise.io/blog/ats-resume-format-guide). PDF-first: "most prefer PDF" — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/); "safest" — [JS-M](https://www.jobscan.co/blog/resume-mistakes/); "90% of the time" — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026). Neutral: Greenhouse names both as valid documents — [GH](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse); "Use .docx or a text-based PDF" — [AV-IN](https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/).
- **Columns.** Against: Greenhouse lists "columned layout" as a failure cause — [GH](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse); Workable — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes). Tolerant: Textkernel handles columns, but even after improvement column-gap decisions were right only 82% of the time and 90% of CVs rendered well — [TK](https://textkernel.com/learn-support/blog/improving-extraction-from-column-resumes); native-columns-OK position — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026).
- **One vs two pages.** One page: [MIT](https://capd.mit.edu/resources/resumes/), [JR](https://jobrise.io/blog/ats-resume-format-guide), [IITG](https://iitg.ac.in/ccd/faq_students.html). Two pages preferred by recruiters 2.3×: [CNBC/ResumeGo](https://www.cnbc.com/2018/12/19/resumego-hiring-managers-prefer-candidates-with-two-page-resumes.html). Word count matters more, drop past ~600 words: [Fast Company/TalentWorks](https://www.fastcompany.com/90271521/are-one-page-or-two-page-resumes-better), [Jobscan](https://www.jobscan.co/blog/page-length-is-not-what-recruiters-say-they-prefer/).
- **Margins floor.** 1 in. default / 0.75 min — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/); 0.5 in. min — [MIT](https://capd.mit.edu/resources/resumes/), [JR](https://jobrise.io/blog/ats-resume-format-guide).
- **Heading font size.** 14–16 pt — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/); ≥12 pt with 10 pt body — [ENH](https://enhancv.com/blog/resume-headings/); 14–18 — [RA](https://www.resumeadapter.com/blog/ats-resume-formatting-rules-2026). Name 18–22 — [JS-F](https://www.jobscan.co/blog/best-fonts-resume-ats-recruiter/) vs 14–16 — [JR](https://jobrise.io/blog/ats-resume-format-guide).
- **Date granularity.** Month+year (most) vs day+month+year — [WK](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes).
- **Abbreviations.** "Don't abbreviate" — [HARV](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/) vs. include both long form and acronym — [SCU](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/).
- **India personal details / CGPA.** Omit DOB/photo/father's name — [JR](https://jobrise.io/blog/ats-resume-format-guide); traditional block still acceptable for campus/forms — [AV-IN](https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/). Show CGPA only if >7.0/65% — JR; always show for freshers incl. 10th/12th — AV-IN.
- **IIT campus formats.** IIT Madras internship guidelines prescribe exact wording for positions of responsibility; institute templates are mandatory and override generic advice (search snippet). — [IITM internship resume guidelines 2025-26](https://internship.iitm.ac.in/downloads/Internship_Resume_Guidelines_2025-26.pdf)

### Inferences
- Recommended resolution for the build spec: (1) region/profile switch `india_campus | india_private | global` controlling CON-08/09/10, SEC-05 and LEN-01; (2) "strict" vs "lenient" parser profile controlling LAY-01 (columns) severity; (3) file-format rule advisory only; (4) length scored on word count bands with page count as secondary.
- Most defensible "hard" rules (backed by a primary ATS vendor): text layer present, ≤2.5 MB, no image-only file, contact info not in header/footer/text box, no tables/columns/graphics/photos/word art, no letter-spaced text, clear consistent sections, unabbreviated job titles (all from Greenhouse) plus one font, standard section names, chronological format, name in filename, spellcheck (Workable).
- The often-quoted "75% of resumes are rejected by ATS" has no verifiable primary source (one guide attributes it to HBR with a dead link; another traces it to a 2012 sales pitch) — the tool's copy should not repeat it.

### Gaps
- No independent, reproducible cross-ATS benchmark (Workday/Taleo/iCIMS/SuccessFactors/Naukri RMS) was found; all per-ATS behavioural claims are from blogs. A local checker can only approximate "generic parser" behaviour (text-layer extraction order), not a specific ATS.
- Parser vendors RChilli and Affinda: no candidate-facing formatting guidance retrieved in this research. LinkedIn/Indeed/Glassdoor/TopResume/Teal/Resume Worded pages were not fetched directly (Teal only via snippet).
- Research used ~30 tool calls; pages returning 403 (c-sharpcorner Python checker article) could not be read.
