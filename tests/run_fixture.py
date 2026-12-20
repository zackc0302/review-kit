"""Regression test: both reviews must find every defect planted in tests/fixture/index.html.
python tests/run_fixture.py"""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT.parent / "plugins" / "review-kit" / "engine"
PORT = "8765"

EXPECT = {
    "ui": {"contrast", "target-size", "clipped-text", "reflow", "focus-visible", "reduced-motion", "bar-edges", "text-spacing", "text-200"},
    "ux": {"form", "no-busy-state", "silent-error", "dialog-focus", "dialog-trap", "dialog-escape", "dialog-aria"},
}
NOT_EXPECTED = {"ux": {"reload-url", "flow-broken"}, "ui": {"probe-error"}}
# Correct markup that must not be reported: (check, text in the finding's label).
NOT_FLAGGED = {"ui": [("clipped-text", "scrolled")], "ux": [("motion-duration", "pulse")]}


def main():
    server = subprocess.Popen([sys.executable, str(ROOT / "fixture" / "server.py"), PORT])
    time.sleep(1)
    ok = True
    try:
        for kind in ("ui", "ux"):
            out = Path(tempfile.mkdtemp(prefix=f"rk-{kind}-"))
            subprocess.run([sys.executable, str(ENGINE / "review.py"), kind, "--config", str(ROOT / "fixture" / "config.json"), "--out", str(out)], check=True)
            findings = json.loads((out / "findings.json").read_text(encoding="utf-8"))["findings"]
            found = {f["check"] for f in findings}
            missing = EXPECT[kind] - found
            extra = (NOT_EXPECTED[kind] & found) | {f"{c} on {m}" for c, m in NOT_FLAGGED[kind] for f in findings if f["check"] == c and m in f.get("label", "") + f.get("note", "")}
            print(f"{kind}: found {sorted(found)}")
            if missing or extra:
                ok = False
                print(f"{kind}: MISSING {sorted(missing)} UNEXPECTED {sorted(extra)}")
    finally:
        server.terminate()
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
