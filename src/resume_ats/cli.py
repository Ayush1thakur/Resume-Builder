"""Command line: `ats serve`, `ats check RESUME`, `ats match RESUME JD`."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .config import load_config
from .datafiles import load_data
from .pipeline import analyze

ROOT = Path(__file__).resolve().parents[2]


def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--region", default=None, choices=["india_private", "india_campus", "global"])
    p.add_argument("--strictness", default=None, choices=["strict", "lenient"])
    p.add_argument("--stage", default="auto", choices=["auto", "fresher", "experienced"])
    p.add_argument("--as-of", default=None, help="Reference date for 'Present' (YYYY-MM-DD); default today")
    p.add_argument("--json", action="store_true", help="Print the full report as JSON")
    p.add_argument("--fail-under", type=float, default=None)


def _report(args, jd_text: str) -> int:
    cfg = load_config(ROOT / "config" / "scoring.yaml", args.region, args.strictness)
    as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
    path = Path(args.resume)
    a = analyze(path.read_bytes(), path.name, data=load_data(ROOT / "data"), cfg=cfg, as_of=as_of, jd_text=jd_text,
                stage=args.stage)
    r = a.report
    if args.json:
        print(json.dumps(r, indent=2, ensure_ascii=False))
    if r["fatal"]:
        print(f"Could not read the resume: {r['fatal']['message']}\n{r['fatal']['fix']}", file=sys.stderr)
        return 2
    s = r["scores"]
    if not args.json:
        print(f"Resume: {r['inputs']['resume_filename']}   as of {r['inputs']['as_of']}   {cfg.region} / {cfg.strictness}")
        print(f"Parseability {s['parseability']['score']} ({s['parseability']['band']})   "
              f"Quality {s['quality']['score']} ({s['quality']['band']})"
              + (f"   JD match {s['jd_match']['score']} ({s['jd_match']['band']})" if s["jd_match"] else ""))
        if r.get("coverage"):
            c = r["coverage"]
            print(f"Grade {c['grade']}: required {c['basic_met']}/{c['basic_total']}, preferred {c['preferred_met']}/{c['preferred_total']}")
        print(f"Overall {s['overall']['score']} ({s['overall']['band']}) = {s['overall']['formula']}")
        print("\nTop fixes:")
        for f in r["fix_list"][:8]:
            print(f"  {f['rank']:>2}. [{f['rule_id']}] +{f['overall_gain']}  {f['message'][:100]}")
    if args.fail_under is not None and float(s["overall"]["score"]) < args.fail_under:
        return 3
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ats", description="Deterministic ATS check, JD matching and resume updating.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sv = sub.add_parser("serve", help="Start the local API server (the UI runs separately from frontend/)")
    sv.add_argument("--port", type=int, default=8765)
    sv.add_argument("--no-reload", action="store_true", help="Do not restart the server when its code changes")
    ck = sub.add_parser("check", help="Check a resume")
    ck.add_argument("resume", help="PDF, DOCX, LaTeX (.tex) or text file")
    _common(ck)
    mt = sub.add_parser("match", help="Compare a resume with a job description")
    mt.add_argument("resume")
    mt.add_argument("jd", help="Path to a .txt or .md file, or - for standard input")
    _common(mt)
    args = ap.parse_args(argv)
    if args.cmd == "serve":
        import uvicorn
        print(f"Resume-Builder is running at http://127.0.0.1:{args.port}  (Ctrl+C to stop)")
        # Reloading matters: a server left running from before an update keeps answering with the old code, and its new pages show 404.
        src = Path(__file__).resolve().parent
        uvicorn.run("resume_ats.server:app", host="127.0.0.1", port=args.port, log_level="warning",
                    reload=not args.no_reload, reload_dirs=[str(src)] if not args.no_reload else None,
                    # Without these a reload waits for the frontend's open connections to close, which they never do.
                    timeout_graceful_shutdown=2, timeout_keep_alive=2)
        return 0
    try:
        jd = ""
        if args.cmd == "match":
            jd = sys.stdin.read() if args.jd == "-" else Path(args.jd).read_text(encoding="utf-8")
        return _report(args, jd)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
