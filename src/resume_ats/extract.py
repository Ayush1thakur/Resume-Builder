"""Turn file bytes into lines plus layout facts (spec §4.1–§4.5). No interpretation happens here."""
from __future__ import annotations

import hashlib
import io
import math
import re
import statistics
import zipfile
from collections import Counter
from pathlib import PurePath

from .dates import RX_DATE_ONLY
from .latex import latex_to_text, looks_like_latex
from .models import Line, RawDoc
from .textutil import normalize

WORD_SETTINGS = dict(x_tolerance=3, y_tolerance=3, keep_blank_chars=False, use_text_flow=False,
                     extra_attrs=["fontname", "size"])
TABLE_SETTINGS = dict(vertical_strategy="lines", horizontal_strategy="lines", snap_tolerance=3, join_tolerance=3)
RX_BOLD = re.compile(r"(?i)bold|black|heavy|semibold|demi")
RX_ITALIC = re.compile(r"(?i)italic|oblique")
RX_STYLE_SUFFIX = re.compile(r"(?i)[-, ]?(bold|italic|oblique|regular|medium|semibold|demibold|demi|light|black|"
                             r"heavy|book|roman|mt|ps|psmt)+$")
RX_LETTER_SPACED = re.compile(r"\b(?:[A-Za-z]\s){4,}[A-Za-z]\b")
RX_GARBLE = re.compile(r"\(cid:\d+\)|\ufffd|[a-z]\?[a-z]")
BULLET_PUA = "\uf0b7\uf0a7\uf0d8\uf076"


def font_family(name: str | None) -> str:
    if not name:
        return "unknown"
    name = re.sub(r"^[A-Z]{6}\+", "", name)
    prev = None
    while prev != name:
        prev = name
        name = RX_STYLE_SUFFIX.sub("", name).rstrip("-, ")
    return name or prev or "unknown"


def _rgb(color):
    if color is None:
        return (0.0, 0.0, 0.0)
    if isinstance(color, (int, float)):
        return (float(color),) * 3
    try:
        vals = [float(v) for v in color]
    except (TypeError, ValueError):
        return None
    if len(vals) == 1:
        return (vals[0],) * 3
    if len(vals) == 3:
        return tuple(vals)
    if len(vals) == 4:
        c, m, y, k = vals
        return ((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))
    return None


def _lum(rgb) -> float:
    def ch(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(min(max(v, 0.0), 1.0)) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b) -> float:
    la, lb = _lum(a), _lum(b)
    return round((max(la, lb) + 0.05) / (min(la, lb) + 0.05), 2)


def _special_counts(text: str) -> dict:
    return {
        "zero_width": sum(text.count(c) for c in "\u200b\u200c\u200d\ufeff"),
        "typographic": sum(text.count(c) for c in "\u2018\u2019\u201c\u201d\u2014\u2026\u00a0"),
        "ligatures": sum(1 for c in text if "\ufb00" <= c <= "\ufb06"),
    }


def _empty_layout() -> dict:
    return {"columns_per_page": [], "tables": [], "images": [], "text_box_count": None, "bar_like_rects": 0,
            "curve_count": 0, "horizontal_rules": 0, "header_footer_text": [], "fonts": [],
            "body_font_size": None, "min_font_size": None, "min_font_sample": "", "margins_in": None,
            "hidden_text": [], "rotated_char_count": 0, "garbled": {"count": 0, "ratio": 0.0, "sample": ""},
            "ligature_chars": 0, "zero_width_chars": 0, "typographic_chars": 0, "link_annotations": [],
            "letter_spaced_runs": [], "page_count": None, "page_count_source": "none", "page_size_pt": None,
            "textless_pages": 0, "chars_per_page": None, "docx_multi_column": False,
            "table_word_share": 0.0, "last_page_fill": None, "max_font_size_page1": None}


def sniff(data: bytes) -> str:
    if data[:5] == b"%PDF-" or b"%PDF-" in data[:1024]:
        return "pdf"
    if data[:2] == b"PK":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if "word/document.xml" in z.namelist():
                    return "docx"
        except zipfile.BadZipFile:
            pass
        return "other"
    if data[:4] == b"\xd0\xcf\x11\xe0" or data[:5] == b"{\\rtf":
        return "other"
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):       # UTF-16 with a byte-order mark (Notepad's "Unicode")
        return "txt"
    head = data[:4096]
    try:
        head.decode("utf-8")
        return "txt"
    except UnicodeDecodeError as exc:
        if exc.start >= len(head) - 3 and len(data) > 4096:      # a character cut in half by the 4096-byte window
            return "txt"
    # Windows "ANSI" text: no NUL bytes and almost no control characters
    control = sum(1 for b in head if b < 32 and b not in (9, 10, 12, 13))
    return "txt" if b"\x00" not in head and control * 100 <= len(head) else "other"


def decode_text(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def extract(data: bytes, filename: str) -> RawDoc:
    name = PurePath(filename.replace("\\", "/")).name or "resume"
    ext = PurePath(name).suffix.lower()
    doc = RawDoc(kind="txt", filename=name, sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data),
                 layout=_empty_layout())
    kind = sniff(data)
    if kind == "other" or (kind == "txt" and ext not in (".txt", ".md", ".tex", "")):
        doc.kind, doc.fatal = ext.lstrip(".") or "unknown", "unsupported"
        doc.fatal_detail = "This file is not readable text" if ext in (".txt", ".md", ".tex") else f"{ext or 'This'} files are not supported"
        return doc
    doc.kind = kind
    doc.ext_mismatch = ext not in ("", "." + kind) and not (kind == "txt" and ext in (".md", ".tex"))
    try:
        if kind == "pdf":
            _pdf(data, doc)
        elif kind == "docx":
            _docx(data, doc)
        else:
            text = decode_text(data)
            if ext == ".tex" or looks_like_latex(text):      # LaTeX source: score what it says, not its markup
                doc.layout["source_latex"] = text
                text = latex_to_text(text)
            _text(text, doc)
    except Exception as exc:  # a broken file must produce a report, not a crash
        if "password" in type(exc).__name__.lower() or "encrypt" in str(exc).lower():
            doc.fatal, doc.fatal_detail = "encrypted", "The file is password-protected"
        else:
            doc.fatal, doc.fatal_detail = "unreadable", f"The file could not be read ({type(exc).__name__})"
        return doc
    for i, ln in enumerate(doc.lines):
        ln.index = i
        letters = [c for c in ln.text if c.isalpha()]
        ln.all_caps = len(letters) >= 2 and not any(c.islower() for c in letters)
    raw_text = "\n".join(ln.raw for ln in doc.lines)
    sc = _special_counts(raw_text)
    lay = doc.layout
    lay["zero_width_chars"], lay["typographic_chars"] = sc["zero_width"], sc["typographic"]
    lay["ligature_chars"] = max(lay["ligature_chars"], sc["ligatures"])
    hits = [h for ln in doc.lines for h in RX_GARBLE.findall(re.sub(r"^\s*(\(cid:\d+\)|\ufffd)\s", "", ln.raw))]
    hits += [c for ln in doc.lines for c in ln.raw.lstrip()[1:] if "\ue000" <= c <= "\uf8ff"]
    nonspace = sum(1 for c in raw_text if not c.isspace()) or 1
    lay["garbled"] = {"count": len(hits), "ratio": round(len(hits) / nonspace, 4),
                      "sample": hits[0] if hits else ""}
    if kind != "docx":
        lay["letter_spaced_runs"] = [m.group() for ln in doc.lines for m in RX_LETTER_SPACED.finditer(ln.raw)][:20]
    if not doc.lines and not doc.fatal:
        doc.fatal, doc.fatal_detail = "no_text", "No readable text was found in the file"
    return doc


# ----------------------------------------------------------------------------------------------- text

def _text(text: str, doc: RawDoc) -> None:
    blank = False
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if not raw.strip():
            blank = True
            continue
        doc.lines.append(Line(index=0, text=normalize(raw).strip(), raw=raw.strip(), big_gap=blank))
        blank = False


# ------------------------------------------------------------------------------------------------ pdf

def _rows(words: list[dict]) -> list[list[dict]]:
    rows: list[list[dict]] = []
    for w in sorted(words, key=lambda w: (round(w["top"], 1), w["x0"])):
        mid, h = (w["top"] + w["bottom"]) / 2, w["bottom"] - w["top"]
        if rows:
            last = rows[-1][-1]
            lmid, lh = (last["top"] + last["bottom"]) / 2, last["bottom"] - last["top"]
            if abs(mid - lmid) <= 0.5 * min(h, lh):
                rows[-1].append(w)
                continue
        rows.append([w])
    for r in rows:
        r.sort(key=lambda w: w["x0"])
    return rows


def _find_gutter(rows: list[list[dict]], width: float) -> tuple[float, float] | None:
    """Whitespace-gutter column detection (spec §4.3). Returns the widest accepted gutter (x_left, x_right)."""
    if len(rows) < 8:
        return None
    lo, hi = int(0.25 * width), int(0.75 * width)
    crossing = [0] * (hi - lo + 1)
    for row in rows:
        covered = set()
        for w in row:
            covered.update(range(max(lo, int(w["x0"])), min(hi, int(math.ceil(w["x1"]))) + 1))
        for b in covered:
            crossing[b - lo] += 1
    limit = 0.15 * len(rows)
    text_height = rows[-1][0]["bottom"] - rows[0][0]["top"] or 1
    best, start = None, None
    for i, c in enumerate(crossing + [10 ** 9]):
        if c <= limit and start is None:
            start = i
        elif c > limit and start is not None:
            a, b = lo + start, lo + i - 1
            start = None
            if b - a < 14:
                continue
            a = max(a, b - 20)      # the left column is ragged; keep the part next to the right column's edge
            two = [r for r in rows if any(w["x1"] <= a + 1 for w in r) and any(w["x0"] >= b - 1 for w in r)
                   and not any(w["x0"] < b - 1 and w["x1"] > a + 1 for w in r)]
            if len(two) < 6:
                continue
            if (two[-1][0]["bottom"] - two[0][0]["top"]) < 0.40 * text_height:
                continue
            date_only = sum(1 for r in two if RX_DATE_ONLY.match(" ".join(w["text"] for w in r if w["x0"] >= b - 1)))
            if date_only * 2 >= len(two):
                continue
            if best is None or (b - a) > (best[1] - best[0]):
                best = (a, b)
    return best


def _mk_line(words: list[dict], page: int) -> Line:
    parts, splits, pos = [], [], 0
    chars = sum(len(w["text"]) for w in words) or 1
    avg_w = sum(w["x1"] - w["x0"] for w in words) / chars
    for i, w in enumerate(words):
        if i:
            if w["x0"] - words[i - 1]["x1"] > max(3 * avg_w, 12):
                splits.append(pos)
            pos += 1
        parts.append(w["text"])
        pos += len(w["text"])
    raw = " ".join(parts)
    fonts, sizes, bold, ital = Counter(), Counter(), 0, 0
    for w in words:
        n = len(w["text"])
        fonts[font_family(w.get("fontname"))] += n
        sizes[round(float(w.get("size") or 0) * 2) / 2] += n
        bold += n if RX_BOLD.search(w.get("fontname") or "") else 0
        ital += n if RX_ITALIC.search(w.get("fontname") or "") else 0
    return Line(index=0, text=normalize(raw).strip(), raw=raw, page=page,
                x0=min(w["x0"] for w in words), x1=max(w["x1"] for w in words),
                top=min(w["top"] for w in words), bottom=max(w["bottom"] for w in words),
                font=fonts.most_common(1)[0][0], size=sizes.most_common(1)[0][0],
                bold=bold >= 0.8 * chars, italic=ital >= 0.8 * chars, gap_splits=splits)


def _pdf(data: bytes, doc: RawDoc) -> None:
    import pdfplumber

    lay = doc.layout
    font_chars, size_chars, color_chars = Counter(), Counter(), Counter()
    size_sample: dict[float, str] = {}
    margins = {"left": [], "right": [], "top": [], "bottom": []}
    total_chars = 0
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        md = pdf.metadata or {}
        doc.meta = {k: str(md.get(k) or "") for k in ("Title", "Author", "Creator", "Producer")}
        lay["page_count"], lay["page_count_source"] = len(pdf.pages), "pdf"
        for pno, page in enumerate(pdf.pages, 1):
            W, H = float(page.width), float(page.height)
            if pno == 1:
                lay["page_size_pt"] = [round(W, 1), round(H, 1)]
            bgs = []
            for r in page.rects:
                rgb = _rgb(r.get("non_stroking_color")) if r.get("fill") else None
                if rgb and (r["x1"] - r["x0"]) > 20 and (r["bottom"] - r["top"]) > 6 and _lum(rgb) < 0.97:
                    bgs.append((r["x0"], r["top"], r["x1"], r["bottom"], rgb))
                if r.get("fill") and 2 <= (r["bottom"] - r["top"]) <= 14 and 15 <= (r["x1"] - r["x0"]) <= 200:
                    lay["bar_like_rects"] += 1
                if (r["bottom"] - r["top"]) <= 2 and (r["x1"] - r["x0"]) >= 0.4 * W:
                    lay["horizontal_rules"] += 1
            for ln in page.lines:
                if abs(ln["bottom"] - ln["top"]) <= 2 and (ln["x1"] - ln["x0"]) >= 0.4 * W:
                    lay["horizontal_rules"] += 1
            lay["curve_count"] += len(page.curves)

            def hidden_reason(c, bgs=bgs, W=W, H=H):
                if float(c.get("size") or 10) < 4.0:
                    return "tiny"
                if c["x1"] < 0 or c["x0"] > W or c["bottom"] < 0 or c["top"] > H:
                    return "off_page"
                rgb = _rgb(c.get("non_stroking_color"))
                if rgb is None:
                    return None
                bg, area = (1.0, 1.0, 1.0), None
                for x0, t, x1, b, col in bgs:
                    if x0 <= c["x0"] and x1 >= c["x1"] and t <= c["top"] + 1 and b >= c["bottom"] - 1:
                        a = (x1 - x0) * (b - t)
                        if area is None or a < area:
                            bg, area = col, a
                return "low_contrast" if contrast(rgb, bg) < 1.5 else None

            run, reason = [], None
            for c in page.chars:
                r = hidden_reason(c) if not c["text"].isspace() else reason
                if r != reason and run:
                    txt = "".join(run).strip()
                    if reason and len(txt.replace(" ", "")) >= 1:
                        lay["hidden_text"].append({"reason": reason, "text": txt[:300], "page": pno})
                    run = []
                reason = r
                run.append(c["text"])
                if not c.get("upright", True):
                    lay["rotated_char_count"] += 1
                if r is None and not c["text"].isspace():
                    total_chars += 1
                    fam = font_family(c.get("fontname"))
                    font_chars[fam] += 1
                    sz = round(float(c.get("size") or 0) * 2) / 2
                    size_chars[sz] += 1
                    rgb = _rgb(c.get("non_stroking_color"))
                    if rgb:
                        color_chars[tuple(round(v, 2) for v in rgb)] += 1
                    margins["left"].append(c["x0"])
                    margins["right"].append(W - c["x1"])
                    margins["top"].append(c["top"])
                    margins["bottom"].append(H - c["bottom"])
            if reason and "".join(run).strip():
                lay["hidden_text"].append({"reason": reason, "text": "".join(run).strip()[:300], "page": pno})

            visible = page.filter(lambda o: o.get("object_type") != "char" or hidden_reason(o) is None)
            words = visible.extract_words(**WORD_SETTINGS)
            n_chars = sum(len(w["text"]) for w in words)
            if n_chars < 50:
                lay["textless_pages"] += 1
            for w in words:
                sz = round(float(w.get("size") or 0) * 2) / 2
                size_sample.setdefault(sz, w["text"])

            for im in page.images:
                area = max(0.0, (im["x1"] - im["x0"]) * (im["bottom"] - im["top"])) / (W * H)
                w_, h_ = im["x1"] - im["x0"], (im["bottom"] - im["top"]) or 1
                photo = pno == 1 and (im["top"] + im["bottom"]) / 2 <= 0.2 * H and 0.6 <= w_ / h_ <= 1.4 \
                    and 0.004 <= area <= 0.08
                lay["images"].append({"page": pno, "area_fraction": round(area, 4), "photo_like": photo,
                                      "top_of_page_1": pno == 1 and (im["top"] + im["bottom"]) / 2 <= 0.2 * H})
            try:
                found = page.find_tables(TABLE_SETTINGS)
            except Exception:
                found = []
            boxes = []
            for t in found:
                cells = t.extract() or []
                rows_n = len(cells)
                cols_n = max((len(r) for r in cells), default=0)
                filled = [c for r in cells for c in r if c and c.strip()]
                if rows_n >= 2 and cols_n >= 2 and len(filled) >= 2:
                    boxes.append((t.bbox, rows_n, cols_n, max(len(c.split()) for c in filled)))
            for bbox, rows_n, cols_n, max_words in boxes:
                nested = any(o is not bbox and o[0] <= bbox[0] and o[1] <= bbox[1] and o[2] >= bbox[2]
                             and o[3] >= bbox[3] for o, *_ in boxes)
                lay["tables"].append({"page": pno, "rows": rows_n, "cols": cols_n, "nested": nested,
                                      "simple_grid": max_words <= 4, "bbox": [round(v, 1) for v in bbox]})
            for h in getattr(page, "hyperlinks", []) or []:
                uri = h.get("uri")
                if not uri:
                    continue
                label = " ".join(w["text"] for w in words
                                 if h["x0"] <= (w["x0"] + w["x1"]) / 2 <= h["x1"]
                                 and h["top"] <= (w["top"] + w["bottom"]) / 2 <= h["bottom"])
                lay["link_annotations"].append({"uri": str(uri), "visible_text": label, "page": pno})

            rows = _rows(words)
            gutter = _find_gutter(rows, W)
            lay["columns_per_page"].append(2 if gutter else 1)
            page_lines: list[Line] = []
            if gutter:
                a, b = gutter
                band_l, band_r = [], []

                def flush():
                    page_lines.extend(band_l + band_r)
                    band_l.clear()
                    band_r.clear()

                for r in rows:
                    if any(w["x0"] < b - 1 and w["x1"] > a + 1 for w in r):
                        flush()
                        page_lines.append(_mk_line(r, pno))
                        continue
                    left = [w for w in r if w["x1"] <= a + 1]
                    right = [w for w in r if w["x0"] >= b - 1]
                    if left:
                        band_l.append(_mk_line(left, pno))
                    if right:
                        band_r.append(_mk_line(right, pno))
                flush()
            else:
                page_lines = [_mk_line(r, pno) for r in rows]
            footers = [ln for ln in page_lines if ln.top is not None and ln.top >= 0.94 * H]
            for ln in footers:
                lay["header_footer_text"].append({"zone": "footer", "page": pno, "text": ln.text})
            page_lines = [ln for ln in page_lines if ln not in footers and ln.text]
            gaps = [bb.top - aa.top for aa, bb in zip(page_lines, page_lines[1:]) if bb.top > aa.top]
            typical = statistics.median(gaps) if gaps else 0
            for aa, bb in zip(page_lines, page_lines[1:]):
                bb.big_gap = typical > 0 and (bb.top - aa.top) > 1.4 * typical
            if pno == 1 and page_lines:
                lay["max_font_size_page1"] = max(ln.size or 0 for ln in page_lines)
            if pno == len(pdf.pages) and page_lines:
                lay["last_page_fill"] = round(max(ln.bottom for ln in page_lines) / H, 3)
            doc.lines.extend(page_lines)

    if lay["page_count"] and lay["textless_pages"] == lay["page_count"]:
        doc.lines = []
        doc.fatal, doc.fatal_detail = "no_text", "No page has a text layer (scanned or image-only PDF)"
    lay["chars_per_page"] = round(total_chars / max(lay["page_count"] or 1, 1))
    _font_facts(lay, font_chars, size_chars, color_chars, size_sample, total_chars)
    if total_chars:
        lay["margins_in"] = {k: round(max(min(v), 0) / 72, 2) for k, v in margins.items()}


def _font_facts(lay, font_chars, size_chars, color_chars, size_sample, total) -> None:
    total = total or 1
    lay["fonts"] = [{"family": f, "char_share": round(n / total, 4)}
                    for f, n in sorted(font_chars.items(), key=lambda x: (-x[1], x[0]))]
    if size_chars:
        top = max(size_chars.values())
        lay["body_font_size"] = min(s for s, n in size_chars.items() if n == top)
        small = [s for s, n in size_chars.items() if n >= 10 and s > 0]
        if small:
            lay["min_font_size"] = min(small)
            lay["min_font_sample"] = size_sample.get(min(small), "")
    lay["text_colors"] = [{"rgb": "#%02X%02X%02X" % tuple(int(round(v * 255)) for v in c),
                           "char_share": round(n / total, 4),
                           "contrast_ratio": contrast(c, (1.0, 1.0, 1.0))}
                          for c, n in sorted(color_chars.items(), key=lambda x: (-x[1], x[0]))]


# ----------------------------------------------------------------------------------------------- docx

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _q(tag: str) -> str:
    return "{%s}%s" % (W_NS, tag)


def _docx(data: bytes, doc: RawDoc) -> None:
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    lay = doc.layout
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        xml = z.read("word/document.xml").decode("utf-8", errors="replace")
        for n in sorted(names):
            m = re.match(r"word/(header|footer)\d*\.xml$", n)
            if m:
                txt = " ".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", z.read(n).decode("utf-8", errors="replace")))
                if txt.strip():
                    lay["header_footer_text"].append({"zone": m.group(1), "page": None, "text": normalize(txt).strip()})
        if "docProps/app.xml" in names:
            app_xml = z.read("docProps/app.xml").decode("utf-8", errors="replace")
            m = re.search(r"<Pages>(\d+)</Pages>", app_xml)
            stale = re.search(r"<Words>0</Words>", app_xml)      # an untouched template value, not a real count
            if m and int(m.group(1)) > 0 and not stale:
                lay["page_count"], lay["page_count_source"] = int(m.group(1)), "docx_app_xml"
            app = z.read("docProps/app.xml").decode("utf-8", errors="replace")
            m = re.search(r"<Application>([^<]*)</Application>", app)
            doc.meta["Creator"] = m.group(1) if m else ""
    lay["text_box_count"] = max(xml.count("<wps:txbx"), xml.count("<v:textbox")) + xml.count("<w:framePr")
    lay["docx_multi_column"] = any(int(n) > 1 for n in re.findall(r'<w:cols[^>]*w:num="(\d+)"', xml))
    n_images = xml.count("<pic:pic") + xml.count("<v:imagedata")
    spaced = [int(v) for v in re.findall(r'<w:spacing w:val="(-?\d+)"', xml)]
    if any(v >= 20 for v in spaced):
        lay["letter_spaced_runs"] = [f"{sum(1 for v in spaced if v >= 20)} run(s) with expanded character spacing"]

    d = docx.Document(io.BytesIO(data))
    cp = d.core_properties
    doc.meta.update({"Title": cp.title or "", "Author": cp.author or ""})
    default_size, default_font = 11.0, "Calibri"
    try:
        normal = d.styles["Normal"]
        default_size = normal.font.size.pt if normal.font.size else default_size
        default_font = normal.font.name or default_font
    except KeyError:
        pass

    def style_attr(style, attr):
        seen = 0
        while style is not None and seen < 10:
            val = getattr(style.font, attr, None)
            if val is not None:
                return val
            style, seen = style.base_style, seen + 1
        return None

    font_chars, size_chars, color_chars = Counter(), Counter(), Counter()
    state = {"blank": False, "body_para": 0, "table_words": 0, "words": 0, "photo": False}

    def add_para(p_el, in_table: bool) -> None:
        para = Paragraph(p_el, d)
        style = para.style
        sname = (style.name if style is not None else "") or ""
        parts, n_bold, n_ital, n_all = [], 0, 0, 0
        fonts, sizes = Counter(), Counter()
        runs = []
        try:
            for item in para.iter_inner_content():
                runs.extend(item.runs if hasattr(item, "runs") else [item])
        except Exception:
            runs = list(para.runs)
        for run in runs:
            txt = run.text or ""
            if not txt:
                continue
            size = run.font.size.pt if run.font.size else None
            if size is None:
                sz = style_attr(style, "size")
                size = sz.pt if sz else default_size
            color = None
            try:
                if run.font.color is not None and run.font.color.rgb is not None:
                    color = str(run.font.color.rgb)
            except Exception:
                color = None
            rgb = tuple(int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)) if color else (0.0, 0.0, 0.0)
            reason = "vanish" if run.font.hidden else ("tiny" if size < 4 else
                                                       ("low_contrast" if contrast(rgb, (1.0, 1.0, 1.0)) < 1.5 else None))
            if reason:
                if txt.strip():
                    lay["hidden_text"].append({"reason": reason, "text": txt.strip()[:300], "page": None})
                continue
            parts.append(txt)
            n = len(txt.replace(" ", ""))
            n_all += n
            bold = run.bold if run.bold is not None else bool(style_attr(style, "bold"))
            ital = run.italic if run.italic is not None else bool(style_attr(style, "italic"))
            n_bold += n if bold else 0
            n_ital += n if ital else 0
            fam = run.font.name or style_attr(style, "name") or default_font
            fonts[fam] += n
            sizes[round(size * 2) / 2] += n
            font_chars[fam] += n
            size_chars[round(size * 2) / 2] += n
            color_chars[tuple(round(v, 2) for v in rgb)] += n
        text = "".join(parts)
        ppr = p_el.find(_q("pPr"))
        numbered = ppr is not None and ppr.find(_q("numPr")) is not None
        is_list = numbered or sname.lower().startswith("list")
        if not in_table:
            state["body_para"] += 1
            if state["body_para"] <= 5 and ("<pic:pic" in p_el.xml or "<v:imagedata" in p_el.xml):
                state["photo"] = True
        segs = [s for s in re.split(r"[\n\v]", text)]
        first = True
        for seg in segs:
            if not seg.strip():
                state["blank"] = True
                continue
            wc = len(seg.split())
            state["words"] += wc
            state["table_words"] += wc if in_table else 0
            doc.lines.append(Line(
                index=0, text=normalize(seg.replace("\t", "   ")).strip(), raw=seg.strip(),
                font=fonts.most_common(1)[0][0] if fonts else default_font,
                size=sizes.most_common(1)[0][0] if sizes else default_size,
                bold=n_all > 0 and n_bold >= 0.8 * n_all, italic=n_all > 0 and n_ital >= 0.8 * n_all,
                big_gap=state["blank"], style_heading=bool(re.match(r"(?i)(heading|title)", sname)),
                in_table=in_table, is_bullet=is_list and first, bullet_glyph="•" if (is_list and first) else None,
                gap_splits=[m.start() for m in re.finditer(r"\t| {3,}", seg.strip())]))
            state["blank"], first = False, False
        seen_txt = set()
        for tx in p_el.iter(_q("txbxContent")):
            for sub in tx.iter(_q("p")):
                t = "".join(n.text or "" for n in sub.iter(_q("t"))).strip()
                if t and t not in seen_txt:
                    seen_txt.add(t)
                    doc.lines.append(Line(index=0, text=normalize(t), raw=t, font=default_font,
                                          size=default_size, big_gap=True))

    def add_table(tbl_el, depth: int) -> None:
        tbl = Table(tbl_el, d)
        rows = tbl_el.findall(_q("tr"))
        cols = max((len(r.findall(_q("tc"))) for r in rows), default=0)
        nested = depth > 0 or any(True for tc in tbl_el.iter(_q("tc")) for _ in tc.iter(_q("tbl")))
        cell_words = []
        for r in rows:
            for tc in r.findall(_q("tc")):
                cell_words.append(len("".join(n.text or "" for n in tc.iter(_q("t"))).split()))
                for child in tc:
                    if child.tag == _q("p"):
                        add_para(child, True)
                    elif child.tag == _q("tbl"):
                        add_table(child, depth + 1)
        filled = [c for c in cell_words if c]
        if len(rows) >= 2 and cols >= 2 and len(filled) >= 2 or (cols >= 2 and sum(cell_words) > 30):
            lay["tables"].append({"page": None, "rows": len(rows), "cols": cols, "nested": nested,
                                  "simple_grid": max(filled, default=0) <= 4, "words": sum(cell_words)})
        del tbl

    for child in d.element.body:
        if child.tag == _q("p"):
            add_para(child, False)
        elif child.tag == _q("tbl"):
            add_table(child, 0)

    for i in range(n_images):
        lay["images"].append({"page": 1, "area_fraction": 0.0, "photo_like": state["photo"] and i == 0,
                              "top_of_page_1": state["photo"] and i == 0})
    try:
        for para in d.paragraphs:
            for h in para.hyperlinks:
                if h.url:
                    lay["link_annotations"].append({"uri": h.url, "visible_text": h.text, "page": None})
    except Exception:
        pass
    words = state["words"]
    lay["table_word_share"] = round(max((t.get("words", 0) for t in lay["tables"] if t["cols"] >= 2), default=0)
                                    / (words or 1), 3)
    if lay["page_count"] is None:
        lay["page_count"], lay["page_count_source"] = max(1, math.ceil(words / 550)), "estimated"
    try:
        s = d.sections[0]
        lay["margins_in"] = {"left": round(s.left_margin.inches, 2), "right": round(s.right_margin.inches, 2),
                             "top": round(s.top_margin.inches, 2), "bottom": round(s.bottom_margin.inches, 2)}
        lay["page_size_pt"] = [round(s.page_width.pt, 1), round(s.page_height.pt, 1)]
    except Exception:
        pass
    _font_facts(lay, font_chars, size_chars, color_chars, {}, sum(font_chars.values()))
    sizes_p1 = [ln.size for ln in doc.lines[:40] if ln.size]
    lay["max_font_size_page1"] = max(sizes_p1) if sizes_p1 else None
