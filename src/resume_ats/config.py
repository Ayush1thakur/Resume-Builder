"""Load config/scoring.yaml, apply strictness and region overlays, and hash the result (spec §8.9)."""
from __future__ import annotations

import copy
import hashlib
import json
from fractions import Fraction
from pathlib import Path

import yaml

REGIONS = ("india_private", "india_campus", "global")
STRICTNESS = ("strict", "lenient")


def F(value) -> Fraction:
    """Exact conversion: numbers from YAML never pass through binary floating point."""
    return value if isinstance(value, Fraction) else Fraction(str(value))


def _merge(target: dict, value: dict) -> None:
    for k, v in value.items():
        if isinstance(v, dict) and isinstance(target.get(k), dict):
            _merge(target[k], v)
        else:
            target[k] = copy.deepcopy(v)


def _apply(cfg: dict, overlay: dict) -> None:
    for path, value in (overlay or {}).items():
        node = cfg
        parts = path.split(".")
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        if isinstance(value, dict):
            _merge(node.setdefault(parts[-1], {}), value)
        else:
            node[parts[-1]] = value


class Config:
    def __init__(self, raw: dict, region: str, strictness: str):
        self.region, self.strictness = region, strictness
        cfg = copy.deepcopy(raw)
        overlays = cfg.pop("overlays", {})
        _apply(cfg, overlays.get("strictness", {}).get(strictness, {}))
        _apply(cfg, overlays.get("region", {}).get(region, {}))
        self.d = cfg
        for score in ("parseability", "quality"):
            total = sum(F(v) for v in cfg["scores"][score]["categories"].values())
            if total != 100:
                raise ValueError(f"Category caps for {score} sum to {total}, not 100")
        canon = json.dumps(cfg, sort_keys=True, separators=(",", ":"), default=str)
        self.sha256 = hashlib.sha256(canon.encode()).hexdigest()
        self.version = str(cfg.get("config_version", "0"))

    def get(self, path: str, default=None):
        node = self.d
        for p in path.split("."):
            if not isinstance(node, dict) or p not in node:
                return default
            node = node[p]
        return node

    def f(self, path: str, default=0) -> Fraction:
        return F(self.get(path, default))

    def rule(self, rule_id: str) -> dict:
        return self.d.get("rules", {}).get(rule_id, {}) or {}

    def param(self, rule_id: str, name: str, default):
        return (self.rule(rule_id).get("params") or {}).get(name, default)


def load_config(path: str | Path, region: str | None = None, strictness: str | None = None) -> Config:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    region = region or raw["profiles"]["default_region"]
    strictness = strictness or raw["profiles"]["default_strictness"]
    if region not in REGIONS:
        raise ValueError(f"Unknown region '{region}'")
    if strictness not in STRICTNESS:
        raise ValueError(f"Unknown strictness '{strictness}'")
    return Config(raw, region, strictness)
