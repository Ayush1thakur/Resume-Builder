"""Logging for the server: one line per API request and per agent event, on the console and in a file next to the database.

The file (output/ats.log by default) stays on this computer. The Gemini key is never logged.
"""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from . import db

log = logging.getLogger("resume_ats")
FORMAT = "%(asctime)s %(levelname)-7s %(name)s  %(message)s"


def log_path():
    return db.db_path().with_name("ats.log")


def setup() -> None:
    """Idempotent: safe to call again when the server reloads or the database path changes."""
    want = str(log_path())
    if getattr(log, "_ats_file", None) == want:
        return
    for h in list(log.handlers):
        log.removeHandler(h)
        h.close()
    log.setLevel(logging.INFO)
    log.propagate = False
    fmt = logging.Formatter(FORMAT, datefmt="%Y-%m-%d %H:%M:%S")
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    log.addHandler(console)
    try:
        log_path().parent.mkdir(parents=True, exist_ok=True)
        file = RotatingFileHandler(want, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        file.setFormatter(fmt)
        log.addHandler(file)
    except OSError as exc:                       # a read-only folder must not stop the server
        log.warning("No log file: %s", exc)
    log._ats_file = want
