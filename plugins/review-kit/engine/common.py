"""Config, browser, sign-in and step running shared by the UI and UX reviews."""
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlparse

HERE = Path(__file__).resolve().parent
PROBES = HERE / "probes"
AXE = HERE / "vendor" / "axe.min.js"

DEFAULT_VIEWPORTS = [
    {"name": "desktop", "width": 1440, "height": 900},
    {"name": "phone", "width": 390, "height": 844, "touch": True},
]


def require_playwright():
    try:
        import playwright  # noqa: F401
    except ImportError:
        sys.exit("Playwright for Python is missing. Run: python setup_env.py  (or: pip install playwright)")


def expand(value):
    """${NAME} in config strings comes from the environment, so passwords stay out of the file."""
    if isinstance(value, str):
        def sub(m):
            if m.group(1) not in os.environ:
                sys.exit(f"Config needs the environment variable {m.group(1)}")
            return os.environ[m.group(1)]
        return re.sub(r"\$\{(\w+)\}", sub, value)
    if isinstance(value, list):
        return [expand(v) for v in value]
    if isinstance(value, dict):
        return {k: expand(v) for k, v in value.items()}
    return value


def load_config(path=None, url=None):
    if url:
        parts = urlparse(url)
        base = f"{parts.scheme}://{parts.netloc}"
        cfg = {"base_url": base, "pages": [{"name": parts.path.strip("/") or "home", "path": parts.path or "/"}]}
    else:
        file = Path(path or ".review/config.json")
        if not file.is_file():
            sys.exit(f"No config at {file}. Pass --url, or write one (see the skill's config.md).")
        cfg = json.loads(file.read_text(encoding="utf-8"))
    cfg = expand(cfg)
    cfg.setdefault("viewports", DEFAULT_VIEWPORTS)
    cfg.setdefault("themes", [{"name": "default"}])
    cfg.setdefault("pages", [{"name": "home", "path": "/"}])
    cfg.setdefault("flows", [])
    cfg.setdefault("latency_ms", 1500)
    cfg.setdefault("api_pattern", "**/api/**")
    return cfg


def launch(pw, headed=False):
    errors = []
    for channel in (None, "msedge", "chrome"):
        try:
            return pw.chromium.launch(headless=not headed, channel=channel) if channel else pw.chromium.launch(headless=not headed)
        except Exception as e:  # noqa: BLE001 - try the next browser
            errors.append(str(e).splitlines()[0])
    sys.exit("No browser found. Run: python -m playwright install chromium\n" + "\n".join(errors))


def new_context(browser, cfg, vp, reduced=False, scheme=None, storage=None):
    ctx = browser.new_context(
        viewport={"width": vp["width"], "height": vp["height"]},
        device_scale_factor=vp.get("scale", 1),
        is_mobile=bool(vp.get("touch")), has_touch=bool(vp.get("touch")),
        reduced_motion="reduce" if reduced else "no-preference",
        color_scheme=scheme or "light",
        locale=cfg.get("locale"),
        storage_state=storage,
    )
    ctx.set_default_timeout(cfg.get("timeout_ms", 10000))
    return ctx


def url_of(cfg, path):
    return urljoin(cfg["base_url"].rstrip("/") + "/", path.lstrip("/")) if not path.startswith("http") else path


def locator(page, target):
    """A step target: CSS, or Playwright's text= / role= selectors."""
    return page.locator(target).first


def settle(page, ms=600):
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except Exception:  # noqa: BLE001 - pages that poll never go idle
        pass
    page.wait_for_timeout(ms)


def run_step(page, cfg, step):
    """One step of a flow or of a page's setup. Returns a short description for the report."""
    if "goto" in step:
        page.goto(url_of(cfg, step["goto"]))
        settle(page)
        return f"go to {step['goto']}"
    if "click" in step:
        locator(page, step["click"]).click()
        return f"click {step['click']}"
    if "tap" in step:
        locator(page, step["tap"]).tap()
        return f"tap {step['tap']}"
    if "hover" in step:
        locator(page, step["hover"]).hover()
        return f"hover {step['hover']}"
    if "fill" in step:
        locator(page, step["fill"]).fill(step.get("value", ""))
        return f"fill {step['fill']}"
    if "type" in step:
        page.keyboard.type(step["type"], delay=step.get("delay", 40))
        return f"type {step['type']!r}"
    if "press" in step:
        page.keyboard.press(step["press"])
        return f"press {step['press']}"
    if "wait" in step:
        page.wait_for_timeout(step["wait"])
        return f"wait {step['wait']}ms"
    if "expect" in step:
        locator(page, step["expect"]).wait_for(state="visible", timeout=step.get("timeout", 10000))
        return f"see {step['expect']}"
    if "eval" in step:
        page.evaluate(step["eval"])
        return "script"
    if "theme" in step:
        apply_theme(page, cfg, step["theme"])
        return f"theme {step['theme']}"
    raise ValueError(f"Unknown step: {step}")


def apply_theme(page, cfg, name):
    for theme in cfg["themes"]:
        if theme["name"] == name and theme.get("script"):
            page.evaluate(theme["script"])
            page.wait_for_timeout(300)


def sign_in(browser, cfg, out_dir):
    """Runs the config's sign-in steps once and returns a storage state file for every later context."""
    login = cfg.get("login")
    if not login:
        return None
    vp = cfg["viewports"][0]
    ctx = new_context(browser, cfg, vp)
    page = ctx.new_page()
    page.goto(url_of(cfg, login.get("path", "/")))
    settle(page, 300)
    for step in login["steps"]:
        run_step(page, cfg, step)
    if login.get("expect"):
        locator(page, login["expect"]).wait_for(state="visible", timeout=15000)
    settle(page, 300)
    state = Path(out_dir) / "auth-state.json"
    ctx.storage_state(path=str(state))
    ctx.close()
    return str(state)


def watch(page, sink):
    """Console errors and failed requests, for the report."""
    page.on("console", lambda m: m.type == "error" and sink.append({"kind": "console", "text": m.text[:300]}))
    page.on("pageerror", lambda e: sink.append({"kind": "pageerror", "text": str(e)[:300]}))
    page.on("response", lambda r: r.status >= 400 and sink.append({"kind": "http", "text": f"{r.status} {r.request.method} {urlparse(r.url).path}"}))
    page.on("requestfailed", lambda r: sink.append({"kind": "network", "text": f"{r.failure} {r.method} {urlparse(r.url).path}"}))


def out_dir_for(kind, base=None):
    from datetime import datetime
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = Path(base or ".review/reports") / f"{stamp}-{kind}"
    path.mkdir(parents=True, exist_ok=True)
    return path
