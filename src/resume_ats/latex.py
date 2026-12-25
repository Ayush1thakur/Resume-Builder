"""LaTeX in and out.

`latex_to_text` turns a LaTeX resume into the plain lines the parser reads, so a .tex file can be scored like any other.
`render_latex` writes a resume as LaTeX source in one plain single-column template.

Neither runs TeX. The converter follows the usual resume templates (article with custom macros, moderncv); a
macro it does not know is replaced by its arguments, which is right far more often than dropping them.
"""
from __future__ import annotations

import re

from .dates import RX_RANGE

RX_LATEX = re.compile(r"\\documentclass|\\begin\s*\{document\}")
RX_DIMEN = re.compile(r"^\s*-?[\d.]*\s*(pt|em|ex|cm|mm|in|bp|sp|\\[a-zA-Z]+)\s*$")
RX_URLISH = re.compile(r"^(https?://|www\.)|^[\w.-]+\.(com|in|org|io|dev|net|me|co|edu|ai|app)\b", re.I)

BREAK = "\n"


def looks_like_latex(text: str) -> bool:
    return bool(RX_LATEX.search(text[:20000]))


# ------------------------------------------------------------------------------------------- LaTeX -> text

SYMBOLS = {
    "bullet": " | ", "cdot": " | ", "textbullet": " | ", "textperiodcentered": " | ", "textbar": "|", "mid": "|", "vert": "|",
    "rightarrow": "->", "to": "->", "textrightarrow": "->", "textendash": "-", "textemdash": "-", "LaTeX": "LaTeX", "TeX": "TeX",
    "ldots": "...", "dots": "...", "textbackslash": "\\", "textasciitilde": "~", "sim": "~", "times": "x", "textasciicircum": "^",
    "textless": "<", "textgreater": ">", "textquotedblleft": '"', "textquotedblright": '"', "textquotesingle": "'",
    "hfill": " | ", "quad": " ", "qquad": " ", "enspace": " ", "space": " ", "newline": BREAK, "par": BREAK, "linebreak": BREAK,
    "item": BREAK + "- ", "hline": "", "noindent": "", "centering": "", "today": "",
}
# commands whose arguments say how the page looks, not what it says: name -> number of brace groups to discard
DROP = {
    "vspace": 1, "hspace": 1, "setlength": 2, "addtolength": 2, "fontsize": 2, "color": 1, "label": 1, "input": 1, "include": 1,
    "usepackage": 1, "pagestyle": 1, "thispagestyle": 1, "definecolor": 3, "includegraphics": 1, "pagenumbering": 1,
    "rule": 2, "raisebox": 1, "setcounter": 2, "newcommand": 2, "renewcommand": 2, "titleformat": 5, "titlespacing": 4,
    "phantom": 1, "hypersetup": 1, "bibliography": 1, "extracolsep": 1, "moderncvstyle": 1, "moderncvcolor": 1, "geometry": 1,
    "faIcon": 1, "selectfont": 0, "makecvtitle": 0, "maketitle": 0, "pdfgentounicode": 0,
}
# formatting: these take exactly one argument, or none, and never more
ONE_ARG = {"textbf", "textit", "emph", "underline", "textsc", "texttt", "textrm", "textsf", "textmd", "textup", "textsl", "mbox",
           "uline", "text", "textnormal", "MakeUppercase", "MakeLowercase", "uppercase", "textsuperscript", "textsubscript"}
NO_ARG = {"tiny", "scriptsize", "footnotesize", "small", "normalsize", "large", "Large", "LARGE", "huge", "Huge", "scshape", "bfseries",
          "itshape", "mdseries", "upshape", "rmfamily", "sffamily", "ttfamily", "raggedright", "raggedleft", "normalfont", "em", "bf", "it"}
ENV_WITH_ARGS = {"tabular", "tabular*", "tabularx", "minipage", "multicols", "array", "longtable", "adjustwidth", "wrapfigure", "list"}
HEADINGS = {"section", "subsection", "cvsection", "sectiontitle", "resumesection", "rSection"}
PREAMBLE_CONTACT = ("name", "title", "address", "phone", "mobile", "email", "homepage", "social", "author", "extrainfo")


class _Reader:
    def __init__(self, s: str):
        self.s, self.i = s, 0

    def skip_spaces(self) -> None:
        while self.i < len(self.s) and self.s[self.i] in " \t":
            self.i += 1

    def group(self, open_ch: str, close_ch: str) -> str | None:
        """Read one balanced {…} or […] group that starts at the cursor, or return None."""
        save = self.i
        self.skip_spaces()
        if self.i >= len(self.s) or self.s[self.i] != open_ch:
            self.i = save
            return None
        start = self.i + 1
        self.i, depth = start, 0                      # depth counts braces inside the group
        while self.i < len(self.s):
            ch = self.s[self.i]
            if ch == "\\":
                self.i += 2
                continue
            if ch == close_ch and depth == 0:
                self.i += 1
                return self.s[start:self.i - 1]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            self.i += 1
        self.i = save
        return None

    def braces(self, limit: int = 8) -> list[str]:
        out = []
        while len(out) < limit:
            g = self.group("{", "}")
            if g is None:
                break
            out.append(g)
        return out

    def brackets(self) -> list[str]:
        out = []
        while True:
            g = self.group("[", "]")
            if g is None:
                return out
            out.append(g)


def _href(url: str, text: str) -> str:
    url = re.sub(r"^mailto:|^tel:", "", url.strip())
    bare = re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
    text = text.strip()
    if not text:
        return bare
    if bare.lower() in text.lower() or "@" in text or RX_URLISH.search(text):
        return text
    return f"{text}: {bare}"


def _join(parts: list[str], sep: str = " | ") -> str:
    return sep.join(p.strip() for p in parts if p.strip())


def _convert(src: str) -> str:
    r, out = _Reader(src), []
    while r.i < len(r.s):
        ch = r.s[r.i]
        if ch == "\\":
            m = re.compile(r"\\([a-zA-Z@]+)\*?").match(r.s, r.i)
            if not m:                                   # control symbol: \\  \&  \,  \'e …
                nxt = r.s[r.i + 1] if r.i + 1 < len(r.s) else ""
                r.i += 2
                if nxt == "\\":
                    r.brackets()                        # \\[4pt]
                    out.append(BREAK)
                elif nxt in "&%$#_{}":
                    out.append(nxt)
                elif nxt in ",;: ":
                    out.append(" ")
                continue
            name = m.group(1)
            r.i = m.end()
            if name in ("begin", "end"):
                env = r.group("{", "}") or ""
                if name == "begin":
                    r.brackets()
                    if env in ENV_WITH_ARGS:
                        r.braces()
                        r.brackets()
                out.append(BREAK)
                continue
            if name in SYMBOLS:
                out.append(SYMBOLS[name])
                if name == "item":
                    label = r.brackets()                # \item[Label]
                    if label:
                        out.append(_convert(label[0]) + " ")
                continue
            if name in NO_ARG:
                continue
            if name in ONE_ARG:
                out.append(_convert(r.group("{", "}") or ""))
                continue
            opts = r.brackets()
            if name in DROP:
                for _ in range(DROP[name]):
                    r.group("{", "}")
                    r.brackets()
                continue
            if name in HEADINGS:
                arg = r.group("{", "}") or ""
                out.append(BREAK + BREAK + _convert(arg).strip().upper() + BREAK)
                continue
            if name == "href":
                a = r.braces(2)
                out.append(_href(a[0] if a else "", _convert(a[1]) if len(a) > 1 else ""))
                continue
            if name == "url":
                out.append(re.sub(r"^https?://(www\.)?", "", (r.group("{", "}") or "").strip()))
                continue
            if name == "textcolor":
                a = r.braces(2)
                out.append(_convert(a[-1]) if len(a) == 2 else "")
                continue
            if name == "resumeItem":
                out.append(BREAK + "- " + _convert(r.group("{", "}") or "").strip() + BREAK)
                continue
            if name in ("resumeSubheading", "resumeSubSubheading"):
                a = [_convert(x) for x in r.braces(4)]
                if len(a) == 4:                             # two rows of two; whichever cell holds the dates goes last
                    when = [x for x in (a[1], a[3]) if RX_RANGE.search(x) or re.search(r"\b(19|20)\d\d\b", x)][:1]
                    a = [a[0], a[2]] + [x for x in (a[1], a[3]) if x not in when] + when
                out.append(BREAK + _join(a) + BREAK)
                continue
            if name == "cventry":                       # moderncv: {dates}{title}{employer}{place}{grade}{description}
                a = [_convert(x) for x in r.braces(6)]
                a += [""] * (6 - len(a))
                out.append(BREAK + _join([a[1], a[2], a[3], a[4], a[0]]) + BREAK + a[5].strip() + BREAK)
                continue
            if name in ("cvitem", "cvline"):
                a = [_convert(x) for x in r.braces(2)]
                out.append(BREAK + _join(a, ": ") + BREAK)
                continue
            if name == "social":
                handle = _convert(r.group("{", "}") or "").strip()
                site = (opts[0] if opts else "").strip().lower()
                prefix = {"linkedin": "linkedin.com/in/", "github": "github.com/", "twitter": "twitter.com/"}.get(site, "")
                out.append(prefix + handle)
                continue
            args = [x for x in r.braces() if not RX_DIMEN.match(x)]       # unknown macro: keep what it says
            if name.startswith("fa") and not args:                         # fontawesome icon
                continue
            if len(args) > 1:
                out.append(BREAK + _join([_convert(x) for x in args]) + BREAK)
            elif args:
                out.append(_convert(args[0]))
            continue
        if ch in "{}$":
            r.i += 1
            continue
        if ch == "~":
            out.append(" ")
        elif ch == "&":
            out.append(" | ")
        else:
            out.append(ch)
        r.i += 1
    return "".join(out)


def latex_to_text(src: str) -> str:
    src = src.replace("\r\n", "\n").replace("\r", "\n")
    src = re.sub(r"(?<!\\)%.*", "", src)                                  # comments
    m = re.search(r"\\begin\s*\{document\}", src)
    preamble, body = (src[:m.start()], src[m.end():]) if m else ("", src)
    body = re.split(r"\\end\s*\{document\}", body)[0]
    head = []
    for name in PREAMBLE_CONTACT:                                         # moderncv keeps contact details in the preamble
        for mm in re.finditer(r"\\" + name + r"(?![a-zA-Z])", preamble):
            if re.search(r"\\(re)?newcommand\s*\{?\s*$", preamble[:mm.start()]):
                continue
            r = _Reader(preamble[mm.end():])
            opts, args = r.brackets(), r.braces(3)
            if not args:
                continue
            if name == "social":
                head.append(_convert("\\social" + "".join(f"[{o}]" for o in opts) + "{" + args[0] + "}"))
            else:
                head.append(_join([_convert(a) for a in args], " " if name in ("name", "author") else ", "))
    body = re.sub(r"\n[ \t]*\n+", r"\\par ", body)                        # a blank line ends a paragraph; a single newline is a space
    body = body.replace("\n", " ")
    text = _convert(body)
    text = text.replace("---", "-").replace("--", "-").replace("``", '"').replace("''", '"')
    lines = []
    for ln in head + text.split("\n"):
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        ln = re.sub(r"^(\|\s*)+|(\s*\|)+$", "", ln).strip()
        ln = re.sub(r"(\s*\|\s*){2,}", " | ", ln)
        if ln and ln != "-":
            lines.append(ln)
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------------------------------- text -> LaTeX

ESCAPES = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
           "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "<": r"\textless{}", ">": r"\textgreater{}", "|": r"$|$",
           "\u2013": "--", "\u2014": "---", "\u2022": r"\textbullet{}", "\u2018": "`", "\u2019": "'", "\u201c": "``", "\u201d": "''",
           "\u20b9": "Rs.", "\u2192": r"$\rightarrow$", "\u00a0": "~", "\u2026": r"\ldots{}", "\u00d7": r"$\times$"}
RX_ESC = re.compile("|".join(re.escape(k) for k in ESCAPES))
RX_LINK = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+|(?:https?://|www\.)[^\s|,;]+|\b[\w-]+(?:\.[\w-]+)*\.(?:com|in|org|io|dev|net|me)(?:/[^\s|,;]*)?")


def tex_escape(text: str) -> str:
    return RX_ESC.sub(lambda m: ESCAPES[m.group()], text)


def _linked(text: str) -> str:
    """Escape a contact line, turning e-mail addresses and URLs into links."""
    out, pos = [], 0
    for m in RX_LINK.finditer(text):
        raw = m.group().rstrip(".")
        target = "mailto:" + raw if "@" in raw else raw if raw.startswith("http") else "https://" + raw
        out.append(tex_escape(text[pos:m.start()]))
        out.append(r"\href{" + target.replace("%", r"\%").replace("#", r"\#") + "}{" + tex_escape(raw) + "}")
        pos = m.start() + len(raw)
    out.append(tex_escape(text[pos:]))
    return "".join(out)


# Standard packages only. LaTeX has no Calibri or Georgia, so each font maps to the nearest face every TeX system ships.
FONT_SETUP = {
    "sans": "\\usepackage{lmodern}\n\\usepackage[scaled=0.92]{helvet}\n\\renewcommand{\\familydefault}{\\sfdefault}",
    "times": "\\usepackage{lmodern}\n\\usepackage{mathptmx}",
    "serif": "\\usepackage{lmodern}",
}
FONT_KIND = {"Times New Roman": "times", "Georgia": "serif", "Garamond": "serif", "Cambria": "serif"}       # every other font is a sans

PREAMBLE = r"""\documentclass[<CLASS>pt,a4paper]{article}
\usepackage[margin=<MARGIN>in]{geometry}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
<FONT>
\usepackage{enumitem}
\usepackage{titlesec}
\usepackage[hidelinks]{hyperref}

% One column, standard fonts, real text: the layout resume parsers read most reliably.
\pagestyle{empty}
\setlength{\parindent}{0pt}
\setlength{\parskip}{0pt}
\titleformat{\section}{\large\bfseries}{}{0pt}{<CAPS>}<RULE>
\titlespacing*{\section}{0pt}{10pt}{5pt}
\setlist[itemize]{leftmargin=1.4em, itemsep=1pt, topsep=2pt, parsep=0pt}
"""


def _preamble(style) -> str:
    if style is None:
        fill = {"CLASS": "10", "MARGIN": "0.75", "FONT": FONT_SETUP["serif"], "CAPS": r"\MakeUppercase", "RULE": r"[\titlerule]"}
    else:
        fill = {"CLASS": str(min(12, max(10, int(style.body_pt)))), "MARGIN": f"{style.margin_in:g}",
                "FONT": FONT_SETUP[FONT_KIND.get(style.font, "sans")] + f"  % nearest standard face to {style.font}",
                "CAPS": r"\MakeUppercase" if style.heading_caps else "", "RULE": r"[\titlerule]" if style.heading_rule else ""}
        if style.line_spacing != 1.0:
            fill["FONT"] += "\n" + rf"\linespread{{{style.line_spacing:g}}}"
    out = PREAMBLE
    for k, v in fill.items():
        out = out.replace(f"<{k}>", v)
    return out


def render_latex(items: list[dict], name_text: str | None = None, style=None) -> str:
    """`items` are merged lines: {"text", "bullet", "role", "section"} (see rewrite._merged), already in display order."""
    out = [_preamble(style)]
    if name_text:
        out.append(r"\hypersetup{pdftitle={" + tex_escape(name_text) + r" - Resume}, pdfauthor={" + tex_escape(name_text) + "}}\n")
    out.append(r"\begin{document}" + "\n")
    if style is not None and style.body_pt != int(style.body_pt):        # the class knows 10, 11 and 12pt only
        out.append(rf"\fontsize{{{style.body_pt:g}}}{{{style.body_pt * 1.2:g}}}\selectfont" + "\n")
    contact = [it for it in items if it["role"] == "contact"]
    if contact:
        out.append(r"\begin{center}")
        first, rest = contact[0]["text"], [c["text"] for c in contact[1:]]
        if name_text and first.strip() != name_text.strip() and any(c.strip() == name_text.strip() for c in rest):
            rest = [first] + [c for c in rest if c.strip() != name_text.strip()]
            first = name_text
        rows = [r"  {\LARGE\bfseries " + tex_escape(first) + "}"] + ["  " + _linked(c) for c in rest]
        out.append((r"\\[3pt]" + "\n").join(rows[:2]) + ("".join(r"\\" + "\n" + x for x in rows[2:])))
        out.append(r"\end{center}" + "\n")
    in_list = False

    def close():
        nonlocal in_list
        if in_list:
            out.append(r"\end{itemize}")
            in_list = False

    for it in items:
        text, role = it["text"], it["role"]
        if role == "contact":
            continue
        if it["section"] == "skills" and role != "heading":      # "Label: a, b, c" lines, not a bullet list
            close()
            label, sep, rest = text.partition(":")
            out.append((r"\textbf{" + tex_escape(label) + ":}" + tex_escape(rest) if sep and len(label) <= 40 else tex_escape(text)) + r"\par")
            continue
        if it["bullet"]:
            if not in_list:
                out.append(r"\begin{itemize}")
                in_list = True
            out.append(r"  \item " + tex_escape(text))
            continue
        close()
        if role == "heading":
            out.append("\n" + r"\section*{" + tex_escape(text.title() if text.isupper() else text) + "}")
        elif role == "entry_header":
            m = RX_RANGE.search(text)
            if m and m.end() >= len(text.rstrip(" )")) - 1 and m.start() > 0:
                head = text[:m.start()].rstrip(" |,-(\u2013")
                out.append(r"\vspace{4pt}\textbf{" + tex_escape(head) + r"} \hfill " + tex_escape(re.sub(r"\s+-\s+", " \u2013 ", m.group())) + r"\par")
            else:
                out.append(r"\vspace{4pt}\textbf{" + tex_escape(text) + r"}\par")
        else:
            out.append(tex_escape(text) + r"\par")
    close()
    out.append("\n" + r"\end{document}" + "\n")
    return "\n".join(out)
