"""Checks and installs what the review engine needs: Playwright for Python and a Chromium it can drive.
Prints the Python command to use. Safe to run again."""
import subprocess
import sys


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd).returncode == 0


def has_playwright():
    try:
        import playwright  # noqa: F401
        return True
    except ImportError:
        return False


def browser_ok():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        for channel in (None, "msedge", "chrome"):
            try:
                b = pw.chromium.launch(channel=channel) if channel else pw.chromium.launch()
                b.close()
                return channel or "chromium"
            except Exception:  # noqa: BLE001 - try the next one
                continue
    return None


def main():
    if not has_playwright():
        if not run([sys.executable, "-m", "pip", "install", "--user", "--quiet", "playwright"]):
            sys.exit("pip install playwright failed; install it by hand, then run this again.")
        import site
        sys.path.append(site.getusersitepackages())
    found = browser_ok()
    if not found:
        run([sys.executable, "-m", "playwright", "install", "chromium"])
        found = browser_ok()
    if not found:
        sys.exit("No browser could start. Try: python -m playwright install --with-deps chromium")
    print(f"ready: python={sys.executable} browser={found}")


if __name__ == "__main__":
    main()
