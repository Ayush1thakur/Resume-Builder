# Resume checker scoring rubrics: how commercial and open-source tools compute "ATS score" and resume-vs-JD match score (as of December 2026)

Reading notes for the report writer:
- "Vendor" means the claim comes from the tool's own page. "Third-party test" means an outside reviewer observed it in a report. Many reviewers sell competing checkers; conflicts are flagged inline.
- No commercial tool publishes numeric weights. The only fully published weighted formula found is the open-source Resume-Matcher (srbhr).
- Pages that could not be fetched: tealhq.com/tool/resume-checker (HTTP 403), the archived 2023 Jobscan tutorial (SSL failure), and a dev.to "8 scanners" test (404). Claims attributed to those come from search-result snippets only and are marked "snippet".

## 1. Score categories and individual checks per tool

### Takeaway
Every tool splits into the same two families: (a) a JD-independent "resume quality / ATS readability" score built from checklist audits (contact info, sections, bullets, quantification, filler/buzzwords, length, dates, file) and (b) a JD-dependent "match score" built from hard skills, soft skills, job title, education and other keywords. Published check lists are fullest for Enhancv (27 named checks in 7 categories), SkillSyncer (Completion + Content checklists), Rezi (about 14 named audits) and Jobscan (5 report sections).

### Cited Findings

**Jobscan (Match Report / Match Rate)**
- Match Report sections: Searchability ("contact info, section headings, job title match, and more"), ATS Tip (tips specific to the employer's detected ATS, detected from company name + web address), Skills and keywords (hard skill and soft skill comparison plus a "Highlighted Skills" view), Recruiter tips (Measurable Results, Negative Keywords, Resume Word Count), Formatting ("fonts and font size, text color, margins, alignment, images, and more"; runs only on uploaded files, not pasted text) — [Jobscan tutorial blog](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/)
- Recruiter tips list also described as: job level match, measurable results, resume tone, web presence, word count (snippet) — [Jobscan homepage](https://jobscan.co/)
- The scanner assesses file type (PDF or .docx), resume length and date formatting, plus section headings and other structural elements (snippet) — [Jobscan resume checker](https://www.jobscan.co/resume-checker)
- Jobscan says its scanner "runs over 30 checks" (snippet) — [Jobscan resume checker](https://www.jobscan.co/resume-checker)
- Third-party test: five sections, four unlocked on free tier (searchability, hard skills, soft skills, recruiter tips); Formatting was unavailable for a PDF. Checks seen included missing sections and a word count of 224 against a suggested minimum of 1000 — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)
- Third-party test: for PDFs Jobscan displays "Formatting analysis is unavailable for PDF files"; Word-file formatting analysis is partly behind an upgrade — [ATS Verification test](https://atsverification.com/blog/ats-checker-test-2026/) (publisher sells a competing checker)
- Third-party test: free plan showed "Low" with the number hidden, 16 hard-skill issues and 8 soft-skill issues; Searchability checks covered phone number, summary section and heading parsing — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/) (competitor)

**Resume Worded (Score My Resume; Targeted Resume)**
- Score My Resume runs "20+ checks" grouped into three areas: Impact (quantified results, strong action verbs, growth and leadership signals rather than duties), Brevity (focused, easy to skim), Style (formatting, word choice, structure, and whether they parse correctly in ATS) — [Resume Worded score guide](https://resumeworded.com/score-guide)
- Another vendor page cites 30+ checks; a third-party review lists four criteria (Impact, Brevity, Sections, Style) (snippet) — [Resume Worded upload page](https://resumeworded.com/upload-resume), [MSPoweruser review](https://mspoweruser.com/de/resume-worded-review)
- "Brevity, wording and style" group includes: resume length and depth, bullet point length, filler words, buzzwords and clichés, passive voice, personal pronouns, spelling. Impact group: whether bullets show measurable results or just list duties. Weak action verb check flags openers like "Assisted" or "Helped". Also section completeness and ATS compatibility (snippet) — [Resume Worded official info](https://resumeworded.com/llm-info)
- Help article (last updated 14 Sep 2020, old) names "impact, soft skills or word choice" as example criteria — [Resume Worded help](https://help.resumeworded.com/article/33-how-is-my-score-calculated)
- Third-party test saw per-check scores on a 1-10 scale: length 4, quantified impact 7, weak roles 5, unnecessary sections 10, repetition 10, dates 7, contact details 10; overall 52/100 — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)
- Third-party test saw "Contact and personal details" at 10/10 with overall 72/100 — [ATS Verification test](https://atsverification.com/blog/ats-checker-test-2026/)
- Two products: Score My Resume grades the document; Targeted Resume grades JD match and gives a "relevancy" score (76/100 labelled "needs improvement" in one test) and flagged a job title mismatch ("Site Safety Manager" vs "EHS Specialist") — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)

**Enhancv resume checker**
- 27 checks in 7 categories — [Enhancv resume checker](https://enhancv.com/resources/resume-checker/):
  1. ATS essentials (6): file format and size; ATS-friendly design; professional email address; header links compliance; resume file name; dates and links consistency
  2. Resume sections (3): essential sections; contact information; section order
  3. Content (5): ATS parse rate; quantifying impact; repetition of words and phrases; spelling and grammar; bullet length and consistency
  4. Job tailoring (4): hard skills match; soft skills match; action verbs; tailored job title
  5. Recruiter red flags (4): resume credibility; interview risk signals; peer benchmarking; LinkedIn profile match
  6. Bias & discrimination (2): age and date bias; employment gaps
  7. Seniority & impact (3): career progression; skills evidence; leadership signals
- Score has two parts: percentage of parsed content ("the proportion of content we can interpret") and issues found — [Enhancv resume checker](https://enhancv.com/resources/resume-checker/)
- Conflicting counts: Enhancv's UK CV checker page says the score comes from 19 checks; Digital Citizen lists 16 factors (snippets) — [Enhancv UK CV checker](https://enhancv.com/uk/cv-checker/), [Digital Citizen](https://www.digitalcitizen.life/best-resume-checker/)
- Third-party test saw: ATS parse rate 90% (score only), quantifying impact, repetition, contact information, spelling and grammar, missing sections, file size and format; five bullets listed as lacking quantified results; "Recruiter checks" locked — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)

**SkillSyncer**
- Resume Score = Completion Score + Content Score (no JD). Match Score = fit to one posting — [SkillSyncer resume score](https://skillsyncer.com/what-is-a-resume-score)
- Completion Score checks: full name, email, phone, location, headline, professional summary, work experience, education, skills — [SkillSyncer resume score](https://skillsyncer.com/what-is-a-resume-score)
- Content Score checks: quantifiable measurements, bullet point count and length, paragraph length, professional summary length, filler words, buzzwords, repeated action verbs, first-person language, weak action verbs, summary containing bullets, experience gap — [SkillSyncer resume score](https://skillsyncer.com/what-is-a-resume-score)
- Match Score covers "hard skills, soft skills and other relevant terms, with hard skills weighted heaviest" — [SkillSyncer resume score](https://skillsyncer.com/what-is-a-resume-score)
- Formatting/parsing is a separate product (ATS Resume Checker) — [SkillSyncer resume score](https://skillsyncer.com/what-is-a-resume-score)
- Third-party test: counted 21 quantifiable accomplishments, flagged missing phone number, noted a bachelor's degree preference, said 474 words fall under its recommended range — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)

**Teal**
- Resume Checker categories: Resume Structure, Information Completeness, Measurable Results, Language & Keyword Usage, Quality Signals, "plus five more" (snippet; page returned 403 on fetch) — [Teal resume checker](https://www.tealhq.com/tool/resume-checker)
- Job Matcher gives a breakdown of alignment with the job's language, keywords and skills; free plan shows the top 5 keywords per JD, Teal+ shows the full list and custom keywords (snippet) — [Teal job matching help](https://intercom.help/tealhq-9a9274919b13/en/articles/9524864-using-job-matching)
- Third-party test: Analyzer showed 10 recommendations all locked; Job Matcher flagged missing keywords (Microsoft Project missing; Jira and PMP detected) — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)
- Third-party test: report showed "7 of 28 hard skills found" and 12 issues, all locked — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)
- Jobscan's framing: Teal separates formatting checks from keyword analysis, Jobscan does both at once (snippet) — [Jobscan vs Teal](https://jobscan.co/blog/jobscan-vs-teal/) (competitor)

**Rezi (Rezi Score)**
- Five categories: Content, Format, Optimization, Best Practices, Application Ready — [Rezi Score explained](https://www.rezi.ai/docs/the-rezi-score-explained)
- Named audits — [Rezi Score explained](https://www.rezi.ai/docs/the-rezi-score-explained):
  - Content: bullet points per experience; achievements with measurable outcomes; context (why the work mattered); personal pronouns
  - Format: resume length; minimum bullets per experience; font size
  - Optimization: keywords and phrases from the JD
  - Best Practices: file naming; skills grouped into categories; word count; date formatting; buzzwords and filler language; passive voice
  - Application Ready: missing details, inconsistencies, overall quality (not itemised)
- Check count is inconsistent across Rezi sources: "23 audits" in docs snippets; FAQ says free plan runs "up to 23 of its 27 checks", the other four (personal pronouns, buzzwords, passive voice, filler words) need Pro; an older Medium post lists only four categories — [Rezi Score explained](https://www.rezi.ai/docs/the-rezi-score-explained), [Rezi Medium post (old)](https://medium.com/rezi-resume/the-new-rezi-score-e811d3a49daf)
- Third-party test saw scores for keywords, content, format, optimization, best practices, application readiness; sample finding: "Your resume has 2 experiences without measured responsibilities or achievements." — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)

**Kickresume**
- More than 20 checks covering formatting, design issues, typefaces, structure and content; three category scores: Design, Structure, Content (snippet) — [Kickresume resume checker](https://www.kickresume.com/resume-checker/)
- Observed scores: 84/100 overall with Design 85, Structure 90, Content 53 — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared); 75/100 with Design 85, Structure 48, Content 100 — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)

**Resume.io**
- 16 checks across three areas: whether software can read the resume, strength of content, match to a job description. With a JD it returns two scores: overall completeness and role match. Individual check names not published — [Resume.io checker](https://resume.io/resume-checker)

**VMock (university career-centre tool)**
- Score out of 100 from three modules: Impact (max 40), Presentation (max 30), Competencies (max 30) (snippet) — [UNCG VMock](https://vmock.uncg.edu)
- Bullet-level feedback checks: action-oriented, active voice, specifics, over-usage, filler words, bullet length; Presentation examines formatting consistency (snippet) — [Oregon State VMock guide](https://career.oregonstate.edu/sites/career.oregonstate.edu/files/2026-05/VmockUserGuides.docx)

**Toptal Resume checker** (not requested, but fully visible rubric)
- Seven categories with 25 dimensions, including keyword analysis, target job fit, achievements and impact, formatting; sub-scores seen: keyword analysis 63%, background and expertise 87%, formatting and ATS readiness 63%, overall 78% — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared) (self-published test of own tool)

**Novoresume, Zety, MyPerfectResume**
- Novoresume: JD match 74/100 labelled "Weak Alignment"; area sub-scores; "Format and Structure" and "keywords" categories; states its score "is not a guarantee of an interview" — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)
- Zety: builder score (69/100 in test), checklist items like adding a summary and completing contact details; no JD matching — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)
- MyPerfectResume: 60/100 "Fair"; generic advice on contact info, summary and word choice; no JD matching — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)

### Inferences
- A union rubric for a local engine, drawn only from the check names above, would be: (1) Parse/ATS essentials: file type and size, text extractability/parse rate, single column/no tables, header-footer content, file name, fonts; (2) Completeness: name, email, phone, location, headline/title, summary, experience, education, skills, links; (3) Structure: standard section headings, section order, date format consistency, employment gaps; (4) Content quality: quantified bullets, action/weak verbs, repeated verbs, filler, buzzwords, passive voice, pronouns, bullet count and length, word count, page count, spelling; (5) JD match: hard skills, soft skills, job title, education/degree, other keywords.
- Every one of these is computable with rules and word lists except "resume credibility", "interview risk signals", "peer benchmarking", "context", and grammar, which are judgment/LLM style checks.

### Gaps
- Full named lists of Resume Worded's 20+/30+ checks, Jobscan's 30+ checks, Teal's ten categories, Kickresume's 20+ checks and Resume.io's 16 checks are not published; only partial names were observable.
- No information found on scoring criteria for ResumeGo, TopResume, Careerflow or Hiration. TopResume is a human-review service by reputation, but I found no source in this session describing its rubric.
- Teal's page blocked automated fetch (403), so its category list rests on a search snippet.

## 2. Weights, relative importance and numeric thresholds

### Takeaway
No commercial vendor publishes numeric weights; they publish only orderings (hard skills heaviest everywhere) and target scores (Jobscan 75%, SkillSyncer/Teal 80, Resume Worded 85+, Rezi 90). Concrete thresholds are published mainly by Rezi (3-6 bullets, 400-1600 words, 8.5-11pt, 1-2 pages) and by upload limits (2MB).

### Cited Findings

**Weights / priority**
- Jobscan match rate priority order: 1 Hard skills, 2 Education level (only when an advanced degree appears in the JD), 3 Job title, 4 Soft skills, 5 Other keywords. "Jobscan weighs hard skills much more heavily than soft skills and one-word keywords." No numeric weights — [Jobscan tutorial blog](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/)
- Jobscan: resume word count and measurable results are NOT factored into match rate; predicted skills do not affect it either — [Jobscan tutorial blog](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/)
- Jobscan: exact job-title matches reportedly had an interview rate 3.5 times higher than non-matches (vendor's own statistic) — [Jobscan tutorial blog](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/)
- SkillSyncer: hard skills weighted heaviest; impact ranking of fixes is hard skills, then exact phrasing, then soft skills, then formatting parsers cannot read — [SkillSyncer resume score](https://skillsyncer.com/what-is-a-resume-score)
- Resume Worded: checks are weighted by importance using hiring-manager insights, not a simple average; each criterion is scored out of 10, and 10 on every criterion equals 100; adding metrics to top bullets counts more than a minor formatting fix; score adapts to seniority — [Resume Worded score guide](https://resumeworded.com/score-guide), [Resume Worded help (2020)](https://help.resumeworded.com/article/33-how-is-my-score-calculated)
- VMock: Impact 40, Presentation 30, Competencies 30 (snippet) — [UNCG VMock](https://vmock.uncg.edu)
- Resume-Matcher (open source): keyword match 40%, skills coverage 20%, job-title match 15%, section completeness 15%, date consistency 10% — [Resume-Matcher README](https://github.com/srbhr/Resume-Matcher/blob/main/README.md)
- AutoApplyMax (small free scanner): a third party reports its published code weights keywords at 60% while its results panel says 40%, and that no resume can score above 90 — [Remote Job Assistant test](https://www.remotejobassistant.com/blog/ats-scanner-free)
- Third-party figures such as "skills 30-65%, job titles 15-30%" exist but are unverified estimates about generic ATS tools, not Jobscan's method (snippet) — [ResumeOptimizerPro](https://resumeoptimizerpro.com/blog/how-matching-algorithms-select-candidates)

**Target scores and bands**

| Tool | Target / bands | Source |
|---|---|---|
| Jobscan | "at least 75%" match rate; a c.2023 Jobscan page said 80% | [Jobscan tutorial blog](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/) |
| Resume Worded | 90-100 exceptional; 85-89 strong; 80-84 solid; below 80 room to grow. Good = 85+, ideal 90+ | [Score guide](https://resumeworded.com/score-guide) |
| SkillSyncer match | 80-100 requirements largely covered; 60-79 usually a vocabulary gap; 40-59 a substantial posting item missing; below 40 often wrong role or parsing problem. Target 80+ | [SkillSyncer](https://skillsyncer.com/what-is-a-resume-score) |
| SkillSyncer resume score | 85+ "usual bar" | [SkillSyncer](https://skillsyncer.com/what-is-a-resume-score) |
| Teal | 80%+ good for both resume score and match score; "don't worry too much about getting your Match Score to 100%" (snippet) | [Teal resume checker](https://www.tealhq.com/tool/resume-checker) |
| Rezi | 90+ ready to apply; 50-89 solid foundation; below 50 update first | [Rezi Score explained](https://www.rezi.ai/docs/the-rezi-score-explained) |
| Enhancv | above 80 "mostly good" | [Enhancv checker](https://enhancv.com/resources/resume-checker/) |
| Resume.io | 80%+ "headed for an interview", 90% "chances double"; 60% or below "50/50"; 40% or below "may not pass"; FAQ calls 60-79 "a solid start" (internally inconsistent) | [Resume.io checker](https://resume.io/resume-checker) |
| VMock | Red 0/1-32, Yellow 33-85, Green 86-100; some schools set own targets (65, 80) (snippet) | [Oregon State guide](https://career.oregonstate.edu/sites/career.oregonstate.edu/files/2026-05/VmockUserGuides.docx), [BGSU](https://www.bgsu.edu/career-center/vmock-career-readiness-tool-powered-by-ai) |

**Numeric content/format thresholds**
- Rezi: 3 to 6 bullets per experience entry (at least 3); length one page, two at most; font size 8.5pt to 11pt; word count 400 to 1600; dates with full month and year; file name "First Last Name – Job Title"; skills grouped into categories; avoid "I", "me", "my" — [Rezi Score explained](https://www.rezi.ai/docs/the-rezi-score-explained)
- Jobscan: one page for 0-10 years' experience; two pages acceptable above 10 years — [Jobscan tutorial blog](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/)
- Jobscan: a scan flagged 224 words against a suggested minimum of 1000 (observed in one test; this conflicts with the one-page advice above) — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)
- SkillSyncer: 474 words flagged as under its recommended range (range itself not stated) — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)
- Upload limits: Enhancv max 2MB, PDF and DOCX only; Resume.io states 2MB on the landing page and 10MB in the upload dialog (DOC, DOCX, PDF) — [Enhancv checker](https://enhancv.com/resources/resume-checker/), [Resume.io checker](https://resume.io/resume-checker)
- Greenhouse (real ATS) cannot parse files over 2.5MB, per a third party's reading of Greenhouse docs — [Remote Job Assistant test](https://www.remotejobassistant.com/blog/ats-scanner-free)

### Inferences
- Since no vendor weights are public, a local engine has to choose its own. A defensible, source-anchored starting point for the match score is the Jobscan ordering (hard skills > education-if-required > job title > soft skills > other keywords) with Resume-Matcher's published numbers as the only concrete precedent (40/20/15/15/10).
- Jobscan's design choice of keeping word count and measurable results out of the match rate, and SkillSyncer/Resume Worded/Teal shipping two separate scores, suggests two independent scores (quality score, match score) rather than one blended number.
- Target bands cluster tightly: "good" starts at 75-85 everywhere; below 40-50 is "not ready".

### Gaps
- No published thresholds found for: bullet length in words/characters, number of quantified bullets required, repetition limits (how many repeats of a verb trigger a flag), or summary length, for any tool. Resume Worded, Enhancv and SkillSyncer check these but do not publish the cutoffs.
- I could not verify the commonly repeated "five or more measurable results" Jobscan guidance; no fetched page states it.
- Jobscan's numeric weights are not public; anyone quoting them is estimating.

## 3. Keyword extraction and matching from the JD

### Takeaway
Tools extract skills by looking JD text up in a proprietary skill/keyword database, split hits into hard skills, soft skills and other keywords, and check presence (and frequency) in the resume. Matching was historically exact-string; Jobscan moved to word-variation matching in October 2023. Synonym and acronym handling remains weak and is a main source of disagreement between tools.

### Cited Findings
- Jobscan before Oct 2023 required an exact match: a JD with "management" and a resume with "manager" or "managed" counted as missing. Since the October 2023 update it detects and matches word variations ("management", "manager", "managed" all count) and displays a variation as if it were an exact match; rationale given is that ATS now recognise word forms and exact matching pushed users toward keyword stuffing — [Jobscan product update Oct 2023](https://www.jobscan.co/blog/product-update-october-2023)
- Older Jobscan tutorial (2023 archive, snippet): plural vs singular were treated as different words; most ATS consider frequency a factor "and that is reflected in the match rate" — [Archived Jobscan tutorial](https://webcf.waybackmachine.org/web/20230324082656/https://www.jobscan.co/jobscan-tutorial)
- Jobscan keyword context view highlights "every use of that keyword" in both resume and JD; a scan may show "15 or more missing skills" and the advice is to prioritise frequently occurring hard skills — [Jobscan tutorial blog](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/)
- Jobscan treats multi-word hard skills as more valuable than one-word keywords ("weighs hard skills much more heavily than soft skills and one-word keywords") — [Jobscan tutorial blog](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/)
- Education: only scored when an advanced degree appears in the JD — [Jobscan tutorial blog](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/)
- Synonyms are not matched: a third-party description says Jobscan flags a gap when the resume says "new business development" and the posting says "client acquisition" — [BestJobSearchApps](https://bestjobsearchapps.com/articles/en/how-your-jobscan-ats-score-works-and-what-score-you-need) (low-quality secondary source)
- Acronyms: guidance is to include both the full term and its acronym (e.g. "product manager" and "PM") — [UC Berkeley iSchool Jobscan guide](https://www.ischool.berkeley.edu/careers/students/jobscan); an ATS won't necessarily know "MBA" equals "Master of Business Administration" (snippet) — [The Muse](https://www.themuse.com/advice/a-job-hunters-guide-to-getting-your-resume-past-the-ats-and-into-human-hands)
- Some real ATS (Bullhorn, Taleo named) require exact tense and singular/plural match (snippet, older article) — [The Muse](https://www.themuse.com/advice/3-things-you-should-know-about-the-robots-reading-your-resume-but-dont); another view describes partial credit for tense/plural changes with exact match weighted higher (snippet) — [ATD blog](https://www.td.org/content/atd-blog/keys-for-resume-wordsmithing-matching-keywords-partial-keywords-and-keyword-logic)
- SkillSyncer: advises matching the posting's exact phrasing; acknowledges different strings can denote the same skill ("Kubernetes" vs "container orchestration"); missing terms are sorted "so the ones worth the most sit at the top"; shows how often the employer mentions each keyword; users can exclude a keyword and the match score recalculates — [SkillSyncer resume score](https://skillsyncer.com/what-is-a-resume-score), [SkillSyncer homepage](https://skillsyncer.com/)
- SkillSyncer's score also draws on years of experience, degree match and job title, per a competitor's description (unconfirmed by SkillSyncer) — [Jobscan vs SkillSyncer](https://www.jobscan.co/blog/jobscan-vs-skillsyncer/)
- ResyMatch (Cultivated Culture): parses resume and JD and checks content against a large internal keyword database; a word can be missed "if it's spelled a little differently" — [ResyMatch help](https://cultivatedculture.crunch.help/en/resymatch/how-resy-match-deals-with-plurals-and-tenses)
- Enhancv: JD-match view splits keywords by priority and marks which already appear; categories are hard skills match, soft skills match, action verbs, tailored job title — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/), [Enhancv checker](https://enhancv.com/resources/resume-checker/)
- Phrase-boundary differences change results: one tool counted "safety audits" as matched, another as missing because the posting says "daily safety audits" — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)
- Extraction failure modes observed in small scanners: 23 of 138 "missing keywords" came only from benefits/pay/location boilerplate ("employee stock", "bay area"); JD section headings such as "Who we are" were treated as job titles on 12 of 21 postings; "Accounting" reported as matched on 19 of 21 postings though only 2 used the word — [Remote Job Assistant test](https://www.remotejobassistant.com/blog/ats-scanner-free)
- Keyword stuffing is rewarded by naive scorers: a resume stuffed with 41 terms rose from 49 to 82 ("Strong match") even though the tool flagged the terms as "skills list only" — [Remote Job Assistant test](https://www.remotejobassistant.com/blog/ats-scanner-free)
- Real ATS behaviour (Greenhouse, third party's reading of vendor docs): Talent Filtering requires recruiter keyword searches to "exactly match" application keywords; Talent Matching sorts applicants into Strong/Good/Partial/Limited based on recruiter-selected skills and "does not auto-reject or auto-advance any candidate" — [Remote Job Assistant test](https://www.remotejobassistant.com/blog/ats-scanner-free)

### Inferences
- A deterministic matcher that reproduces mainstream behaviour needs: a curated skill taxonomy with hard/soft labels; longest-phrase-first matching for multi-word skills; lemma/stem variation matching (post-2023 Jobscan behaviour); an explicit alias table for acronyms and synonyms (since tools don't infer them); JD frequency as the importance signal for ranking missing keywords; and a user "exclude keyword" override (SkillSyncer).
- The observed failure modes imply three preprocessing rules: strip JD boilerplate sections (benefits, pay, location, about-us) before extraction; never infer the job title from JD section headings; and discount keywords that appear only in a skills list rather than in experience bullets, to resist stuffing.
- Reporting exact-match and variation-match separately would be more informative than Jobscan's choice to display them identically, given that some real ATS searches are exact-string.

### Gaps
- No vendor discloses how required vs preferred qualifications are distinguished or weighted; I found nothing on this for any tool.
- No vendor documents whether resume-side frequency must reach JD-side frequency for full credit. Jobscan shows both counts but the scoring rule is not stated in any page I could fetch.
- Stemming algorithm, stop lists and taxonomy sources (e.g. ESCO, O*NET, Lightcast) used by commercial tools are not disclosed.

## 4. Report layouts

### Takeaway
Reports share a common shape: a headline score with a label, category sub-scores, a pass/fail checklist per category with a fix and reason, and (for JD matching) a table of JD skills marked present/missing with frequency, sorted by importance.

### Cited Findings
- Jobscan Match Report: match rate at top; sections Searchability, ATS Tip, Hard skills, Soft skills, Recruiter tips, Formatting; skills comparison shows resume vs JD usage with a "Highlighted Skills" view and keyword-in-context highlighting; issue counts per section (e.g. "16 hard-skill issues and 8 soft-skill issues") — [Jobscan tutorial blog](https://www.jobscan.co/blog/use-jobscan-to-get-past-an-applicant-tracking-system/), [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)
- Resume Worded: 0-100 overall, each check scored 1-10 with named lines (length, quantified impact, weak roles, unnecessary sections, repetition, dates, contact details), keyword suggestions, and sample bullet rewrites; takes a seniority level rather than a JD for Score My Resume — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)
- Enhancv: score on the left of the screen, personalised report with an actionable task list, parse results and identified issues with a fix and reason per check; lists the specific bullets lacking quantified results; job match percentage shown before/after tailoring (61% to 88% in the page's image caption) — [Enhancv checker](https://enhancv.com/resources/resume-checker/), [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)
- SkillSyncer: Match Score number; terms the posting asked for, those on the resume, and those missing, sorted by value; keywords missing with how often the employer mentions them; Resume Score with Completion and Content sub-scores and checklist items; headline text like "critically below the recommended score of 80" — [SkillSyncer resume score](https://skillsyncer.com/what-is-a-resume-score), [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)
- Teal: overall percentage plus numbered issue list; Job Matcher shows match score and "7 of 28 hard skills found" style counts — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)
- Kickresume: overall score plus Design / Structure / Content sub-scores out of 100 — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)
- Rezi: sub-scores per category and sentence-form findings with counts ("Your resume has 2 experiences without measured responsibilities or achievements.") — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)
- Resume-Matcher (open source): ATS Check tab renders the PDF, extracts text and reports parseability, reading order, contact details and section headings; JD Match tab shows the JD beside the resume with shared keywords highlighted, the weighted score, missing keywords, and missing keywords the user's master resume already contains — [Resume-Matcher README](https://github.com/srbhr/Resume-Matcher/blob/main/README.md)
- ATS Verification and SkillSyncer show an "extracted text" panel so the user sees what the parser read; Resume Worded, Jobscan and Teal do not — [ATS Verification test](https://atsverification.com/blog/ats-checker-test-2026/) (publisher's own tool)
- Small scanners attach labels to bands: "Poor match" (47), "Fair match" (49), "Good match" (61), "Strong match" (82) — [Remote Job Assistant test](https://www.remotejobassistant.com/blog/ats-scanner-free)

### Inferences
- A comparable local report would contain: (1) header with two scores (quality, match) and a band label; (2) extracted-text/parse panel; (3) per-category sub-scores; (4) checklist rows with status, measured value, threshold, and fix text; (5) keyword table with columns skill, type (hard/soft/other), JD count, resume count, match type (exact/variation/missing), where found (skills list vs experience); (6) job title and education match rows; (7) per-bullet findings listing the specific offending bullets.
- Showing the measured value next to the threshold (e.g. "224 words, minimum 1000") is the pattern reviewers found most actionable.

### Gaps
- I could not view live report screenshots; layouts are reconstructed from text descriptions in reviews and vendor pages.
- Exact column layout of Jobscan's skills comparison table (resume count vs JD count) is widely described but was not confirmed verbatim in a fetched page.

## 5. Open-source implementations and algorithms

### Takeaway
The leading open-source project, srbhr/Resume-Matcher (about 29.7k stars, Apache-2.0), now computes its ATS score in plain rule-based code with a published weighted formula and no LLM call, which makes it the closest existing reference for a deterministic local engine. Most other repos are small TF-IDF + cosine similarity or embedding demos.

### Cited Findings
- Resume-Matcher current version: score out of 100 = keyword match 40% + skills coverage 20% + job-title match 15% + section completeness 15% + date consistency 10%. Described as "plain code", no LLM call. Scoring code at `apps/backend/app/services/ats.py`; ATS check at `apps/backend/app/services/ats_parse/` — [Resume-Matcher README](https://github.com/srbhr/Resume-Matcher/blob/main/README.md)
- Resume-Matcher ATS Check: renders PDF, extracts text with pdfminer, reports parseability, reading order, contact details, section headings; no LLM. LLMs (via LiteLLM; Ollama or cloud providers) are used only for tailoring, cover letters and interview prep — [Resume-Matcher repo](https://github.com/srbhr/Resume-Matcher)
- Resume-Matcher stack: FastAPI, Python 3.14+, Next.js 16, React 19, SQLite default, Playwright/Chromium for PDF; Apache-2.0; 29.7k stars — [Resume-Matcher repo](https://github.com/srbhr/Resume-Matcher)
- Older Resume-Matcher versions were described as using embeddings (FastEmbed) to measure resume-to-job closeness (snippet; not confirmed on the current README) — [srbhr dev.to post](https://dev.to/srbhr/creating-a-game-changer-in-job-search-an-open-source-ats-resume-matcher-31g9)
- o-bm/ResumeMatch: TF-IDF similarity between JD and resume text files using NLTK and scikit-learn (snippet) — [o-bm/ResumeMatch](https://github.com/o-bm/ResumeMatch)
- aschneem/Job-Matcher: personal experiment using TF-IDF cosine similarity to match one resume to many postings (snippet) — [Job-Matcher](https://github.com/aschneem/Job-Matcher)
- twittt/ResumeMatcherLocalNLP (MIT): local NLP + cosine similarity, outputs a match score and suggestions (snippet) — [ResumeMatcherLocalNLP](https://github.com/twittt/ResumeMatcherLocalNLP)
- Trailblazer29/Resume-Scanner: resume vs JD similarity across several file formats (snippet) — [Resume-Scanner](https://github.com/Trailblazer29/Resume-Scanner)
- pyresparser: extracts name, email, mobile number, skills, total experience, education, experience from PDF/DOCX using spaCy (en_core_web_sm) and NLTK; skills are found by matching against an editable `skills.csv`; education/experience extraction noted as "not very accurate"; works only with pinned older spaCy versions (snippet) — [pyresparser on PyPI](https://pypi.org/project/pyresparser/1.0.5/), [pyresparser fork](https://github.com/bao1018/pyresparser)
- A FastAPI tutorial returns a 0-100 match score from cosine similarity plus skill overlap (snippet) — [dev.to tutorial](https://dev.to/femostic4j/build-a-resume-parser-job-matcher-api-with-fastapi-and-nlp-36gb)
- GitHub topic listing for further repos — [resume-scoring topic](https://github.com/topics/resume-scoring)

### Inferences
- Determinism by algorithm class (general property, not from a cited source): keyword/skill-list overlap, TF-IDF + cosine and BM25 are deterministic given fixed tokenisation and corpus; local embedding models are deterministic for fixed model weights and hardware settings but opaque; LLM-based scorers are not reliably reproducible.
- TF-IDF cosine over whole documents yields a similarity number but no explainable checklist; the commercial tools' reports are all checklist/keyword-table shaped, so dictionary-based skill matching (pyresparser's `skills.csv` pattern, Resume-Matcher's rule code) is the better fit for a deterministic, explainable engine.
- Resume-Matcher's `ats.py` is worth reading directly before designing weights; I only saw the README description, not the code.

### Gaps
- I did not read Resume-Matcher's `ats.py` source, so exact tokenisation, variation matching and per-component formulas are unknown.
- No BM25-based or sentence-transformers-based resume scorer was located in this session's results; they likely exist but are unverified here.
- Star counts, licences and maintenance status of the smaller repos were not checked.

## 6. Criticisms: score variance and relation to real ATS behaviour

### Takeaway
The same resume routinely scores 30-70 points apart across tools, because each picks different keywords, handles phrases/synonyms differently and weights differently. Vendors and testers alike state that real ATS do not produce these scores and rarely auto-reject on keyword counts; scores are a checklist, not a pass mark.

### Cited Findings
- Toptal test (one resume, one JD): overall scores 52 (Resume Worded), 64 (Teal), 78 (Toptal), 80 (Enhancv), 83 (Jobscan), 84 (Kickresume), 86 (Rezi). Conclusion: "ATS checker scores aren't comparable on their own"; scores "don't represent a universal hiring threshold"; treat the number "as guidance, not a pass mark" — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared) (Toptal tested its own tool too)
- Enhancv test (one anonymised resume, one JD): JD match "ranged from 21 to 76%": Teal 21% match / 50% overall, SkillSyncer 23/100, Enhancv 59% match / 80 overall, Novoresume 74, Kickresume 75, Resume Worded 76 relevancy / 78 overall; Zety 69 and MyPerfectResume 60 without JD matching. Anonymising the document "lowers the resume scores all across the board due to missing details" — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/) (competitor-run)
- Remote Job Assistant test (19 Dec 2026): same resume and posting scored 47, 49, 70 and 95 across four scanner scores; on 11 of 21 postings two scanners' missing-keyword lists shared no terms; lists ranged 4-8 terms vs 4-28 terms per posting; an off-target accountant resume still got 86 and "Excellent! Your resume is highly ATS-friendly" from a format-only scanner — [Remote Job Assistant test](https://www.remotejobassistant.com/blog/ats-scanner-free) (publisher sells job-application tools)
- Other reported spreads (snippets, unfetched): one PDF through eight scanners scored 54 to 91; a Senior Frontend test reported Teal 53, Jobscan 78, Enhancv 81, Resume Worded 95 — [StylingCV](https://stylingcv.com/blog/best-resume-checkers-2026-we-tested-10-tools-with-the-same-resume-only-3-were-accurate/), [scale.jobs](https://scale.jobs/blog/ats-resume-scanners-comparison-accuracy-test)
- Parsing-diagnosis accuracy test (7 fictional files, 4 with real reading problems): right verdict Resume Worded 6/7, Jobscan 4/7 with 10 false alarms, SkillSyncer 4/7, Teal 0/2; author states "No tool here is a real employer's system", "Seven files is a small test", "It is not a statistical ranking" — [ATS Verification test](https://atsverification.com/blog/ats-checker-test-2026/) (author built the top-ranked tool; disclosed)
- Enhancv: "no such thing as an ATS score"; no online tool gives one — [Enhancv checker](https://enhancv.com/resources/resume-checker/)
- Rezi: real ATS don't give a resume an official score; recruiters won't see the percentage shown in Rezi (snippet) — [Rezi Score explained](https://www.rezi.ai/docs/the-rezi-score-explained)
- Applications are "rarely rejected automatically"; automatic rejections are tied to hard knock-out criteria such as missing essential credentials or unwillingness to relocate; a low match score "usually means keyword mismatch", not rejection — [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)
- Greenhouse (per a third party's reading of its help docs): never shows recruiters a percentage from the resume; auto-reject runs on yes/no and select application questions, not keyword counts; optional Talent Matching buckets applicants Strong/Good/Partial/Limited and "does not auto-reject or auto-advance any candidate"; recruiter keyword filters need exact matches — [Remote Job Assistant test](https://www.remotejobassistant.com/blog/ats-scanner-free)
- Semantic matching in some ATS may recognise a skill described in a bullet without the exact keyword, so keyword-only scores can understate fit — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared)
- AI rewriting/tailoring features can fabricate: one rewrite included an unsupported achievement; a tailoring beta added skills the candidate never listed ("OSHA regulations 29 CFR 1910: Advanced") — [Toptal test](https://www.toptal.com/resume/career-center/best-free-ats-resume-checkers-tools-tested-and-compared), [Enhancv comparison](https://enhancv.com/blog/best-resume-checkers/)
- User complaint: SkillSyncer keyword suggestions "didn't make sense" with no way to mark them N/A (snippet; the tool does now offer keyword exclusion) — [Trustpilot](https://uk.trustpilot.com/review/www.skillsyncer.com?page=3)
- Unsourced statistics circulate: figures like "97.4% Fortune 500 ATS adoption" (attributed to a Jobscan usage report) and failure rates of about 16.5% / 40.8% / 39.4% labelled "verified industry baseline" with no study named — [BestJobSearchApps](https://bestjobsearchapps.com/articles/en/how-your-jobscan-ats-score-works-and-what-score-you-need)

### Inferences
- Because cross-tool numbers are not comparable, a local engine's absolute score matters less than (a) its stability (same input, same output), (b) transparency of each deduction, and (c) the specific gap lists. The useful cross-tool signal is agreement on specific gaps, not on the number.
- The three things that plausibly matter in real ATS workflows, per the cited evidence, are: the file parses to correct text; exact-string terms a recruiter might search for are present; and knock-out questions are answered. A local tool should weight parse correctness and exact hard-skill presence above stylistic audits.
- Design guards suggested by the criticisms: cap or discount skills-list-only keywords (anti-stuffing), exclude JD boilerplate, allow user keyword exclusion, and never auto-add skills the resume does not evidence.

### Gaps
- Every same-resume comparison found was run by a party with a commercial interest (Toptal, Enhancv, ATS Verification, Remote Job Assistant) and used one to seven resumes; no independent, statistically meaningful study was found.
- No Reddit or recruiter-forum threads were retrieved in this session; recruiter opinion here is second-hand through vendor blogs.
- Greenhouse behaviour is reported via a third party's reading; Greenhouse's own documentation was not fetched. Behaviour of Workday, Lever, iCIMS, Taleo was not researched here (assumed in scope of another researcher).
