# Verifies the data/ seed files. Usage: python verify_data.py <data_dir>
import json, os, re, sys
from collections import Counter, defaultdict
D = sys.argv[1]
errs, warns = [], []
def E(m): errs.append(m)
def W(m): warns.append(m)
def load(n):
    with open(os.path.join(D, n), encoding="utf-8") as f:
        return json.load(f)
def norm(s): return re.sub(r"[\s\-]+", " ", s.lower()).strip()
def dups(xs, key=lambda s: s.lower()):
    c = Counter(key(x) for x in xs); return sorted(k for k, v in c.items() if v > 1)
def is_sorted(xs): return list(xs) == sorted(xs, key=lambda s: (s.lower(), s))
def chk_list(name, xs, lower=True, normdup=False):
    if not isinstance(xs, list) or not all(isinstance(x, str) and x.strip() == x and x for x in xs):
        E(f"{name}: not a clean list of strings"); return
    d = dups(xs, norm if normdup else (lambda s: s.lower()))
    if d: E(f"{name}: duplicates {d}")
    if not is_sorted(xs): E(f"{name}: not sorted")
    if lower:
        bad = [x for x in xs if x != x.lower()]
        if bad: E(f"{name}: not lower-case {bad[:5]}")
FILES = ["action_verbs.json","weak_phrases.json","buzzwords.json","section_headings.json","skill_aliases.json",
         "soft_skills.json","tech_term_casing.json","ats_safe_fonts.json","degrees.json"]
data = {}
for f in FILES:
    try:
        data[f] = load(f)
        if data[f].get("version") != 1: E(f"{f}: version != 1")
    except Exception as ex:
        E(f"{f}: cannot load: {ex}")
if errs:
    print("\n".join(errs)); sys.exit(1)
print("== counts ==")
# 1 action verbs
av = data["action_verbs.json"]
CATS = ["leadership","technical","analysis","communication","creative","achievement","improvement","collaboration",
        "sales_customer","teaching_mentoring","financial","organisational","initiative"]
if list(av["categories"]) != CATS: E(f"action_verbs: categories {list(av['categories'])}")
allv = set()
for c, vs in av["categories"].items():
    chk_list(f"action_verbs.{c}", vs); allv |= set(vs)
    print(f"action_verbs.{c}: {len(vs)}")
lem = av["lemmas"]
print(f"action_verbs unique verbs: {len(allv)} (target 350+); lemmas: {len(lem)}; british_variants: {len(av.get('british_variants',{}))}")
if len(allv) < 350: E("action_verbs: fewer than 350 unique")
if set(lem) != allv: E(f"action_verbs: lemma keys != verbs; missing {sorted(allv-set(lem))[:5]} extra {sorted(set(lem)-allv)[:5]}")
if not is_sorted(list(lem)): E("action_verbs.lemmas not sorted")
for k, v in lem.items():
    if set(v) != {"base","present","gerund"} or not all(isinstance(x,str) and x for x in v.values()):
        E(f"lemma {k}: bad shape")
forms = defaultdict(set)
for k, v in lem.items():
    for f in {k, v["base"], v["present"], v["gerund"]}: forms[f].add(k)
amb = {f: sorted(ks) for f, ks in forms.items() if len(ks) > 1}
if amb: E(f"action_verbs: a surface form maps to >1 lemma: {amb}")
for k, v in av.get("british_variants", {}).items():
    if v["canonical"] not in lem: E(f"british variant {k}: unknown canonical")
    if k in forms: E(f"british variant {k} collides with a lemma form")
# 2 weak phrases
wp = data["weak_phrases.json"]["items"]
print(f"weak_phrases: {len(wp)} (target 60+); weak_unless_metric: {sum(i['weak_unless_metric'] for i in wp)}; by severity {dict(Counter(i['severity'] for i in wp))}")
if len(wp) < 60: E("weak_phrases < 60")
for i in wp:
    if not {"phrase","severity","replacements","weak_unless_metric"} <= set(i) or set(i) - {"phrase","severity","replacements","weak_unless_metric","note"}:
        E(f"weak_phrases: bad keys {i}")
    if i["severity"] not in ("high","medium","low"): E(f"weak: severity {i}")
    if not isinstance(i["weak_unless_metric"], bool): E(f"weak: bool {i}")
    if not i["replacements"] or len(set(i["replacements"])) != len(i["replacements"]): E(f"weak: replacements {i['phrase']}")
    for r in i["replacements"]:
        if r not in lem: E(f"weak: replacement '{r}' ({i['phrase']}) not an action verb")
chk_list("weak_phrases.phrase", [i["phrase"] for i in wp], normdup=True)
# 3 buzzwords
bz = data["buzzwords.json"]["items"]
print(f"buzzwords: {len(bz)} (target 120+); by category {dict(Counter(i['category'] for i in bz))}; by severity {dict(Counter(i['severity'] for i in bz))}")
if len(bz) < 120: E("buzzwords < 120")
for i in bz:
    if set(i) != {"phrase","category","severity"}: E(f"buzz: keys {i}")
    if i["category"] not in ("cliche","filler","vague_quantifier"): E(f"buzz: category {i}")
    if i["severity"] not in ("high","medium","low"): E(f"buzz: severity {i}")
chk_list("buzzwords.phrase", [i["phrase"] for i in bz], normdup=True)
# 4 sections
sh = data["section_headings.json"]["sections"]
KEYS = ["contact","summary","experience","education","skills","projects","certifications","awards","publications",
        "languages","volunteer","internships","positions_of_responsibility","extracurricular","interests","references","personal_details"]
if list(sh) != KEYS: E(f"section_headings keys {list(sh)}")
owner = defaultdict(set)
def hnorm(s): return re.sub(r"\s+", " ", s.lower().replace("&", "and")).strip()
for k, v in sh.items():
    if set(v) != {"standard","avoid"}: E(f"section {k}: keys")
    chk_list(f"section.{k}.standard", v["standard"]); chk_list(f"section.{k}.avoid", v["avoid"])
    for kind in ("standard","avoid"):
        for h in v[kind]: owner[h.lower()].add(f"{k}.{kind}")
    print(f"section_headings.{k}: standard {len(v['standard'])}, avoid {len(v['avoid'])}")
x = {h: sorted(o) for h, o in owner.items() if len(o) > 1}
if x: E(f"section_headings: heading in more than one list {x}")
print(f"section_headings total: {len(owner)}")
# 5 skills
sk = data["skill_aliases.json"]["skills"]
print(f"skill_aliases: {len(sk)} canonical (target 500+); aliases total {sum(len(s['aliases']) for s in sk)}; requires_context {sum(s['requires_context'] for s in sk)}")
if len(sk) < 500: E("skills < 500")
for c, n in sorted(Counter(s["category"] for s in sk).items()): print(f"  skill category {c}: {n}")
d = dups([s["canonical"] for s in sk])
if d: E(f"skills: duplicate canonical {d}")
if [s["canonical"] for s in sk] != sorted((s["canonical"] for s in sk), key=lambda s: (s.lower(), s)): E("skills not sorted")
amap = defaultdict(set)
for s in sk:
    req = {"canonical","aliases","type","category","requires_context"}
    if not req <= set(s) or set(s) - req - {"context_hint","ambiguous_aliases"}: E(f"skill keys {s['canonical']}")
    if s["type"] not in ("hard","soft"): E(f"skill type {s['canonical']}")
    if not isinstance(s["requires_context"], bool): E(f"skill bool {s['canonical']}")
    chk_list(f"skill[{s['canonical']}].aliases", s["aliases"])
    if s["canonical"].lower() not in s["aliases"]: E(f"skill {s['canonical']}: canonical not in aliases")
    if s["requires_context"]:
        if not s.get("context_hint") or not s.get("ambiguous_aliases"): E(f"skill {s['canonical']}: context fields missing")
        if not set(s.get("ambiguous_aliases", [])) <= set(s["aliases"]): E(f"skill {s['canonical']}: ambiguous alias not in aliases")
    elif "context_hint" in s or "ambiguous_aliases" in s: E(f"skill {s['canonical']}: context fields without requires_context")
    for a in s["aliases"]: amap[a.lower()].add(s["canonical"])
col = {a: sorted(c) for a, c in amap.items() if len(c) > 1}
if col:
    E(f"skills: {len(col)} alias collisions")
    for a, c in sorted(col.items()): print(f"  COLLISION '{a}' -> {c}")
nmap = defaultdict(set)
for s_ in sk:
    for a_ in s_["aliases"]: nmap[re.sub(r"[\s\-\.]+", "", a_)].add(s_["canonical"])
ncol = {a_: sorted(c) for a_, c in nmap.items() if len(c) > 1}
if ncol: E(f"skills: alias collisions after removing spaces/hyphens/dots: {ncol}")
for t in ["c","r","go","spark","swift","rust","excel","word","access"]:
    hit = [s for s in sk if t in s.get("ambiguous_aliases", [])]
    if len(hit) != 1: E(f"skills: ambiguous token '{t}' not flagged exactly once")
# 6 soft
so = data["soft_skills.json"]["skills"]
print(f"soft_skills: {len(so)} (target 80+)")
if len(so) < 80: E("soft < 80")
chk_list("soft_skills", so, normdup=True)
x = sorted(set(so) & set(amap))
if x: E(f"soft skill also a hard-skill alias: {x}")
# 7 casing
tc = data["tech_term_casing.json"]["terms"]
print(f"tech_term_casing: {len(tc)} (target 200+)")
if len(tc) < 200: E("casing < 200")
if list(tc) != sorted(tc): E("casing not sorted")
for k, v in tc.items():
    if k != k.lower() or not v: E(f"casing key {k}")
# 8 fonts
fo = data["ats_safe_fonts.json"]
chk_list("fonts", fo["fonts"]); chk_list("risky", fo["risky"])
x = sorted(set(fo["fonts"]) & set(fo["risky"]))
if x: E(f"font in both lists {x}")
print(f"ats_safe_fonts: fonts {len(fo['fonts'])}, risky {len(fo['risky'])}")
# 9 degrees
dg = data["degrees.json"]["degrees"]
print(f"degrees: {len(dg)} canonical; aliases {sum(len(x['aliases']) for x in dg)}; by level {dict(Counter(x['level'] for x in dg))}")
dmap = defaultdict(set)
LV = {"secondary","higher_secondary","diploma","bachelor","master","doctorate"}
if {x["level"] for x in dg} != LV: E("degrees: not all levels present")
if dups([x["canonical"] for x in dg]): E("degrees dup canonical")
if [x["canonical"] for x in dg] != sorted((x["canonical"] for x in dg), key=str.lower): E("degrees not sorted")
for x in dg:
    if set(x) != {"canonical","aliases","level"} or x["level"] not in LV: E(f"degree keys {x['canonical']}")
    chk_list(f"degree[{x['canonical']}]", x["aliases"])
    for a in x["aliases"]: dmap[a].add(x["canonical"])
col = {a: sorted(c) for a, c in dmap.items() if len(c) > 1}
if col: E(f"degrees: alias collisions {col}")
for a in ["b.tech","b.e.","bca","mca","b.sc","m.sc","m.tech","bba","mba","pgdm","b.com","class x","class xii","ssc","hsc","icse","cbse class x","bs","ba","ms","meng","phd"]:
    if a not in dmap: E(f"degrees: required alias missing {a}")
# cross-file
bzp = {i["phrase"] for i in bz}; wpp = {i["phrase"] for i in wp}
for name, s in [("buzzword is an action-verb form", bzp & set(forms)), ("buzzword is a skill alias", bzp & set(amap)),
                ("buzzword is a soft skill", bzp & set(so)), ("buzzword also a weak phrase", bzp & wpp),
                ("soft skill is an action-verb form", set(so) & set(forms))]:
    if s: W(f"{name}: {sorted(s)}")
x = sorted(p for p in wpp if p in lem)
W(f"weak phrases that are also action verbs (expected only weak_unless_metric ones): {x}")
bad = [i["phrase"] for i in wp if i["phrase"] in lem and not i["weak_unless_metric"]]
if bad: E(f"weak phrase is an action verb but not weak_unless_metric: {bad}")
# raw file hygiene
for f in FILES + ["README.md"]:
    p = os.path.join(D, f)
    if not os.path.exists(p): E(f"missing {f}"); continue
    raw = open(p, "rb").read()
    if raw.startswith(b"\xef\xbb\xbf"): E(f"{f}: has BOM")
    raw.decode("utf-8")
    if f.endswith(".json") and b"\n  \"" not in raw: E(f"{f}: not 2-space indented")
extra = sorted(set(os.listdir(D)) - set(FILES) - {"README.md"})
if extra: W(f"unexpected files in data/: {extra}")
print("\n== warnings ==" ); print("\n".join(warns) or "none")
print("\n== errors ==" ); print("\n".join(errs) or "none")
print("\nRESULT:", "FAIL" if errs else "CLEAN")
sys.exit(1 if errs else 0)
