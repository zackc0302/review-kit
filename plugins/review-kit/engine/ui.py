"""Measured UI checks: every configured page at every viewport and theme, plus the stress passes WCAG asks for
(320 px reflow, text spacing, 200% text, reduced motion, keyboard focus)."""
import json
from pathlib import Path

from common import AXE, PROBES, apply_theme, locator, new_context, run_step, settle, url_of, watch

UI_JS = (PROBES / "ui.js").read_text(encoding="utf-8")
AXE_JS = AXE.read_text(encoding="utf-8")
SPACING_CSS = "*{line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}p{margin-bottom:2em!important}"
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
MAX_TABS = 40

OVERLAY = """items => {
  document.querySelectorAll('[data-review-overlay]').forEach(n => n.remove())
  const groups = new Map()
  for (const it of items) {
    if (!it.rect || !it.rect.w) continue
    const key = [it.rect.x, it.rect.y, it.rect.w, it.rect.h].map(Math.round).join(',')
    const g = groups.get(key) || { rect: it.rect, ns: [], fail: false }
    g.ns.push(it.n); g.fail = g.fail || it.level === 'fail'
    groups.set(key, g)
  }
  for (const g of groups.values()) {
    const color = g.fail ? '#d93036' : '#c27c0e'
    const x = Math.max(0, g.rect.x - 3), y = Math.max(0, g.rect.y - 3)
    const box = document.createElement('div')
    box.setAttribute('data-review-overlay', '')
    Object.assign(box.style, { position: 'absolute', left: x + 'px', top: y + 'px', width: g.rect.w + 6 + 'px', height: g.rect.h + 6 + 'px',
      border: `2px solid ${color}`, background: color + '14', borderRadius: '4px', zIndex: 2147483647, pointerEvents: 'none', boxSizing: 'border-box' })
    const tag = document.createElement('span')
    tag.textContent = g.ns.join(',')
    Object.assign(tag.style, { position: 'absolute', right: '-2px', top: y < 20 ? '100%' : '-20px', background: color, color: '#fff',
      font: '600 12px/18px system-ui', padding: '0 6px', borderRadius: '3px', whiteSpace: 'nowrap' })
    box.appendChild(tag)
    document.body.appendChild(box)
  }
}"""


def open_page(browser, cfg, spec, vp, storage, theme=None, reduced=False, scheme=None):
    ctx = new_context(browser, cfg, vp, reduced=reduced, scheme=scheme, storage=storage)
    page = ctx.new_page()
    events = []
    watch(page, events)
    page.goto(url_of(cfg, spec["path"]))
    settle(page, cfg.get("settle_ms", 800))
    if theme:
        apply_theme(page, cfg, theme)
    for step in spec.get("steps", []):
        run_step(page, cfg, step)
    page.wait_for_timeout(400)
    return ctx, page, events


def probe(page, **opts):
    page.evaluate(UI_JS)
    page.evaluate("o => window.__ui.run(o)", opts)
    return page.evaluate("() => window.__ui.serialize()")


def axe(page):
    page.evaluate(AXE_JS)
    result = page.evaluate("""tags => axe.run(document, { runOnly: { type: 'tag', values: tags }, resultTypes: ['violations'] })
      .then(r => r.violations.map(v => ({ id: v.id, impact: v.impact, help: v.help, url: v.helpUrl,
        nodes: v.nodes.slice(0, 8).map(n => { const el = document.querySelector(n.target[0]); const r = el && el.getBoundingClientRect();
          return { target: n.target.join(' '), summary: (n.failureSummary || '').split('\\n').slice(0, 3).join(' '),
            rect: r ? { x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height } : null } }) })))""", AXE_TAGS)
    out = []
    for v in result:
        # Our own contrast check reads modern colour syntax; axe's is kept only where ours had nothing to say.
        if v["id"] in ("color-contrast", "target-size"):
            continue
        level = "fail" if v["impact"] in ("serious", "critical") else "warn"
        for n in v["nodes"]:
            out.append({"check": f"axe:{v['id']}", "level": level, "note": f"{v['help']} ({v['impact']}). {n['summary']}",
                        "label": n["target"], "rect": n["rect"], "data": {"help": v["url"]}, "target": n["target"]})
    return out


def focus_pass(page):
    """Tabs through the page: each stop must look different when focused (2.4.7) and not sit under other content (2.4.11)."""
    page.evaluate(UI_JS)
    # No mouse click to reset focus: it would close any open dialog or menu the page state depends on.
    page.evaluate("() => { document.activeElement && document.activeElement.blur && document.activeElement.blur(); window.scrollTo(0, 0) }")
    found, seen = [], set()
    for _ in range(MAX_TABS):
        page.keyboard.press("Tab")
        page.wait_for_timeout(120)
        r = page.evaluate("""() => {
          const el = document.activeElement
          if (!el || el === document.body) return null
          const key = window.__ui.label(el) + '|' + el.getBoundingClientRect().top
          const focused = window.__ui.look(el)
          el.blur()
          const plain = window.__ui.look(el)
          el.focus({ focusVisible: true })
          el.scrollIntoView({ block: 'nearest' })
          const b = el.getBoundingClientRect()
          let hidden = b.width > 0 && b.height > 0
          for (const [fx, fy] of [[.5, .5], [.2, .2], [.8, .8], [.2, .8], [.8, .2]]) {
            const top = document.elementFromPoint(b.left + b.width * fx, b.top + b.height * fy)
            if (!top || top === el || el.contains(top) || top.contains(el)) { hidden = false; break }
          }
          return { key, same: focused === plain, hidden, label: window.__ui.label(el),
                   rect: { x: b.left + scrollX, y: b.top + scrollY, w: b.width, h: b.height } }
        }""")
        if not r or r["key"] in seen:
            if r is None:
                continue
            break
        seen.add(r["key"])
        if r["same"]:
            field = r["label"].startswith(("input", "textarea"))
            found.append({"check": "focus-visible", "level": "warn" if field else "fail",
                          "note": "only the text caret shows focus; check against 2.4.7 and the house rules" if field else "nothing changes when it gets keyboard focus",
                          "label": r["label"], "rect": r["rect"]})
        if r["hidden"]:
            found.append({"check": "focus-obscured", "level": "fail", "note": "keyboard focus lands under other content", "label": r["label"], "rect": r["rect"]})
    return found


def annotate(page, items, path, crops=12):
    """Screenshot of the viewport with numbered boxes; findings outside it get their own close-up,
    since many apps scroll inside a fixed frame and a full-page capture shows them as blank space."""
    page.evaluate("() => { document.activeElement && document.activeElement.blur && document.activeElement.blur(); window.scrollTo(0, 0) }")
    vw, vh = page.evaluate("() => [innerWidth, innerHeight]")
    inside = lambda r: r and r["y"] < vh and r["y"] + r["h"] > 0 and r["x"] < vw and r["x"] + r["w"] > 0
    page.evaluate(OVERLAY, [i for i in items if inside(i.get("rect"))])
    page.screenshot(path=str(path))
    page.evaluate("() => document.querySelectorAll('[data-review-overlay]').forEach(n => n.remove())")
    done = 0
    for it in items:
        if inside(it.get("rect")) or done >= crops or it["level"] != "fail" and done >= crops // 2:
            continue
        rect = page.evaluate("""it => {
          const el = it.i !== undefined && window.__ui && window.__ui.last[it.i] ? window.__ui.last[it.i].el
                   : it.target ? document.querySelector(it.target) : null
          if (!el || !el.getBoundingClientRect) return null
          el.scrollIntoView({ block: 'center', inline: 'center' })
          const r = el.getBoundingClientRect()
          return { x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height, vx: r.left, vy: r.top }
        }""", {"i": it.get("i"), "target": it.get("target")})
        if not rect or not rect["w"]:
            continue
        page.evaluate(OVERLAY, [{**it, "rect": rect}])
        pad = 60
        x0, y0 = max(0, rect["vx"] - pad), max(0, rect["vy"] - pad)
        clip = {"x": x0, "y": y0, "width": min(vw - x0, rect["w"] + 2 * pad), "height": min(vh - y0, rect["h"] + 2 * pad)}
        if clip["width"] > 4 and clip["height"] > 4:
            crop = path.with_name(f"{path.stem}-n{it['n']}.png")
            page.screenshot(path=str(crop), clip=clip)
            it["crop"] = crop.name
            done += 1
        page.evaluate("() => document.querySelectorAll('[data-review-overlay]').forEach(n => n.remove())")


def review_page(browser, cfg, spec, storage, out):
    """All passes for one page; returns findings with where they were seen and the screenshots taken."""
    findings, shots, logs = [], [], []
    schemes = cfg.get("color_schemes", ["light", "dark"]) if cfg.get("emulate_color_scheme") else [None]
    vps = [v for v in cfg["viewports"] if not spec.get("viewports") or v["name"] in spec["viewports"]]
    for vp in vps:
        for theme in cfg["themes"]:
            for scheme in schemes:
                where = "/".join(x for x in (vp["name"], theme["name"] if len(cfg["themes"]) > 1 else "", scheme or "") if x)
                try:
                    ctx, page, events = open_page(browser, cfg, spec, vp, storage, theme=theme["name"], scheme=scheme)
                except Exception as e:  # noqa: BLE001 - report the page and go on with the rest
                    findings.append({"check": "page-broken", "level": "fail", "note": f"could not reach this state: {str(e).splitlines()[0][:200]}",
                                     "label": "", "rect": None, "page": spec["name"], "where": where, "shot": None})
                    continue
                items = probe(page, touch=bool(vp.get("touch"))) + axe(page)
                if vp is vps[0] and theme is cfg["themes"][0] and scheme in (None, "light"):
                    items += focus_pass(page)
                for n, it in enumerate(items, 1):
                    it["n"] = n
                shot = out / f"{spec['name']}-{where.replace('/', '-')}.png"
                annotate(page, items, shot)
                shots.append({"where": where, "file": shot.name})
                for it in items:
                    findings.append({**it, "page": spec["name"], "where": where, "shot": shot.name})
                logs += [{**e, "page": spec["name"], "where": where} for e in events]
                ctx.close()
    if not vps:
        return findings, shots, logs
    base = vps[0]
    findings += stress(browser, cfg, spec, storage, base, out, shots)
    return findings, shots, logs


def stress(browser, cfg, spec, storage, base, out, shots):
    """WCAG stress passes; each runs on its own so one unreachable state doesn't hide the others."""
    found = []

    def run(name, vp, prepare, pick, reduced=False):
        try:
            ctx, page, _ = open_page(browser, cfg, spec, vp, storage, reduced=reduced)
        except Exception as e:  # noqa: BLE001 - e.g. the state only exists on wider screens
            found.append({"check": "page-broken", "level": "warn", "note": f"{name}: state not reachable ({str(e).splitlines()[0][:160]})",
                          "label": "", "rect": None, "page": spec["name"], "where": name, "shot": None})
            return
        try:
            if prepare:
                prepare(page)
            found.extend(mark(page, pick(page), spec, name, out, shots))
        finally:
            ctx.close()

    def reflow(page):
        items = [i for i in probe(page) if i["check"] in ("reflow", "clipped-text")]
        for i in items:
            i["check"] = "reflow" if i["check"] == "reflow" else "reflow-clipped"
        return items

    def bigger(page):
        items = [i for i in probe(page) if i["check"] in ("clipped-text", "reflow")]
        for i in items:
            i["check"], i["level"] = "text-200", "warn"
        return items

    run("320px", {"name": "320px", "width": 320, "height": 256}, None, reflow)
    run("text-spacing", base, lambda pg: (pg.add_style_tag(content=SPACING_CSS), pg.wait_for_timeout(300)), lambda pg: probe(pg, only="clipped"))
    run("text-200", base, lambda pg: (pg.add_style_tag(content="html{font-size:200%!important}"), pg.wait_for_timeout(300)), bigger)
    run("reduced-motion", base, lambda pg: pg.wait_for_timeout(1500), lambda pg: probe(pg, only="motion"), reduced=True)
    return found


def mark(page, items, spec, where, out, shots):
    if not items:
        return []
    for n, it in enumerate(items, 1):
        it["n"] = n
    shot = out / f"{spec['name']}-{where}.png"
    annotate(page, items, shot)
    shots.append({"where": where, "file": shot.name})
    return [{**it, "page": spec["name"], "where": where, "shot": shot.name} for it in items]


def merge(findings):
    """One entry per problem: the same check on the same element is listed once with every place it was seen."""
    groups = {}
    for f in findings:
        key = (f["page"], f["check"], f["label"], f["note"].split(" (")[0] if f["check"].startswith("axe:") else f["note"])
        g = groups.setdefault(key, {**f, "seen": []})
        g["seen"].append({"where": f["where"], "shot": f.get("crop") or f["shot"], "n": f.get("n")})
    return sorted(groups.values(), key=lambda f: (f["level"] != "fail", f["page"], f["check"]))


def run(browser, cfg, storage, out):
    all_findings, all_shots, logs = [], {}, []
    pages = cfg["pages"]
    if cfg.get("only_pages"):
        pages = [p for p in pages if p["name"] in cfg["only_pages"]]
    for spec in pages:
        f, shots, log = review_page(browser, cfg, spec, storage, out)
        all_findings += f
        all_shots[spec["name"]] = shots
        logs += log
    merged = merge(all_findings)
    data = {"kind": "ui", "base_url": cfg["base_url"], "findings": merged, "shots": all_shots, "logs": dedupe(logs)}
    (Path(out) / "findings.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


def dedupe(logs):
    seen, out = set(), []
    for e in logs:
        k = (e["kind"], e["text"])
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out
