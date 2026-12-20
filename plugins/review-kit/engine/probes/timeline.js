// Records what the page does after an action, frame by frame: how much content a region shows, layout shifts,
// long frames, animations that start, the first DOM change, dialogs that open or close and busy indicators.
// window.__tl.start(regionSelector) before the action, window.__tl.stop() after; stop() returns the record.
(() => {
  if (window.__tl) return
  const BUSY = '[aria-busy="true"],[role=progressbar],progress,[class*=skeleton i],[class*=spinner i],[class*=loading i],[class*=shimmer i]'
  const dialogs = () => [...document.querySelectorAll('[role=dialog],[role=alertdialog],dialog[open]')].filter(d => {
    const r = d.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(d).visibility === 'visible'
  })
  const amount = sel => {
    const root = (sel && document.querySelector(sel)) || document.querySelector('main') || document.body
    return (root.innerText || '').replace(/\s+/g, '').length
  }
  const rectOf = el => { const r = el.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)].join(',') }
  const name = el => {
    if (!(el instanceof Element)) return ''
    const t = (el.getAttribute('aria-label') || el.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 30)
    return `${el.tagName.toLowerCase()}${typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/)[0] : ''}${t ? ` "${t}"` : ''}`
  }

  let rec = null
  const shifts = []
  const events = []
  try { new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) shifts.push({ t: e.startTime, v: e.value }) }).observe({ type: 'layout-shift', buffered: true }) } catch {}
  try { new PerformanceObserver(l => { for (const e of l.getEntries()) if (e.interactionId) events.push({ t: e.startTime, d: e.duration, name: e.name }) }).observe({ type: 'event', durationThreshold: 16, buffered: true }) } catch {}
  let lcp = 0
  try { new PerformanceObserver(l => { const e = l.getEntries().at(-1); if (e) lcp = e.startTime }).observe({ type: 'largest-contentful-paint', buffered: true }) } catch {}

  window.__tl = {
    vitals() {
      const cls = shifts.reduce((s, x) => s + x.v, 0)
      return { lcp: Math.round(lcp), cls: +cls.toFixed(3), inp: Math.round(Math.max(0, ...events.map(e => e.d))) }
    },
    start(region) {
      const t0 = performance.now()
      const before = { amount: amount(region), dialogs: dialogs().map(d => d), focus: document.activeElement }
      rec = { t0, region, before, frames: [], firstChange: null, firstWhat: null, input: null, anims: [], seen: new Set(), mo: null, raf: 0, last: t0, dialogRects: new Map() }
      // Times count from the moment the page receives the click or key, not from when the test asked for it.
      rec.onInput = e => { if (rec && rec.input === null) rec.input = e.timeStamp }
      for (const t of ['pointerdown', 'mousedown', 'keydown', 'click']) addEventListener(t, rec.onInput, true)
      rec.mo = new MutationObserver(list => {
        if (!rec || rec.firstChange !== null || rec.input === null) return
        // The browser restyles form fields on its own (autofill); that is not the page responding.
        const m = list.find(x => !(x.type === 'attributes' && x.attributeName === 'style' && /^(INPUT|TEXTAREA|SELECT)$/.test(x.target.tagName)))
        if (!m) return
        rec.firstChange = performance.now()
        rec.firstWhat = `${m.type}${m.attributeName ? ' ' + m.attributeName : ''} on ${name(m.target.nodeType === 1 ? m.target : m.target.parentElement)}`
      })
      rec.mo.observe(document.body, { subtree: true, childList: true, attributes: true, characterData: true })
      const tick = now => {
        if (!rec) return
        const dt = now - rec.last; rec.last = now
        const ds = dialogs()
        for (const d of ds) { const k = rec.dialogRects.get(d) || []; k.push([now - (rec.input ?? t0), rectOf(d), getComputedStyle(d).opacity]); rec.dialogRects.set(d, k) }
        rec.frames.push({ t: Math.round(now - (rec.input ?? t0)), gap: Math.round(dt), amount: amount(region), busy: !!document.querySelector(BUSY), dialogs: ds.length })
        for (const a of document.getAnimations()) {
          if (rec.seen.has(a)) continue
          rec.seen.add(a)
          const timing = a.effect?.getTiming?.() || {}
          rec.anims.push({ t: Math.round(now - (rec.input ?? t0)), target: name(a.effect?.target), kind: a.constructor.name, prop: a.transitionProperty || a.animationName || '', duration: typeof timing.duration === 'number' ? Math.round(timing.duration) : timing.duration, iterations: timing.iterations, easing: timing.easing })
        }
        rec.raf = requestAnimationFrame(tick)
      }
      rec.raf = requestAnimationFrame(tick)
      for (const a of document.getAnimations()) rec.seen.add(a)
      return true
    },
    stop() {
      if (!rec) return null
      cancelAnimationFrame(rec.raf)
      rec.mo.disconnect()
      for (const t of ['pointerdown', 'mousedown', 'keydown', 'click']) removeEventListener(t, rec.onInput, true)
      const r = rec
      const base = r.input ?? r.t0
      rec = null
      const after = { amount: amount(r.region), dialogs: dialogs().length, focus: name(document.activeElement) }
      // How long each dialog took to stop moving or fading.
      const settle = []
      for (const [d, samples] of r.dialogRects) {
        let last = samples[0]
        for (const s of samples) if (s[1] !== last[1] || s[2] !== last[2]) last = s
        settle.push({ dialog: name(d), first: Math.round(samples[0][0]), settled: Math.round(last[0]), stillOpen: d.isConnected && dialogs().includes(d) })
      }
      const shiftsIn = shifts.filter(s => s.t >= r.t0).reduce((a, s) => a + s.v, 0)
      return {
        firstChange: r.firstChange === null ? null : Math.round(r.firstChange - base),
        firstWhat: r.firstWhat,
        gotInput: r.input !== null,
        before: { amount: r.before.amount, dialogs: r.before.dialogs.length },
        after,
        frames: r.frames,
        longestFrame: Math.max(0, ...r.frames.slice(1).map(f => f.gap)),
        anims: r.anims.slice(0, 40),
        dialogs: settle,
        cls: +shiftsIn.toFixed(3),
        inp: Math.round(Math.max(0, ...events.filter(e => e.t >= r.t0).map(e => e.d))),
      }
    },
  }
})()
