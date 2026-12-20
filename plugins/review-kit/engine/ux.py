"""Measured UX evidence: page loads (Core Web Vitals, reload keeps the page), forms and destructive controls,
and each configured flow run three ways: at full speed (timeline per step), with slow API responses
(filmstrip of what the person sees while waiting) and with the last step's API calls failing."""
import json
from pathlib import Path

from common import PROBES, locator, new_context, run_step, settle, url_of, watch

TL_JS = (PROBES / "timeline.js").read_text(encoding="utf-8")
UX_JS = (PROBES / "ux.js").read_text(encoding="utf-8")
FILMSTRIP_MS = [100, 400, 1000, 2000, 4000]
ACTIONS = ("click", "tap", "press", "fill", "type", "goto")


def context(browser, cfg, vp, storage):
    ctx = new_context(browser, cfg, vp, storage=storage)
    ctx.add_init_script(TL_JS)
    return ctx


def finding(check, level, note, where, page=None, flow=None, step=None, shot=None, rect=None, label="", data=None):
    return {"check": check, "level": level, "note": note, "where": where, "page": page, "flow": flow, "step": step,
            "shot": shot, "rect": rect, "label": label, "data": data}


def pages_pass(browser, cfg, storage, out, vp):
    results, found = [], []
    for spec in cfg["pages"]:
        ctx = context(browser, cfg, vp, storage)
        page = ctx.new_page()
        events = []
        watch(page, events)
        page.goto(url_of(cfg, spec["path"]))
        settle(page, 1500)
        for step in spec.get("steps", []):
            run_step(page, cfg, step)
        page.wait_for_timeout(500)
        vitals = page.evaluate("() => window.__tl.vitals()")
        page.evaluate(UX_JS)
        inv = page.evaluate("() => ({ forms: __ux.forms(), actions: __ux.actions(), destructive: __ux.destructive(), text: __ux.text() })")
        url_before = page.url
        shot = f"page-{spec['name']}-{vp['name']}.png"
        page.screenshot(path=str(out / shot), full_page=False)
        page.reload()
        settle(page, 800)
        kept = page.url == url_before
        where = vp["name"]
        lcp, cls = vitals["lcp"], vitals["cls"]
        if lcp > 4000:
            found.append(finding("lcp", "fail", f"largest content shows after {lcp} ms (poor: over 4000)", where, spec["name"], shot=shot))
        elif lcp > 2500:
            found.append(finding("lcp", "warn", f"largest content shows after {lcp} ms (good is 2500 or less)", where, spec["name"], shot=shot))
        if cls > 0.25:
            found.append(finding("cls", "fail", f"layout shift {cls} while loading (poor: over 0.25)", where, spec["name"], shot=shot))
        elif cls > 0.1:
            found.append(finding("cls", "warn", f"layout shift {cls} while loading (good is 0.1 or less)", where, spec["name"], shot=shot))
        if not kept:
            found.append(finding("reload-url", "fail", f"reloading {url_before} lands on {page.url}", where, spec["name"], shot=shot))
        for f in inv["forms"]:
            for issue in f["issues"]:
                level = "fail" if "paste" in issue or "no label" in issue else "warn"
                found.append(finding("form", level, issue, where, spec["name"], shot=shot, rect=f["rect"], label=f["label"]))
        results.append({"page": spec["name"], "where": where, "vitals": vitals, "forms": inv["forms"], "actions": inv["actions"],
                        "destructive": inv["destructive"], "shot": shot, "console": events[:20]})
        (out / f"text-{spec['name']}-{vp['name']}.txt").write_text(inv["text"], encoding="utf-8")
        ctx.close()
    return results, found


def slow_route(page, cfg, ms, fail=False, hits=None):
    def handler(route):
        if hits is not None:
            hits.append(route.request.url)
        if fail:
            route.fulfill(status=500, content_type="application/json", body='{"detail":"review-kit injected failure"}')
            return
        page.wait_for_timeout(ms)
        try:
            route.continue_()
        except Exception:  # noqa: BLE001 - the page may have navigated away meanwhile
            pass
    page.route(cfg["api_pattern"], handler)


def measured(step):
    return step.get("measure", any(k in step for k in ("click", "tap", "press")))


def fast_pass(browser, cfg, flow, storage, out, vp):
    """Each step with a timeline; records which steps open a dialog, for the dialog pass."""
    ctx = context(browser, cfg, vp, storage)
    page = ctx.new_page()
    events = []
    watch(page, events)
    page.goto(url_of(cfg, flow.get("start", "/")))
    settle(page, 800)
    steps, found, opens = [], [], []
    where = f"{vp['name']}/fast"
    for i, step in enumerate(flow["steps"]):
        region = step.get("region", flow.get("region"))
        rec = None
        before = page.evaluate("() => document.querySelectorAll('[role=dialog],[role=alertdialog],dialog[open]').length")
        if measured(step):
            page.evaluate("r => window.__tl.start(r)", region)
        desc = run_step(page, cfg, step)
        if measured(step):
            page.wait_for_timeout(step.get("observe_ms", 1500))
            rec = page.evaluate("() => window.__tl.stop()")
        else:
            page.wait_for_timeout(200)
        after = page.evaluate("() => document.querySelectorAll('[role=dialog],[role=alertdialog],dialog[open]').length")
        if after > before:
            opens.append(i)
        shot = f"flow-{flow['name']}-{i + 1:02d}.png"
        page.screenshot(path=str(out / shot))
        steps.append({"i": i + 1, "step": desc, "url": page.url, "timeline": summarize(rec), "shot": shot, "dialog_opened": after > before, "dialog_closed": after < before})
        if rec:
            found += judge_fast(rec, flow["name"], i + 1, desc, where, shot)
    final_url = page.url
    page.reload()
    settle(page, 800)
    if page.url != final_url:
        found.append(finding("reload-url", "fail", f"after the flow, reloading {final_url} lands on {page.url}", where, flow=flow["name"]))
    ctx.close()
    return steps, found, opens, events


def summarize(rec):
    if not rec:
        return None
    frames = rec["frames"]
    changed = [f["t"] for a, f in zip(frames, frames[1:]) if f["amount"] != a["amount"] or f["dialogs"] != a["dialogs"]]
    return {"first_change_ms": rec["firstChange"], "first_change": rec.get("firstWhat"), "content_done_ms": changed[-1] if changed else None,
            "busy_shown": any(f["busy"] for f in frames), "longest_frame_ms": rec["longestFrame"], "cls": rec["cls"], "inp_ms": rec["inp"],
            "animations": rec["anims"][:12], "dialogs": rec["dialogs"], "text_before": rec["before"]["amount"], "text_after": rec["after"]["amount"],
            "focus_after": rec["after"]["focus"]}


def judge_fast(rec, flow, i, desc, where, shot):
    out = []
    if rec["firstChange"] is None:
        out.append(finding("no-response", "warn", f"nothing on the page changed within the observed time after: {desc}", where, flow=flow, step=i, shot=shot))
    elif rec["firstChange"] > 100:
        out.append(finding("slow-feedback", "warn", f"first change ({rec['firstWhat']}) {rec['firstChange']} ms after: {desc} (0.1 s feels instant)", where, flow=flow, step=i, shot=shot))
    if rec["inp"] > 500:
        out.append(finding("inp", "fail", f"interaction took {rec['inp']} ms to paint (poor: over 500)", where, flow=flow, step=i, shot=shot))
    elif rec["inp"] > 200:
        out.append(finding("inp", "warn", f"interaction took {rec['inp']} ms to paint (good is 200 or less)", where, flow=flow, step=i, shot=shot))
    if rec["cls"] > 0.1:
        out.append(finding("cls", "warn", f"layout shifted {rec['cls']} after: {desc}", where, flow=flow, step=i, shot=shot))
    for a in rec["anims"]:
        d = a.get("duration")
        # Only one-off transitions: a pulse or spinner that repeats is a busy indicator, not a move to wait for.
        if isinstance(d, (int, float)) and d > 500 and a.get("iterations") in (None, 1):
            out.append(finding("motion-duration", "warn", f"{a['target']} {a['prop'] or a['kind']} runs {d} ms (keep UI motion 100-500 ms)", where, flow=flow, step=i, shot=shot))
    for d in rec["dialogs"]:
        took = d["settled"] - d["first"]
        if took > 500:
            out.append(finding("dialog-motion", "warn", f"{d['dialog']} took {took} ms to settle", where, flow=flow, step=i, shot=shot))
    return out


def slow_pass(browser, cfg, flow, storage, out, vp):
    """API responses held back; filmstrip after each measured step, and whether a busy state shows while waiting."""
    ms = flow.get("latency_ms", cfg["latency_ms"])
    ctx = context(browser, cfg, vp, storage)
    page = ctx.new_page()
    page.goto(url_of(cfg, flow.get("start", "/")))
    settle(page, 800)
    slow_route(page, cfg, ms)
    strips, found = [], []
    where = f"{vp['name']}/slow-{ms}ms"
    for i, step in enumerate(flow["steps"]):
        if not measured(step):
            run_step(page, cfg, step)
            page.wait_for_timeout(200)
            continue
        region = step.get("region", flow.get("region"))
        page.evaluate("r => window.__tl.start(r)", region)
        t0 = page.evaluate("() => performance.now()")
        desc = run_step(page, cfg, step)
        frames = []
        for mark in FILMSTRIP_MS:
            now = page.evaluate("() => performance.now()")
            if mark > now - t0:
                page.wait_for_timeout(mark - (now - t0))
            name = f"slow-{flow['name']}-{i + 1:02d}-{mark}ms.png"
            page.screenshot(path=str(out / name))
            frames.append({"ms": mark, "shot": name})
        page.wait_for_timeout(max(0, ms + 800 - FILMSTRIP_MS[-1]))
        rec = page.evaluate("() => window.__tl.stop()")
        s = summarize(rec)
        strips.append({"i": i + 1, "step": desc, "frames": frames, "timeline": s})
        done = s["content_done_ms"]
        if done and done > 1000 and not s["busy_shown"]:
            early = rec["firstChange"] is not None and rec["firstChange"] < 1000
            level = "warn" if early else "fail"
            found.append(finding("no-busy-state", level, f"with {ms} ms API latency the result lands at {done} ms and no busy indicator was detected"
                                 + (f" ({rec['firstWhat']} at {rec['firstChange']} ms; check the filmstrip)" if early else ""), where, flow=flow["name"], step=i + 1, shot=frames[2]["shot"]))
    ctx.close()
    return strips, found


def error_pass(browser, cfg, flow, storage, out, vp):
    """Replays the flow and makes every API call from the last measured step on fail with 500."""
    idx = [i for i, s in enumerate(flow["steps"]) if measured(s)]
    if not idx or flow.get("error_check") is False:
        return None, []
    last = flow.get("error_from_step", idx[-1] + 1) - 1
    ctx = context(browser, cfg, vp, storage)
    page = ctx.new_page()
    page.goto(url_of(cfg, flow.get("start", "/")))
    settle(page, 800)
    for step in flow["steps"][:last]:
        run_step(page, cfg, step)
        page.wait_for_timeout(200)
    values = page.evaluate("() => [...document.querySelectorAll('input,textarea')].map(e => e.value)")
    text_before = page.evaluate("() => document.body.innerText")
    hits = []
    slow_route(page, cfg, 0, fail=True, hits=hits)
    try:
        desc = run_step(page, cfg, flow["steps"][last])
    except Exception as e:  # noqa: BLE001 - a failing step is evidence too
        desc = f"step failed: {e}"
    page.wait_for_timeout(2500)
    if not hits:
        ctx.close()
        return None, []
    shot = f"error-{flow['name']}.png"
    page.screenshot(path=str(out / shot))
    text_after = page.evaluate("() => document.body.innerText")
    alerts = page.evaluate("() => [...document.querySelectorAll('[role=alert],[role=status],[aria-live],[class*=toast i],[class*=error i]')].map(e => e.innerText.trim()).filter(Boolean).slice(0, 5)")
    kept = page.evaluate("() => [...document.querySelectorAll('input,textarea')].map(e => e.value)")
    new_lines = [ln for ln in text_after.splitlines() if ln.strip() and ln not in text_before][:10]
    result = {"step": desc, "shot": shot, "failed_calls": len(hits), "alerts": alerts, "new_text": new_lines, "inputs_before": [v[:40] for v in values if v], "inputs_after": [v[:40] for v in kept if v]}
    found = []
    if not alerts and not new_lines:
        found.append(finding("silent-error", "fail", f"the API failed with 500 on '{desc}' and nothing new appeared on the page", f"{vp['name']}/error", flow=flow["name"], shot=shot))
    lost = [v for v in values if v and v not in kept]
    if lost:
        found.append(finding("input-lost", "warn", f"text the person typed was gone after the failure: {lost[:2]}", f"{vp['name']}/error", flow=flow["name"], shot=shot))
    ctx.close()
    return result, found


def dialog_pass(browser, cfg, flow, storage, out, vp, opens):
    """For each step that opened a dialog: focus moves in, Tab stays in, Escape closes and focus returns to the trigger."""
    results, found = [], []
    for i in opens:
        ctx = context(browser, cfg, vp, storage)
        page = ctx.new_page()
        page.goto(url_of(cfg, flow.get("start", "/")))
        settle(page, 800)
        for step in flow["steps"][:i]:
            run_step(page, cfg, step)
            page.wait_for_timeout(200)
        step = flow["steps"][i]
        trigger = step.get("click") or step.get("tap")
        run_step(page, cfg, step)
        page.wait_for_timeout(800)
        page.evaluate(UX_JS)
        state = page.evaluate("() => __ux.dialogState()")
        if not state:
            ctx.close()
            continue
        where, name = f"{vp['name']}/dialog", state["label"]
        escaped = 0
        for _ in range(12):
            page.keyboard.press("Tab")
            if not page.evaluate("() => __ux.focusInLastDialog()"):
                escaped += 1
        if not state["focusInside"]:
            found.append(finding("dialog-focus", "fail", f"opening {name} leaves focus on {state['focus']}", where, flow=flow["name"], step=i + 1, rect=state["rect"], label=name))
        if escaped:
            found.append(finding("dialog-trap", "fail", f"Tab leaves {name} ({escaped} of 12 presses)", where, flow=flow["name"], step=i + 1, rect=state["rect"], label=name))
        if not state["modal"]:
            found.append(finding("dialog-aria", "warn", f"{name} has no aria-modal", where, flow=flow["name"], step=i + 1, label=name))
        if not state["name"]:
            found.append(finding("dialog-aria", "warn", f"{name} has no accessible name (aria-labelledby or aria-label)", where, flow=flow["name"], step=i + 1, label=name))
        page.keyboard.press("Escape")
        page.wait_for_timeout(600)
        page.keyboard.press("Escape")
        page.wait_for_timeout(600)
        still = page.evaluate("() => __ux.openCount()")
        back = None
        if trigger:
            try:
                back = locator(page, trigger).evaluate("el => el === document.activeElement || el.contains(document.activeElement)")
            except Exception:  # noqa: BLE001 - trigger may be gone, which is itself worth noting
                back = None
        if still:
            found.append(finding("dialog-escape", "fail", f"Escape does not close {name}", where, flow=flow["name"], step=i + 1, label=name))
        elif trigger and back is False:
            found.append(finding("dialog-return-focus", "warn", f"closing {name} does not put focus back on {trigger} (focus is on {page.evaluate('() => __ux.active()')})", where, flow=flow["name"], step=i + 1, label=name))
        results.append({"step": i + 1, "dialog": name, "accessible_name": state["name"], "focus_on_open": state["focus"], "tab_escapes": escaped, "escape_closes": not still, "focus_returns": back})
        ctx.close()
    return results, found


def run(browser, cfg, storage, out):
    out = Path(out)
    vps = cfg["viewports"]
    pages, found = [], []
    for vp in vps:
        p, f = pages_pass(browser, cfg, storage, out, vp)
        pages += p
        found += f
    flows = []
    flow_list = cfg["flows"]
    if cfg.get("only_flows"):
        flow_list = [f for f in flow_list if f["name"] in cfg["only_flows"]]
    for flow in flow_list:
        for vp in [v for v in vps if v["name"] in flow.get("viewports", [vps[0]["name"]])]:
            entry = {"flow": flow["name"], "viewport": vp["name"], "goal": flow.get("goal", "")}
            try:
                entry["steps"], f, opens, entry["console"] = fast_pass(browser, cfg, flow, storage, out, vp)
                found += f
                entry["slow"], f = slow_pass(browser, cfg, flow, storage, out, vp)
                found += f
                entry["error"], f = error_pass(browser, cfg, flow, storage, out, vp)
                found += f
                entry["dialogs"], f = dialog_pass(browser, cfg, flow, storage, out, vp, opens)
                found += f
            except Exception as e:  # noqa: BLE001 - one broken flow should not stop the others
                entry["broken"] = str(e).splitlines()[0][:300]
                found.append(finding("flow-broken", "fail", f"flow could not run: {entry['broken']}", vp["name"], flow=flow["name"]))
            flows.append(entry)
    data = {"kind": "ux", "base_url": cfg["base_url"], "latency_ms": cfg["latency_ms"], "findings": found, "pages": pages, "flows": flows}
    (out / "findings.json").write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return data
