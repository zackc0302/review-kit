"""Entry point.

  python review.py ui  --config .review/config.json
  python review.py ux  --url http://localhost:5173/
  python review.py ui  --config .review/config.json --gate     # exit 1 when any 'fail' is found (for CI)
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import launch, load_config, out_dir_for, require_playwright, sign_in  # noqa: E402
from report import write_report  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Measured UI / UX review of a running web app")
    ap.add_argument("kind", choices=["ui", "ux"])
    ap.add_argument("--config", help="config file (default .review/config.json)")
    ap.add_argument("--url", help="review a single URL without a config file")
    ap.add_argument("--out", help="report folder (default .review/reports/<time>-<kind>)")
    ap.add_argument("--pages", help="comma-separated page names to review")
    ap.add_argument("--flows", help="comma-separated flow names to run (ux)")
    ap.add_argument("--gate", action="store_true", help="exit with code 1 when any finding is a 'fail'")
    ap.add_argument("--ignore", help="comma-separated checks to leave out of the gate")
    ap.add_argument("--baseline", help="JSON list of known fails; with --gate only fails not in it count")
    ap.add_argument("--write-baseline", help="write the current fails to this file and exit 0")
    ap.add_argument("--headed", action="store_true")
    args = ap.parse_args()

    require_playwright()
    from playwright.sync_api import sync_playwright

    cfg = load_config(args.config, args.url)
    if args.pages:
        cfg["only_pages"] = args.pages.split(",")
        cfg["pages"] = [p for p in cfg["pages"] if p["name"] in cfg["only_pages"]]
    if args.flows:
        cfg["only_flows"] = args.flows.split(",")
    out = Path(args.out) if args.out else out_dir_for(args.kind, cfg.get("reports_dir"))
    out.mkdir(parents=True, exist_ok=True)

    started = time.time()
    with sync_playwright() as pw:
        browser = launch(pw, args.headed)
        storage = sign_in(browser, cfg, out)
        if args.kind == "ui":
            import ui
            data = ui.run(browser, cfg, storage, out)
        else:
            import ux
            data = ux.run(browser, cfg, storage, out)
        browser.close()
    if storage:
        Path(storage).unlink(missing_ok=True)

    data["seconds"] = round(time.time() - started)
    (out / "findings.json").write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    report = write_report(data, out)
    ignored = set((args.ignore or "").split(",")) | set(cfg.get("gate_ignore", []))
    fails = [f for f in data["findings"] if f["level"] == "fail" and f["check"] not in ignored]
    if args.write_baseline:
        keys = sorted({key(f) for f in fails})
        Path(args.write_baseline).write_text(json.dumps(keys, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"baseline: {len(keys)} known fails written to {args.write_baseline}")
        return
    if args.baseline and Path(args.baseline).is_file():
        known = set(json.loads(Path(args.baseline).read_text(encoding="utf-8")))
        new = [f for f in fails if key(f) not in known]
        fixed = known - {key(f) for f in fails}
        print(f"baseline: {len(fails) - len(new)} known, {len(new)} new" + (f", {len(fixed)} fixed (remove them from the baseline)" if fixed else ""))
        for f in new:
            print(f"  NEW {key(f)}: {f['note'][:160]}")
        fails = new
    warns = [f for f in data["findings"] if f["level"] == "warn"]
    print(f"{args.kind} review: {len(fails)} fail, {len(warns)} warn, {data['seconds']} s")
    print(f"report: {report}")
    print(f"data:   {out / 'findings.json'}")
    if args.gate and fails:
        sys.exit(1)


def key(f):
    """Stable across builds: CSS-module hashes and generated ids are dropped from the element label."""
    label = re.sub(r"_([A-Za-z][\w-]*?)_[a-z0-9]{5}_\d+", r"\1", f.get("label") or "")
    label = re.sub(r"(radix-)?_r_\w+?_", "", label)
    return f"{f.get('page') or f.get('flow')}|{f['check']}|{label}"


if __name__ == "__main__":
    main()
