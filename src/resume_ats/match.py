"""Resume-vs-JD matching and the boolean search simulation (spec §6.5–§6.11)."""
from __future__ import annotations

import re
from datetime import date
from fractions import Fraction

from rapidfuzz import fuzz

from .config import Config, F
from .datafiles import LEVEL_RANK, DataBundle
from .models import Resume
from .parse_jd import JD, normalise_title
from .textutil import STOPWORDS, stem


class ResumeIndex:
    """Token views of the visible resume text used by every matcher."""

    def __init__(self, res: Resume, data: DataBundle):
        self.toks = [t.text for t in res.tokens]
        self.pos: dict[str, list[int]] = {}
        for i, t in enumerate(self.toks):
            self.pos.setdefault(t, []).append(i)
        self.stems = [stem(t) for t in self.toks]
        self.stem_pos: dict[str, list[int]] = {}
        for i, s in enumerate(self.stems):
            self.stem_pos.setdefault(s, []).append(i)
        stripped = re.sub(r"[:;.,\"'\-_&*]", " ", res.text.lower())
        self.ws = stripped.split()
        self.ws_pos: dict[str, list[int]] = {}
        for i, t in enumerate(self.ws):
            self.ws_pos.setdefault(t, []).append(i)

    def has_seq(self, seq: list[str], prefix_last: bool = False) -> bool:
        if not seq:
            return False
        if prefix_last and len(seq) == 1:
            return any(t.startswith(seq[0]) for t in self.pos)
        return any(self.toks[i:i + len(seq)] == seq for i in self.pos.get(seq[0], []))

    def has_ws_seq(self, seq: list[str], prefix: bool = False) -> bool:
        if not seq:
            return False
        if prefix and len(seq) == 1:
            return any(t.startswith(seq[0]) for t in self.ws_pos)
        return any(self.ws[i:i + len(seq)] == seq for i in self.ws_pos.get(seq[0], []))

    def stem_match(self, stems: list[str], window: int) -> bool:
        stems = [s for s in stems if s]
        if not stems:
            return False
        if len(stems) == 1:
            return stems[0] in self.stem_pos
        if any(s not in self.stem_pos for s in stems):
            return False
        for i in self.stem_pos[stems[0]]:
            lo, hi = max(0, i - window + 1), i + window
            if all(any(lo <= p < hi and abs(p - i) < window for p in self.stem_pos[s]) for s in stems[1:]):
                return True
        return False


def _content_stems(text: str, data: DataBundle) -> list[str]:
    return [stem(t.text) for t in data.toks(text) if t.text not in STOPWORDS]


def match_resume(res: Resume, jd: JD, data: DataBundle, cfg: Config, as_of: date, excluded: list[str]) -> dict:
    idx = ResumeIndex(res, data)
    credit = {k: F(v) for k, v in cfg.get("jd_match.credit").items()}
    window = int(cfg.get("matching.stem_window", 8))
    recent = int(cfg.get("matching.recent_months", 36))
    as_idx = as_of.year * 12 + as_of.month - 1
    excl = {e.casefold() for e in excluded}
    dict_tokens = {t for t in idx.pos if data.skill_trie.root.get(t)}

    def one(s: dict) -> dict:
        ev = res.skills.get(s["canonical"])
        sk = data.skills[s["canonical"]]
        out = {"canonical": s["canonical"], "type": s["type"], "requirement": s["requirement"],
               "jd_count": s["count"], "jd_surface": s["first_surface"], "jd_surfaces": s["surfaces"],
               "weight": s["weight"], "segment": s["segment"], "resume_count": 0, "status": "missing",
               "resume_surfaces": [], "evidence_level": None, "months_experience": None, "last_used": None,
               "is_recent": None, "possible_misspelling": None, "where": [], "category": sk.category,
               "excluded": s["canonical"].casefold() in excl, "min_years": s.get("min_years"),
               "alt_group": s.get("alt_group"), "alt_note": None}
        if ev:
            jd_seqs = {tuple(t.text for t in data.toks(x)) for x in s["surfaces"]}
            res_seqs = {tuple(t.text for t in data.toks(x)) for x in ev.surfaces}
            out.update(status="exact" if jd_seqs & res_seqs else "alias", resume_count=ev.count,
                       resume_surfaces=ev.surfaces, evidence_level=ev.evidence_level,
                       months_experience=ev.months_experience,
                       last_used=ev.last_used.label() if ev.last_used else None,
                       where=sorted(set(ev.entry_ids) | {x for x in ev.sections if x not in ("experience", "projects")}))
            if ev.evidence_level == "dated_role" and ev.last_used:
                out["is_recent"] = (as_idx - ev.last_used.idx) <= recent
        else:
            canon_toks = [t.text for t in data.toks(s["canonical"])]
            eligible = s["type"] == "soft" or (len(canon_toks) >= 2 and all(t.isalpha() and len(t) >= 4 for t in canon_toks))
            if eligible and any(idx.stem_match(_content_stems(surf, data), window) for surf in [s["canonical"], *s["surfaces"]]):
                out["status"] = "stem"
            elif len(canon_toks) == 1 and len(canon_toks[0]) >= 5 and s["type"] != "soft":
                best = (0, "")
                for t in sorted(idx.pos):
                    if len(t) >= 5 and t.isalpha() and t not in dict_tokens:
                        r = fuzz.ratio(canon_toks[0], t)
                        if r > best[0]:
                            best = (r, t)
                if best[0] >= int(cfg.get("matching.fuzzy_min_ratio", 90)):
                    out["possible_misspelling"] = best[1]
        out["credit"] = credit[out["status"]]
        return out

    skills = [one(s) for s in jd.skills + jd.certifications]
    soft = [one(s) for s in jd.soft_skills]

    # "AWS, Azure or GCP": one requirement, met by the best of the alternatives. The others stop counting.
    groups: dict[int, list[dict]] = {}
    for s in skills:
        if s["alt_group"] is not None and not s["excluded"]:
            groups.setdefault(s["alt_group"], []).append(s)
    for members in groups.values():
        if len(members) < 2:
            continue
        best = max(members, key=lambda s: (s["credit"], s["weight"]))      # ties: the first one the JD names
        names = ", ".join(s["jd_surface"] for s in members)
        best["weight"] = max(s["weight"] for s in members)
        if best["status"] == "missing":
            best["alt_note"] = f"The JD accepts any one of: {names}. Add the one you have."
        for s in members:
            if s is not best:
                s["excluded"] = True
                s["alt_note"] = f"Not counted: the JD accepts any one of {names}" + \
                    (f", and the resume has {best['jd_surface']}." if best["status"] != "missing" else f"; {best['jd_surface']} stands for the group.")

    keywords = []
    for k in jd.other_keywords:
        seq = k["term"].split()
        status = "exact" if idx.has_seq(seq) else ("stem" if idx.stem_match(k["stems"], window) else "missing")
        keywords.append({"term": k["term"], "count": k["count"], "weight": k["weight"], "status": status,
                         "credit": Fraction(1) if status == "exact" else credit[status],
                         "excluded": k["term"].casefold() in excl})

    # Title alignment (§6.9)
    title = {"jd_title": jd.title_raw, "jd_normalised": jd.title_normalised, "best_resume_title": None,
             "score": Fraction(0), "method": None, "applicable": bool(jd.title_normalised)}
    if jd.title_normalised:
        J = set(_content_stems(jd.title_normalised, data))
        cands = []
        if res.contact.get("headline"):
            cands.append((res.contact["headline"], True))
        latest = max(res.experience, key=lambda e: (e.end.idx if e.end else -1), default=None)
        for e in res.experience:
            if e.title:
                cands.append((e.title, e is latest))
        for raw, primary in cands:
            normed = normalise_title(raw)
            R = set(_content_stems(normed, data))
            if normed == jd.title_normalised:
                sc, method = Fraction(1), "equal"
            else:
                sc, method = (Fraction(len(J & R), len(J | R)) if (J | R) else Fraction(0)), "jaccard"
            if not primary:
                sc *= Fraction(9, 10)
            if sc > title["score"] or title["best_resume_title"] is None:
                title.update(best_resume_title=raw, score=sc, method=method)

    # Years (§8.3.4)
    d = res.derived
    match_months = F(d["total_experience_months"]) + cfg.f("experience.internship_factor") * d["internship_months"]
    years = {"required_min": jd.min_years, "resume_months": match_months, "applicable": jd.min_years is not None or bool(jd.per_skill_years),
             "overall_ratio": None, "per_skill_ratio": None, "per_skill": []}
    if jd.min_years is not None and jd.years_source_text != "largest per-skill figure":
        need = F(jd.min_years) * 12
        years["overall_ratio"] = Fraction(1) if need == 0 else min(Fraction(1), match_months / need)
    if jd.per_skill_years:
        ratios = []
        for canon, yrs in sorted(jd.per_skill_years.items()):
            ev = res.skills.get(canon)
            have = ev.months_experience if ev and ev.months_experience else 0
            r = min(Fraction(1), Fraction(have) / (F(yrs) * 12)) if yrs else Fraction(1)
            ratios.append(r)
            years["per_skill"].append({"skill": canon, "required_years": yrs, "have_months": have, "ratio": r})
        years["per_skill_ratio"] = sum(ratios) / len(ratios)
    blend = cfg.get("jd_match.experience_blend")
    if years["overall_ratio"] is not None and years["per_skill_ratio"] is not None:
        years["score"] = F(blend["overall"]) * years["overall_ratio"] + F(blend["per_skill"]) * years["per_skill_ratio"]
    else:
        years["score"] = years["overall_ratio"] if years["overall_ratio"] is not None else years["per_skill_ratio"]

    # Education (§8.3.5)
    edu = {"required_level": jd.degree_level, "resume_level": d.get("highest_level"), "applicable": jd.degree_level is not None,
           "level_score": Fraction(0), "field_score": Fraction(1), "fields": jd.degree_fields, "resume_field": None,
           "field_match": True}
    if jd.degree_level:
        have, need = LEVEL_RANK.get(d.get("highest_level") or "", 0), LEVEL_RANK[jd.degree_level]
        edu["level_score"] = Fraction(1) if have >= need else (F(cfg.get("jd_match.education.one_level_below")) if have == need - 1 and have else Fraction(0))
        fields = [e.field_of_study for e in res.education if e.field_of_study]
        edu["resume_field"] = fields[0] if fields else None
        if jd.degree_fields:
            want = {s for f in jd.degree_fields for s in _content_stems(f, data)}
            got = {s for f in fields for s in _content_stems(f, data)}
            got |= {s for e in res.education for s in _content_stems(e.header_text, data)}
            edu["field_match"] = bool(want & got)
            if not edu["field_match"]:
                edu["field_score"] = F(cfg.get("jd_match.education.field_mismatch"))
    edu["score"] = edu["level_score"] * edu["field_score"]

    return {"skills": skills, "soft_skills": soft, "other_keywords": keywords, "title": title, "years": years,
            "education": edu, "index": idx}


# ------------------------------------------------------------------------------- boolean search (§6.11)

class QueryError(ValueError):
    pass


def _lex(q: str) -> list[tuple[str, str]]:
    out, i = [], 0
    while i < len(q):
        c = q[i]
        if c.isspace():
            i += 1
        elif c in "()":
            out.append((c, c))
            i += 1
        elif c == '"':
            j = q.find('"', i + 1)
            if j < 0:
                raise QueryError("Unclosed quote")
            phrase = q[i + 1:j]
            if "*" in phrase:
                raise QueryError("A wildcard inside quotes is not supported")
            out.append(("PHRASE", phrase))
            i = j + 1
        else:
            j = i
            while j < len(q) and not q[j].isspace() and q[j] not in '()"':
                j += 1
            word = q[i:j]
            if word in ("AND", "OR", "NOT"):
                out.append((word, word))
            else:
                out.append(("TERM", word))
            i = j
    return out


def parse_query(q: str) -> tuple[dict, list[str]]:
    notes = []
    if re.search(r"[\u201c\u201d]", q):
        notes.append("Curly quotes are not recognised by ATS search; the phrase was searched as separate words.")
        q = re.sub(r"[\u201c\u201d]", " ", q)
    toks = _lex(q)
    kept = []
    for kind, val in toks:
        if kind == "TERM" and val in ("and", "or", "not"):
            notes.append(f"Lower-case '{val}' is not an operator and was ignored; write it in capitals.")
            continue
        if kind == "TERM" and val.endswith("*") and len(val.rstrip("*")) < 3:
            raise QueryError("A wildcard needs at least 3 characters before the *")
        kept.append((kind, val))
    pos = 0

    def peek():
        return kept[pos][0] if pos < len(kept) else None

    def or_expr():
        nonlocal pos
        node = and_expr()
        while peek() == "OR":
            pos += 1
            node = {"op": "OR", "args": [node, and_expr()]}
        return node

    def and_expr():
        nonlocal pos
        node = not_expr()
        while peek() in ("AND", "NOT", "TERM", "PHRASE", "("):
            if peek() == "AND":
                pos += 1
            node = {"op": "AND", "args": [node, not_expr()]}
        return node

    def not_expr():
        nonlocal pos
        if peek() == "NOT":
            pos += 1
            return {"op": "NOT", "args": [atom()]}
        return atom()

    def atom():
        nonlocal pos
        if pos >= len(kept):
            raise QueryError("The query ends unexpectedly")
        kind, val = kept[pos]
        pos += 1
        if kind == "(":
            node = or_expr()
            if peek() != ")":
                raise QueryError("Missing closing parenthesis")
            pos += 1
            return node
        if kind in ("TERM", "PHRASE"):
            return {"op": "LEAF", "text": val, "phrase": kind == "PHRASE", "wildcard": kind == "TERM" and val.endswith("*")}
        raise QueryError(f"Unexpected '{val}'")

    if not kept:
        raise QueryError("The query is empty")
    tree = or_expr()
    if pos != len(kept):
        raise QueryError(f"Unexpected '{kept[pos][1]}'")
    return tree, notes


def _leaf(leaf: dict, idx: ResumeIndex, data: DataBundle, mode: str) -> bool:
    text = leaf["text"].lower().rstrip("*")
    wild = leaf["wildcard"]
    if mode == "punct_stripped":
        seq = re.sub(r"[:;.,\"'\-_&*]", " ", text).split()
        if not leaf["phrase"] and len(seq) == 1 and (len(seq[0]) == 1 or seq[0] in ("no", "not", "the", "one", "and", "or")):
            return True
        return idx.has_ws_seq(seq, prefix=wild)
    seq = [t.text for t in data.toks(text)]
    if idx.has_seq(seq, prefix_last=wild):
        return True
    if mode == "related_terms" and not leaf["phrase"] and len(seq) == 1 and len(seq[0]) >= 6 and seq[0].isalpha():
        return any(t.startswith(seq[0][:6]) for t in idx.pos)
    return False


def _eval(node: dict, idx, data, mode: str) -> bool:
    if node["op"] == "LEAF":
        return _leaf(node, idx, data, mode)
    if node["op"] == "NOT":
        return not _eval(node["args"][0], idx, data, mode)
    vals = [_eval(a, idx, data, mode) for a in node["args"]]
    return all(vals) if node["op"] == "AND" else any(vals)


def _leaves(node: dict, negated: bool = False) -> list[dict]:
    if node["op"] == "LEAF":
        return [] if negated else [node]
    return [l for a in node["args"] for l in _leaves(a, negated or node["op"] == "NOT")]


MODES = ("literal", "punct_stripped", "related_terms")


def run_query(query: str, origin: str, idx: ResumeIndex, data: DataBundle) -> dict:
    out = {"query": query, "origin": origin, "parse_error": None, "notes": [], "result": None, "leaves": []}
    try:
        tree, notes = parse_query(query)
    except QueryError as exc:
        out["parse_error"] = str(exc)
        return out
    out["notes"] = notes
    out["result"] = {m: _eval(tree, idx, data, m) for m in MODES}
    seen = set()
    for leaf in _leaves(tree):
        key = (leaf["text"].lower(), leaf["phrase"])
        if key in seen:
            continue
        seen.add(key)
        out["leaves"].append({"term": leaf["text"], "is_phrase": leaf["phrase"], "is_wildcard": leaf["wildcard"],
                              **{m: _leaf(leaf, idx, data, m) for m in MODES}})
    return out


def _q(term: str) -> str:
    return f'"{term}"' if " " in term else term


def search_simulation(res: Resume, jd: JD | None, m: dict | None, data: DataBundle, user_queries: list[str],
                      idx: ResumeIndex | None = None) -> dict | None:
    idx = idx or ResumeIndex(res, data)
    queries: list[tuple[str, str, str]] = []
    if jd:
        main = [s["first_surface"] for s in jd.skills if s["requirement"] in ("required", "unspecified")]
        pref = [s["first_surface"] for s in jd.skills if s["requirement"] == "preferred"]
        t = jd.title_normalised
        if t:
            queries.append(("A1", f'"{t}"', "auto"))
            if len(main) >= 3:
                queries.append(("A2", f'"{t}" AND ' + " AND ".join(_q(s) for s in main[:3]), "auto"))
        if main:
            queries.append(("A3", " AND ".join(_q(s) for s in main[:5]), "auto"))
            for k, s in enumerate(main[:8], 1):
                queries.append((f"A4.{k}", _q(s), "auto"))
        if pref:
            queries.append(("A5", "(" + " OR ".join(_q(s) for s in pref[:6]) + ")", "auto"))
    for q in user_queries:
        if q.strip():
            queries.append(("U", q.strip(), "user"))
    if not queries:
        return None
    results = []
    for qid, q, origin in queries:
        r = run_query(q, origin, idx, data)
        r["id"] = qid
        results.append(r)
    table: dict[str, dict] = {}
    for r in results:
        if r["origin"] == "auto":
            for leaf in r["leaves"]:
                table.setdefault(leaf["term"].lower(), leaf)
    found = sum(1 for l in table.values() if l["literal"])
    pairs = []
    source = [s["canonical"] for s in jd.skills] if jd else sorted(c for c, ev in res.skills.items() if ev.type == "hard")
    for canon in source:
        sk = data.skills[canon]
        forms = {canon, *sk.aliases}
        short = sorted({f for f in forms if " " not in f and len(f) <= 6 and
                        (f == canon and (canon.isupper() or re.search(r"[^A-Za-z0-9]", canon)) or
                         (f != canon and f.upper() == canon.upper() and canon.isupper()))}, key=len)
        if canon.isupper() and " " not in canon and len(canon) <= 6:
            short = [canon]
        longs = sorted((f for f in forms if len(f.split()) >= 2 and f.replace(" ", "").isalpha()), key=lambda f: (-len(f), f))
        if short and longs:
            sp = idx.has_seq([t.text for t in data.toks(short[0])])
            present_long = next((f for f in longs if idx.has_seq([t.text for t in data.toks(f)])), None)
            pairs.append({"canonical": canon, "short_form": short[0], "long_form": present_long or longs[0],
                          "short_present": sp, "long_present": present_long is not None})
    return {"queries": results, "term_table": sorted(table.values(), key=lambda l: l["term"].lower()),
            "literal_hit_rate": f"{found / len(table):.2f}" if table else None, "acronym_pairs": pairs}
