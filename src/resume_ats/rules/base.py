"""Rule registry, the result builder and deduction modes (spec §7.1–§7.2)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction

from ..config import Config, F
from ..datafiles import DataBundle
from ..models import Resume
from ..textutil import clip

PARSE_CATS = ("file", "layout", "typography", "sections", "contact", "dates")
QUALITY_CATS = ("impact", "wording", "bullets", "length", "conventions", "integrity")
SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
RULES: list[dict] = []


@dataclass
class Ctx:
    res: Resume
    data: DataBundle
    cfg: Config
    as_of: date
    jd: object | None = None
    match: dict | None = None
    search: dict | None = None
    user_queries: list[str] = field(default_factory=list)

    @property
    def lay(self) -> dict:
        return self.res.layout

    @property
    def stage(self) -> str:
        return self.res.derived["career_stage"]

    @property
    def kind(self) -> str:
        return self.res.raw.kind

    def line(self, i: int | None) -> str:
        return self.res.lines[i].text if i is not None and 0 <= i < len(self.res.lines) else ""


@dataclass
class Result:
    rule_id: str
    title: str
    category: str
    counts_in: str
    severity: str
    status: str = "pass"
    points_max: Fraction = Fraction(0)
    points_lost: Fraction = Fraction(0)
    measured: str | None = None
    threshold: str | None = None
    message: str = ""
    fix: str = ""
    findings: list[dict] = field(default_factory=list)
    findings_truncated: int = 0
    source: str = "project default"
    _hit: Fraction = Fraction(0)

    # ---- builder helpers
    def hit(self, points, evidence: str, fix: str = "", line: int | None = None, detail: str | None = None, **meta):
        self.findings.append({"evidence": clip(str(evidence)), "fix": fix or self.fix, "line": line,
                              "detail": detail, "points": F(points), **meta})
        self._hit += F(points)

    def note(self, evidence: str, fix: str = "", line: int | None = None, detail: str | None = None, **meta):
        self.hit(0, evidence, fix, line, detail, **meta)

    def fail(self, message: str, fix: str = "", lost=None):
        self.status, self.message, self.fix = "fail", message, fix or self.fix
        self.points_lost = self.points_max if lost is None else F(lost)

    def warn(self, message: str, fix: str = "", lost=None):
        self.status, self.message, self.fix = "warn", message, fix or self.fix
        self.points_lost = self.points_max / 2 if lost is None else F(lost)

    def info(self, message: str, fix: str = ""):
        self.status, self.message, self.fix = "info", message, fix or self.fix

    def na(self, why: str = "Not applicable to this input."):
        self.status, self.message = "na", why

    def skipped(self, why: str):
        self.status, self.message = "skipped", why

    def unknown(self, message: str):
        self.status, self.message = "unknown", message

    def ratio(self, value, target, floor, message: str, fix: str = ""):
        value, target, floor = F(value), F(target), F(floor)
        if value >= target:
            return
        frac = min(Fraction(1), max(Fraction(0), (target - value) / (target - floor)))
        self.points_lost = self.points_max * frac
        self.status = "fail" if value <= floor else "warn"
        self.message, self.fix = message, fix or self.fix

    def finish(self):
        if self.findings and self.status == "pass":
            if self.severity == "info" or (self.points_max == 0 and self.counts_in in ("parseability", "quality")):
                self.status = "info"
            elif self.counts_in in ("parseability", "quality"):
                self.points_lost = min(self.points_max, self._hit)
                self.status = "fail" if self.points_lost >= self.points_max else "warn"
                if self._hit == 0:
                    self.status, self.points_lost = "info", Fraction(0)
            else:
                self.status = "warn"
        if self.status in ("pass", "info", "na", "skipped", "unknown"):
            self.points_lost = Fraction(0)
        self.points_lost = min(self.points_lost, self.points_max)
        if not self.message:
            if self.findings:
                self.message = self.findings[0]["evidence"] if len(self.findings) == 1 else f"{len(self.findings)} findings."
            elif self.status == "pass":
                self.message = "No problem found."
        if not self.fix and self.findings:
            self.fix = self.findings[0]["fix"]
        self.findings.sort(key=lambda f: (f["line"] if f["line"] is not None else 10 ** 6))
        if len(self.findings) > 50:
            self.findings_truncated = len(self.findings) - 50
            self.findings = self.findings[:50]
        return self


def rule(rule_id: str, title: str, category: str, severity: str, points, source: str = "project default",
         needs_jd: bool = False, geometry: bool = False):
    counts = "parseability" if category in PARSE_CATS else "quality" if category in QUALITY_CATS else category

    def deco(fn):
        RULES.append({"id": rule_id, "title": title, "category": category, "counts_in": counts,
                      "severity": severity, "points": F(points), "source": source, "fn": fn,
                      "needs_jd": needs_jd, "geometry": geometry})
        return fn
    return deco


def catalogue(cfg: Config) -> list[dict]:
    out = []
    for meta in RULES:
        o = cfg.rule(meta["id"])
        out.append({"id": meta["id"], "title": meta["title"], "category": meta["category"],
                    "counts_in": meta["counts_in"], "severity": o.get("severity", meta["severity"]),
                    "points": str(F(o.get("points", meta["points"]))), "enabled": o.get("enabled", True),
                    "source": meta["source"]})
    return out


def run_rules(c: Ctx) -> list[Result]:
    results = []
    for meta in RULES:
        o = c.cfg.rule(meta["id"])
        if o.get("enabled", True) is False:
            continue
        r = Result(meta["id"], meta["title"], meta["category"], meta["counts_in"],
                   o.get("severity", meta["severity"]), points_max=F(o.get("points", meta["points"])),
                   source=meta["source"])
        try:
            if meta["needs_jd"] and c.jd is None:
                r.na("Needs a job description.")
            elif meta["geometry"] and c.kind == "txt":
                r.na("Needs a PDF or DOCX file; plain text carries no layout.")
            else:
                meta["fn"](c, r)
        except Exception as exc:  # a broken rule never stops the run (§7.2)
            r.findings, r._hit = [], Fraction(0)
            r.skipped(f"Internal error in rule {meta['id']}: {type(exc).__name__}: {exc}")
        results.append(r.finish())
    return results
