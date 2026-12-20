"""measurements.md: what the engine measured, for the reviewer (a person or the skill's agent) to judge."""
from collections import Counter
from pathlib import Path


def esc(s):
    return str(s or "").replace("|", "\\|").replace("\n", " ")


def where_list(f):
    seen = f.get("seen") or [{"where": f.get("where"), "shot": f.get("shot"), "n": f.get("n")}]
    return ", ".join(f"{s['where']}" + (f" [#{s['n']}]({s['shot']})" if s.get("n") and s.get("shot") else f" ([shot]({s['shot']}))" if s.get("shot") else "") for s in seen[:6]) + (f" +{len(seen) - 6}" if len(seen) > 6 else "")


def collapse(findings, limit=4):
    """Many warns of one check on one page become one row listing the elements."""
    out, groups = [], {}
    for f in findings:
        if f["level"] == "warn":
            groups.setdefault((f.get("page"), f.get("flow"), f.get("step"), f["check"]), []).append(f)
        else:
            out.append(f)
    for _, fs in groups.items():
        if len(fs) <= limit:
            out += fs
            continue
        labels = sorted({x.get("label") or "" for x in fs})
        out.append({**fs[0], "label": f"{len(fs)} elements", "note": fs[0]["note"] + " - also: " + "; ".join(l[:40] for l in labels[:8]) + (" ..." if len(labels) > 8 else "")})
    return out


def findings_table(findings):
    lines = ["| level | check | where | element | measured |", "|---|---|---|---|---|"]
    for f in collapse(findings):
        place = f.get("page") or f.get("flow") or ""
        if f.get("step"):
            place += f" step {f['step']}"
        lines.append(f"| {f['level']} | {f['check']} | {esc(place)}: {where_list(f)} | {esc(f.get('label'))[:60]} | {esc(f['note'])[:220]} |")
    return "\n".join(lines)


def ui_body(data):
    out = []
    shots = data.get("shots", {})
    for page, items in shots.items():
        out.append(f"- **{page}**: " + ", ".join(f"[{s['where']}]({s['file']})" for s in items))
    return "## Screenshots (numbered boxes match the findings)\n\n" + "\n".join(out)


def ux_body(data):
    out = ["## Pages\n"]
    for p in data.get("pages", []):
        v = p["vitals"]
        out.append(f"### {p['page']} ({p['where']})\n")
        out.append(f"- [screenshot]({p['shot']}), visible text in `text-{p['page']}-{p['where']}.txt`")
        out.append(f"- load: LCP {v['lcp']} ms, CLS {v['cls']}")
        if p["forms"]:
            out.append("- fields: " + "; ".join(f"{esc(f['label'])} ({f['type']}{', autocomplete=' + f['autocomplete'] if f['autocomplete'] else ''})" for f in p["forms"][:12]))
        if p["destructive"]:
            out.append("- destructive controls: " + "; ".join(esc(d["label"]) for d in p["destructive"][:12]))
        out.append("- action labels: " + ", ".join(f"{esc(a['name'])}" + (f" x{a['count']}" if a["count"] > 1 else "") for a in p["actions"][:40]))
        out.append("")
    out.append("## Flows\n")
    for fl in data.get("flows", []):
        out.append(f"### {fl['flow']} ({fl['viewport']})\n")
        if fl.get("goal"):
            out.append(f"Goal: {fl['goal']}\n")
        if fl.get("broken"):
            out.append(f"**Could not run:** {fl['broken']}\n")
            continue
        out.append("| # | step | first change | content done | busy shown | INP | animations | screenshot |")
        out.append("|---|---|---|---|---|---|---|---|")
        for s in fl.get("steps", []):
            t = s.get("timeline") or {}
            anims = "; ".join(f"{esc(a['target'])[:30]} {a['prop'] or a['kind']} {a['duration']}ms" for a in (t.get("animations") or [])[:3])
            out.append(f"| {s['i']} | {esc(s['step'])[:60]} | {t.get('first_change_ms', '')} | {t.get('content_done_ms', '') or ''} | {t.get('busy_shown', '')} | {t.get('inp_ms', '')} | {anims} | [shot]({s['shot']}) |")
        if fl.get("slow"):
            out.append(f"\nWith {data.get('latency_ms')} ms API latency (filmstrip after each action):\n")
            for s in fl["slow"]:
                t = s["timeline"]
                out.append(f"- step {s['i']} {esc(s['step'])}: content done {t['content_done_ms']} ms, busy shown {t['busy_shown']}; "
                           + " ".join(f"[{fr['ms']}ms]({fr['shot']})" for fr in s["frames"]))
        if fl.get("error"):
            e = fl["error"]
            out.append(f"\nAPI failure on '{esc(e['step'])}' ({e.get('failed_calls')} calls failed): [screenshot]({e['shot']}); alerts: {e['alerts'] or 'none'}; new text: {e['new_text'][:5] or 'none'}; "
                       f"typed text kept: {e['inputs_after'] == e['inputs_before'] if e['inputs_before'] else 'n/a'}")
        for d in fl.get("dialogs") or []:
            out.append(f"\nDialog at step {d['step']} {esc(d['dialog'])}: name '{esc(d['accessible_name'])}', focus on open {esc(d['focus_on_open'])}, "
                       f"Tab escapes {d['tab_escapes']}/12, Escape closes {d['escape_closes']}, focus returns {d['focus_returns']}")
        if fl.get("console"):
            out.append("\nConsole and network errors: " + "; ".join(esc(c["text"])[:120] for c in fl["console"][:8]))
        out.append("")
    return "\n".join(out)


def write_report(data, out):
    out = Path(out)
    findings = data["findings"]
    counts = Counter((f["level"], f["check"]) for f in findings)
    summary = ", ".join(f"{c} {lvl} {chk}" for (lvl, chk), c in sorted(counts.items(), key=lambda x: (x[0][0] != "fail", -x[1])))
    parts = [f"# {data['kind'].upper()} measurements: {data['base_url']}\n",
             f"{len([f for f in findings if f['level'] == 'fail'])} fail, {len([f for f in findings if f['level'] == 'warn'])} warn"
             + (f" in {data.get('seconds')} s" if data.get("seconds") else "") + f". {summary}\n",
             "These are measurements, not the review. Fails break a stated threshold; warns need a look.\n",
             "## Findings\n", findings_table(findings) if findings else "None.", ""]
    parts.append(ui_body(data) if data["kind"] == "ui" else ux_body(data))
    logs = data.get("logs") or []
    if logs:
        parts.append("\n## Console and network errors\n")
        parts += [f"- {esc(l['page'])} {l['where']}: {l['kind']} {esc(l['text'])[:200]}" for l in logs[:30]]
    path = out / "measurements.md"
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")
    return path
