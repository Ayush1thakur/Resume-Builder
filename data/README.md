# data/ — word lists and dictionaries

Seed data for the resume checker and resume-vs-JD matcher. Every rule that depends on a word list reads it from here, so the tool's "definition" of a good resume can be tuned without touching code. All files are UTF-8 JSON with 2-space indent, a top-level `"version"`, lower-cased match strings and alphabetically sorted lists (stable diffs). Loaders should hash each file (SHA-256) into the report so a score can be reproduced.

## Files

| File | Schema | Used for |
|---|---|---|
| `action_verbs.json` | `categories: {<category>: [past-tense verb]}`, `lemmas: {<past>: {base, present, gerund}}`, `british_variants: {<-ise/-lled past>: {canonical, base, present, gerund}}` | Bullet-opener check, tense check, repeated-verb check. Match any tense through `lemmas`; no stemmer needed. 13 categories: leadership, technical, analysis, communication, creative, achievement, improvement, collaboration, sales_customer, teaching_mentoring, financial, organisational, initiative. |
| `weak_phrases.json` | `items: [{phrase, severity, replacements[], weak_unless_metric, note?}]` | Flag weak/passive openers and suggest replacements. `weak_unless_metric: true` means the phrase is fine when the same bullet contains a metric (sources disagree on these verbs). Every replacement is a key in `action_verbs.json` `lemmas`. |
| `buzzwords.json` | `items: [{phrase, category, severity}]`, category = `cliche` \| `filler` \| `vague_quantifier` | Cliché, filler and vague-quantity penalties. |
| `section_headings.json` | `sections: {<key>: {standard[], avoid[]}}` | Map a heading line to a section key. `standard` = recognised (pass); `avoid` = creative, combined or boilerplate headings (flag, but still map to the key). A heading appears in one list only. |
| `skill_aliases.json` | `skills: [{canonical, aliases[], type, category, requires_context, ambiguous_aliases?, context_hint?}]` | Core skill dictionary for resume and JD matching. `aliases` always contains the lower-cased canonical name. No alias maps to two skills, even after removing spaces, hyphens and dots. |
| `soft_skills.json` | `skills: [..]` | Classify JD/resume terms as soft skills; "claimed but not shown" check. |
| `tech_term_casing.json` | `terms: {<lower-case form or misspelling>: <correct display form>}` | Casing/spelling consistency ("Javascript" → "JavaScript", "node js" → "Node.js"). |
| `ats_safe_fonts.json` | `fonts[]`, `risky[]` (lower-case family names) | Font check. Strip the PDF subset prefix (`ABCDEF+`) and weight suffixes before lookup. A font in neither list is "unknown" (warn, not fail). |
| `degrees.json` | `degrees: [{canonical, aliases[], level}]`, level = `secondary` \| `higher_secondary` \| `diploma` \| `bachelor` \| `master` \| `doctorate` | Education parsing and the JD degree-ladder comparison. |

## Matching notes for implementers

- **Normalise before lookup**: lower-case, NFKC, collapse whitespace. For `buzzwords.json`, `weak_phrases.json` and `soft_skills.json` also treat hyphen and space as equal ("detail-oriented" = "detail oriented"); entries are unique under that rule. For section headings, strip a trailing colon and treat `&` and `and` as given (both spellings are listed).
- **Longest match wins** everywhere ("worked closely with" beats "worked"; "machine learning models" beats "machine learning").
- **`requires_context`**: only the aliases listed in `ambiguous_aliases` need confirmation (e.g. `c`, `r`, `go`, `spark`, `excel`, `word`, `access`). Accept them when the token sits in a Skills section or delimiter-separated list, or when a `context_hint` word appears nearby. The other aliases of the same skill ("golang", "microsoft word") match anywhere.
- **Verb vs noun/adjective**: some surface forms are both an action verb and something else (soft skills such as "mentoring", "planning"; `weak_unless_metric` verbs such as "managed"). Position decides: first word of a bullet → verb rules; inside a skills list or summary → skill/buzzword rules.
- **Low-severity single-word buzzwords** ("dynamic", "driven", "creative", "responsible", "robust") can sit inside real technical terms ("dynamic programming", "test-driven development", "responsible AI"). Run skill matching first and skip buzzword hits that fall inside a matched skill span.
- **`successfully`, `effectively`** and similar adverbs live in `buzzwords.json` (filler), not in `weak_phrases.json`.
- **Degrees**: two- and three-letter aliases ("ba", "bs", "ms", "ma", "md", "pg") should only be matched inside an Education section or a JD requirement sentence. Bare "be", "bed", "bit", "mit", "cbse" and "high school" are deliberately absent (English words, or ambiguous between Class X and XII); use the dotted or qualified forms. PGDM/PGP are levelled `master` (MBA-equivalent); a generic PG diploma is `diploma`.
- **Skill `type`** is `"hard"` for every entry; certifications are identified by `category: "certification"`. Soft skills live only in `soft_skills.json`.
- **Casing**: common English words that are also tech names (go, c, r, rust, swift, spring, react, word, excel, unity) are left out of `tech_term_casing.json` to avoid false flags. Treat accepted variants (pandas/Pandas, NGINX/nginx, React/React.js) as warnings.

## Adding entries

1. Edit the JSON directly; keep strings lower-case (except `canonical` and casing values, which carry display casing) and keep each list sorted.
2. New verb: add the past-tense form to one or more `categories` and add its `lemmas` entry (base, present, gerund). A surface form must not belong to two lemmas.
3. New skill: check that none of its aliases already exists under another skill. If an alias is an ordinary word or a single letter, set `requires_context: true` and list it in `ambiguous_aliases` with a `context_hint`.
4. New heading: add it to exactly one section, in `standard` or `avoid`.
5. Bump `"version"` only when the schema changes, not for new entries.
6. Re-run the validation (duplicates, sort order, alias collisions, lemma coverage) before committing.

## Provenance

These lists were compiled for this project from the research notes in `research_notes/`. They are word lists, not published standards.

- **Derived from published lists** (named in the research notes):
  - `action_verbs.json` — the core of each category merges the MIT CAPD "Resume Action Verbs" list, Indeed's action-verb list and The Muse's "185 Powerful Verbs" (via a university reprint), with partial lists from Harvard FAS and Jobscan. Category assignment is the project's own.
  - `weak_phrases.json` — the core entries ("responsible for", "duties included", "worked", "participated", "involved", "help", "assist") follow Boston University College of Engineering's bullet-point guide and Jobscan's examples; `weak_unless_metric` reflects the conflict between Jobscan's "overused verbs" and the CareerBuilder/Harris Poll "most wanted" terms.
  - `buzzwords.json` — the `high` severity clichés (some with close variants such as "proven track record") and several others come from the CareerBuilder/Harris Poll hiring-manager survey (2014), LinkedIn's overused-buzzword rankings, TopResume (via CNBC) and Rezi's checker examples. Those surveys are US data and over a decade old.
  - `section_headings.json` — standard and avoid lists start from the vendor and career-centre lists in the formatting notes (Workable, Enhancv, Jobscan/Santa Clara University, atsverification, resumeadapter). Sources disagree on "Core Competencies", "Objective" and "About Me"; here the first two are `standard` and "About Me" is `avoid`.
  - `ats_safe_fonts.json` — the first twelve safe fonts and the named risky fonts (Comic Sans, Avenir, Montserrat, Proxima Nova, Poppins, script/typewriter/icon fonts) come from the Jobscan, resumeadapter and atsverification articles. No ATS vendor publishes a font list.
- **Project-compiled** (general knowledge, no single published source): the modern software/data verbs and other verb additions, all `lemmas` and `british_variants`, most weak-phrase extensions and all replacements, the vague-quantifier and filler lists, India campus headings, `skill_aliases.json`, `soft_skills.json`, `tech_term_casing.json`, the extended font lists and `degrees.json`. Aptos and Computer Modern/Latin Modern are intentionally in neither font list (one unverified report against Aptos; LaTeX fonts are fine when the PDF has a Unicode map).

Severities, context hints and category labels are project defaults, meant to be tuned.
