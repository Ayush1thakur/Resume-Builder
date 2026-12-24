# Resume-Builder

A local, single-user tool that scores a resume the way ATS platforms and resume checkers do, and compares a resume against a job description.

- **ATS check** — parseability, formatting, sections, wording and content rules, each with a pass/fail result and a reason.
- **Resume vs JD match** — keyword, skill, title, education and experience coverage against a pasted job description.
- **Deterministic** — the same resume and JD always produce the same score. No LLM calls in the scoring path.
- **Local only** — no login, no accounts, no data leaves the machine.

## Status

Research and specification phase. No application code yet.

## Where things are

| Path | What it holds |
| --- | --- |
| `docs/BUILD_SPEC.md` | The build specification: rules, scoring formulas, data files, architecture. Start here if you are implementing. |
| `data/` | Word lists and dictionaries: action verbs, weak phrases, buzzwords, skills, headings, degrees. |
| `scripts/verify_data.py` | Validates the data files: `python scripts/verify_data.py data` |
| `reports/` | The research report the spec is derived from, with sources. |
| `research_notes/` | Raw research notes per topic, with source URLs. |
