"""Parseability rules: file, layout, typography, sections, contact, dates (spec §7.3–§7.8)."""
from __future__ import annotations

import re
import statistics

from ..dates import REJECTED_CLASSES
from ..parse_resume import COMPANY_SUFFIXES, RX_EMAIL, RX_PHONE
from ..textutil import norm_heading
from .base import Ctx, Result, rule

RX_FILENAME_JUNK = re.compile(r"(?i)(?:^|[_\-\s(])(final|copy|draft|new|latest|updated|edited|v\d+|\d{6,8})(?:$|[_\-\s)])|\(\d+\)")
RX_DECORATIVE = re.compile(r"(?i)comic|script|brush|handwrit|papyrus|curlz|chiller|jokerman|impact|lobster|pacifico|courier|typewriter")
RX_ICON_FONT = re.compile(r"(?i)fontawesome|font ?awesome|material ?(icons|symbols)|icomoon|glyphicons|ionicons|webdings|wingdings|dingbats")
RX_TITLE_ABBR = re.compile(r"(?i)\b(sr|jr|mgr|exec|asst|assoc|engr|dev|admin|mktg|mgmt|svp|avp)\b\.?")
RX_NUMERIC_FULL_DATE = re.compile(r"\b\d{1,2}([/.-])\d{1,2}\1(?:\d{4}|\d{2})\b")
SAFE_GLYPHS = {"•", "-", "*", "–"}

# ------------------------------------------------------------------------------------------------ file


@rule("FILE-01", "The file type can be parsed", "file", "critical", 20, "Greenhouse, Workable")
def file_01(c: Ctx, r: Result):
    r.measured = c.kind.upper()
    if c.kind == "txt":
        r.info("Plain text was analysed. Layout, font and file checks need the PDF or DOCX you will actually submit.")
    elif c.res.raw.ext_mismatch:
        r.warn("The file extension does not match the file's content.", "Save the file with the extension that matches its real type.", 0)


@rule("FILE-02", "The PDF has a real text layer", "file", "critical", 20, "Greenhouse, Workable; threshold PD", geometry=True)
def file_02(c, r):
    if c.kind != "pdf":
        return r.na("PDF only.")
    n, pages = c.lay["textless_pages"], c.lay["page_count"] or 1
    r.measured = f"{c.lay['chars_per_page']} characters per page"
    fix = "Export the file from a word processor instead of scanning it or saving it as an image."
    if n:
        r.fail(f"{n} of {pages} pages have no selectable text. Most parsers do not run OCR and will see nothing.", fix)
    elif (c.lay["chars_per_page"] or 0) < 200:
        r.warn("Very little selectable text was found per page.", fix)


@rule("FILE-03", "File size", "file", "high", 8, "Greenhouse (2.5 MB); Enhancv (2 MB)")
def file_03(c, r):
    mb = c.res.raw.size_bytes / 1048576
    r.measured, r.threshold = f"{mb:.2f} MB", "≤ 2.0 MB"
    fix = "Remove or compress images."
    if mb > 2.5:
        r.fail(f"The file is {mb:.2f} MB. Greenhouse cannot parse resumes over 2.5 MB.", fix)
    elif mb > 2.0:
        r.warn(f"The file is {mb:.2f} MB. Several checkers cap uploads at 2 MB.", fix)


@rule("FILE-04", "File name", "file", "low", 2, "Workable; pattern PD")
def file_04(c, r):
    name = c.res.raw.filename
    if name.startswith("pasted-"):
        return r.na("Pasted text has no file name.")
    stem_, ext = (name.rsplit(".", 1) + [""])[:2]
    fix = f"Rename the file to Firstname_Lastname_Resume.{ext or 'pdf'}. Avoid 'final', version numbers, copies and spaces."
    words = [w for w in re.findall(r"[A-Za-z]+", c.res.contact.get("name") or "") if len(w) >= 3]
    if words and not any(w.lower() in stem_.lower() for w in words):
        r.hit(1, f"'{name}' does not contain your name", fix)
    if RX_FILENAME_JUNK.search(stem_):
        r.hit(1, f"'{name}' contains a version or copy marker", fix)
    if re.search(r"[^A-Za-z0-9_-]", stem_):
        r.hit(1, f"'{name}' contains spaces or special characters", fix)


@rule("FILE-07", "Extracted text is not garbled", "file", "high", 12, "Jobscan; threshold PD")
def file_07(c, r):
    g = c.lay["garbled"]
    r.measured = f"{g['count']} unreadable characters"
    fix = "Change the font or the export method, then check the Parser view again."
    if g["ratio"] > 0.01:
        r.fail(f"The extracted text contains {g['count']} unreadable characters, for example '{g['sample']}'. A parser sees the same.", fix)
    elif g["count"]:
        r.warn(f"{g['count']} unreadable characters were extracted, for example '{g['sample']}'.", fix)


@rule("FILE-08", "Document properties", "file", "low", 1, "Workable", geometry=True)
def file_08(c, r):
    title, author = c.res.raw.meta.get("Title", ""), c.res.raw.meta.get("Author", "")
    name_words = {w.lower() for w in re.findall(r"[A-Za-z]{3,}", c.res.contact.get("name") or "")}
    bad_title = bool(re.search(r"(?i)template|untitled|^document\d*$|^microsoft word - ", title))
    bad_author = bool(author) and bool(name_words) and not (name_words & {w.lower() for w in re.findall(r"[A-Za-z]{3,}", author)})
    if bad_title or bad_author:
        r.fail(f"Document properties show Title '{title}' and Author '{author}'.", "Set the document title and author to your own name.")


@rule("FILE-09", "The file came from a design tool", "file", "info", 0, "project default", geometry=True)
def file_09(c, r):
    m = re.search(r"(?i)canva|figma|photoshop|illustrator|indesign|sketch|powerpoint|keynote",
                  " ".join(c.res.raw.meta.get(k, "") for k in ("Producer", "Creator")))
    if m:
        r.info(f"This file was created with {m.group()}. Design tools often produce layouts that parsers misread.",
               "Check the Parser view carefully.")


@rule("FILE-10", "PDF or DOCX advisory", "file", "info", 0, "Workable, Greenhouse, career centres")
def file_10(c, r):
    if c.kind == "pdf":
        msg = "A text-based PDF is accepted by most systems. One ATS vendor (Workable) prefers .docx; if a portal asks for Word, upload .docx."
    elif c.kind == "docx":
        msg = "A .docx is the conservative choice for older systems. Several career sources prefer PDF because it preserves layout; follow whatever the application form asks for."
    else:
        return r.na()
    if c.cfg.region.startswith("india"):
        msg += " One India guide recommends .docx when uploading to Naukri."
    r.info(msg)

# ---------------------------------------------------------------------------------------------- layout


@rule("LAY-01", "Single-column layout", "layout", "high", 10, "Greenhouse, Workable, Textkernel", geometry=True)
def lay_01(c, r):
    fix = "Use a single column. A parser that reads straight across mixes the columns together."
    cols = c.lay["columns_per_page"]
    if any(n >= 2 for n in cols):
        page = next(i for i, n in enumerate(cols, 1) if n >= 2)
        r.fail(f"Page {page} is laid out in {cols[page - 1]} columns.", fix)
    elif c.lay["docx_multi_column"] or c.lay["table_word_share"] > 0.5:
        r.fail("The document body is laid out in columns (a multi-column section or a layout table).", fix)


@rule("LAY-02", "No tables for content", "layout", "high", 8, "Greenhouse, Workable, Jobscan", geometry=True)
def lay_02(c, r):
    tables = c.lay["tables"]
    if not tables:
        return
    fix = "Use plain lines, and align dates with a tab. Extraction strips table structure, so dates detach from job titles."
    t = tables[0]
    where = f" on page {t['page']}" if t.get("page") else ""
    msg = f"{len(tables)} table(s) found; the first is {t['rows']}×{t['cols']}{where}."
    if any(t["nested"] or not t["simple_grid"] for t in tables):
        r.fail(msg, fix)
    else:
        r.warn(msg, fix)


@rule("LAY-03", "No text boxes or frames", "layout", "high", 8, "Greenhouse", geometry=True)
def lay_03(c, r):
    if c.kind != "docx":
        return r.na("DOCX only: text boxes cannot be told apart from ordinary text in a PDF.")
    n = c.lay["text_box_count"] or 0
    if n:
        r.fail(f"{n} text box(es) or frame(s) were found. Their content is read out of order or skipped.", "Move the content into the body text.")


@rule("LAY-04", "Nothing essential in the page header or footer", "layout", "critical", 12, "Greenhouse, Workable, Jobscan", geometry=True)
def lay_04(c, r):
    zones = c.lay["header_footer_text"]
    if not zones:
        return
    body = c.res.text.lower()
    fix = "Many parsers skip headers and footers. Put all contact details in the first lines of the body."
    for z in zones:
        items = [("email", m.group()) for m in RX_EMAIL.finditer(z["text"])] + [("phone number", m.group()) for m in RX_PHONE.finditer(z["text"])]
        for kind, val in items:
            if val.lower() not in body:
                return r.fail(f"Your {kind} appears only in the page {z['zone']}.", fix)
    if c.kind == "pdf" and all(re.fullmatch(r"(?i)(page\s*)?\d+(\s*(of|/)\s*\d+)?", z["text"].strip()) for z in zones):
        return
    r.warn(f"Text was found in the page {zones[0]['zone']}: '{zones[0]['text'][:60]}'.", fix, 1)


@rule("LAY-05", "No embedded images", "layout", "medium", 4, "Greenhouse, Jobscan", geometry=True)
def lay_05(c, r):
    imgs = c.lay["images"]
    if not imgs:
        return
    fix = "Parsers cannot read text inside images, and images inflate the file size. Remove them."
    r.measured = f"{len(imgs)} image(s)"
    if len(imgs) >= 3 or any(i["area_fraction"] > 0.10 for i in imgs):
        r.fail(f"{len(imgs)} image(s) found.", fix)
    else:
        r.warn(f"{len(imgs)} image(s) found.", fix)


@rule("LAY-06", "No skill bars or charts", "layout", "medium", 4, "Jobscan; threshold PD", geometry=True)
def lay_06(c, r):
    if c.kind != "pdf":
        return r.na("PDF only.")
    if c.lay["bar_like_rects"] >= 4 or c.lay["curve_count"] >= 8:
        r.fail("Graphics that look like skill bars, icons or charts were found. They vanish on extraction.",
               "State the level in words, for example 'Java (Expert)'.")


@rule("LAY-07", "No icon glyphs", "layout", "medium", 4, "Jobscan")
def lay_07(c, r):
    seen = set()
    for ln in c.res.lines:
        for ch in ln.raw.lstrip()[1:]:
            o = ord(ch)
            if (0xE000 <= o <= 0xF8FF or 0x1F300 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF) and ch not in seen and ch not in "✓✔➤➢":
                seen.add(ch)
                r.hit(1, f"Icon '{ch}' in '{ln.text[:40]}'", "Icons can extract as gibberish. Replace each with a text label such as 'Phone:' or 'Email:'.", ln.index)


@rule("LAY-08", "Page margins", "layout", "medium", 3, "MIT (0.5 in); Santa Clara (0.75–1 in)", geometry=True)
def lay_08(c, r):
    m = c.lay["margins_in"]
    if not m:
        return r.skipped("Margins could not be measured.")
    side, val = min(m.items(), key=lambda kv: kv[1])
    r.measured, r.threshold = f"{val} in ({side})", "≥ 0.5 in"
    if val < 0.5:
        r.fail(f"The {side} margin is {val} in.", "Keep every margin at 0.5 in or more; 0.75–1.0 in is the usual advice.")


@rule("LAY-09", "No letter-spaced text", "layout", "high", 8, "Greenhouse, Workable")
def lay_09(c, r):
    runs = c.lay["letter_spaced_runs"]
    if runs:
        r.fail(f"'{runs[0]}' is written with spaces between the letters. A parser reads separate letters, not a word.", "Remove the character spacing.")


@rule("LAY-12", "Job headers share one format", "layout", "medium", 4, "Greenhouse")
def lay_12(c, r):
    sigs = [e.signature for e in c.res.experience]
    if len(sigs) < 2 or len(set(sigs)) == 1:
        return
    common = max(set(sigs), key=sigs.count)
    msg = f"Job headers use different layouts ({', '.join(sorted(set(sigs)))}); T = title, C = company, L = location, D = dates."
    fix = "Use the same order of title, company, location and dates for every job."
    if sigs.count(common) * 2 < len(sigs):
        r.fail(msg, fix)
    else:
        r.warn(msg, fix)


@rule("LAY-13", "Divider lines used sparingly", "layout", "low", 1, "Santa Clara, Rice; threshold PD", geometry=True)
def lay_13(c, r):
    n, limit = c.lay.get("horizontal_rules") or 0, len(c.res.sections) + 2
    r.measured, r.threshold = f"{n} lines", f"≤ {limit}"
    if n > limit:
        r.warn(f"{n} divider lines found.", "Use simple lines sparingly, between sections only.")


@rule("LAY-14", "Standard page size", "layout", "info", 0, "project default", geometry=True)
def lay_14(c, r):
    ps = c.lay["page_size_pt"]
    if ps and not any(abs(ps[0] - w) <= 2 and abs(ps[1] - h) <= 2 for w, h in ((595, 842), (612, 792))):
        r.info(f"Page size is {ps[0]} × {ps[1]} pt.", "Use A4 for India, the UK and the EU, or US Letter for the US.")


@rule("LAY-15", "No rotated text", "layout", "medium", 3, "project default", geometry=True)
def lay_15(c, r):
    n = c.lay["rotated_char_count"]
    if n:
        r.fail(f"{n} characters are rotated. Parsers read rotated text out of order.", "Set all text horizontally.")

# ------------------------------------------------------------------------------------------ typography


@rule("TYP-01", "Standard font", "typography", "low", 3, "Jobscan and career-centre convention", geometry=True)
def typ_01(c, r):
    safe = ", ".join(sorted(f.title() for f in list(c.data.safe_fonts)[:60] if f in ("arial", "calibri", "cambria", "georgia", "helvetica", "times new roman", "verdana")))
    for f in c.lay["fonts"]:
        if f["char_share"] < 0.05 or f["family"] in ("unknown", "theme"):
            continue
        fam = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", f["family"]).lower().replace("-", " ").strip()
        fix = f"Use a standard resume font such as {safe}."
        if RX_DECORATIVE.search(fam):
            return r.fail(f"Font '{f['family']}' is a decorative font.", fix)
        if fam not in c.data.safe_fonts and fam.replace(" ", "") not in {s.replace(" ", "") for s in c.data.safe_fonts}:
            r.warn(f"Font '{f['family']}' is not on the list of standard resume fonts.", fix)


@rule("TYP-02", "Few font families", "typography", "low", 2, "Workable, Jobscan", geometry=True)
def typ_02(c, r):
    fams = [f["family"] for f in c.lay["fonts"] if f["char_share"] >= 0.02]
    r.measured, r.threshold = f"{len(fams)} fonts", "1–2"
    fix = "Use one font throughout; two at most."
    if len(fams) >= 4:
        r.fail(f"{len(fams)} fonts are used ({', '.join(fams)}).", fix)
    elif len(fams) == 3:
        r.warn(f"3 fonts are used ({', '.join(fams)}).", fix)


@rule("TYP-03", "Body font size", "typography", "medium", 4, "Santa Clara, Jobscan, MIT (10–12 pt)", geometry=True)
def typ_03(c, r):
    size = c.lay["body_font_size"]
    if not size:
        return r.skipped("Font size could not be read.")
    lo = float(c.cfg.param("TYP-03", "body_min_pt", 10))
    r.measured, r.threshold = f"{size} pt", f"{lo:g}–12 pt"
    if size < lo:
        r.fail(f"Body text is {size} pt.", "Use 10–12 pt.")
    elif size > 12:
        r.warn(f"Body text is {size} pt.", "Use 10–12 pt.")


@rule("TYP-04", "No very small text", "typography", "medium", 3, "MIT; threshold PD", geometry=True)
def typ_04(c, r):
    size = c.lay["min_font_size"]
    lo = float(c.cfg.param("TYP-04", "min_any_pt", 9))
    if size and size < lo:
        r.measured, r.threshold = f"{size} pt", f"≥ {lo:g} pt"
        r.fail(f"Some text is {size} pt ('{c.lay['min_font_sample']}').", "Keep all text at 10 pt or larger.")


@rule("TYP-05", "Section heading size", "typography", "low", 1, "Enhancv, Santa Clara", geometry=True)
def typ_05(c, r):
    sizes = [ln.size for ln in c.res.lines if ln.role == "heading" and ln.size]
    body = c.lay["body_font_size"]
    if not sizes or not body:
        return
    med = statistics.median(sizes)
    r.measured = f"{med} pt headings, {body} pt body"
    if not (body + 1 <= med <= 18):
        r.fail(f"Section headings are {med} pt against a {body} pt body.", "Make headings 12–16 pt and larger than the body.")


@rule("TYP-06", "Name size", "typography", "low", 1, "Jobscan, Enhancv", geometry=True)
def typ_06(c, r):
    i = c.res.contact.get("name_line")
    if i is None or not c.res.lines[i].size:
        return
    size, biggest = c.res.lines[i].size, c.lay["max_font_size_page1"] or 0
    r.measured = f"{size} pt"
    if not (14 <= size <= 22) or size < biggest:
        r.fail(f"Your name is {size} pt.", "Make it the largest text on the page, between 14 and 22 pt.")


@rule("TYP-07", "Safe bullet glyphs", "typography", "medium", 4, "Santa Clara")
def typ_07(c, r):
    seen = set()
    for ln in c.res.lines:
        g = ln.bullet_glyph
        if ln.is_bullet and g and g not in SAFE_GLYPHS and g not in seen and not re.match(r"\(?\w{1,2}[.)]", g):
            seen.add(g)
            r.hit(2, f"Bullet '{g}'", f"Bullet '{g}' can extract as a box or a question mark. Use • or -.", ln.index)


@rule("TYP-08", "No ligature characters", "typography", "high", 6, "atsverification")
def typ_08(c, r):
    n = c.lay["ligature_chars"]
    if n:
        r.fail(f"{n} ligature characters (such as ﬁ and ﬂ) are stored as single glyphs. A word like 'financial' may then fail a keyword search.",
               "Turn ligatures off; for LaTeX, add the cmap package.")


@rule("TYP-09", "No invisible or typographic characters", "typography", "low", 2, "atsverification")
def typ_09(c, r):
    fix = "Use straight quotes, a hyphen or en dash, and ordinary spaces."
    if c.lay["zero_width_chars"]:
        r.fail(f"{c.lay['zero_width_chars']} zero-width characters found.", fix)
    elif c.lay["typographic_chars"]:
        r.warn(f"{c.lay['typographic_chars']} special characters found (curly quotes, em dashes, ellipses or non-breaking spaces).", fix)


@rule("TYP-10", "Text contrast", "typography", "medium", 3, "Santa Clara; threshold PD (WCAG 4.5:1)", geometry=True)
def typ_10(c, r):
    for col in c.lay.get("text_colors", []):
        if col["char_share"] >= 0.005 and 1.5 <= col["contrast_ratio"] < 4.5:
            return r.fail(f"Text in colour {col['rgb']} has a contrast of {col['contrast_ratio']}:1 against white.",
                          "Use dark text on a white background.")


@rule("TYP-11", "Few text colours", "typography", "low", 1, "Santa Clara; threshold PD", geometry=True)
def typ_11(c, r):
    n = sum(1 for col in c.lay.get("text_colors", []) if col["char_share"] >= 0.01)
    mx = 3 if c.cfg.strictness == "lenient" else 2
    r.measured, r.threshold = f"{n} colours", f"≤ {mx}"
    if n > mx + 2:
        r.fail(f"{n} text colours are used.", "Keep to black plus one accent colour.")
    elif n > mx:
        r.warn(f"{n} text colours are used.", "Keep to black plus one accent colour.")


@rule("TYP-14", "One bullet glyph", "typography", "low", 1, "project default")
def typ_14(c, r):
    glyphs = sorted({c.res.lines[b.line].bullet_glyph for e in c.res.experience for b in e.bullets
                     if c.res.lines[b.line].bullet_glyph and not re.match(r"\(?\w{1,2}[.)]", c.res.lines[b.line].bullet_glyph)})
    if len(glyphs) > 1:
        r.fail(f"Bullets use different glyphs ({' '.join(glyphs)}).", "Use one bullet glyph throughout.")

# -------------------------------------------------------------------------------------------- sections


@rule("SEC-01", "Required sections exist", "sections", "critical", 16, "Santa Clara, SkillSyncer, Textkernel")
def sec_01(c, r):
    have = set(c.res.section_types())
    for need in ("education", "skills", "experience"):
        ok = need in have or (need == "experience" and c.stage == "fresher" and "projects" in have)
        if not ok:
            h = c.data.standard_heading[need]
            r.hit(8, f"No {need} section was found", f"Add a section under the plain heading '{h}'.", section=need)


@rule("SEC-02", "Headings are standard labels", "sections", "medium", 8, "Workable, Enhancv, Textkernel")
def sec_02(c, r):
    pts = {"avoid": 3, "calculated": 3, "unknown": 2, "contested": c.cfg.param("SEC-02", "contested_points", 1)}
    for s in c.res.sections:
        st = s["heading_status"]
        if s["type"] == "contact" or st not in pts:
            continue
        std = c.data.standard_heading.get(s["type"], "a standard heading")
        if st == "calculated":
            r.hit(pts[st], f"Your {s['type']} content has no heading", f"Add the heading '{std}' on its own line.", s["first_line"])
        elif st == "unknown":
            r.hit(pts[st], f"Heading '{s['heading_text']}' is not a label parsers look for",
                  "Use a standard heading such as Work Experience, Education, Skills or Projects.", s["first_line"])
        else:
            r.hit(pts[st], f"Heading '{s['heading_text']}' is not a label every parser recognises", f"Use '{std}'.",
                  s["first_line"], section=s["type"], heading=s["heading_text"])


@rule("SEC-04", "One section per heading", "sections", "low", 1, "atsverification")
def sec_04(c, r):
    for s in c.res.sections:
        h = s["heading_text"]
        if re.search(r"\s(and|&)\s|/", h, re.I) and s["heading_status"] != "standard" and s["type"] != "contact":
            r.hit(1, f"Heading '{h}' combines two sections", "Give each section its own heading.", s["first_line"])


@rule("SEC-06", "Reverse-chronological order", "sections", "high", 6, "Harvard, Workable, Santa Clara")
def sec_06(c, r):
    for group in (c.res.experience, c.res.education):
        dated = [e for e in group if e.end]
        for a, b in zip(dated, dated[1:]):
            if b.end.idx > a.end.idx or (b.is_current and not a.is_current):
                return r.fail(f"'{b.label}' is listed after an older entry.", "Put the most recent first.")


@rule("SEC-07", "Not a functional resume", "sections", "medium", 4, "Workable")
def sec_07(c, r):
    exp = c.res.experience
    first_exp = next((s["first_line"] for s in c.res.sections if s["type"] == "experience"), None)
    if not exp or first_exp is None or sum(len(e.bullets) for e in exp) / len(exp) >= 1:
        return
    for s in c.res.sections:
        if s["type"] in ("skills", "other") and s["first_line"] < first_exp and \
                sum(1 for i in s["content_lines"] if c.res.lines[i].is_bullet) >= 4:
            return r.fail("This looks like a functional (skills-based) resume: achievements sit under skill headings and jobs have no bullets.",
                          "Move each achievement under the job where it happened.")


@rule("SEC-09", "Each job has title and company", "sections", "high", 6, "Santa Clara, atsverification")
def sec_09(c, r):
    fix = "Put title, company, location and dates on the header lines of each job."
    for n, e in enumerate(c.res.experience, 1):
        for fld, val, pts in (("title", e.title, 2), ("company", e.company, 2), ("location", e.location, "0.5")):
            if not val:
                r.hit(pts, f"Job {n} ('{e.header_text[:60]}') has no recognisable {fld}", fix, e.header_lines[0])


@rule("SEC-10", "Each degree has its fields", "sections", "medium", 4, "Santa Clara")
def sec_10(c, r):
    fix = "Give degree, institution and graduation (or expected) month and year."
    for n, e in enumerate(c.res.education, 1):
        for fld, val, pts in (("degree", e.degree_canonical, "1.5"), ("institution", e.institution, 1), ("end date", e.end, 1)):
            if not val:
                r.hit(pts, f"Education entry {n} ('{e.header_text[:60]}') has no recognisable {fld}", fix, e.header_lines[0])


@rule("SEC-11", "Job titles are not abbreviated", "sections", "low", 2, "Greenhouse")
def sec_11(c, r):
    for e in c.res.experience:
        m = RX_TITLE_ABBR.search(e.title or "")
        if m:
            r.hit(1, f"Title '{e.title}' is abbreviated", "Write the title in full ('Senior', not 'Sr.').", e.title_line, abbr=m.group())


@rule("SEC-12", "Heading on its own line", "sections", "low", 2, "Textkernel")
def sec_12(c, r):
    for s in c.res.sections:
        if s["heading_inline"]:
            r.hit(1, f"Heading '{s['heading_text']}' shares a line with its content",
                  "Put the heading on its own line directly above the content.", s["first_line"])


@rule("SEC-13", "No duplicate sections", "sections", "medium", 3, "Textkernel")
def sec_13(c, r):
    types = [s["type"] for s in c.res.sections if s["type"] not in ("other", "contact")]
    for t in sorted(set(types)):
        if types.count(t) > 1 and not (t == "experience" and any(s.get("internship") for s in c.res.sections)) and t != "volunteer":
            r.hit("1.5", f"There are {types.count(t)} separate {t} sections", "Merge them into one.")


@rule("SEC-14", "No empty sections", "sections", "low", 1, "Textkernel")
def sec_14(c, r):
    for s in c.res.sections:
        if s["type"] not in ("contact", "references") and s["word_count"] == 0:
            r.hit(1, f"Section '{s['heading_text']}' is empty", "Remove it or fill it.", s["first_line"])


@rule("SEC-15", "Content sits under recognised headings", "sections", "medium", 4, "Textkernel, Enhancv; threshold PD")
def sec_15(c, r):
    v = c.res.derived["line_assignment_rate"]
    r.measured, r.threshold = f"{v:.0%}", "≥ 95%"
    r.ratio(v, "0.95", "0.70", f"{v:.0%} of lines sit under headings a parser would recognise.",
            "Put every block of content under a standard heading; see the highlighted lines in the Parser view.")


@rule("SEC-16", "No oversized secondary section", "sections", "medium", 2, "Textkernel")
def sec_16(c, r):
    wc: dict[str, int] = {}
    for s in c.res.sections:
        wc[s["type"]] = wc.get(s["type"], 0) + s["word_count"]
    core = wc.get("experience", 0) + wc.get("education", 0)
    exempt = {"experience", "education", "contact"} | ({"projects"} if c.stage == "fresher" else set())
    for t, n in wc.items():
        if t not in exempt and core and n > core:
            return r.fail(f"The {t} section ({n} words) is larger than Experience and Education together ({core} words).", "Trim it.")


@rule("SEC-17", "Company names are recognisable", "sections", "info", 0, "Greenhouse")
def sec_17(c, r):
    names = [e.company for e in c.res.experience
             if e.company and not any(w in COMPANY_SUFFIXES for w in re.findall(r"[a-z]+", e.company.lower()))]
    if names:
        r.info("Greenhouse notes that company names without identifying words (Inc., Ltd, LLC, Pvt Ltd) may not be recognised: " + ", ".join(names) + ".",
               "Where the legal name has such a word, include it.")


@rule("SEC-18", "Expected fields were extracted", "sections", "medium", 4, "Enhancv; threshold PD")
def sec_18(c, r):
    v = c.res.derived["field_fill_rate"]
    r.measured, r.threshold = f"{v:.0%}", "≥ 90%"
    r.ratio(v, "0.90", "0.50", f"Only {v:.0%} of expected fields could be extracted. Missing: {', '.join(c.res.derived['missing_fields'][:8])}.",
            "Write each job as: title, company, location, dates; and each degree as: degree, institution, year.")


@rule("SEC-19", "Reasonable number of jobs", "sections", "low", 1, "Textkernel")
def sec_19(c, r):
    if len(c.res.experience) > 30:
        r.fail(f"{len(c.res.experience)} jobs are listed. Parsers flag resumes with more than 30.", "Condense older roles.")

# --------------------------------------------------------------------------------------------- contact


@rule("CON-01", "Name is the first line", "contact", "critical", 8, "Greenhouse, Workable")
def con_01(c, r):
    i = c.res.contact.get("name_line")
    fix = "Put your full name, as plain text, alone on the first line."
    if i is None:
        r.fail("Your name was not found in the first lines.", fix)
    elif i != 0:
        r.warn(f"Your name is on line {i + 1}, not the first line.", fix)


@rule("CON-02", "Email address", "contact", "critical", 8, "Harvard, MIT, Textkernel")
def con_02(c, r):
    con = c.res.contact
    fix = "Add your email as plain text near the top."
    if not con["emails"]:
        r.fail("No email address was found.", fix)
    elif con["first_seen"].get("email", 0) > con["block_last_line"]:
        r.warn("The email address is not in the contact lines at the top.", fix)


@rule("CON-03", "Professional email", "contact", "low", 2, "Enhancv; lists PD")
def con_03(c, r):
    bad_words = ["cool", "hot", "sexy", "king", "queen", "rockstar", "ninja", "lover", "cute", "baby", "angel", "devil", "killer", "boss", "swag", "420", "69"]
    legacy = {"hotmail.com", "yahoo.com", "yahoo.co.in", "rediffmail.com", "aol.com"}
    fix = "Use a personal address based on your name that you will keep."
    for email in c.res.contact["emails"][:1]:
        local, _, domain = email.lower().partition("@")
        if re.search(r"\d{4,}", local):
            r.hit(1, f"Email '{email}': the name part has 4 or more digits in a row", fix)
        if any(w in local for w in bad_words):
            r.hit(1, f"Email '{email}': the name part reads as informal", fix)
        if domain in legacy:
            r.hit(1, f"Email '{email}': {domain} is a legacy mail domain", fix)
        if domain.endswith(".edu") or domain.endswith(".ac.in"):
            r.hit(1, f"Email '{email}': a college address may expire", fix)


@rule("CON-04", "Phone number with country code", "contact", "critical", 6, "Textkernel")
def con_04(c, r):
    phones = c.res.contact["phones"]
    if not phones:
        return r.fail("No phone number was found.", "Add a phone number with its country code: +91 98765 43210.")
    if c.cfg.param("CON-04", "require_country_code", True) and not phones[0]["has_country_code"]:
        r.warn(f"The phone number '{phones[0]['raw']}' has no country code.", "Write the phone number with its country code: +91 98765 43210.", 1)


@rule("CON-05", "Location", "contact", "low", 2, "SkillSyncer, Santa Clara")
def con_05(c, r):
    if not c.res.contact["location"]:
        r.fail("No location was found.", "Add 'City, State' or 'City, Country' to the contact line.")


@rule("CON-06", "LinkedIn URL", "contact", "medium", 3, "Santa Clara")
def con_06(c, r):
    li = next((l for l in c.res.contact["links"] if l["kind"] == "linkedin"), None)
    if not li:
        r.fail("No LinkedIn URL was found.", "Add linkedin.com/in/yourname.")
    elif re.search(r"-[0-9a-f]{8,}/?$", li["url"]):
        r.warn("Your LinkedIn URL still has the auto-generated suffix.", "Customise your LinkedIn URL.", 1)


@rule("CON-07", "GitHub or portfolio link", "contact", "medium", 2, "project default")
def con_07(c, r):
    if not any(l["kind"] in ("github", "portfolio") for l in c.res.contact["links"]):
        r.fail("No GitHub or portfolio link was found.", "For software and data roles, add github.com/yourname.")


@rule("CON-11", "Contact details are at the top", "contact", "high", 4, "Textkernel")
def con_11(c, r):
    for item, key in (("email", "email"), ("phone number", "phone"), ("LinkedIn URL", "linkedin")):
        i = c.res.contact["first_seen"].get(key)
        if i is not None and i >= 12:
            r.hit(2, f"Your {item} first appears on line {i + 1}", "Put all contact details in the first lines of page 1.", i)


@rule("CON-12", "Links are visible as text", "contact", "low", 2, "resumeadapter")
def con_12(c, r):
    for l in c.res.contact["links"]:
        if l["from_annotation_only"]:
            r.hit(1, f"'{l['visible_text'] or 'A link'}' is a hyperlink whose address is not visible",
                  f"Plain-text extraction keeps only the label. Write the address itself: {l['url']}.")


@rule("CON-14", "One email, one phone", "contact", "low", 2, "Textkernel")
def con_14(c, r):
    for item, vals in (("email addresses", c.res.contact["emails"]), ("phone numbers", c.res.contact["phones"])):
        if len(vals) > 1:
            r.hit(1, f"{len(vals)} {item} were found", "Give one.")


@rule("CON-15", "Headline under the name", "contact", "low", 1, "SkillSyncer")
def con_15(c, r):
    if not c.res.contact["headline"]:
        r.fail("There is no professional title under your name.", "Add a one-line title under your name, for example 'Backend Engineer'.")

# ----------------------------------------------------------------------------------------------- dates


@rule("DATE-01", "Every job has a start and an end with month and year", "dates", "high", 6, "Santa Clara, Jobscan, Textkernel")
def date_01(c, r):
    yo = c.cfg.param("DATE-01", "year_only_pts", "2.5")
    fix = "Write both dates with month and year: 'Mar 2022 – Present'. A year-only date is read as January, which can cost up to 11 months of experience at each end."
    for e in c.res.experience:
        if not e.start or not e.end:
            r.hit("2.5", f"Job '{e.label}' has a missing or unreadable start or end date", fix, e.header_lines[0])
        elif e.start.precision == "year" or e.end.precision == "year":
            r.hit(yo, f"Job '{e.label}' has year-only dates ({e.date_raw})", fix, e.date_line, kind="year_only")


@rule("DATE-02", "One date format throughout", "dates", "medium", 3, "Santa Clara, Jobscan")
def date_02(c, r):
    classes = {}
    for ym, _ in c.res.all_dates:
        if ym.format_class not in ("present", "present_alt", "may"):
            classes.setdefault(ym.format_class, ym.raw)
    r.measured = f"{len(classes)} format(s)"
    if len(classes) > 1:
        r.fail(f"Dates use {len(classes)} formats ({', '.join(repr(v) for v in classes.values())}).",
               "Choose one — 'Mar 2022' or '03/2022' — and use it everywhere.")


@rule("DATE-03", "Current role ends with 'Present'", "dates", "low", 1, "resumeadapter")
def date_03(c, r):
    for ym, i in c.res.all_dates:
        if ym.format_class == "present_alt":
            r.hit("0.5", f"'{ym.raw}'", f"Replace '{ym.raw}' with 'Present'.", i, token=ym.raw)


@rule("DATE-04", "No discouraged date forms", "dates", "medium", 3, "Santa Clara, Jobscan")
def date_04(c, r):
    for ym, i in c.res.all_dates:
        if ym.format_class in REJECTED_CLASSES:
            r.hit(1, f"'{ym.raw}'", f"'{ym.raw}' is a form parsers misread. Write 'Mar 2023' or '03/2023'.", i, token=ym.raw, klass=ym.format_class)


@rule("DATE-05", "One range separator", "dates", "low", 1, "project default")
def date_05(c, r):
    kinds = {e.date_sep for e in c.res.experience + c.res.education if e.date_sep}
    if len(kinds) > 1:
        r.fail("Date ranges use both dashes and words.", "Use one style: 'Mar 2022 – Jun 2024'.")


@rule("DATE-06", "Employment gaps", "dates", "info", 0, "Harvard Business School (2021)")
def date_06(c, r):
    lim = int(c.cfg.get("experience.gap_months", 6))
    for g in c.res.derived["gaps"]:
        if g["months"] > lim:
            r.note(f"A {g['months']}-month gap between '{g['before']}' and '{g['after']}'",
                   "Be ready to explain it; some employers filter on gaps over six months.")


@rule("DATE-07", "Dates are logical", "dates", "medium", 3, "project default")
def date_07(c, r):
    now = c.as_of.year * 12 + c.as_of.month - 1
    for e in c.res.experience:
        if e.start and e.end and e.end.idx < e.start.idx:
            r.hit(2, f"Job '{e.label}': the end date is before the start date", "Correct the dates.", e.date_line)
        if e.start and e.start.idx > now:
            r.hit(2, f"Job '{e.label}': the start date is in the future", "Correct the dates.", e.date_line)


@rule("DATE-08", "Dates sit next to the title", "dates", "high", 4, "atsverification; threshold PD")
def date_08(c, r):
    for e in c.res.experience:
        if e.title_line is not None and e.date_line is not None and abs(e.title_line - e.date_line) > 1:
            r.hit(2, f"The dates for '{e.label}' are {abs(e.title_line - e.date_line)} lines from its title",
                  "Keep title, company and dates within one line of each other.", e.date_line)


@rule("DATE-09", "Lines do not start with the date", "dates", "low", 1, "Harvard, resumeadapter")
def date_09(c, r):
    for e in c.res.experience:
        if e.date_first:
            r.hit("0.5", f"The line for '{e.label}' starts with its date", "Put the title or company first and the date at the end.", e.date_line)


@rule("DATE-11", "A role in the past year", "dates", "info", 0, "Textkernel")
def date_11(c, r):
    n = c.res.derived["months_since_last_role"]
    if n is not None and n > 12:
        r.info(f"Your most recent role ended {n} months ago and nothing is marked 'Present'. Parsers flag resumes with no job in the past year.",
               "If you are still in that role, end its date range with 'Present'.")


@rule("DATE-12", "Old history is condensed", "dates", "low", 1, "Textkernel, Enhancv; threshold PD")
def date_12(c, r):
    now = c.as_of.year * 12 + c.as_of.month - 1
    lim = int(c.cfg.get("experience.old_role_months", 180))
    for e in c.res.experience:
        if e.end and now - e.end.idx > lim and len(e.bullets) > 2:
            return r.fail(f"'{e.label}' ended over 15 years ago and still has {len(e.bullets)} bullets.",
                          "Condense old roles, or move them to an 'Earlier Experience' section.")


@rule("DATE-13", "No ambiguous all-numeric dates", "dates", "low", 1, "atsverification (India)")
def date_13(c, r):
    for ln in c.res.lines:
        for m in RX_NUMERIC_FULL_DATE.finditer(ln.text):
            r.hit("0.5", f"'{m.group()}'", f"'{m.group()}' can be read as day/month or month/day. Write the month as a word: '15 Mar 2002'.", ln.index)


__all__ = ["norm_heading"]
