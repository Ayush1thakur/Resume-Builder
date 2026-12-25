"""Quality rules: impact, wording, bullets, length, conventions, integrity (spec §7.9–§7.14)."""
from __future__ import annotations

import re
from functools import lru_cache
from collections import Counter

from ..parse_resume import ADVERB_ALLOW, has_headword, phrase_hits
from ..skills import find_skills, mask_urls
from ..textutil import STOPWORDS, stem
from .base import Ctx, Result, rule

RX_PRONOUN_I = re.compile(r"(?<![A-Za-z0-9/.&+#-])I(?:'m|'ve|'d|'ll)?(?![A-Za-z0-9/.&+#-])")
RX_PRONOUN_WORDS = re.compile(r"(?i)\b(me|my|mine|myself|we|our|ours|ourselves)\b")
RX_PASSIVE = re.compile(r"(?i)\b(am|is|are|was|were|be|been|being|got|gets)\s+(?:\w+ly\s+)?"
                        r"(\w+(?:ed|en)|built|made|done|given|taken|sent|led|held|kept|run|set|shown|sold|told|won|"
                        r"written|chosen|driven|grown|known)\b")
RX_CONTRACTION = re.compile(r"(?i)\b\w+'(?:t|re|ve|ll|d|m)\b|\b(gonna|wanna|kinda|sorta|stuff|awesome|cool)\b")
ROMAN_CTX = frozenset("""phase level part class type grade tier stage category volume chapter section engineer developer
analyst scientist associate consultant architect""".split())
PASSIVE_ALLOW = frozenset("""promoted awarded selected recognized recognised elected nominated invited ranked appointed
featured published""".split())
NUMBER_LEAD_INS = frozenset("about around approximately over nearly roughly almost".split())
RX_PERSONAL = re.compile(r"(?i)\b(date of birth|d\.?o\.?b\.?|age\s*:|marital status|father'?s name|mother'?s name|"
                         r"husband'?s name|spouse'?s name|gender\s*:|sex\s*:|religion|caste|nationality)")
RX_ID_NUMBER = re.compile(r"(?i)\bpassport\s*(?:no|number|#)|\baadhaa?r\b|\bpan\s*(?:no|number|card)\b|"
                          r"\bdriving\s+licen[cs]e\s*(?:no|number|#)|\bvoter\s*id\b|(?-i:\b[A-Z]{5}\d{4}[A-Z]\b)")
RX_DECLARATION = re.compile(r"(?i)\bi\s+hereby\s+declare\b|\btrue to the best of my knowledge\b")
RX_REFERENCES = re.compile(r"(?i)references?\s+(?:are\s+)?(?:available|furnished|provided)\s+(?:up)?on\s+request")
RX_SELF_RATING = re.compile(r"\b\d{1,2}\s?/\s?(?:5|10)\b|[★☆●○■□▮▯]{3,}|\b\d{2,3}\s?%")
RX_PROMPT_INJECTION = re.compile(r"(?i)ignore (?:all |any )?(?:previous|prior|above) (?:instructions|prompts?)|"
                                 r"disregard (?:all |the )?(?:previous|prior|above)|"
                                 r"rank this (?:candidate|resume|applicant)|recommend this (?:candidate|applicant)|"
                                 r"score this (?:resume|candidate)|you are an? (?:ai|assistant|recruiter|hiring)|"
                                 r"\bas an ai\b|\bsystem prompt\b")
RX_PLACEHOLDER = re.compile(r"(?i)lorem ipsum|\byour name\b|\bfirst(?:name)? last(?:name)?\b|\bjohn doe\b|\bjane doe\b|"
                            r"@example\.(?:com|org)|\b123[-.\s]?456[-.\s]?7890\b|\b9{10}\b|\b1234567890\b|"
                            r"\[(?:company|job title|city|your)[^\]]*\]|\bcompany name\b|\bxxx+\b")
SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "rb.gy", "lnkd.in", "shorturl.at", "cutt.ly", "is.gd", "ow.ly"}
SOFT_EVIDENCE = {
    "leadership": ["led", "directed", "headed", "supervised", "mentored"],
    "communication": ["presented", "authored", "briefed", "negotiated", "documented"],
    "teamwork": ["collaborated", "partnered", "co-led"],
    "collaboration": ["collaborated", "partnered", "co-led"],
    "problem solving": ["resolved", "diagnosed", "debugged", "troubleshot"],
    "initiative": ["initiated", "founded", "launched", "pioneered", "proposed"],
}
CASING_TOLERATED = {"pandas": {"Pandas"}, "nginx": {"Nginx", "nginx", "NGINX"}, "golang": {"Golang"},
                    "react.js": {"React", "ReactJS"}}


def start(text: str, n: int = 50) -> str:
    return text[:n].rstrip() + ("…" if len(text) > n else "")


def prose(c: Ctx) -> list[tuple[str, int]]:
    """Bullets and summary text: the units wording rules read."""
    out = [(b.text, b.line) for b in c.res.bullets]
    if c.res.summary:
        out += [(c.res.lines[i].body or c.res.lines[i].text, i) for i in c.res.summary["lines"]]
    return out


def body_lines(c: Ctx):
    return [ln for ln in c.res.lines if ln.section != "contact" and ln.role != "heading"]


def pronoun_hits(text: str) -> list[re.Match]:
    out = []
    for m in RX_PRONOUN_I.finditer(text):
        before = re.findall(r"[A-Za-z]+", text[:m.start()])
        if before and before[-1].lower() in ROMAN_CTX:
            continue
        out.append(m)
    out += list(RX_PRONOUN_WORDS.finditer(text)) + list(re.finditer(r"\bus\b", text))
    return sorted(out, key=lambda m: m.start())

# ---------------------------------------------------------------------------------------------- impact


@rule("LANG-03", "Bullets start with an action verb", "impact", "medium", 8, "Harvard, MIT, Boston University; threshold PD")
def lang_03(c: Ctx, r: Result):
    bs = c.res.bullets
    if not bs:
        return r.fail("No bullets were found under any job or project.", "Describe each job and project in bullets that start with an action verb.")
    bad = [b for b in bs if b.opener_class not in ("verb", "unlisted_verb")]
    v = (len(bs) - len(bad)) / len(bs)
    r.measured, r.threshold = f"{len(bs) - len(bad)} of {len(bs)} bullets", "≥ 90%"
    for b in bad:
        r.note(f"'{start(b.text)}' starts with {b.opener_class.replace('_', ' ')} '{b.opener_token}'",
               "Start with a verb such as Built, Led, Reduced or Designed.", b.line, bullet=b.id)
    r.ratio(f"{v:.6f}", c.cfg.param("LANG-03", "target", "0.90"), c.cfg.param("LANG-03", "floor", "0.50"),
            f"{len(bad)} of {len(bs)} bullets do not start with an action verb.",
            "Start each bullet with a past-tense action verb such as Built, Led, Reduced or Designed.")


@rule("VERB-02", "No '-ing' or '-s' openers", "impact", "low", 2, "Boston University, Jobscan")
def verb_02(c, r):
    for b in c.res.bullets:
        if b.opener_class in ("verb_gerund", "unlisted_gerund", "verb_third_person"):
            forms = c.data.verb_forms.get(b.canonical_verb or "", {})
            hint = f"'{(b.canonical_verb or '').capitalize()}' for past work, '{forms.get('base', '').capitalize()}' for current work" if b.canonical_verb else "the plain past-tense verb"
            r.hit("0.5", f"'{start(b.text, 40)}'", f"Start with the plain verb: {hint}.", b.line, bullet=b.id)


@rule("VERB-03", "Opening verbs are not overused", "impact", "medium", 4, "Jobscan; threshold PD")
def verb_03(c, r):
    counts = Counter(b.canonical_verb for b in c.res.bullets if b.canonical_verb and b.opener_class.startswith("verb"))
    for verb, n in sorted(counts.items()):
        if n >= 3:
            cats = c.data.verb_categories.get(verb, [])
            alts = [v for v in (c.data.category_verbs.get(cats[0], []) if cats else []) if v != verb and v not in counts][:5]
            r.hit("1.5" if n >= 4 else "0.5", f"'{verb.capitalize()}' opens {n} bullets",
                  "Vary it: " + ", ".join(a.capitalize() for a in alts) + "." if alts else "Vary the opening verb.",
                  verb=verb, alternatives=alts)


@rule("VERB-04", "No repeated opener within a job", "impact", "low", 2, "Jobscan; threshold PD")
def verb_04(c, r):
    for e in c.res.experience:
        verbs = [b.canonical_verb for b in e.bullets]
        for v in sorted({v for v in verbs if v}):
            n = verbs.count(v)
            consecutive = any(a == b == v for a, b in zip(verbs, verbs[1:]))
            if n >= 3 or consecutive:
                r.hit(1, f"In '{e.label}', {n} bullets start with '{v.capitalize()}'", "Use a different verb for each bullet in a job.", e.header_lines[0])
            elif n == 2:
                r.hit("0.5", f"In '{e.label}', 2 bullets start with '{v.capitalize()}'", "Use a different verb for each bullet in a job.", e.header_lines[0])


@rule("VERB-05", "Variety of opening verbs", "impact", "low", 2, "vendor dataset; threshold PD")
def verb_05(c, r):
    verbs = [b.canonical_verb or b.opener_token for b in c.res.bullets if b.opener_class in ("verb", "unlisted_verb")]
    if len(verbs) < 5:
        return r.na("Fewer than 5 verb-opened bullets.")
    v = len(set(verbs)) / len(verbs)
    r.measured, r.threshold = f"{len(set(verbs))} distinct verbs in {len(verbs)} bullets", "≥ 80%"
    r.ratio(f"{v:.6f}", "0.80", "0.60", f"Only {len(set(verbs))} different verbs open {len(verbs)} bullets.",
            "Aim for a different verb on at least four bullets in five.")


@rule("VERB-06", "Leadership verbs are present", "impact", "info", 0, "vendor dataset")
def verb_06(c, r):
    n = sum(1 for b in c.res.bullets if "leadership" in b.verb_categories)
    r.measured = f"{n} bullets"
    if n == 0 and c.stage == "experienced" and c.res.bullets:
        r.info("No bullet opens with a leadership verb (Led, Directed, Mentored …).", "If you led people or work, say so.")


@rule("QUANT-01", "Share of bullets with a metric", "impact", "medium", 8, "Harvard, MIT, Rezi; threshold PD")
def quant_01(c, r):
    bs = [b for e in c.res.experience for b in e.bullets] or c.res.bullets
    if not bs:
        return r.fail("No bullets to measure.", "Add bullets with measurable results.")
    v = sum(b.metric_weight for b in bs) / len(bs)
    r.measured, r.threshold = f"{v:.0%} of bullets", "≥ 40%"
    for b in bs:
        if b.metric_weight == 0:
            r.note(f"No number: '{start(b.text, 70)}'", "Add how many, how much or how fast.", b.line, bullet=b.id)
    r.ratio(f"{v:.6f}", c.cfg.param("QUANT-01", "target", "0.40"), c.cfg.param("QUANT-01", "floor", "0.10"),
            f"{v:.0%} of experience bullets contain a number. Aim for at least 40%.",
            "Add a measurable result to more bullets: how many, how much, how fast, how often.")


@rule("QUANT-02", "At least five quantified bullets", "impact", "medium", 4, "vendor dataset (five-metric bar)")
def quant_02(c, r):
    n = sum(1 for b in c.res.bullets if b.metric_weight == 1)
    r.measured, r.threshold = f"{n} bullets", "≥ 5"
    r.ratio(n, 5, 0, f"{n} bullets contain a measurable result. A large resume dataset used five or more as its bar.",
            "Quantify at least five bullets across the resume.")


@rule("QUANT-03", "Every job shows a result", "impact", "low", 3, "Rezi, Boston University")
def quant_03(c, r):
    for e in c.res.experience:
        if len(e.bullets) >= 2 and not any(b.metric_weight for b in e.bullets):
            r.hit(1, f"'{e.label}' has no measured result", "Add a number to at least one bullet: how many, how much, how fast.", e.header_lines[0])


@rule("QUANT-04", "Bullets have action, measure and method", "impact", "low", 3, "XYZ formula (Laszlo Bock); threshold PD")
def quant_04(c, r):
    bs = [b for e in c.res.experience for b in e.bullets] or c.res.bullets
    if not bs:
        return r.na("No bullets.")
    v = sum(b.xyz for b in bs) / len(bs)
    weakest = min(bs, key=lambda b: (b.xyz, b.line))
    r.measured, r.threshold = f"{v:.1f} of 3", "≥ 2.0"
    r.ratio(f"{v:.6f}", 2, 1, f"Bullets average {v:.1f} of 3 parts (action verb, measurable result, how you did it). Weakest: '{start(weakest.text, 60)}'",
            "Write bullets as: accomplished X, as measured by Y, by doing Z.")


@rule("SKL-02", "Listed skills are evidenced", "impact", "medium", 4, "Textkernel, Boston University; threshold PD")
def skl_02(c, r):
    listed = [ev for ev in c.res.skills.values() if ev.type == "hard" and "skills" in ev.sections]
    if len(listed) < 3:
        return r.na("Fewer than 3 hard skills in a Skills section.")
    bare = sorted(ev.canonical for ev in listed if ev.evidence_level == "skills_list_only")
    v = (len(listed) - len(bare)) / len(listed)
    r.measured, r.threshold = f"{len(listed) - len(bare)} of {len(listed)} skills evidenced", "≥ 70%"
    r.ratio(f"{v:.6f}", "0.70", "0.30", f"{len(bare)} listed skills never appear in a job or project: {', '.join(bare[:12])}.",
            "A parser cannot date a skill that is only in a list. Mention each in a bullet where you used it.")
    r.findings = [{"evidence": s, "fix": "Mention it in a bullet where you used it.", "line": None, "detail": None, "points": 0} for s in bare[:20]] if r.status != "pass" else []

# --------------------------------------------------------------------------------------------- wording


@rule("WORD-01", "Weak phrases", "wording", "medium", 8, "Boston University, Jobscan; list and points PD")
def word_01(c, r):
    pts = {"high": 1.5, "medium": 1.0, "low": 0.5}
    for b in c.res.bullets:
        for h in b.weak_phrases:
            p = pts.get(h["severity"], 0.5) * (2 if h["at_start"] else 1)
            repl = ", ".join(x.capitalize() for x in h["item"].get("replacements", [])[:3])
            r.hit(str(p), f"'{h['phrase']}' in '{start(b.text, 60)}'",
                  f"'{h['phrase']}' describes a duty, not an action. Start with what you did: {repl}.", b.line, phrase=h["phrase"], bullet=b.id)
    if c.res.summary:
        for i in c.res.summary["lines"]:
            for h in phrase_hits(c.res.lines[i].text, c.data.weak_trie, c.data):
                if not h["item"].get("weak_unless_metric"):
                    r.hit(str(pts.get(h["severity"], 0.5)), f"'{h['phrase']}' in the summary", f"Replace '{h['phrase']}' with what you did.", i, phrase=h["phrase"])


def _buzz(c: Ctx, category: str):
    for ln in body_lines(c):
        text = ln.body or ln.text
        spans = [(s["start"], s["end"]) for s in find_skills(text, c.data)]
        for h in phrase_hits(text, c.data.buzz_trie, c.data):
            if h["category"] == category and not any(a <= h["start"] and h["end"] <= z for a, z in spans):
                yield ln, text, h


@rule("WORD-02", "Clichés and buzzwords", "wording", "medium", 5, "CareerBuilder survey, LinkedIn, Rezi; allowance PD")
def word_02(c, r):
    pts = {"high": "1.5", "medium": "1.0", "low": "0.5"}
    jd_soft = {s["canonical"].lower() for s in (c.jd.soft_skills if c.jd else [])}
    free = 1
    for ln, text, h in _buzz(c, "cliche"):
        if h["phrase"] in jd_soft:
            r.note(f"'{h['phrase']}' (also a soft skill in the JD)", "Show it with a result rather than stating it.", ln.index)
        elif free > 0:
            free -= 1
            r.note(f"'{h['phrase']}'", f"'{h['phrase']}' is a claim with no evidence. Remove it, or show it with a result.", ln.index, phrase=h["phrase"])
        else:
            r.hit(pts.get(h["severity"], "0.5"), f"'{h['phrase']}' in '{start(text, 60)}'",
                  f"'{h['phrase']}' is a claim with no evidence. Remove it, or show it with a result.", ln.index, phrase=h["phrase"])


@rule("WORD-03", "Filler words", "wording", "low", 3, "Rezi")
def word_03(c, r):
    for ln, text, h in _buzz(c, "filler"):
        r.hit("0.5", f"'{h['phrase']}' in '{start(text, 60)}'", f"Delete the filler word '{h['phrase']}'.", ln.index, phrase=h["phrase"])


@rule("WORD-04", "Vague quantifiers", "wording", "low", 3, "Harvard; list PD")
def word_04(c, r):
    metric_lines = {i for b in c.res.bullets if b.metric_weight for i in b.lines}
    for ln, text, h in _buzz(c, "vague_quantifier"):
        after = text[h["end"]:].split()[:2]
        if h["phrase"] in NUMBER_LEAD_INS and any(re.search(r"\d", w) for w in after):
            continue
        if h["phrase"] in ("significant", "substantial", "considerable") and ln.index in metric_lines:
            continue
        r.hit("0.5", f"'{h['phrase']}' in '{start(text, 60)}'", f"'{h['phrase']}' is vague. Give the number: how many, how much, how often.", ln.index, phrase=h["phrase"])


def _adverbs(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", text.lower()) if len(w) >= 5 and w.endswith("ly") and w not in ADVERB_ALLOW]


@rule("WORD-05", "Adverb overuse", "wording", "low", 2, "project default")
def word_05(c, r):
    alladv = [a for text, _ in prose(c) for a in _adverbs(text)]
    words = c.res.derived["word_count"] or 1
    r.measured = f"{len(alladv)} adverbs"
    fix = "Let the result carry the emphasis; delete most of them."
    if len(alladv) > 0.02 * words:
        r.fail(f"{len(alladv)} adverbs ({', '.join(sorted(set(alladv))[:6])}).", fix)
    elif any(len(_adverbs(b.text)) > 1 for b in c.res.bullets):
        r.warn(f"A bullet has more than one adverb ({', '.join(sorted(set(alladv))[:6])}).", fix)


@rule("VERB-01", "No adverb before the opening verb", "wording", "low", 1, "project default")
def verb_01(c, r):
    for b in c.res.bullets:
        if b.leading_adverb:
            r.hit("0.5", f"'{start(b.text, 40)}'", f"Delete '{b.leading_adverb}' and start with the verb. The number should show the success.", b.line, bullet=b.id)


@rule("LANG-01", "No first-person pronouns", "wording", "medium", 5, "Harvard, MIT, Rezi")
def lang_01(c, r):
    for ln in body_lines(c):
        if ln.section == "declaration":
            continue
        for m in pronoun_hits(ln.body or ln.text):
            r.hit(1, f"'{m.group()}' in '{start(ln.body or ln.text, 60)}'", f"Remove '{m.group()}'. Resumes are written without 'I', 'my' or 'we'.", ln.index)


ENGLISH_COMMON = frozenset("and of in the to for with on at a an by from as is using".split())


@lru_cache(maxsize=2)
def _wordlist(path: str) -> frozenset:
    with open(path, encoding="utf-8") as f:
        return frozenset(w.strip().lower() for w in f if w.strip())


RX_RUPEE = re.compile(r"₹|\bRs\.?\s?\d|\bINR\b|\d\s?(?:lakhs?|lacs?|crores?|cr)\b", re.I)
RX_OTHER_MONEY = re.compile(r"[$€£]\s?\d|\b(?:USD|EUR|GBP)\b|\d\s?(?:million|billion|mn|bn)\b", re.I)


@rule("QUANT-05", "Currency fits the audience", "impact", "info", 0, "India resume guide (Avua)")
def quant_05(c, r):
    if c.cfg.region != "global":
        return r.na("Checked for the global region only.")
    text = c.res.text
    if RX_RUPEE.search(text) and not RX_OTHER_MONEY.search(text):
        r.info("All amounts are in rupees.", "For multinational and overseas roles, one India guide advises USD; keep rupees, lakh and crore for India-only companies.")


@rule("LANG-02", "Spelling (optional)", "wording", "medium", 3, "Harvard, MIT")
def lang_02(c, r):
    from pathlib import Path
    words_file = Path(__file__).resolve().parents[3] / "data" / "external" / "wordlist_en.txt"
    if not words_file.exists():
        return r.skipped("No word list is installed (data/external/wordlist_en.txt), so spelling is not checked.")
    known = _wordlist(str(words_file))
    skill_words = {t.text for name in c.data.skills for t in c.data.toks(name)}
    allow = {str(w).lower() for w in c.cfg.param("LANG-02", "allow", []) or []}
    seen = set()
    for ln in c.res.lines:
        if ln.section == "contact":
            continue
        for w in re.findall(r"\b[a-z]{4,}\b", ln.text):          # lower-case words only: names and acronyms are left alone
            if w not in known and w not in skill_words and w not in allow and w not in seen:
                seen.add(w)
                r.hit("0.5", f"'{w}'", f"'{w}' is not in the word list. Check the spelling.", ln.index)


@rule("LANG-08", "Written in English", "wording", "high", 0, "project default")
def lang_08(c, r):
    """The word lists, verb forms and skill dictionary are English, so no other language can be scored fairly."""
    letters = [ch for ch in c.res.text if ch.isalpha()]
    foreign = sum(1 for ch in letters if ord(ch) > 0x24F)
    words = re.findall(r"[A-Za-z]+", c.res.text.lower())
    fix = "The checks, word lists and skill dictionary are English-only. Treat every score for this resume as unreliable, or check an English version."
    if letters and foreign * 100 > 30 * len(letters):
        r.warn(f"{foreign / len(letters):.0%} of the letters are not in the Latin alphabet.", fix)
    elif len(words) >= 120 and sum(w in ENGLISH_COMMON for w in words) * 100 < 2 * len(words):
        r.warn("Almost none of the common English words (and, of, in, the, with) appear, so this does not look like English.", fix)


@rule("LANG-04", "Tense matches the role", "wording", "low", 3, "Boston University, Jobscan")
def lang_04(c, r):
    for e in c.res.experience:
        if not e.bullets or not e.end:
            continue
        if not e.is_current:
            for b in e.bullets:
                if b.tense in ("present", "third_person", "gerund") and b.opener_class != "weak_phrase":
                    r.hit("0.5", f"'{e.label}' has ended, but '{start(b.text, 30)}' is in the present tense", "Use the past tense for a role that has ended.", b.line, bullet=b.id)
        else:
            past = sum(1 for b in e.bullets if b.tense == "past")
            pres = sum(1 for b in e.bullets if b.tense in ("present", "third_person", "gerund"))
            if past > 0.25 * len(e.bullets) and pres > 0.25 * len(e.bullets):
                r.hit("0.5", f"'{e.label}' mixes past and present tense", "Use the present for ongoing work and the past for completed results, consistently.", e.header_lines[0])


@rule("LANG-06", "Passive voice", "wording", "low", 3, "Harvard, Rezi; pattern PD")
def lang_06(c, r):
    for text, line in prose(c):
        for m in RX_PASSIVE.finditer(text):
            if m.group(2).lower() not in PASSIVE_ALLOW:
                r.hit("0.5", f"'{m.group()}' in '{start(text, 60)}'", f"'{m.group()}' is passive. Say who did it: start with the verb.", line)


@rule("LANG-07", "Consistent end punctuation", "wording", "low", 1, "project default")
def lang_07(c, r):
    bs = [b for e in c.res.experience for b in e.bullets]
    a = sum(1 for b in bs if b.ends_with_period)
    m = min(a, len(bs) - a)
    r.measured = f"{a} with a full stop, {len(bs) - a} without"
    if m > 2:
        r.fail(f"{a} bullets end with a full stop and {len(bs) - a} do not.", "Pick one style.")
    elif m > 0:
        r.warn(f"{a} bullets end with a full stop and {len(bs) - a} do not.", "Pick one style.")


@rule("WORD-06", "No contractions or slang", "wording", "low", 1, "Harvard; list PD")
def word_06(c, r):
    for text, line in prose(c):
        for m in RX_CONTRACTION.finditer(RX_PRONOUN_I.sub(" ", text)):
            r.hit("0.5", f"'{m.group()}'", f"Avoid '{m.group()}' in a resume.", line)


@rule("WORD-07", "One spelling variety", "wording", "low", 1, "project default")
def word_07(c, r):
    if c.res.derived["spelling_variety"] == "mixed":
        r.fail("The resume mixes British (-ise) and American (-ize) spelling.", "Use one spelling variety throughout.")


@rule("WORD-08", "Repeated words", "wording", "low", 2, "Enhancv; threshold PD")
def word_08(c, r):
    skill_tokens = {t.text for m in c.res.mentions for t in c.data.toks(m.surface)}
    counts, sample = Counter(), {}
    for ln in body_lines(c):
        for t in c.data.toks(mask_urls(ln.text)):
            w = t.text
            if len(w) >= 4 and w.isalpha() and w not in STOPWORDS and w not in skill_tokens:
                counts[stem(w)] += 1
                sample.setdefault(stem(w), w)
    limit = max(6, 0.015 * c.res.derived["word_count"])
    for s, n in sorted(counts.items(), key=lambda x: (-x[1], x[0])):
        if n > limit:
            r.hit("0.5", f"'{sample[s]}' appears {n} times", "Vary the wording.")


def casing_hits(res, data):
    """Yield (line, start, end, found, canonical) for technical terms written in the wrong casing."""
    for ln in res.lines:
        if ln.all_caps or ln.section == "contact":
            continue
        text = mask_urls(ln.text)
        toks = data.toks(text)
        for i, j, p in data.casing_trie.scan(toks):
            a, z = toks[i].start, toks[j - 1].end
            found, canon = ln.text[a:z], p["canonical"]
            if found == canon or found in CASING_TOLERATED.get(p["key"], ()):
                continue
            if found.lower() != canon.lower() and len(found) <= 3:
                continue
            if found.isupper() and len(found) > 4 and found.lower() == canon.lower():
                continue
            yield ln, a, z, found, canon


@rule("CASE-01", "Technical terms use official casing", "wording", "low", 3, "project default (dictionary)")
def case_01(c, r):
    seen = set()
    for ln, _a, _z, found, canon in casing_hits(c.res, c.data):
        if (found.lower(), canon) not in seen:
            seen.add((found.lower(), canon))
            r.hit("0.5", f"'{found}' should be '{canon}'", f"Write '{canon}', not '{found}'.", ln.index, found=found, canonical=canon)


@rule("CASE-02", "One casing per term", "wording", "low", 1, "project default")
def case_02(c, r):
    forms: dict[str, set[str]] = {}
    for m in c.res.mentions:
        if c.res.lines[m.line].all_caps:
            continue
        forms.setdefault(m.surface.lower(), set()).add(m.surface)
    for key, vs in sorted(forms.items()):
        if len(vs) > 1:
            a, b = sorted(vs)[:2]
            r.hit("0.5", f"'{a}' and '{b}' are both used", "Use one spelling.")


@rule("READ-01", "Summary readability", "wording", "info", 0, "project default")
def read_01(c, r):
    s = c.res.summary
    if s and ((s["flesch_reading_ease"] is not None and s["flesch_reading_ease"] < 30) or s["longest_sentence_words"] > 35):
        r.info(f"The summary is dense (reading ease {s['flesch_reading_ease']}; longest sentence {s['longest_sentence_words']} words).",
               "Shorter sentences scan faster.")

# --------------------------------------------------------------------------------------------- bullets


@rule("LEN-04", "Bullets per job", "bullets", "low", 4, "Rezi (3–6), Teal; costs PD")
def len_04(c, r):
    exp = c.res.experience
    latest = max(exp, key=lambda e: e.end.idx if e.end else -1, default=None)
    for e in exp:
        n = len(e.bullets)
        hi = 8 if e is latest else 6
        if n <= 1 or n > 8:
            r.hit("1.5", f"'{e.label}' has {n} bullet(s)", "Aim for 3 to 6 bullets per job.", e.header_lines[0])
        elif n == 2 or n > hi:
            r.hit("0.5", f"'{e.label}' has {n} bullets", "Aim for 3 to 6 bullets per job.", e.header_lines[0])


@rule("LEN-05", "Bullets per project", "bullets", "low", "1.5", "upper bound PD")
def len_05(c, r):
    for e in c.res.projects:
        n = len(e.bullets)
        if n < 2 or n > 4:
            r.hit("0.5", f"Project '{e.label}' has {n} bullet(s)", "Use 2 or 3 bullets, and name the technologies on the title line.",
                  e.header_lines[0] if e.header_lines else None)


@rule("LEN-06", "Bullet length in words", "bullets", "low", 5, "threshold PD")
def len_06(c, r):
    for b in c.res.bullets:
        w = b.word_count
        if w < 8 or w > 35:
            p = "0.75"
        elif w < 12 or w > 28:
            p = "0.25"
        else:
            continue
        r.hit(p, f"{w} words: '{start(b.text, 60)}'", "Aim for 12 to 28 words: enough to state action, method and result, short enough to scan.", b.line, bullet=b.id)


@rule("BUL-01", "Bullet length in lines", "bullets", "low", 2, "Zippia; costs PD")
def bul_01(c, r):
    for b in c.res.bullets:
        if b.rendered_lines >= 3:
            r.hit("0.75" if b.rendered_lines >= 4 else "0.25", f"{b.rendered_lines} lines: '{start(b.text, 60)}'", "Keep bullets to one or two lines.", b.line)


@rule("LEN-08", "Jobs are described in bullets", "bullets", "medium", 3, "SkillSyncer")
def len_08(c, r):
    for e in c.res.experience:
        body = [i for i in e.paragraph_lines if len(c.res.lines[i].text.split()) > 6]
        if (not e.bullets and body) or len(body) > 3:
            r.hit("1.5", f"'{e.label}' is written as a paragraph", "Break it into bullets, one achievement each.", e.header_lines[0])


@rule("BUL-02", "The latest job has the most detail", "bullets", "low", 1, "Teal")
def bul_02(c, r):
    dated = [e for e in c.res.experience if e.end]
    if len(dated) < 2:
        return
    latest = max(dated, key=lambda e: e.end.idx)
    older = max((e for e in dated if e is not latest), key=lambda e: len(e.bullets))
    if len(latest.bullets) < len(older.bullets):
        r.fail(f"Your most recent job has {len(latest.bullets)} bullets and '{older.label}' has {len(older.bullets)}.",
               "Give the most detail to the most recent role.")


@rule("BUL-03", "Lead with the strongest bullet", "bullets", "low", "1.5", "project default")
def bul_03(c, r):
    for e in c.res.experience:
        if len(e.bullets) >= 3 and any(b.metric_weight for b in e.bullets) and not e.bullets[0].metric_weight:
            r.hit("0.5", f"In '{e.label}', the first bullet has no number", "Move a quantified bullet to the top.", e.bullets[0].line, entry=e.id)


@rule("BUL-04", "No trailing 'etc.'", "bullets", "low", 1, "Harvard; pattern PD")
def bul_04(c, r):
    for b in c.res.bullets:
        if re.search(r"(?i)\betc\b\.?|\band (so on|more|others)\s*\.?$", b.text):
            r.hit("0.5", f"'{start(b.text, 70)}'", "Replace 'etc.' with the specific items, or end the list.", b.line, bullet=b.id)


@rule("BUL-05", "Bullets do not restate the title", "bullets", "low", 1, "Boston University")
def bul_05(c, r):
    for e in c.res.experience:
        want = {w for w in re.findall(r"[a-z]+", (e.title or "").lower()) if w not in STOPWORDS}
        if len(want) < 2:
            continue
        for b in e.bullets:
            if want <= set(re.findall(r"[a-z]+", b.text.lower())[:8]):
                r.hit("0.5", f"'{start(b.text, 60)}'", "This bullet repeats your job title. Use the space for what you achieved.", b.line)


@rule("BUL-06", "No run-on bullets", "bullets", "low", 1, "project default")
def bul_06(c, r):
    for b in c.res.bullets:
        if b.text.count(",") > 3 or len(re.findall(r"\band\b", b.text, re.I)) > 2:
            r.hit("0.25", f"'{start(b.text, 70)}'", "This bullet strings several ideas together. Split it in two.", b.line)

# ---------------------------------------------------------------------------------------------- length


@rule("LEN-01", "Page count", "length", "medium", 5, "MIT, India guides, IIT Guwahati")
def len_01(c, r):
    n = c.lay["page_count"]
    if not n or c.kind == "txt":
        return r.skipped("Page count is not available for this input.")
    est = " (estimated from word count)" if c.lay["page_count_source"] == "estimated" else ""
    yrs = c.res.derived["total_experience_years"]
    r.measured, r.threshold = f"{n} page(s){est}", "1 page" if c.stage == "fresher" else "1–2 pages"
    if n >= 3:
        r.fail(f"The resume is {n} pages{est}. With {yrs} years of experience, keep it to {'one page' if c.stage == 'fresher' else 'two pages'}.", "Cut older and weaker material.")
    elif n == 2 and c.stage == "fresher":
        msg = f"The resume is 2 pages{est}. With {yrs} years of experience, one page is expected."
        if c.cfg.param("LEN-01", "fresher_two_pages", "warn") == "fail":
            r.fail(msg, "Cut it to one page.")
        else:
            r.warn(msg, "Cut it to one page.")


@rule("LEN-03", "The last page is not nearly empty", "length", "low", 1, "project default")
def len_03(c, r):
    fill, pages = c.lay.get("last_page_fill"), c.lay.get("page_count") or 0
    if c.kind != "pdf" or pages < 2 or fill is None:
        return r.na("Applies to PDFs of two or more pages.")
    r.measured, r.threshold = f"{fill:.0%} of the last page", "≥ 33%"
    if fill < 1 / 3:
        r.warn(f"The last page is only {fill:.0%} full.", f"Cut back to {pages - 1} page{'s' if pages > 2 else ''} or fill the page.")


@rule("LEN-02", "Word count", "length", "medium", 4, "vendor dataset (400–1000; best 475–600); 300 floor PD")
def len_02(c, r):
    n = c.res.derived["word_count"]
    p = lambda k, d: int(c.cfg.param("LEN-02", k, d))
    lo, hi, wlo, whi = p("pass_min", 400), p("pass_max", 1000), p("warn_min", 300), p("warn_max", 1600)
    r.measured, r.threshold = f"{n} words", f"{lo}–{hi} words"
    msg = f"The resume has {n} words; the target is {lo}–{hi}."
    fix = "Add detail to your most recent roles." if n < lo else "Cut older roles, long bullets and filler."
    if n < wlo or n > whi:
        r.fail(msg, fix)
    elif n < lo or n > hi:
        r.warn(msg, fix)


@rule("LEN-07", "Summary length", "length", "low", 2, "Jobscan, Coursera")
def len_07(c, r):
    s = c.res.summary
    if not s:
        return r.na("No summary.")
    w, n = s["word_count"], s["sentence_count"]
    r.measured, r.threshold = f"{w} words, {n} sentences", "40–80 words, 2–5 sentences"
    fix = "Aim for 40–80 words in 2 to 5 sentences."
    if w > 120 or s["line_count"] > 6:
        r.fail(f"The summary has {w} words in {n} sentences.", fix)
    elif not (40 <= w <= 80 and 2 <= n <= 5):
        r.warn(f"The summary has {w} words in {n} sentences.", fix)


@rule("LEN-09", "Number of skills listed", "length", "info", 0, "vendor dataset")
def len_09(c, r):
    s = c.res.skills_section
    if not s:
        return r.na("No skills section.")
    r.measured = f"{s['hard_count']} hard skills"
    if s["hard_count"] < 10 or s["hard_count"] > 20:
        r.info(f"{s['hard_count']} hard skills are listed. One vendor-reported dataset linked 15–20 skill keywords to more interviews; no other figure was found.")


@rule("SUM-01", "Summary has substance", "length", "low", "1.5", "project default")
def sum_01(c, r):
    s = c.res.summary
    if not s:
        return r.na("No summary.")
    missing = []
    if not has_headword(s["text"]):
        missing.append("your role")
    if not re.search(r"\d", s["text"]):
        missing.append("a number")
    if len({h["canonical"] for h in find_skills(s["text"], c.data) if h["type"] == "hard"}) < 2:
        missing.append("at least two key skills")
    for m in missing:
        r.hit("0.5", f"The summary lacks {m}", "State your role, years or level, two to four key skills and one number.", s["lines"][0])


@rule("SUM-02", "Summary is prose", "length", "low", "0.5", "SkillSyncer")
def sum_02(c, r):
    if c.res.summary and c.res.summary["has_bullets"]:
        r.fail("The summary is written as bullets.", "Write the summary as two to four sentences.")


@rule("SUM-03", "No objective-style phrasing", "length", "low", 1, "resumeadapter, Enhancv")
def sum_03(c, r):
    s = c.res.summary
    m = re.search(r"(?i)\b(seeking|looking for|to obtain|aspiring|wish to|desire to|opportunity to)\b", s["text"]) if s else None
    if m:
        msg, fix = f"'{m.group()}' is objective-style wording.", "Say what you offer, not what you want."
        r.info(msg, fix) if c.stage == "fresher" else r.fail(msg, fix)

# ----------------------------------------------------------------------------------------- conventions

ORDER = {
    "experienced": ["summary", "experience", "skills", "education", "projects", "certifications", "awards"],
    "fresher": ["summary", "education", "skills", "projects", "experience", "certifications", "awards"],
    "campus": ["summary", "education", "experience", "projects", "skills", "certifications", "awards", "declaration"],
}


@rule("SEC-03", "A summary for experienced candidates", "conventions", "low", 1, "Enhancv")
def sec_03(c, r):
    if c.stage == "experienced" and not c.res.has("summary"):
        r.fail("There is no summary section.", "Add a 2–4 sentence summary at the top. It is standard from about three years of experience.")


@rule("SEC-05", "Section order", "conventions", "low", 2, "India guides, Harvard")
def sec_05(c, r):
    expected = ORDER["campus" if c.cfg.region == "india_campus" else c.stage]
    found = []
    for s in c.res.sections:
        if s["type"] in expected and s["type"] not in found:
            found.append(s["type"])
    want = [t for t in expected if t in found]
    alt = list(want)
    if c.stage == "experienced" and "skills" in alt and "education" in alt:
        i, j = alt.index("skills"), alt.index("education")
        alt[i], alt[j] = alt[j], alt[i]
    if c.cfg.region == "india_campus" and "experience" in alt and "projects" in alt:
        i, j = alt.index("experience"), alt.index("projects")
        alt[i], alt[j] = alt[j], alt[i]
    if found not in (want, alt):
        r.fail(f"Sections are ordered {', '.join(found)}.", f"For your profile the usual order is {', '.join(want)}.")


@rule("SEC-08", "No boilerplate", "conventions", "low", 2, "MIT, Harvard")
def sec_08(c, r):
    for ln in c.res.lines:
        m = RX_REFERENCES.search(ln.text)
        if m:
            r.hit(1, f"'{m.group()}'", f"Remove '{m.group()}'. It adds nothing and uses space.", ln.index, kind="references")
    if c.res.lines and re.fullmatch(r"(?i)\s*(resume|résumé|curriculum vitae|cv|bio-?data)\s*", c.res.lines[0].text):
        r.hit(1, f"The first line is '{c.res.lines[0].text}'", "Remove the title line; start with your name.", 0, kind="title")


@rule("CON-08", "Personal data that should be omitted", "conventions", "medium", 4, "India guides, MIT, Harvard, Textkernel")
def con_08(c, r):
    each, cap = c.cfg.param("CON-08", "points_each", 1), c.cfg.param("CON-08", "cap", 3)
    seen = set()
    for ln in c.res.lines:
        for m in RX_PERSONAL.finditer(ln.text):
            key = m.group(1).lower().rstrip(": ")
            if key not in seen:
                seen.add(key)
                r.hit(each, f"'{ln.text[:60]}'", f"Remove '{m.group(1).rstrip(': ')}'. It is not needed for private-sector or global applications and invites bias.", ln.index, field=key)
    r._hit = min(r._hit, type(r._hit)(str(cap)))


@rule("CON-16", "Identity numbers", "conventions", "medium", 3, "Textkernel")
def con_16(c, r):
    for ln in c.res.lines:
        m = RX_ID_NUMBER.search(ln.text)
        if m:
            return r.fail(f"An identity document reference was found: '{m.group()}'.", "Never put identity document numbers on a resume.")


@rule("CON-09", "Photograph", "conventions", "high", 4, "MIT, Harvard, India guides, Greenhouse", geometry=True)
def con_09(c, r):
    if any(i["photo_like"] for i in c.lay["images"]):
        r.fail("A photo-like image was found at the top of the first page.",
               "Remove the photo. It is not expected for private-sector or global applications, and it is also a parsing hazard.")


@rule("CON-10", "Declaration block", "conventions", "low", 1, "India guides")
def con_10(c, r):
    if c.res.has("declaration") or RX_DECLARATION.search(c.res.text):
        r.fail("A declaration block was found.", "Remove the declaration and signature block. Modern India guides omit it; traditional formats still include it.")


@rule("CON-13", "No full street address", "conventions", "low", 1, "India guides, Enhancv")
def con_13(c, r):
    if c.res.contact["location_is_street_address"]:
        r.fail("A full street address was found in the contact lines.", "Give only city and state or country.")


@rule("EDU-01", "Grade shows its scale", "conventions", "low", "0.5", "India guides")
def edu_01(c, r):
    for e in c.res.education:
        if e.grade and e.grade["kind"] in ("cgpa", "gpa") and not e.grade["scale"]:
            return r.fail(f"'{e.grade['raw']}' has no scale.", "Write the scale: 'CGPA: 8.2/10'.")


@rule("EDU-03", "Degree is recognisable", "conventions", "low", 1, "method PD")
def edu_03(c, r):
    for e in c.res.education:
        if not e.degree_canonical:
            r.hit("0.5", f"'{e.header_text[:60]}' was not recognised as a degree",
                  "Write it in a standard form, ideally full name and abbreviation: 'Bachelor of Technology (B.Tech)'.", e.header_lines[0])


@rule("LINK-01", "Link hygiene", "conventions", "low", 1, "project default")
def link_01(c, r):
    for l in c.res.contact["links"]:
        host = re.sub(r"(?i)^https?://(www\.)?", "", l["url"]).split("/")[0].lower()
        problem = "it is a shortened link" if host in SHORTENERS else "it uses http://" if l["url"].lower().startswith("http://") else \
            "it looks broken across a line" if l["url"].endswith("-") else None
        if problem:
            r.hit("0.5", f"Link '{l['url']}': {problem}", "Write the full, direct https address on one line.", l.get("line"))


@rule("SKL-01", "Skills are grouped", "conventions", "low", 1, "Rezi")
def skl_01(c, r):
    s = c.res.skills_section
    if s and s["hard_count"] > 10 and s["labelled_groups"] < 2:
        r.fail(f"{s['hard_count']} skills are listed without groups.", "Group the skills under labels: 'Languages:', 'Frameworks:', 'Databases:', 'Cloud & DevOps:', 'Tools:'.")


@rule("SKL-03", "Few bare soft skills", "conventions", "low", 1, "threshold PD")
def skl_03(c, r):
    s = c.res.skills_section
    if s and s["soft_count"] > 3:
        r.fail(f"{s['soft_count']} soft skills are listed bare ({', '.join(s['soft_items'][:6])}).", "Show them through results in your bullets instead.")


@rule("SKL-04", "No self-ratings", "conventions", "low", 1, "Jobscan")
def skl_04(c, r):
    for s in c.res.sections:
        if s["type"] == "skills":
            for i in s["content_lines"]:
                m = RX_SELF_RATING.search(c.res.lines[i].text)
                if m:
                    return r.fail(f"A self-rating was found: '{m.group()}'.", "Remove ratings. If level matters, state it in words: 'Java (Expert)'.")


@rule("SKL-05", "Claimed soft skills are shown", "conventions", "low", 1, "mapping PD")
def skl_05(c, r):
    s = c.res.skills_section
    if not s:
        return
    openers = {b.canonical_verb for b in c.res.bullets if b.canonical_verb}
    for name in s["soft_items"]:
        verbs = SOFT_EVIDENCE.get(name.lower())
        if verbs and not (openers & set(verbs)):
            r.hit("0.5", f"'{name}' is listed but no bullet shows it", f"Add a bullet that starts with a verb such as {', '.join(v.capitalize() for v in verbs[:3])}.")


@rule("QUANT-06", "Numbers written as digits", "conventions", "info", 0, "project default")
def quant_06(c, r):
    for b in c.res.bullets:
        if b.metrics and b.metric_weight < 1:
            r.note(f"'{b.metrics[0]['text']}' in '{start(b.text, 50)}'", "Write the number as a digit. Digits are easier to spot.", b.line)

# ------------------------------------------------------------------------------------------- integrity


@rule("STUFF-01", "Hidden text", "integrity", "critical", 10, "Fortune, Built In; tests PD")
def stuff_01(c, r):
    runs = [h for h in c.lay["hidden_text"] if len(h["text"].replace(" ", "")) >= 3]
    for h in runs[:20]:
        r.note(f"Hidden text ({h['reason'].replace('_', ' ')}): '{h['text'][:120]}'", "Remove it.")
    if runs:
        r.fail(f"Hidden text was found ({runs[0]['reason'].replace('_', ' ')}): '{runs[0]['text'][:80]}'.",
               "An ATS shows recruiters the underlying text, and hidden keywords get candidates rejected. Remove it.")


@rule("STUFF-02", "Keyword density", "integrity", "high", 5, "resume-job-alignment test; threshold PD")
def stuff_02(c, r):
    words = c.res.derived["word_count"] or 1
    mx = float(c.cfg.param("STUFF-02", "density_max", 0.03))
    for ev in sorted(c.res.skills.values(), key=lambda e: -e.count):
        if ev.type == "hard" and ev.count > 5 and ev.count / words > mx:
            return r.fail(f"'{ev.canonical}' appears {ev.count} times ({ev.count / words:.1%} of all words).",
                          "Repetition beyond a few mentions adds nothing in a presence-based search and reads as stuffing.")
    in_skills = sum(len(c.data.toks(m.surface)) for m in c.res.mentions if c.data.skills[m.canonical].type == "hard")
    if in_skills > 0.30 * max(len(c.res.tokens), 1):
        r.fail(f"Skill names make up {in_skills / len(c.res.tokens):.0%} of the resume's words.", "Describe what you did with the skills instead of listing them repeatedly.")


@rule("STUFF-03", "Text present but not visible when rendered", "integrity", "critical", 0, "project default")
def stuff_03(c, r):
    r.skipped("Reserved: it needs a page renderer, which this version does not include. Hidden text that can be measured is covered by STUFF-01.")


@rule("STUFF-04", "Instructions addressed to an AI", "integrity", "critical", 10, "Built In")
def stuff_04(c, r):
    hay = c.res.text + "\n" + "\n".join(h["text"] for h in c.lay["hidden_text"])
    m = RX_PROMPT_INJECTION.search(hay)
    if m:
        r.fail(f"The text '{m.group()}' looks like an instruction to an AI screener.", "Remove it.")


@rule("STUFF-05", "Keyword dumps", "integrity", "medium", 3, "project default")
def stuff_05(c, r):
    for ln in c.res.lines:
        if ln.section in ("skills", "contact"):
            continue
        items = [x for x in re.split(r"[,|]", ln.text) if x.strip()]
        if len(items) >= 15 and all(len(x.split()) <= 3 for x in items):
            r.hit("1.5", f"A block of {len(items)} keywords outside the Skills section", "Long keyword lists without context read as stuffing. Keep the skills you can evidence.", ln.index)
    s = c.res.skills_section
    if s and len(s["items"]) > 40:
        r.hit("1.5", f"The Skills section lists {len(s['items'])} items", "Keep the skills you can evidence; 15–20 is a common range.")


@rule("STUFF-06", "Text copied from the JD", "integrity", "high", 5, "project default", needs_jd=True)
def stuff_06(c, r):
    a = [t.text for t in c.res.tokens]
    b = [t.text for t in c.data.toks(c.jd.text)]
    grams_b = {tuple(b[i:i + 5]) for i in range(len(b) - 4)}
    grams_a = {tuple(a[i:i + 5]) for i in range(len(a) - 4)}
    share = len(grams_a & grams_b) / len(grams_a) if grams_a else 0
    longest, best_i = 0, 0
    pos_b: dict[str, list[int]] = {}
    for i, t in enumerate(b):
        pos_b.setdefault(t, []).append(i)
    prev: dict[int, int] = {}
    for i, t in enumerate(a):
        cur = {}
        for j in pos_b.get(t, []):
            cur[j] = prev.get(j - 1, 0) + 1
            if cur[j] > longest:
                longest, best_i = cur[j], i
        prev = cur
    r.measured = f"longest shared run {longest} words"
    text = " ".join(a[best_i - longest + 1:best_i + 1][:12])
    fix = "Use the JD's key terms, but describe your own work in your own words."
    if longest >= 25 or share > 0.20:
        r.fail(f"{longest} consecutive words match the JD: '{text}…'.", fix)
    elif longest >= 12:
        r.warn(f"{longest} consecutive words match the JD: '{text}…'.", fix)


@rule("STUFF-07", "Placeholder or fake data", "integrity", "high", 5, "Greenhouse")
def stuff_07(c, r):
    seen = set()
    for ln in c.res.lines:
        for m in RX_PLACEHOLDER.finditer(ln.text):
            if m.group().lower() not in seen:
                seen.add(m.group().lower())
                r.hit("2.5", f"'{m.group()}'", f"'{m.group()}' looks like template placeholder text. Replace it with real details.", ln.index)
