"""Data models shared by the pipeline (a condensed form of spec §3)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Line:
    index: int
    text: str                       # normalised text (hidden text removed)
    raw: str = ""                   # text before normalisation
    page: int | None = None
    x0: float | None = None
    x1: float | None = None
    top: float | None = None
    bottom: float | None = None
    font: str | None = None
    size: float | None = None
    bold: bool = False
    italic: bool = False
    all_caps: bool = False
    big_gap: bool = False           # a larger-than-usual vertical gap (or blank line) above
    style_heading: bool = False     # DOCX "Heading N" / "Title" style
    in_table: bool = False
    gap_splits: list[int] = field(default_factory=list)   # char offsets of wide horizontal gaps (PDF)
    is_bullet: bool = False
    bullet_glyph: str | None = None
    section: str = "contact"
    entry_id: str | None = None
    role: str = "unassigned"        # heading | entry_header | bullet | bullet_continuation | paragraph | contact
    body: str = ""                  # text with the bullet glyph removed


@dataclass
class RawDoc:
    kind: str                       # pdf | docx | txt
    filename: str
    sha256: str
    size_bytes: int
    lines: list[Line] = field(default_factory=list)
    layout: dict = field(default_factory=dict)
    meta: dict = field(default_factory=dict)
    fatal: str | None = None        # unsupported | encrypted | no_text | unreadable
    fatal_detail: str = ""
    ext_mismatch: bool = False


@dataclass
class YM:
    year: int
    month: int
    precision: str                  # month | year
    raw: str
    is_present: bool
    format_class: str

    @property
    def idx(self) -> int:
        return self.year * 12 + self.month - 1

    def label(self) -> str:
        if self.is_present:
            return "Present"
        months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
        return f"{months[self.month - 1]} {self.year}" if self.precision == "month" else str(self.year)


@dataclass
class DateRange:
    start: YM | None
    end: YM | None
    sep_kind: str | None            # dash | word
    span: tuple[int, int]
    raw: str


@dataclass
class Bullet:
    id: str
    text: str
    line: int
    lines: list[int]
    section: str
    entry_id: str | None
    word_count: int = 0
    rendered_lines: int = 1
    ends_with_period: bool = False
    opener_token: str = ""
    opener_class: str = "other"
    canonical_verb: str | None = None
    verb_categories: list[str] = field(default_factory=list)
    leading_adverb: str | None = None
    tense: str = "none"
    metrics: list[dict] = field(default_factory=list)
    metric_weight: float = 0.0
    xyz: int = 0
    weak_phrases: list[dict] = field(default_factory=list)
    buzzwords: list[dict] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)


@dataclass
class Entry:
    id: str
    kind: str                       # experience | education | project
    header_lines: list[int] = field(default_factory=list)
    header_text: str = ""
    title: str | None = None
    company: str | None = None
    location: str | None = None
    start: YM | None = None
    end: YM | None = None
    date_raw: str | None = None
    date_sep: str | None = None
    date_line: int | None = None
    title_line: int | None = None
    date_first: bool = False
    is_current: bool = False
    employment_type: str = "unspecified"
    months: int | None = None
    signature: str = ""
    bullets: list[Bullet] = field(default_factory=list)
    paragraph_lines: list[int] = field(default_factory=list)
    # education
    degree_raw: str | None = None
    degree_canonical: str | None = None
    level: str | None = None
    field_of_study: str | None = None
    institution: str | None = None
    grade: dict | None = None
    # project
    name: str | None = None
    tech_line: str | None = None

    @property
    def label(self) -> str:
        if self.kind == "experience":
            bits = [b for b in (self.title, self.company) if b]
            return " at ".join(bits) if bits else (self.header_text or self.id)
        if self.kind == "education":
            return self.degree_raw or self.institution or self.header_text or self.id
        return self.name or self.header_text or self.id

    @property
    def valid(self) -> bool:
        return bool(self.start and self.end and self.end.idx >= self.start.idx)


@dataclass
class Mention:
    canonical: str
    surface: str
    kind: str                       # canonical | alias
    line: int
    section: str
    entry_id: str | None


@dataclass
class SkillEvidence:
    canonical: str
    type: str
    category: str
    count: int = 0
    surfaces: list[str] = field(default_factory=list)
    sections: list[str] = field(default_factory=list)
    entry_ids: list[str] = field(default_factory=list)
    evidence_level: str = "skills_list_only"
    months_experience: int | None = None
    last_used: YM | None = None
    first_line: int = 0


@dataclass
class Resume:
    raw: RawDoc
    lines: list[Line]
    sections: list[dict] = field(default_factory=list)
    contact: dict = field(default_factory=dict)
    summary: dict | None = None
    experience: list[Entry] = field(default_factory=list)
    education: list[Entry] = field(default_factory=list)
    projects: list[Entry] = field(default_factory=list)
    skills_section: dict | None = None
    skills: dict[str, SkillEvidence] = field(default_factory=dict)
    mentions: list[Mention] = field(default_factory=list)
    bullets: list[Bullet] = field(default_factory=list)
    derived: dict = field(default_factory=dict)
    all_dates: list[tuple[YM, int]] = field(default_factory=list)   # (date, line) in experience and education
    text: str = ""
    tokens: list = field(default_factory=list)

    @property
    def layout(self) -> dict:
        return self.raw.layout

    def section_types(self) -> list[str]:
        return [s["type"] for s in self.sections]

    def has(self, typ: str) -> bool:
        return any(s["type"] == typ for s in self.sections)
