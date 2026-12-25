"""Dictionary skill detection with context rules for ambiguous names (spec §6.3–§6.4)."""
from __future__ import annotations

import re

from .datafiles import DataBundle

DEFAULT_CUES = frozenset("programming language languages developer development coding scripting framework".split())
RX_URLISH = re.compile(r"(?i)\b[\w.+-]+@[\w-]+\.[\w.-]+|(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|in|io|org|net|dev|me|ai|co)(?:/\S*)?")


def mask_urls(text: str) -> str:
    return RX_URLISH.sub(lambda m: " " * len(m.group()), text)


def _list_context(text: str, start: int, end: int) -> bool:
    before = text[:start].rstrip()
    after = text[end:].lstrip()
    ok_before = not before or before[-1] in ",|/;(:•"
    ok_after = not after or after[0] in ",|/;)."
    return ok_before and ok_after and sum(text.count(c) for c in ",|/;") >= 2


# A longer name usually evidences the shorter one inside it ("AWS Lambda" shows AWS). These pairs are different things.
NOT_IMPLIED = {("React Native", "React"), ("Objective-C", "C"), ("SQL Injection", "SQL"), ("Ant Design", "Ant"),
               ("Hadoop YARN", "Yarn"), ("Looker Studio", "Looker")}


def find_skills(text: str, data: DataBundle, *, trusted: bool = False) -> list[dict]:
    """Return accepted skill mentions in `text`, in order.

    `trusted` marks text where ambiguous names are expected (a Skills section, a short JD requirement bullet).
    """
    masked = mask_urls(text)
    toks = data.toks(masked)
    hits = []
    for i, j, p in data.skill_trie.scan(toks):
        sk = data.skills[p["canonical"]]
        start, end = toks[i].start, toks[j - 1].end
        hits.append({"canonical": sk.canonical, "type": sk.type, "surface": text[start:end],
                     "surface_key": p["surface"], "kind": p["kind"], "start": start, "end": end,
                     "ti": i, "tj": j, "amb": p["surface"] in sk.ambiguous, "skill": sk})
    # A longer match also evidences the unambiguous skills nested inside it ("AWS EC2" evidences "AWS").
    for h in list(hits):
        for i in range(h["ti"], h["tj"]):
            for j in range(i + 1, h["tj"] + 1):
                if (i, j) == (h["ti"], h["tj"]):
                    continue
                node = data.skill_trie.root
                for t in toks[i:j]:
                    node = node.get(t.text)
                    if node is None:
                        break
                p = node.get("\0") if node else None
                if p and p["canonical"] != h["canonical"] and (h["canonical"], p["canonical"]) not in NOT_IMPLIED:
                    sk = data.skills[p["canonical"]]
                    if p["surface"] in sk.ambiguous or sk.type == "soft":
                        continue
                    hits.append({"canonical": sk.canonical, "type": sk.type, "surface": text[toks[i].start:toks[j - 1].end],
                                 "surface_key": p["surface"], "kind": p["kind"], "start": toks[i].start,
                                 "end": toks[j - 1].end, "ti": i, "tj": j, "amb": False, "skill": sk, "nested": True})
    hits.sort(key=lambda h: (h["start"], -h["end"]))
    firm = [h for h in hits if not h["amb"] and h["type"] != "soft"]
    firm_tok = {t for h in firm for t in range(h["ti"], h["tj"])}
    out = []
    for h in hits:
        if h["amb"]:
            sk, orig, key = h["skill"], h["surface"], h["surface_key"]
            casing = orig in (sk.canonical, sk.canonical.upper(), key.upper(), key.capitalize())
            if not casing and not (trusted and len(key) > 2):
                continue
            near = range(max(0, h["ti"] - 3), min(len(toks), h["tj"] + 3))
            cue = any(t in firm_tok or toks[t].text in DEFAULT_CUES or toks[t].text in sk.hints
                      for t in near if not (h["ti"] <= t < h["tj"]))
            if not (trusted or cue or _list_context(masked, h["start"], h["end"])):
                continue
        out.append({k: h[k] for k in ("canonical", "type", "surface", "kind", "start", "end", "ti", "tj")})
    return out
