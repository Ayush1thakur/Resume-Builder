# Deterministic rules decode how ATS shortlist

No real applicant tracking system produces the single 0–100 "ATS score" that resume checkers sell, so the local tool has to define its own score openly and model the three mechanisms that verifiably decide whether a resume is seen: knockout questions, parse quality, and literal keyword retrieval or bucketed matching against required and preferred qualifications. Vendor documentation shows three scoring families: deterministic questionnaire scoring (Oracle Taleo, SAP SuccessFactors), coarse AI buckets (Workday HiredScore A–D, Greenhouse's five labels, SmartRecruiters' Winston Match, iCIMS Job Fit tiers), and boolean or frequency-based recruiter search (Taleo, Greenhouse, Lever, Bullhorn, Naukri Resdex). Commercial checkers all compute two things, a JD-independent quality score from checklist audits and a JD-dependent match score dominated by hard skills, yet none publishes numeric weights, and the same resume scores 30 to 70 points apart across tools. The only fully published formula is the open-source Resume-Matcher's 40/20/15/15/10 split. That leaves room for a transparent local engine: every check that vendors and checkers name is computable with rules, regexes and word lists, except a handful of judgment checks such as "credibility". The strongest rules come from primary vendor documents (Greenhouse's parse-failure list, Textkernel's resume-quality codes, Taleo's search manual); thresholds such as bullet length or keyword-density limits have no published source and are labelled below as design defaults that the user can tune. The recommended build is a Python core with a CLI and a localhost-only UI, two scores that are never blended (Resume Score and JD Match Score), a separate knockout panel, and byte-identical output for identical inputs.

## Real ATS grade in buckets, search literally and reject on questions

### Three scoring families exist, and none is a resume percentage

**Oracle Taleo is the best-documented deterministic model, and it scores answers to questions, not resume text.** Each prescreening answer or competency is tagged Required ("the candidate must have the competency or the right answer") or Asset (it "would distinguish a candidate"), and an optional Weight assigns points used for ranking; Oracle's rule is "only weight assets not requirements". Oracle's worked examples give a multi-select question with weights totalling 6 (items worth 1, 3 and 2 score 17%, 50% and 33%) and a single-answer question with weights 3/2/1 (100%, 67%, 33%). A submission becomes an **ACE candidate** when it meets all Required criteria and a configured condition such as a Result of at least n% or n of n assets, and recruiters filter and sort on "Meet required criteria", "Assets Met X/Y" and "Results between (%)" ([Oracle Taleo prescreening](https://docs.oracle.com/en/cloud/saas/taleo-enterprise/21b/otfru/prescreening-candidates.html)). SAP SuccessFactors works the same way: the indexed preview of its knowledge-base article gives the rating as points on score-enabled questions divided by total score-enabled points, times 100, and a candidate below a configured "Required Score" "will be automatically disqualified" ([SAP KBA 2204476](https://userapps.support.sap.com/sap/support/knowledge/en/2204476); the full article sits behind an SAP login, so this rests on the preview only).

**The AI graders compare the resume with the job and output coarse buckets.** Workday's HiredScore assigns A to D: A meets all basic qualifications and most preferred ones and exceeds an unpublished average-match threshold; B meets all basic qualifications; C meets most; D does not meet most. Workday's own documentation says C and D candidates "might still be a great fit" ([Workday candidate grades](https://doc.workday.com/hiredscore/en-us/workday-hiredscore/recruiter-productivity-/reference--candidate-grades.html), [Workday HiredScore grades](https://doc.workday.com/hiredscore/en-us/workday-hiredscore/recruiter-productivity-/concept--hiredscore-grades.html)). Greenhouse, long described as search-only, now ships opt-in **Talent Matching** with five labels (Strong, Good, Partial, Limited match, and Needs manual review). It scores against a recruiter calibration of weighted criteria, with **4–6 key skills recommended** plus optional years of experience, industry and job titles, and it "does not automatically advance or reject candidates" ([Greenhouse Talent Matching](https://support.greenhouse.io/hc/en-us/articles/41396009937307-Talent-Matching)). SmartRecruiters' Winston Match shows an overall rating with sub-ratings for Skills, Work Experience and Education ([SAP Learning](https://learning.sap.com/courses/smartrecruiters-for-sap-successfactors-academy/introducing-winston-match)); iCIMS produces a per-job Job Fit score and tier with no published formula ([iCIMS release notes](https://community.icims.com/articles/Knowledge/Release-Notes-Winter-Release-2021-iCIMS-Talent-Cloud-AI)); Ashby checks each recruiter-defined criterion against the resume with citations and lets humans filter on the result ([Ashby](https://www.ashbyhq.com/blog/product/ai-assisted-application-review)).

**Keyword frequency matters in exactly one documented place.** Bullhorn's search score depends on how often the search terms appear in the resume and how often they appear across the database, a TF-IDF-style relevance ([Bullhorn KB](https://kb.bullhorn.com/ats/Content/BHATS/Topics/determinCandidatesScore.htm)). The only published matching weights anywhere are Textkernel's category weights: EDUCATION, JOB_TITLES, SKILLS, INDUSTRIES, LANGUAGES, CERTIFICATIONS, EXECUTIVE_TYPE and MANAGEMENT_LEVEL, set by the integrator, recommended to sum to 1, with only the listed categories counted ([Textkernel match API](https://developer.textkernel.com/tx-platform/v9/search-match/querying-api/match-by-document/)). No default values are published. Nothing official was found on scoring in Lever, Jobvite or BambooHR, and no India-specific ATS (Darwinbox, Zoho Recruit, Naukri RMS) was researched in depth.

The pattern across these systems is consistent: split the job into required and preferred qualifications, check each against evidence, then bucket. **Separating "required" from "preferred" in the job description is therefore the most important parsing step the tool performs**, and a 0–100 number is a convenience that should be shown alongside a bucket.

### Knockout answers reject people; formatting does not

The automatic rejection that vendors document runs on application-question answers. Taleo's disqualification questions "decide if candidates move forward in the selection process or are automatically disqualified" ([Oracle Taleo prescreening](https://docs.oracle.com/en/cloud/saas/taleo-enterprise/21b/otfru/prescreening-candidates.html)); Greenhouse says auto-rejection follows "very specific rules that are set and controlled directly by recruiters" ([Greenhouse blog](https://my.greenhouse.com/blogs/what-really-happens-after-you-apply-for-a-job)). In a 2025 interview study of 25 US recruiters, **92% said their ATS does not auto-reject for formatting, content or design**, 84% rely on knockout questions for work authorisation, certifications or location, and only two reported content-threshold rejection. The same recruiters reported 400–600 applicants per entry-level opening and 2,000 or more for tech roles, reviewed largely in arrival order, with postings paused at roughly 500–1,000 applicants ([Enhancv recruiter study](https://enhancv.com/blog/does-ats-reject-resumes/)). The sample is small and published by a resume-tool vendor.

The famous "75% of resumes are rejected by ATS" has no traceable study; secondary reporting attributes it to a 2012 sales pitch by a defunct vendor ([The Interview Guys](https://blog.theinterviewguys.com/?p=1967)). Filtering is nonetheless real. The 2021 Harvard Business School and Accenture "Hidden Workers" survey found **88% of employers agreed that qualified high-skill candidates are vetted out for not matching the exact job-description criteria** ([HBS Working Knowledge](https://www.library.hbs.edu/working-knowledge/how-to-tap-the-talent-automated-hr-platforms-miss)), and co-author Joseph Fuller said half of US companies filter out applicants unemployed for more than six months ([Harvard Gazette](https://news.harvard.edu/gazette/story/2021/09/new-study-says-hidden-workers-are-being-excluded/)). "Rejected by the ATS" in practice means one of three things: a failed knockout, a rank or arrival position below where the recruiter stopped reading, or never being returned by a search. No source measures how often each happens, so the tool must never print a probability of rejection.

### Parsers turn the file into text, then sections, then dated facts

Textkernel (formerly Sovren, owned by Bullhorn) publishes the richest schema. Its parser converts the file to plain text, segments it into typed sections, and records for each the exact `HeaderTextFound`, or `CALCULATED` when the location was inferred without a header. There are 26 section types, including WORK_HISTORY, EDUCATION, SKILLS, SUMMARY, OBJECTIVE, CERTIFICATIONS, LANGUAGES and CONTACT_INFO. Dates carry FoundYear, FoundMonth and FoundDay flags and **default a missing day or month to 01**. Total `MonthsOfWorkExperience` does not double-count overlapping ranges. Each skill gets `MonthsExperience` and a `LastUsed` date "derived from position dates", plus a `FoundIn` pointer to the section and position where it appeared ([Textkernel parser API](https://developer.textkernel.com/tx-platform/v10/resume-parser/api/)). RChilli's schema mirrors this with per-skill `ExperienceInMonth` and `LastUsed`, and adds fields for current and expected salary and preferred location ([RChilli fields](https://docs.rchilli.com/kc/c_RChilli_resume_parser_fields)).

Two practical rules follow directly. A skill that appears only in a Skills block has no dates, so its months and recency are unknown; Textkernel's quality code 112 says as much and recommends putting skills in the context of work history. And a role written "2021 – 2023" parses as January 2021 to January 2023, so year-only dates can lose up to eleven months of experience per boundary.

Textkernel also publishes **resume-quality codes that amount to a vendor-written lint list**: no email (211), no phone (212), jobs without start or end dates (224, 225), no job within the past year (226), a section larger than work history and education combined (303), contact information not at the top (311), multiple sections of one type (323), sections with no header (325), document truncated for length (408), no WORK HISTORY or EDUCATION section (413, 414), date ranges written vertically across lines (418), and columnar layout (433), with the comment that "it is a HUGE MISTAKE for candidates to represent data in columns". Personal data such as passport number, marital status and date of birth also draws codes (121–124) ([Textkernel resume quality](https://developer.textkernel.com/tx-platform/v10/resume-parser/overview/parser-output/)). Some codes are US-centric; code 233 penalises dates in the education section, which Indian recruiters expect, so it should not be imported.

### What breaks parsing is documented; the consequence is manual correction

Greenhouse's official list of causes of failed or partial parses is the best primary source: a file over **2.5 MB**; a resume "with spaces between the letters"; graphics, photos or word art; an image upload instead of a document; "complex resumes with tables, headers, and footers"; name and contact details in a header, footer or text box; columned layouts; unclear sections with differing formats; company names without identifying words such as Inc. or LTD; and abbreviated titles ("Sr. Account Exec" instead of "Senior Account Executive"). The outcome is that a recruiter must correct fields by hand ([Greenhouse unsuccessful parse](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse)). Workable, also an ATS vendor, adds that headers and footers "often get interspersed with the main body of text", and advises one standard font, typical section titles, chronological format and no character-spacing tricks ([Workable](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes)).

Columns are a risk, not a certainty. Textkernel estimates 10–15% of CVs use columns and reports that its column-detection model raised well-rendered column CVs from **62% to 90%** in a review of about 700 documents ([Textkernel column blog](https://textkernel.com/learn-support/blog/improving-extraction-from-column-resumes)). One in ten still scrambling is reason enough to warn. PDF versus DOCX is unresolved: Greenhouse and Taleo accept both, Workable prefers Word, career-centre guidance leans PDF ([Santa Clara University](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/)), and Textkernel still attaches a quality code to PDFs without explaining why. The tool should accept a text-based PDF or DOCX and hard-fail only image-only or unextractable files. No vendor source was found on fonts, ligatures, bullet glyphs or which platforms run OCR; those are properties of text extraction that the tool can test directly rather than assert.

### Recruiter search is boolean and literal

Taleo's keyword search supports AND, OR, NOT and parentheses, with **AND as the default**; exact phrases in straight double quotes; and a trailing `*` wildcard needing at least three characters. Synonym-like behaviour is opt-in: "Related Terms" retrieves words with the same first six letters, and "Conceptual Search" must be activated by an administrator. Taleo indexes only the three most recent attachments and generally does not index punctuation (`: ; . , " ' - _ & *`) outside email and phone fields ([Taleo advanced search](https://docs.oracle.com/en/cloud/saas/taleo-enterprise/21d/otrcg/c-advancedsearchkeywords.html)). Greenhouse's full-text search has the same operators, keeps quoted phrases "intact in the exact word order stated" and supports `Java*` wildcards ([Greenhouse boolean search](https://support.greenhouse.io/hc/en-us/articles/202360199-Search-candidates-using-Boolean-queries)); Lever searches the whole database with AND, OR and NOT ([Lever help](https://help.lever.co/hc/en-us/articles/20087317030685)).

For an Indian candidate, Naukri Resdex matters as much as any ATS. Its Any, All and Excluding keyword boxes map to OR, AND and NOT ([Naukri Resdex FAQ](https://www.naukri.com/faq/recruiter-resdex)), and "resume freshness" (when the candidate was last active) is a recruiter filter and sort key ([Naukri recruiter FAQ](https://recruiterfaq.naukri.com/2016/12/29/what-is-resume-freshness)). Profile activity on Naukri is a retrieval factor that no resume edit changes.

No vendor documents automatic synonym or acronym expansion in standard search. The consequences for the tool are concrete: write both the acronym and the long form, match multi-word job-description phrases as exact phrases, treat the exact job title as its own criterion, and reward presence rather than repetition. Because Taleo drops punctuation, tokens like "C++", "C#", ".NET" and "CI/CD" may not be retrievable as typed there; adding a spelled-out variant is a defensible mitigation, though unproven.

## Checkers agree on what to audit and disagree on every number

### Two score families and a shared checklist

Every commercial checker separates a resume-quality score from a job-match score. Jobscan's Match Report has sections for Searchability (contact information, section headings, job-title match), Hard skills, Soft skills, Recruiter tips (measurable results, negative keywords, word count) and Formatting ([Jobscan tutorial](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/)). Resume Worded groups "20+ checks" under Impact, Brevity and Style and scores each check out of 10 ([Resume Worded score guide](https://resumeworded.com/score-guide)). Enhancv names **27 checks in seven categories**, including file format and size, professional email, file name, essential sections, section order, ATS parse rate, quantifying impact, repetition, bullet length, hard and soft skills match, action verbs, tailored job title and employment gaps ([Enhancv checker](https://enhancv.com/resources/resume-checker/)). SkillSyncer's Resume Score adds a Completion Score (name, email, phone, location, headline, summary, experience, education, skills) to a Content Score (quantifiable measurements, bullet count and length, summary length, filler words, buzzwords, repeated and weak action verbs, first-person language, experience gap) ([SkillSyncer](https://skillsyncer.com/what-is-a-resume-score)). Rezi's audits cover bullets per experience, measurable outcomes, personal pronouns, length, font size, file naming, grouped skills, word count, date formatting, buzzwords, filler and passive voice ([Rezi score explained](https://www.rezi.ai/docs/the-rezi-score-explained)).

The union of those named checks is the tool's rubric, and almost all of it is deterministic. The exceptions (Enhancv's "resume credibility", "interview risk signals" and "peer benchmarking", Rezi's "context", and free-form grammar) are judgment calls that a rule engine should leave out rather than fake.

### Orderings and targets are public; weights are not

Jobscan publishes a priority order for its match rate: **hard skills, then education level (only when the JD names an advanced degree), then job title, then soft skills, then other keywords**, with hard skills weighted "much more heavily than soft skills and one-word keywords". Word count and measurable results are deliberately excluded from the match rate ([Jobscan tutorial](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/)). SkillSyncer likewise weights hard skills heaviest ([SkillSyncer](https://skillsyncer.com/what-is-a-resume-score)). The single concrete precedent is the open-source Resume-Matcher, whose score is **keyword match 40%, skills coverage 20%, job-title match 15%, section completeness 15% and date consistency 10%**, computed in plain code with no LLM call ([Resume-Matcher README](https://github.com/srbhr/Resume-Matcher/blob/main/README.md)).

| Tool | Published target or bands | Source |
|---|---|---|
| Jobscan | Match rate of at least 75% | [Jobscan tutorial](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/) |
| Resume Worded | 90–100 exceptional, 85–89 strong, 80–84 solid, below 80 room to grow | [Score guide](https://resumeworded.com/score-guide) |
| SkillSyncer match | 80–100 largely covered, 60–79 vocabulary gap, 40–59 substantial item missing, below 40 wrong role or parse problem | [SkillSyncer](https://skillsyncer.com/what-is-a-resume-score) |
| Rezi | 90+ ready, 50–89 solid foundation, below 50 update first | [Rezi score explained](https://www.rezi.ai/docs/the-rezi-score-explained) |
| Enhancv | Above 80 "mostly good" | [Enhancv checker](https://enhancv.com/resources/resume-checker/) |

Concrete content thresholds are rare. Rezi publishes 3–6 bullets per experience, one page (two at most), 8.5–11 pt fonts, 400–1,600 words and dates with month and year ([Rezi score explained](https://www.rezi.ai/docs/the-rezi-score-explained)); Jobscan says one page for up to ten years of experience ([Jobscan tutorial](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/)). No tool publishes its cut-offs for bullet length, repetition or the number of quantified bullets.

### Keyword matching moved from exact strings to word variations

Until October 2023 Jobscan required an exact match, so "manager" did not satisfy "management"; it now counts word variations and displays them as if exact ([Jobscan product update](https://www.jobscan.co/blog/product-update-october-2023)). Synonyms and acronyms remain unmatched, which is why guides tell candidates to include both "product manager" and "PM" ([UC Berkeley iSchool](https://www.ischool.berkeley.edu/careers/students/jobscan)). SkillSyncer sorts missing terms by value, shows how often the employer mentions each, and lets the user exclude a keyword and recompute ([SkillSyncer](https://skillsyncer.com/what-is-a-resume-score)).

A December 2026 test of small scanners catalogues the failure modes a new engine must avoid: **23 of 138 "missing keywords" came from benefits, pay and location boilerplate**; job-description headings such as "Who we are" were read as job titles on 12 of 21 postings; and a resume stuffed with 41 terms rose from 49 to 82 even though the tool itself flagged them as "skills list only" ([Remote Job Assistant](https://www.remotejobassistant.com/blog/ats-scanner-free)). The publisher sells job-application tools, so treat the counts as illustrative.

### The same resume scores 52 to 86, so stability beats calibration

One resume and one job description produced 52 (Resume Worded), 64 (Teal), 78 (Toptal), 80 (Enhancv), 83 (Jobscan), 84 (Kickresume) and 86 (Rezi) in Toptal's test, which concluded that the scores "aren't comparable on their own" ([Toptal](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)). Enhancv's test saw JD match range from 21% to 76% ([Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)). Every such comparison was run by a party with a commercial interest on one to seven resumes; no independent study exists. Enhancv itself states there is "no such thing as an ATS score" ([Enhancv checker](https://enhancv.com/resources/resume-checker/)). Reviewers also caught AI rewriting features inventing achievements and skills ([Toptal](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)), a strong argument for a rule engine that never adds a skill the resume does not evidence.

Since absolute numbers do not transfer between tools, the properties worth building are reproducibility, a traceable reason for every point lost, and specific gap lists.

### Reports converge on one layout

The common shape is a headline score with a band label, category sub-scores, a pass/fail checklist with the measured value beside the threshold and a fix, and, for matching, a table of job-description skills marked present or missing with frequency, sorted by importance. Jobscan highlights each keyword in context ([Jobscan tutorial](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/)); Enhancv lists the specific bullets lacking numbers ([Toptal](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)); Rezi writes findings as counted sentences ("Your resume has 2 experiences without measured responsibilities"); Resume-Matcher shows the JD beside the resume with shared keywords highlighted ([Resume-Matcher README](https://github.com/srbhr/Resume-Matcher/blob/main/README.md)). Only some tools show an extracted-text panel revealing what the parser read ([ATS Verification](https://atsverification.com/blog/ats-checker-test-2026/)); the local tool should make that panel its first screen.

## The resume-only rule set: parse first, then structure, then words

The rules below are the tool's definition. The "Basis" column separates rules backed by a primary ATS or parser vendor from rules backed by career-centre convention and from design defaults with no published source. Severities are a design proposal: CRITICAL means content is lost or unreadable, HIGH means fields are likely mis-mapped, MEDIUM means a convention is broken, LOW is polish.

### File and text layer

| ID | Deterministic check | Threshold | Severity | Basis |
|---|---|---|---|---|
| FILE-01 | Extension and MIME type | `.pdf`, `.docx` pass; `.doc`, `.rtf`, `.txt` warn; images, `.pages` fail | CRITICAL | [Greenhouse](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse), [Workable](https://resources.workable.com/stories-and-insights/how-ATS-reads-resumes) |
| FILE-02 | Text layer present | No characters on a page plus an image covering most of it means scanned; fail | CRITICAL | Greenhouse (image uploads fail); threshold is a default |
| FILE-03 | File size | Over 2.5 MB fail | HIGH | Greenhouse 2.5 MB limit |
| FILE-04 | File name | Contains candidate name; flag `final`, `v2`, `copy`, `(1)`, spaces | LOW | Workable ("put your name in the filename"), Enhancv and Rezi checks |
| FILE-05 | Not encrypted or password-protected | Must extract | CRITICAL | Design default |
| FILE-06 | Garbled text: `(cid:NN)`, U+FFFD, private-use codepoints, `?` inside words | Zero occurrences; over 1–2% of characters is a failure | HIGH | [Jobscan](https://www.jobscan.co/blog/resume-mistakes/) ("Profile" becoming "Pro?le") |
| FILE-07 | Ligature codepoints U+FB00–FB06 in extracted text | Zero; normalise with NFKC for matching but flag | HIGH | [ATS Verification](https://atsverification.com/blog/10-most-common-ats-parsing-failures/) |

PDF versus DOCX is reported as an advisory, never scored, because primary vendors conflict.

### Layout and typography

| ID | Deterministic check | Threshold | Severity | Basis |
|---|---|---|---|---|
| LAY-01 | Column count (vertical empty gutter in the middle half of the page spanning 40%+ of text height; DOCX `w:cols`) | One column pass; two or more warn | HIGH | Greenhouse, [Textkernel 433](https://developer.textkernel.com/tx-platform/v10/resume-parser/overview/parser-output/) |
| LAY-02 | Tables (DOCX `w:tbl`; PDF ruled grids) | None; nested tables fail | HIGH | Greenhouse, Workable |
| LAY-03 | Text boxes and floating frames (`w:txbxContent`) | None | HIGH | Greenhouse |
| LAY-04 | Contact details found only in header or footer zone | Email, phone or name there is CRITICAL; page numbers LOW | CRITICAL | Greenhouse, Workable |
| LAY-05 | Embedded images; photo-sized image near top | None | HIGH | Greenhouse |
| LAY-06 | Filled shapes suggesting skill bars or charts | None | MEDIUM | [Jobscan](https://www.jobscan.co/blog/resume-mistakes/) |
| LAY-07 | Icon glyphs, emoji, icon fonts | None; use text labels "Phone:", "Email:" | MEDIUM | Jobscan |
| LAY-08 | Letter-spaced text, regex `\b(?:[A-Za-z]\s){4,}[A-Za-z]\b` | None | HIGH | Greenhouse, Workable |
| LAY-09 | Reading-order divergence between two extractors | Token-sequence similarity below about 0.9 flags "order is parser-dependent" | HIGH | Textkernel column blog; threshold is a default |
| LAY-10 | Margins | At least 0.5 in | MEDIUM | [MIT CAPD](https://capd.mit.edu/resources/resumes/) |
| TYP-01 | Font family in a standard set (Arial, Calibri, Cambria, Garamond, Georgia, Helvetica, Tahoma, Times New Roman, Verdana) | Pass; others warn | LOW | [Jobscan fonts](https://www.jobscan.co/blog/best-fonts-resume-ats-recruiter/) (convention) |
| TYP-02 | Distinct font families | One ideal; warn at three | LOW | Workable ("one standard font") |
| TYP-03 | Body font size (modal) | 10–12 pt; below 10 fail | MEDIUM | MIT ("no size smaller than 10pt") |
| TYP-04 | Bullet glyph | `•`, `-`, `*`, `–` pass; ✔ ► ➢ ◆ ★ and symbol-font bullets warn | MEDIUM | [Santa Clara University](https://www.scu.edu/careercenter/toolkit/job-scan-common-ats-resume-formatting-mistakes/) |
| TYP-05 | Hidden text: white or near-white fill, size under 4–5 pt | None; exclude from matching and raise a hard warning | CRITICAL | [Fortune](https://fortune.com/2024/12/05/job-applicants-white-font-hack-hr-applications/) |

No source shows that bold, italics or capitals break parsing, and no line-spacing number could be sourced, so neither is scored.

### Sections, contact details and dates

Parsers segment by header text, and Textkernel requires a header on its own line directly above its content. The header dictionary below merges third-party lists; no ATS vendor publishes its own ([ATS Verification headings](https://atsverification.com/blog/ats-resume-section-headings/), [Enhancv headings](https://enhancv.com/blog/resume-headings/)). Tier A is the plainest label, Tier B passes with a note.

| Section | Tier A | Tier B |
|---|---|---|
| Summary | Summary, Professional Summary | Profile, Career Summary, Summary of Qualifications, Executive Summary, Objective, Career Objective |
| Experience | Experience, Work Experience, Professional Experience | Work History, Employment History, Relevant Experience, Internship Experience |
| Education | Education | Academic Background, Education & Qualifications, Education & Training |
| Skills | Skills, Technical Skills | Core Competencies, Areas of Expertise, Tech Stack, Tools & Technologies |
| Projects | Projects | Selected Projects, Key Projects, Relevant Projects, Academic Projects |
| Certifications | Certifications | Licenses & Certifications, Professional Certifications |
| Awards | Awards, Achievements | Awards & Honors, Awards & Recognitions |
| Others | Publications, Languages, Volunteer Experience | Research & Publications, Language Proficiency, Volunteer Work |

Creative headings ("My Journey", "The Toolkit", "What I'm Good At", "Superpowers") are flagged; sources disagree on "Core Competencies", "About Me" and "Objective", so those warn rather than fail. Detection should score typography and dictionary membership together and report each section as found by header, inferred, or missing, mirroring Textkernel's `HeaderTextFound` and `CALCULATED`.

| ID | Deterministic check | Threshold | Severity | Basis |
|---|---|---|---|---|
| SEC-01 | Contact block, Experience (or Projects and Internships for freshers), Education, Skills present | All | CRITICAL | Textkernel 413/414, Enhancv, SkillSyncer |
| SEC-02 | Every heading maps to the dictionary; one section per type | Unmapped warns | MEDIUM | Textkernel 323/325, Greenhouse |
| SEC-03 | Reverse-chronological order within Experience and Education | Strict | HIGH | Workable, [Harvard](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/) |
| SEC-04 | Section order by profile: experienced = Summary, Experience, Skills/Education; fresher = Education, Skills, Projects, Internships | Deviation warns | LOW | [ATS Verification India](https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/) |
| SEC-05 | Each role has title, company, location, date range; titles unabbreviated (`Sr`, `Jr`, `Mgr`, `Exec`) | Missing dates HIGH | HIGH/LOW | Greenhouse |
| SEC-06 | "References available on request"; document titled "Curriculum Vitae" | None | LOW | MIT, Harvard |
| CON-01 | Name on first body line | Required | CRITICAL | Textkernel 311 |
| CON-02 | Email, regex `[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}` | Exactly one, in the top block | CRITICAL | Textkernel 211, 132 |
| CON-03 | Phone; India mobile after stripping `^(?:\+?91|0)?[6-9]\d{9}$`; `+91` present for global applications | Missing CRITICAL; no country code LOW | CRITICAL/LOW | Textkernel 212; [jobrise](https://jobrise.io/blog/ats-resume-format-guide) |
| CON-04 | Location as city and state or country; flag street address | City level | LOW | Convention |
| CON-05 | LinkedIn URL `linkedin\.com/in/…` written as visible text; GitHub for software and data roles | LinkedIn missing MEDIUM | MEDIUM | Santa Clara University; GitHub is a design default |
| CON-06 | Sensitive data: date of birth, marital status, father's name, gender, religion, passport, Aadhaar, PAN | Global and India-private profiles MEDIUM; India campus or PSU profile info only | MEDIUM | Textkernel 121–124, MIT, jobrise |
| CON-07 | Photo; declaration and signature block | Warn outside the India-traditional profile | HIGH/LOW | Greenhouse; ATS Verification India |
| DATE-01 | Every role has start and end with month and year | 100% | HIGH | Textkernel 224/225; date default to 01 |
| DATE-02 | One format across the document (`Mon YYYY`, `Month YYYY` or `MM/YYYY`); current role ends "Present" | One class | MEDIUM | Santa Clara University, Jobscan |
| DATE-03 | Rejected patterns: year-only ranges, `'21`, seasons, `2020/06`, "Now", "Till date" | None | MEDIUM | Jobscan; "Till date" is a design addition |
| DATE-04 | Start and end on the same line as the title or company | Required | HIGH | Textkernel 418 |
| DATE-05 | Employment gap between merged intervals | Over 6 months flagged | LOW | Harvard Gazette (six-month filter) |
| DATE-06 | No role within the past year of the as-of date | Flag | LOW | Textkernel 226 |

Experience is computed as the union of Experience-section intervals so concurrent roles are not double-counted, with "Present" resolved to an explicit `--as-of` date so that results reproduce.

India needs a profile switch. Modern India guidance says to omit photograph, date of birth, father's name and marital status and to write the phone with +91 ([jobrise](https://jobrise.io/blog/ats-resume-format-guide)), while the traditional personal-details block survives for campus, government and PSU hiring, and freshers are expected to show CGPA and 10th and 12th percentages because campus drives publish cut-offs ([ATS Verification India](https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/)). Three profiles (`india_campus`, `india_private`, `global`) should control CON-06, CON-07, section order and length. UK and EU conventions were not sourced and should not be encoded.

### Length and bullet structure

Length advice conflicts, and the conflict resolves better on word count than page count. MIT says one page unless experience is extensive ([MIT CAPD](https://capd.mit.edu/resources/resumes/)); India guides say one page under three years and two otherwise, with three reading "as padded" ([ATS Verification India](https://atsverification.com/blog/resume-format-indian-tech-jobs-2026/)). A TalentWorks analysis, as relayed by Cultivated Culture, found **475–600 words doubled interviews**, and 77% of 125,484 scanned resumes fell outside that range; ResyMatch itself recommends 400–1,000 ([Cultivated Culture](https://cultivatedculture.com/resume-statistics/)). All of this is vendor-collected correlation.

| ID | Check | Pass | Warn | Fail | Basis |
|---|---|---|---|---|---|
| LEN-01 | Pages by computed experience | Under 3 years: 1; otherwise 1–2 | 2 pages under 3 years | 3 or more | MIT, India guides |
| LEN-02 | Total words | 400–1,000 (475–600 ideal for one page) | 1,000–1,600 | Under 300 or over 1,600 | Cultivated Culture, Rezi |
| LEN-03 | Bullets per role | 3–6 | 2 or 7–8 | 0–1, over 8, or paragraphs | Rezi |
| LEN-04 | Words per bullet | 12–28 | 8–11 or 29–35 | Under 8 or over 35 | Design default |
| LEN-05 | Summary | 2–4 sentences, 40–80 words | Outside | Absent with 3+ years | [Jobscan summary](https://www.jobscan.co/blog/resume-summary/), Enhancv |
| LEN-06 | Hard skills listed | 10–20, grouped by category | Outside | Over about 40 | Rezi (grouping); count is a default |

### Good words, weak words and buzzwords

University guidance is consistent: start each bullet with a specific action verb, avoid "Responsible for" and "Duties included", minimise generic verbs (worked, participated, involved) and supporting-actor verbs (help, assist), use no personal pronouns, prefer active voice, and use simple past tense for past roles and present for current ones ([Boston University](https://www.bu.edu/eng/files/2022/07/Better-Bullet-Points-for-Resumes.pdf), [Harvard](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume), [MIT](https://capd.mit.edu/resources/resumes/)). Jobscan adds never to repeat the same verb and gives the formula "action verb + what you did + measurable result" ([Jobscan resume words](https://www.jobscan.co/blog/resume-words/)).

The verb lexicon below merges three fully retrieved published lists: MIT CAPD ([MIT action verbs](https://capd.mit.edu/resources/resume-action-verbs/)), Indeed ([Indeed](https://www.indeed.com/career-advice/resumes-cover-letters/action-verbs-to-make-your-resume-stand-out)) and The Muse's 185 verbs via a college reprint ([Baker College reprint](https://services.baker.edu/TDClient/1973/Portal/KB/PrintArticle?ID=113075)). Category assignment is the tool's own. Store each verb in past tense as the key, match base and present forms too, and accept British spellings (Analysed, Optimised, Organised).

| Category | Verbs |
|---|---|
| Leadership | Administered, Aligned, Assigned, Authorized, Chaired, Championed, Coordinated, Cultivated, Delegated, Directed, Empowered, Enabled, Executed, Fostered, Guided, Headed, Hired, Inspired, Led, Managed, Mobilized, Motivated, Orchestrated, Oversaw, Planned, Prioritized, Recruited, Shaped, Spearheaded, Steered, Supervised, Unified |
| Technical | Architected, Assembled, Automated, Built, Coded, Computed, Configured, Debugged, Deployed, Detected, Developed, Devised, Diagnosed, Engineered, Installed, Integrated, Maintained, Modified, Operated, Programmed, Repaired, Solved, Systematized, Tested, Troubleshot, Updated, Upgraded, Validated |
| Analysis and research | Analyzed, Assessed, Audited, Calculated, Classified, Collected, Compiled, Discovered, Evaluated, Examined, Explored, Extracted, Forecasted, Identified, Inspected, Interpreted, Investigated, Mapped, Measured, Quantified, Reported, Researched, Reviewed, Summarized, Surveyed, Tracked, Verified |
| Achievement | Accomplished, Achieved, Attained, Completed, Delivered, Doubled, Drove, Earned, Exceeded, Outperformed, Overcame, Reached, Resolved, Surpassed, Won |
| Improvement | Accelerated, Advanced, Amplified, Boosted, Centralized, Consolidated, Converted, Decreased, Eliminated, Enhanced, Expanded, Expedited, Improved, Increased, Lowered, Maximized, Minimized, Optimized, Overhauled, Rebuilt, Reduced, Refined, Reorganized, Restructured, Revamped, Revitalized, Simplified, Standardized, Streamlined, Strengthened, Transformed |
| Initiative | Established, Formalized, Formed, Founded, Implemented, Initiated, Instituted, Introduced, Launched, Pioneered |
| Communication | Authored, Briefed, Co-authored, Composed, Consulted, Conveyed, Convinced, Documented, Drafted, Edited, Explained, Influenced, Mediated, Negotiated, Persuaded, Presented, Promoted, Proposed, Published, Wrote |
| Collaboration and teaching | Advised, Coached, Collaborated, Contributed, Educated, Facilitated, Instructed, Mentored, Partnered, Taught, Trained |
| Creative | Conceptualized, Created, Curated, Customized, Designed, Illustrated, Invented, Modeled, Prototyped*, Redesigned, Visualized |
| Financial and administrative | Allocated, Budgeted, Estimated, Projected, Reconciled, Arranged, Monitored, Organized, Prepared, Processed, Scheduled |

Modern software verbs absent from those published lists (Benchmarked, Containerized, Migrated, Refactored, Scaled, Shipped, Provisioned, Profiled, Parallelized, and Prototyped, starred above) should live in a separate file marked as a supplement with no external source.

Sources conflict on a few verbs. Jobscan calls Managed, Led, Created, Implemented, Improved, Achieved, Developed, Resolved, Planned and Assisted the most overused ([Jobscan resume words](https://www.jobscan.co/blog/resume-words/)), yet a CareerBuilder survey of over 2,000 hiring managers ranked Achieved (52%), Improved (48%), Trained/Mentored (47%), Managed (44%) and Created (43%) as the terms they most want to see ([CBS News](https://www.cbsnews.com/news/job-applicants-leave-the-jargon-at-home)). A three-tier design resolves this: result verbs (achievement, improvement, initiative) score highest; specific activity verbs score normally; and a weak-if-unquantified tier (Assisted, Participated, Handled, Helped, Supported, Worked, Contributed, Provided, Maintained, Ensured) earns credit only when the bullet also contains a metric.

| Weak phrase (highest severity as a bullet opener) | Severity | Replacement direction |
|---|---|---|
| responsible for; duties included; tasked with; in charge of | High | Managed, Led, Directed, Oversaw, or the specific verb for the duty |
| worked on / with; helped; assisted; participated in; involved in | High | Developed, Built, Collaborated with, or name what the help consisted of |
| handled; dealt with; used / utilized; did; made | Medium | Managed, Resolved, Applied, Implemented, Produced |
| gained experience in; exposure to; familiar with; knowledge of | Medium | Applied or Built … using X |
| was given; was asked to; tried to; attempted to | Medium | State what was achieved |
| successfully; effectively (before a verb); served as; able to | Low | Delete; let the metric show success |

The core of this table comes from Boston University and Jobscan; the extensions follow the same principle and are design additions.

For buzzwords, the best-documented list is the same CareerBuilder survey: hiring managers called these turn-offs: **best of breed (38%), go-getter (27%), think outside the box (26%), synergy (22%), go-to person (22%), thought leadership (16%), value add (16%), results-driven (16%), team player (15%), bottom-line (14%), hard worker (13%), strategic thinker (12%), dynamic (12%), self-motivated (12%), detail-oriented (11%), proactively (11%), track record (10%)** ([CBS News](https://www.cbsnews.com/news/job-applicants-leave-the-jargon-at-home)). LinkedIn's overused list adds motivated, passionate, creative, driven, extensive experience, responsible, strategic, organizational and expert ([CBS News on LinkedIn](https://www.cbsnews.com/news/want-to-get-an-employers-eye-cut-these-buzzwords)); a TopResume expert adds specialized, skilled and experienced, plus the fillers "frequently" and "thoroughly" ([CNBC](https://www.cnbc.com/2023/04/20/buzzwords-to-avoid-using-on-your-resume.html)); Rezi flags hardworking, proven ability and the fillers just, very and really ([Rezi score explained](https://www.rezi.ai/docs/the-rezi-score-explained)). These surveys are US data and more than a decade old. Half of 125,484 scanned resumes contained a buzzword, cliché or pronoun, mostly one or two instances ([Cultivated Culture](https://cultivatedculture.com/resume-statistics/)), so the penalty should start at the second or third occurrence. One exception is essential: a soft-skill phrase that appears in the target job description is a keyword, not a cliché; allow it and check that a bullet evidences it.

| ID | Check | Default threshold | Basis |
|---|---|---|---|
| LANG-01 | First-person pronouns `\b(I|me|my|mine|myself|we|our|us)\b` (`I` case-sensitive) | Zero | Harvard, MIT, Rezi |
| LANG-02 | Bullet opens with a lexicon verb; not a noun, `-ing` form or adverb | 90% of bullets | Boston University, MIT |
| LANG-03 | Same opening verb | At most 2 uses in the resume; never consecutive | Jobscan; number is a default |
| LANG-04 | Passive voice: form of "be" plus past participle; allow "was promoted / awarded / selected" | Flag each | Harvard, Rezi |
| LANG-05 | Tense: past for ended roles; no mixing within a role | Flag | Boston University, Jobscan |
| LANG-06 | Weak phrases and buzzwords from the lists above | Weak openers each; buzzwords from the second occurrence | Sources above |
| LANG-07 | Vague quantifiers (various, several, many, numerous, a number of, etc.) | Flag | Design default |
| LANG-08 | Acronym and long form both present for JD-relevant terms | Both | Santa Clara University |
| LANG-09 | Canonical casing (JavaScript, GitHub, PostgreSQL, Node.js, MySQL) and one casing per term | Consistent | Design default |
| LANG-10 | Spelling against a dictionary plus a tech-term allowlist | Zero | Harvard (top mistake), Workable |

### Quantification

Only **26% of 125,484 scanned resumes had five or more measurable metrics, and 36% had none** ([Cultivated Culture](https://cultivatedculture.com/resume-statistics/)); five metrics is the only published bar, and no study gives an optimal share of quantified bullets. The best-known formula is Laszlo Bock's "Accomplished [X] as measured by [Y] by doing [Z]" ([Inc.](https://www.inc.com/bill-murphy-jr/google-recruiters-say-these-5-resume-tips-including-x-y-z-formula-will-improve-your-odds-of-getting-hired-at-google.html)). A bullet counts as quantified when it matches a percentage; a currency amount (including ₹, Rs, INR, lakh, crore and LPA); a multiplier ("3x", "doubled"); a count with a unit noun (users, requests, services, engineers, tickets); a time or data-scale figure (ms, hours, GB); a rank or score ("top 5%", "AIR 432", "99.9% uptime", "p95"); or a from–to comparison. Years, date ranges, phone numbers and version strings (Python 3.11, ES6, S3, EC2, OAuth2) must be excluded. As design defaults: at least five quantified bullets passes, 40–60% of experience bullets is good, under 20% is poor, and each bullet earns an XYZ completeness score of 0–3 for a strong verb, a metric, and a method clause introduced by "by", "using", "through" or a named technology.

## The matching engine: literal first, weighted, and resistant to stuffing

### Parse the job description into required and preferred before extracting anything

No vendor or checker documents how it segments job descriptions, so this stage is the tool's own design, driven by the failure modes observed in small scanners. Segment by header lines into required (Requirements, Minimum Qualifications, Must Have, What You Need), preferred (Nice to Have, Good to Have, Preferred Qualifications, Bonus), responsibilities, and boilerplate (About Us, Benefits, Perks, Compensation, Equal Opportunity). Boilerplate gets weight zero, which removes the benefits-and-location noise that produced 23 false "missing keywords" in the test cited earlier. Sentence-level cues override the section: "must", "required", "mandatory" and "minimum" mark required; "preferred", "plus", "good to have", "familiarity with" and "exposure to" mark preferred. Extract minimum years with a regex over "N+ years", attach years to a skill named in the same sentence, map degrees onto an ordered ladder (diploma, bachelor's including B.Tech/B.E./BCA/B.Sc, master's including M.Tech/MCA/MBA, doctorate), and take the job title from the first line or an explicit "Role:" label, never from a section heading.

### A curated taxonomy does the heavy lifting

Skill identification is dictionary lookup, which is how the open-source SkillNER works ([SkillNER](https://github.com/AnasAito/SkillNER)). Two public taxonomies are safe to bundle. **O\*NET 31.1** is licensed CC BY 4.0 and includes a Software Skills file of 31,821 occupation-by-technology rows and a Job Titles file of 54,295 rows ([O\*NET database](https://www.onetcenter.org/database.html)). **ESCO v1.2.1** ships skills with alternative labels and a 1,201-item digital-skills collection ([ESCO dataset structure](https://esco.ec.europa.eu/en/structure-esco-downloadable-datasets)). Lightcast Open Skills is larger but its terms permit only non-commercial reuse, access is by contract, and Lightcast may suspend it at any time ([Lightcast terms](https://legal.lightcast.io/lightcast-legal/open-terms-of-use)), so it should be an optional user-supplied import that is never committed to the public repository.

No single clearly licensed tech-skills list with synonyms was found, so project-owned files are unavoidable and are the real differentiator: a core skills file (canonical name, aliases, type, category, match mode), an alias map (JS/JavaScript, K8s/Kubernetes, ML/machine learning, AWS/Amazon Web Services, Postgres/PostgreSQL, Node/NodeJS/Node.js, Golang/Go, CI/CD and its long forms, DSA, OOP), and an "implies" map (React implies JavaScript, Django implies Python, Spring Boot implies Java) used only for clearly labelled partial credit, because real keyword filters are literal.

### Tokenise for tech symbols and match the longest phrase

Normalise both documents identically: Unicode NFKC, ligatures expanded, smart quotes and zero-width characters replaced, line-break hyphens rejoined. The tokeniser must keep `c++`, `c#`, `.net`, `node.js`, `ci/cd` and `scikit-learn` as single tokens. This matters because the popular FlashText library treats every character outside `[A-Za-z0-9_]` as a word boundary ([FlashText README](https://github.com/vi3k6i5/flashtext)), which mishandles exactly those terms. A token-level trie with longest-match-first scanning avoids that and stops "java" firing inside "javascript". Ambiguous short names need context rules: match "C", "R" and "Go" only inside a skills list or beside related terms, and require original capitalisation for names that collide with ordinary words (Spring, Swift, Rust, Spark, Flask, Express).

Each job-description term then receives one of five statuses, reported separately because different systems credit different things:

| Status | Meaning | Credit (default) | Mirrors |
|---|---|---|---|
| Exact | Same token sequence appears | 1.0 | Quoted-phrase boolean search in Taleo and Greenhouse |
| Alias | Acronym or known synonym appears | 1.0, with advice to add the JD's exact form | Guidance to write both forms |
| Variation | Same stem (managed, management) | 0.5 | Jobscan after October 2023 |
| Implied | A child skill appears (React for JavaScript) | 0.5 | Tool's own partial credit |
| Missing | None of the above | 0 | n/a |

Stemming with Snowball suits generic words and is never applied to taxonomy terms. Fuzzy matching (RapidFuzz is MIT-licensed, [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz)) serves only to suggest corrections such as "Kubernets" → "Kubernetes" and earns no score. An optional strict view should show what a Taleo-style search would find with and without the trailing-wildcard and same-first-six-letters relaxations.

### One weighted formula, configurable, with knockouts kept outside it

The weights below are design defaults. Their ordering follows Jobscan's published priority and their structure follows Textkernel's weighted categories; no vendor publishes numbers that could validate them, so they belong in a versioned config file.

| Component | Default weight | Sub-score (0–1) |
|---|---|---|
| Required hard skills | 35 | Weighted coverage: sum of term weight × match credit ÷ sum of term weights |
| Preferred hard skills | 10 | Same over preferred skills |
| Years of experience | 15 | min(1, resume years ÷ JD minimum); per-skill years where the JD gives them |
| Job title alignment | 10 | 1.0 for an exact normalised title match; otherwise token overlap with resume titles |
| Education | 10 | 1.0 at or above the required level; 0.5 one level below; 0 otherwise |
| Other keywords | 10 | Coverage of residual JD terms, stem matches allowed |
| Soft skills | 5 | Coverage of JD soft skills |
| Placement and recency | 5 | Share of matched required skills found in dated experience bullets and in a role ending within three years |

A term's weight rises with its section (required above responsibilities above preferred), with capped repetition in the job description, and with appearance in the job title. Components the job description does not mention are dropped and the remaining weights renormalised, which mirrors Textkernel's rule that only listed categories count. The placement component encodes the parser finding that skills outside dated roles have no months or recency.

Knockouts sit beside the score and never inside it: minimum years not met, required degree absent, required certification absent, and any work-authorisation, location, relocation or shift statement in the job description. For Indian applications, notice period and current and expected CTC belong here as reminders; they are application-form fields the tool cannot verify, and no India-specific knockout data was found. A 90 with a failed knockout must say so in the headline.

Three simulated views translate the same evidence into what real systems show. A HiredScore-style grade applies Workday's published definitions: A for all required and most preferred, B for all required, C for most required, D otherwise. A Taleo-style line reports "required met: yes/no, assets met X of Y". A Greenhouse-style view asks the user to mark the four to six key skills and reports each as met or not met with the evidence line. These are approximations of documented output shapes, and the report should describe them as such.

### Stuffing defences are built into the arithmetic

Boolean search is presence or absence, and Bullhorn's frequency score is normalised by database frequency, so repetition buys little in real systems while it inflated a naive scanner's score from 49 to 82. Credit therefore saturates: one mention is a match, two or three is "well evidenced", and more adds nothing. A skill present only in the Skills list is flagged "unevidenced" and earns no placement credit. Hidden, white or tiny text is excluded from matching and raises a hard warning; recruiters see it once formatting is stripped, and commentators report candidates being blacklisted for it ([Fortune](https://fortune.com/2024/12/05/job-applicants-white-font-hack-hr-applications/)). Density limits (one skill above 3–4% of tokens), long verbatim overlap with the job description, and a Skills section above about 40 items trigger warnings; those thresholds have no published source and need tuning on fixtures. The engine suggests adding a missing term only "where true" and never inserts it.

### Report layout and build shape

The report should open with the extracted text and detected sections, then show the Resume Score (parseability plus content) and the JD Match Score with bands, the knockout panel, the three simulated views, a checklist in which every row carries the measured value, the threshold and the fix, and a keyword table with columns for term, type, JD section, JD count, resume count, match status and where found. Missing terms sort by lost contribution. Bands of 80 and above (strong), 65–79 (competitive), 50–64 (needs tailoring) and below 50 (weak) sit loosely on the vendors' 75–85 targets. Saving each run as JSON plus HTML gives the user the report-to-report comparison they asked for.

For the stack, pdfplumber is MIT-licensed and exposes per-character font name, size, fill colour and coordinates along with images, rectangles and table finding ([pdfplumber](https://github.com/jsvine/pdfplumber)), which covers the font, hidden-text, column and table checks in one library. PyMuPDF is faster but AGPL or commercial ([PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html)), which would bind a public GitHub repository; that is a decision for the user, not a default. python-docx reads DOCX headers and footers separately from the body ([python-docx](https://python-docx.readthedocs.io/en/latest/user/hdrftr.html)). The best-documented rule-based resume parser to model is OpenResume's four steps (text items, lines, sections, attributes scored by additive features such as "bold +2, contains a digit −4" for the name) ([OpenResume parser](https://www.open-resume.com/resume-parser)); its licence was not confirmed, so re-implement the approach rather than copying code. Resume-Matcher's `ats.py` is the closest existing deterministic scorer and worth reading before finalising weights. The recommended shape is a Python core of pure functions (extract, layout checks, parse resume, parse JD, match, score, report), a CLI, and a server bound to 127.0.0.1 with no accounts, telemetry or outbound calls. Determinism comes from an explicit as-of date, sorted iteration, pinned dependencies, data-file hashes embedded in every report, and golden-file tests. Optional static embeddings such as Model2Vec (MIT, no torch dependency, [Model2Vec](https://github.com/MinishLab/model2vec)) could later power an informational "related phrasing" panel, kept out of the score; their cross-machine determinism is undocumented.

## Conclusion

The research inverts the usual framing. Resume checkers imply that a hidden machine grades the document and that a high enough number passes; the vendor documentation describes software that parses a file into dated facts, lets recruiters search those facts with literal operators, optionally sorts applicants into four or five buckets on required versus preferred qualifications, and rejects automatically only on answers to questions. A local tool earns its keep by showing the user those three surfaces directly (what was extracted, which exact phrases a search would or would not hit, and which requirements have dated evidence) instead of chasing agreement with any commercial score. The score is the user's own definition, and its value lies in being stable and explainable enough to compare one draft with the next.

Three limits should stay visible in the product. First, every numeric weight and most thresholds here are design defaults; the only way to calibrate them is the user's own record of applications and callbacks, which the saved reports make possible. Second, the outcome statistics behind content rules (TalentWorks, ResyMatch, CareerBuilder) are vendor-collected, mostly American, partly a decade old and second-hand; they justify the direction of a rule, not its size, and nothing comparable exists for Indian hiring. Third, behaviour inside Workday, iCIMS, Lever and Indian platforms is largely undocumented, so the tool simulates a generic parser and a strict searcher. Factors the tool cannot see, including applying early, typed application-form fields and Naukri profile freshness, plausibly matter as much as anything on the page.
