"""Resume updating.

The updater works in two steps so that a human stays in control of every claim on the resume:

1. A *rewriter* proposes `Edit` objects. Each edit is small, explains itself and names the rule it fixes.
2. The caller chooses which edits to apply. `apply_edits` produces the updated lines, and the renderers
   turn those lines into a clean single-column .docx or plain text.

The built-in `DeterministicRewriter` only makes changes that cannot alter the facts: it reformats, removes
filler and normalises spelling. Anything that would add a claim (a missing JD skill, a new headline) is an
edit with `needs_confirmation=True` and is never selected by default.

The language-model agents in agents.py return the same `Edit` objects, so selection, application, rendering and
re-scoring are shared. They replace a whole bullet, so `payload["absorb"]` names its continuation lines, whose
text is now part of the first line.
"""
from __future__ import annotations

import hashlib
import io
import re
from dataclasses import asdict, dataclass, field
from typing import Protocol

from .datafiles import SKILL_GROUP_LABELS, DataBundle
from .dates import RX_RANGE
from .parse_resume import RX_BULLET, classify_opener
from .pipeline import Analysis
from .rules.quality import RX_DECLARATION, RX_PERSONAL, RX_REFERENCES, casing_hits
from .skills import find_skills

FILLER_SWAPS = {"in order to": "to", "so as to": "to", "in an effort to": "to", "as well as": "and",
                "due to the fact that": "because", "with the help of": "using", "for the purpose of": "for",
                "with regard to": "on", "with respect to": "on", "in terms of": "in"}
TITLE_ABBR = {"sr": "Senior", "jr": "Junior", "mgr": "Manager", "asst": "Assistant", "assoc": "Associate",
              "engr": "Engineer", "exec": "Executive", "mktg": "Marketing", "mgmt": "Management"}
# Phrases where "X-ing something" was the candidate's own work, so the verb can lead the bullet.
OWNED = ("responsible for", "duties include", "duties included", "tasked with", "in charge of", "charged with",
         "assigned to", "entrusted with", "worked on", "work on", "working on", "was responsible for",
         "had to", "able to", "ability to", "job involved", "focused on", "took part in")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


@dataclass
class Edit:
    id: str
    kind: str                       # replace | delete_line | add_skill | insert_line
    category: str                   # wording | formatting | cleanup | keywords | ai
    rule_id: str
    title: str
    reason: str
    line: int | None = None
    start: int | None = None
    end: int | None = None
    before: str = ""
    after: str = ""
    choices: list[str] = field(default_factory=list)
    selected: bool = True
    needs_confirmation: bool = False
    context: str = ""
    payload: dict = field(default_factory=dict)
    source: str = "deterministic"

    def public(self) -> dict:
        d = asdict(self)
        d.pop("payload")
        d["group"] = self.payload.get("group")
        d["gain"] = self.payload.get("gain")
        return d


class Rewriter(Protocol):
    name: str

    def propose(self, a: Analysis, data: DataBundle) -> list[Edit]: ...


def _eid(*parts) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:10]


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


class DeterministicRewriter:
    name = "deterministic"

    def propose(self, a: Analysis, data: DataBundle) -> list[Edit]:
        res, cfg = a.res, a.cfg
        lines = res.lines
        edits: list[Edit] = []

        def rep(line, start, end, after, rule_id, title, reason, category="wording", **kw):
            before = lines[line].text[start:end]
            if before == after:
                return
            edits.append(Edit(id=_eid("r", rule_id, line, start, end, after), kind="replace", category=category,
                              rule_id=rule_id, title=title, reason=reason, line=line, start=start, end=end,
                              before=before, after=after, context=lines[line].text, **kw))

        def delete(line, rule_id, title, reason, **kw):
            edits.append(Edit(id=_eid("d", rule_id, line), kind="delete_line", category="cleanup", rule_id=rule_id,
                              title=title, reason=reason, line=line, before=lines[line].text, after="",
                              context=lines[line].text, **kw))

        entries = {e.id: e for e in res.experience + res.projects}

        # ---- bullet openers
        for b in res.bullets:
            ln = lines[b.line]
            off = len(ln.text) - len(ln.text.lstrip())
            m = RX_BULLET.match(ln.text)
            off = m.end() if m and ln.is_bullet else off
            off += len(ln.text[off:]) - len(ln.text[off:].lstrip())
            body = ln.text[off:]
            toks = data.toks(body)
            if not toks:
                continue
            entry = entries.get(b.entry_id or "")
            current = bool(entry and entry.is_current)
            op = classify_opener(body, data)
            first = toks[0]
            if first.text in ("i", "we") and len(toks) > 1:
                nxt = toks[1]
                rep(b.line, off, off + nxt.end, _cap(body[nxt.start:nxt.end]), "LANG-01", "Drop the pronoun",
                    f"Resumes are written without '{body[first.start:first.end]}'.")
                continue
            if op["adverb"] and len(toks) > 1:
                nxt = toks[1]
                rep(b.line, off, off + nxt.end, _cap(body[nxt.start:nxt.end]), "VERB-01", "Start with the verb",
                    f"'{op['adverb'].capitalize()}' adds nothing; the result should show the success.")
                continue
            weak = data.weak_trie.match_at(toks, 0)
            if op["klass"] == "weak_phrase" and weak:
                j, item = weak
                phrase = item["phrase"]
                nxt = toks[j] if j < len(toks) else None
                look = data.forms.get(nxt.text) if nxt else None
                if look and look[1] in ("gerund", "base") and nxt.text not in ("lead",):
                    verb = look[0]
                    owned = phrase in OWNED
                    rep(b.line, off, off + nxt.end, _cap(verb), "WORD-01", "Lead with the action verb",
                        f"'{_cap(phrase)}' describes a duty. '{_cap(verb)}' says what you did."
                        + ("" if owned else " Apply this only if you did the work yourself, not just assisted."),
                        selected=owned, needs_confirmation=not owned)
                else:
                    choices = [_cap(v) for v in item.get("replacements", [])][:5]
                    if choices and not item.get("weak_unless_metric"):
                        rep(b.line, off, off + toks[j - 1].end, choices[0], "WORD-01", "Replace the weak opener",
                            f"'{_cap(phrase)}' is a weak opener. Pick the verb that is true for what you did; "
                            "you may need to adjust the rest of the bullet.",
                            choices=choices, selected=False, needs_confirmation=True)
                continue
            if op["klass"] in ("verb_gerund", "verb_third_person") and op["verb"]:
                forms = data.verb_forms.get(op["verb"], {})
                new = forms.get("base", op["verb"]) if (current and op["klass"] == "verb_third_person") else op["verb"]
                rep(b.line, off, off + first.end, _cap(new), "VERB-02", "Use the plain verb",
                    f"Start with '{_cap(new)}', not '{body[:first.end]}'.")

        # ---- filler words, trailing "etc.", end punctuation
        prose_lines = {i for b in res.bullets for i in b.lines} | set(res.summary["lines"] if res.summary else [])
        for i in sorted(prose_lines):
            text = lines[i].text
            toks = data.toks(text)
            spans = [(s["start"], s["end"]) for s in find_skills(text, data)]
            for ti, tj, item in data.buzz_trie.scan(toks):
                if item.get("category") != "filler":
                    continue
                a0, z0 = toks[ti].start, toks[tj - 1].end
                if any(x <= a0 and z0 <= y for x, y in spans):
                    continue
                swap = FILLER_SWAPS.get(item["phrase"])
                if swap is not None:
                    rep(i, a0, z0, swap, "WORD-03", "Tighten the wording", f"'{item['phrase']}' can be '{swap}'.")
                elif " " not in item["phrase"] and item["phrase"].endswith("ly"):
                    z1 = z0 + 1 if text[z0:z0 + 1] == " " else z0
                    rep(i, a0, z1, "", "WORD-03", "Delete the filler word", f"'{item['phrase']}' is filler.")
            m = re.search(r"(?i),?\s*(?:and\s+)?\betc\b\.?\s*$", text)
            if m:
                rep(i, m.start(), len(text), "", "BUL-04",
                    "Remove 'etc.'", "End the list with the specific items instead of 'etc.'.")
        exp_b = [b for e in res.experience for b in e.bullets]
        with_dot = [b for b in exp_b if b.ends_with_period]
        if with_dot and len(with_dot) != len(exp_b):
            add_dot = len(with_dot) * 2 > len(exp_b)
            for b in exp_b:
                last = b.lines[-1]
                text = lines[last].text
                if add_dot and not b.ends_with_period and not re.search(r"\betc\.?$", text):
                    rep(last, len(text), len(text), ".", "LANG-07", "Consistent punctuation", "Most bullets end with a full stop.", category="formatting")
                elif not add_dot and b.ends_with_period and not re.search(r"\betc\.$", text):
                    rep(last, len(text.rstrip()) - 1, len(text), "", "LANG-07", "Consistent punctuation", "Most bullets have no full stop.", category="formatting")

        # ---- casing of technical terms
        for ln, a0, z0, found, canon in casing_hits(res, data):
            rep(ln.index, a0, z0, canon, "CASE-01", "Official casing", f"Write '{canon}', not '{found}'.", category="formatting")

        # ---- dates
        seen = set()
        for ym, i in res.all_dates:
            cls, raw = ym.format_class, ym.raw
            new = None
            if cls == "present_alt":
                new = "Present"
            elif cls in ("mon_dot_yyyy", "apostrophe_year"):
                new = f"{MONTHS[ym.month - 1]} {ym.year}"
            elif cls in ("m_yyyy", "mm_yyyy_alt"):
                new = f"{ym.month:02d}/{ym.year}"
            pos = lines[i].text.find(raw)
            if new and pos >= 0 and (i, pos) not in seen:
                seen.add((i, pos))
                rep(i, pos, pos + len(raw), new, "DATE-03" if cls == "present_alt" else "DATE-04", "Standard date form",
                    f"Parsers read '{new}' more reliably than '{raw}'.", category="formatting")

        # ---- headings, titles, phone, grade scale
        for s in res.sections:
            if s["heading_status"] in ("avoid", "contested") and not s["heading_inline"] and s["heading_line"] is not None \
                    and s["type"] not in ("references", "declaration", "contact", "other"):
                std = data.standard_heading.get(s["type"])
                old = lines[s["heading_line"]].text
                if std and not RX_REFERENCES.search(old):
                    new = std.upper() if lines[s["heading_line"]].all_caps else std
                    core = old.rstrip(": ")
                    rep(s["heading_line"], 0, len(core), new, "SEC-02", "Standard section heading",
                        f"'{core}' is not a label every parser recognises; '{new}' is.", category="formatting")
        for e in res.experience:
            if e.title and e.title_line is not None:
                text = lines[e.title_line].text
                pos = text.find(e.title)
                for m in re.finditer(r"(?i)\b(sr|jr|mgr|asst|assoc|engr|exec|mktg|mgmt)\b\.?", e.title):
                    if pos >= 0:
                        rep(e.title_line, pos + m.start(), pos + m.end(), TITLE_ABBR[m.group(1).lower()], "SEC-11",
                            "Spell out the title", "Abbreviated titles may not be recognised.", category="formatting")
        phones = res.contact["phones"]
        if phones and phones[0]["country"] == "IN" and not phones[0]["has_country_code"] and cfg.param("CON-04", "require_country_code", True):
            ph = phones[0]
            pos = lines[ph["line"]].text.find(ph["raw"])
            d = ph["digits"][-10:]
            if pos >= 0:
                rep(ph["line"], pos, pos + len(ph["raw"]), f"+91 {d[:5]} {d[5:]}", "CON-04", "Add the country code",
                    "Write the phone number with its country code.", category="formatting")
        for e in res.education:
            g = e.grade
            if g and g["kind"] == "cgpa" and not g["scale"] and 4 < g["value"] <= 10:
                for i in e.header_lines:
                    pos = lines[i].text.find(g["raw"])
                    if pos >= 0:
                        rep(i, pos + len(g["raw"]), pos + len(g["raw"]), "/10", "EDU-01", "Show the grade scale",
                            "A CGPA needs its scale to be read correctly.", category="formatting")
                        break

        # ---- boilerplate and personal data
        if lines and re.fullmatch(r"(?i)\s*(resume|résumé|curriculum vitae|cv|bio-?data)\s*", lines[0].text):
            delete(0, "SEC-08", "Remove the title line", "Start with your name; a parser expects the name on the first line.")
        for ln in lines:
            if RX_REFERENCES.search(ln.text):
                delete(ln.index, "SEC-08", "Remove boilerplate", "'References available on request' adds nothing.")
        if cfg.region != "india_campus":
            for s in res.sections:
                if s["type"] == "declaration":
                    for i in range(s["first_line"], s["last_line"] + 1):
                        if not RX_REFERENCES.search(lines[i].text):
                            delete(i, "CON-10", "Remove the declaration", "Modern India guides omit the declaration block.")
            removed = set()
            for ln in lines:
                if ln.section != "declaration" and RX_DECLARATION.search(ln.text):
                    delete(ln.index, "CON-10", "Remove the declaration", "Modern India guides omit the declaration block.")
                elif RX_PERSONAL.search(ln.text) and len(ln.text.split()) <= 10:
                    removed.add(ln.index)
                    delete(ln.index, "CON-08", "Remove personal data",
                           "Date of birth, marital status and similar details are not needed for private-sector or global applications.")
            for s in res.sections:
                if s["type"] == "personal_details" and s["heading_line"] is not None and s["content_lines"] \
                        and all(i in removed for i in s["content_lines"]):
                    delete(s["heading_line"], "CON-08", "Remove the empty heading", "Its content was removed.")

        # ---- JD: use the JD's own spelling, then offer the missing terms
        if a.match:
            for s in a.match["skills"]:
                if s["status"] == "alias" and not s["excluded"]:
                    target = s["jd_surface"]
                    done = False
                    for mm in res.mentions:
                        if mm.canonical != s["canonical"] or done:
                            continue
                        cands = [mm.line] + next((b.lines for b in res.bullets if b.line == mm.line), [])
                        for i in cands:
                            pos = lines[i].text.find(mm.surface)
                            a_, b_ = mm.surface.lower(), target.lower()
                            if a_ in b_ or b_ in a_:        # one already contains the other: nothing a search would miss
                                continue
                            if pos >= 0 and lines[i].section != "contact":
                                rep(i, pos, pos + len(mm.surface), target, "JDM-04", "Use the JD's spelling",
                                    f"The JD writes '{target}'; a literal search does not know '{mm.surface}' is the same. "
                                    "Tick this only if the two mean the same thing in your case.",
                                    category="keywords", selected=False, needs_confirmation=True)
                                done = True
                                break
            gains = {k["canonical"]: k["gain"] for k in (a.report.get("keyword_table") or [])}
            for s in a.match["skills"]:
                if s["status"] == "missing" and not s["excluded"]:
                    group = SKILL_GROUP_LABELS.get(s["category"], "Skills")
                    name = s["jd_surface"] if any(ch.isupper() for ch in s["jd_surface"]) else s["jd_surface"].title()
                    edits.append(Edit(
                        id=_eid("s", s["canonical"]), kind="add_skill", category="keywords",
                        rule_id="JDM-01" if s["requirement"] != "preferred" else "JDM-02",
                        title=f"Add '{name}' to Skills",
                        reason=f"The JD asks for it ({s['requirement']}). Tick this only if you really have the skill, "
                               "then also mention it in a bullet under the job where you used it.",
                        after=name, selected=False, needs_confirmation=True,
                        payload={"group": group, "gain": gains.get(s["canonical"]), "canonical": s["canonical"]}))
            t = a.match["title"]
            if t["applicable"] and t["score"] < 1 and a.jd.title_normalised and res.contact.get("name_line") is not None:
                title = " ".join(w if w.isupper() else w.capitalize() for w in a.jd.title_normalised.split())
                if res.contact.get("headline_line") is not None:
                    i = res.contact["headline_line"]
                    edits.append(Edit(id=_eid("h", title), kind="replace", category="keywords", rule_id="JDM-07",
                                      title="Use the JD's title as your headline",
                                      reason="Recruiters search for the exact title. Apply only if it describes your work accurately.",
                                      line=i, start=0, end=len(lines[i].text), before=lines[i].text, after=title,
                                      context=lines[i].text, selected=False, needs_confirmation=True))
                else:
                    edits.append(Edit(id=_eid("h", title), kind="insert_line", category="keywords", rule_id="JDM-07",
                                      title="Add the JD's title as your headline",
                                      reason="Recruiters search for the exact title. Apply only if it describes your work accurately.",
                                      line=res.contact["name_line"], after=title, selected=False, needs_confirmation=True))
        # One proposal per piece of text: an earlier, more specific edit wins over a later overlapping one.
        seen_ids, unique, spans = set(), [], {}
        for e in edits:
            if e.id in seen_ids:
                continue
            if e.kind == "replace":
                taken = spans.setdefault(e.line, [])
                if any(e.start < z and x < e.end for x, z in taken) or (e.start == e.end and (e.start, e.end) in taken):
                    continue
                taken.append((e.start, e.end))
            seen_ids.add(e.id)
            unique.append(e)
        return unique


REWRITERS: list[Rewriter] = [DeterministicRewriter()]


def propose_edits(a: Analysis, data: DataBundle) -> list[Edit]:
    if a.res is None:
        return []
    out: list[Edit] = []
    for rw in REWRITERS:
        for e in rw.propose(a, data):
            e.source = rw.name
            out.append(e)
    return out


# ------------------------------------------------------------------------------------------- applying

def _tidy(text: str) -> str:
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\s+([,.;:])", r"\1", text)
    text = re.sub(r"([,;:])\1+", r"\1", text)
    return re.sub(r",\s*\.", ".", text).strip()


def drop_superseded(edits: list[Edit], selected: set[str]) -> set[str]:
    """A chosen whole-line rewrite wins over the small edits on the same text. Returns the ids that still apply."""
    whole = [e for e in edits if e.id in selected and e.category == "ai"]
    covered = {i for e in whole for i in [e.line, *e.payload["absorb"]]}
    return {e.id for e in edits if e.id in selected and (e.category == "ai" or e.kind != "replace" or e.line not in covered)}


def apply_edits(a: Analysis, edits: list[Edit], selected: set[str], choices: dict[str, str] | None = None) -> list[dict]:
    """Apply the chosen edits and return output lines: {text, role, section, status, before, notes, src}."""
    choices = choices or {}
    res = a.res
    chosen = [e for e in edits if e.id in selected]
    by_line: dict[int, list[Edit]] = {}
    deleted, inserts = set(), {}
    for e in chosen:
        if e.kind == "replace":
            by_line.setdefault(e.line, []).append(e)
            deleted.update(e.payload.get("absorb", []))
        elif e.kind == "delete_line":
            deleted.add(e.line)
        elif e.kind == "insert_line":
            inserts.setdefault(e.line, []).append(e)
    out: list[dict] = []
    for ln in res.lines:
        text, notes = ln.text, []
        if ln.index in deleted:
            out.append({"text": "", "role": ln.role, "section": ln.section, "status": "deleted", "before": ln.text,
                        "notes": [e.title for e in chosen if (e.kind == "delete_line" and e.line == ln.index) or ln.index in e.payload.get("absorb", [])], "src": ln.index})
        else:
            taken: list[tuple[int, int]] = []
            for e in sorted(by_line.get(ln.index, []), key=lambda e: (-(e.end - e.start), e.start)):
                if any(e.start < z and x < e.end for x, z in taken) or (e.start == e.end and any(x == e.start for x, _ in taken)):
                    continue
                taken.append((e.start, e.end))
            for e in sorted(by_line.get(ln.index, []), key=lambda e: (-e.start, -e.end)):
                if (e.start, e.end) not in taken:
                    continue
                taken.remove((e.start, e.end))
                after = choices.get(e.id, e.after)
                if e.choices and after not in e.choices:
                    after = e.after
                text = text[:e.start] + after + text[e.end:]
                notes.append(e.title)
            if notes:
                text = _tidy(text)
                if ln.role in ("bullet", "heading"):
                    m = RX_BULLET.match(text) if ln.is_bullet else None
                    head = m.end() if m else 0
                    text = text[:head] + _cap(text[head:])
            out.append({"text": text, "role": ln.role, "section": ln.section,
                        "status": "changed" if text != ln.text else "same",
                        "before": next((e.before for e in by_line.get(ln.index, []) if e.payload.get("absorb")), ln.text), "notes": notes[::-1], "src": ln.index})
        for e in inserts.get(ln.index, []):
            out.append({"text": e.after, "role": "contact", "section": "contact", "status": "inserted", "before": "",
                        "notes": [e.title], "src": None})

    # Skills the user confirmed
    adds = [e for e in chosen if e.kind == "add_skill"]
    if adds:
        idx = [k for k, o in enumerate(out) if o["section"] == "skills" and o["role"] != "heading" and o["status"] != "deleted"]
        by_group: dict[str, list[str]] = {}
        for e in adds:
            by_group.setdefault(e.payload.get("group") or "Skills", []).append(e.after)
        if not idx:
            out.append({"text": "SKILLS", "role": "heading", "section": "skills", "status": "inserted", "before": "",
                        "notes": ["Added a Skills section"], "src": None})
            idx_insert = len(out)
        else:
            idx_insert = idx[-1] + 1
        labelled = {k: re.match(r"^\W*([^:]{1,40}):", out[k]["text"]) for k in idx}
        for group, names in by_group.items():
            key = group.lower().split()[0].rstrip("s")
            target = next((k for k in idx if labelled[k] and key in labelled[k].group(1).lower()), None)
            if target is None and idx and not any(labelled.values()):
                target = idx[-1]
            if target is not None:
                o = out[target]
                o["text"] = o["text"].rstrip(" .,;") + ", " + ", ".join(names)
                o["status"] = "changed" if o["status"] == "same" else o["status"]
                o["notes"] = o["notes"] + [f"Added {', '.join(names)}"]
            else:
                out.insert(idx_insert, {"text": f"{group}: {', '.join(names)}", "role": "paragraph", "section": "skills",
                                        "status": "inserted", "before": "", "notes": [f"Added {', '.join(names)}"], "src": None})
                idx_insert += 1
    return out


# ------------------------------------------------------------------------------------------ rendering

def _body(o: dict) -> tuple[bool, str]:
    m = RX_BULLET.match(o["text"])
    if o["role"] == "bullet" and m:
        return True, o["text"][m.end():].strip()
    if o["role"] == "bullet":
        return True, o["text"].strip()
    return False, o["text"].strip()


def _merged(out_lines: list[dict]) -> list[dict]:
    """Live lines with bullet continuations folded into their bullet."""
    items: list[dict] = []
    for o in out_lines:
        if o["status"] == "deleted" or not o["text"].strip():
            continue
        is_bullet, text = _body(o)
        status = o["status"] if o["status"] in ("changed", "inserted") else "same"
        was = _body({**o, "text": o.get("before") or ""})[1] if status == "changed" else "" if status == "inserted" else text
        if o["role"] == "bullet_continuation" and items and items[-1]["bullet"]:
            last = items[-1]
            last["text"] += " " + text
            last["before"] = (last["before"] + " " + was).strip()
            if status != "same" and last["status"] == "same":
                last["status"] = "changed"
            last["notes"] += [n for n in o.get("notes") or [] if n not in last["notes"]]
            continue
        # status, before and notes are for showing what changed on screen; the renderers ignore them
        items.append({"text": text, "bullet": is_bullet, "role": o["role"], "section": o["section"],
                      "status": status, "before": was, "notes": list(o.get("notes") or [])})
    return items


def laid_out(out_lines: list[dict], style=None) -> list[dict]:
    """The merged lines in the order the style asks for. A style moves whole sections; it never changes a line."""
    from .layout import reorder
    return reorder(_merged(out_lines), style)


def view_of(out_lines: list[dict], name_text: str | None, source_latex: str | None = None, style=None) -> dict:
    """What the resume viewer shows: the merged lines for the page preview, and the same resume as LaTeX and text."""
    from .latex import render_latex
    items = laid_out(out_lines, style)
    return {"name": name_text, "items": items, "latex": render_latex(items, name_text, style), "text": render_text(out_lines, style),
            "source_latex": source_latex, "style": style.public() if style else None}


def render_text(out_lines: list[dict], style=None) -> str:
    parts = []
    for it in laid_out(out_lines, style):
        if it["role"] == "heading":
            parts.append("")
            parts.append(it["text"].upper())
        else:
            parts.append(("• " if it["bullet"] else "") + it["text"])
    return "\n".join(parts).strip() + "\n"


def render_docx(out_lines: list[dict], name_text: str | None, style=None) -> bytes:
    """A clean single-column document: standard font, real bullets, no tables, text boxes or graphics.

    `style` (layout.Style) sets the font, sizes, margins, spacing, heading look and section order. Without one the
    plain defaults are used and the sections stay in the order of the resume.
    """
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt

    from .layout import Style
    st = style or Style()
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Inches(st.margin_in)
    sec.top_margin = sec.bottom_margin = Inches(st.margin_in if style else 0.7)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = st.font, Pt(st.body_pt)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), st.font)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.space_before = Pt(0)
    if st.line_spacing != 1.0:
        normal.paragraph_format.line_spacing = st.line_spacing
    if name_text:
        doc.core_properties.author = name_text
        doc.core_properties.title = f"{name_text} - Resume"
    width = sec.page_width - sec.left_margin - sec.right_margin
    items = laid_out(out_lines, style)
    name_done = False
    for it in items:
        text = it["text"]
        if it["role"] == "contact":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(text)
            if not name_done and (name_text is None or text.strip() == name_text.strip()):
                run.bold, run.font.size, name_done = True, Pt(st.body_pt + 7.5), True
                p.paragraph_format.space_after = Pt(2)
        elif it["role"] == "heading":
            p = doc.add_paragraph()
            p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(10), Pt(3)
            if style is None:
                shown = text
            elif st.heading_caps:
                shown = text.upper()
            else:
                shown = text.title() if text.isupper() else text
            run = p.add_run(shown)
            run.bold, run.font.size = True, Pt(st.body_pt + 1.5)
            if style is not None and st.heading_rule:           # a paragraph border, which is plain text formatting and not a drawing
                borders, bottom = OxmlElement("w:pBdr"), OxmlElement("w:bottom")
                for k, v in (("val", "single"), ("sz", "6"), ("space", "1"), ("color", "808080")):
                    bottom.set(qn("w:" + k), v)
                borders.append(bottom)
                p._p.get_or_add_pPr().append(borders)
        elif it["bullet"]:
            p = doc.add_paragraph(text, style="List Bullet")
            p.paragraph_format.space_after = Pt(1)
        elif it["role"] == "entry_header":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(5)
            m = RX_RANGE.search(text)
            if m and m.end() >= len(text.rstrip(" )")) - 1 and m.start() > 0:
                head = text[:m.start()].rstrip(" |,-(\u2013")
                p.paragraph_format.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT)
                p.add_run(head).bold = True
                p.add_run("\t" + m.group())
            else:
                p.add_run(text).bold = True
        else:
            doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def suggested_filename(name: str | None) -> str:
    parts = re.findall(r"[A-Za-z]+", name or "")
    return ("_".join(p.capitalize() for p in parts[:3]) + "_Resume") if parts else "Updated_Resume"
