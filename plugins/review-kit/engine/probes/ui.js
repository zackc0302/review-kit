// Measured UI checks, run inside the page. Each finding: { check, level, el, note, data }.
// window.__ui.run(opts) returns findings; elements stay in window.__ui.last for overlays.
(() => {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 1
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  const colorCache = new Map()

  // Any CSS colour (oklch, color-mix, named...) to [r, g, b, a] in sRGB, via the canvas.
  function rgba(css) {
    if (colorCache.has(css)) return colorCache.get(css)
    ctx.clearRect(0, 0, 1, 1)
    ctx.fillStyle = '#000'
    ctx.fillStyle = css
    ctx.fillRect(0, 0, 1, 1)
    const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data
    const out = [r, g, b, a / 255]
    colorCache.set(css, out)
    return out
  }
  const over = (top, bottom) => {
    const a = top[3] + bottom[3] * (1 - top[3])
    if (!a) return [0, 0, 0, 0]
    return [0, 1, 2].map(i => (top[i] * top[3] + bottom[i] * bottom[3] * (1 - top[3])) / a).concat(a)
  }
  const lum = ([r, g, b]) => {
    const c = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4 }
    return 0.2126 * c(r) + 0.7152 * c(g) + 0.0722 * c(b)
  }
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05) }

  const visible = el => {
    if (!el.isConnected) return false
    const s = getComputedStyle(el)
    if (s.visibility !== 'visible' || s.display === 'none') return false
    const r = el.getBoundingClientRect()
    return r.width > 0 && r.height > 0
  }
  // Text for screen readers only: a 1px box or a clipped one.
  const srOnly = el => {
    for (let n = el; n && n !== document.body; n = n.parentElement) {
      const s = getComputedStyle(n), r = n.getBoundingClientRect()
      if (r.width <= 2 && r.height <= 2) return true
      if ((s.clip && s.clip !== 'auto') || /inset\(50%\)/.test(s.clipPath)) return true
    }
    return false
  }
  const opacityChain = el => { let o = 1; for (let n = el; n; n = n.parentElement) o *= parseFloat(getComputedStyle(n).opacity); return o }
  const disabled = el => !!el.closest('[disabled],[aria-disabled="true"],[inert]')

  // The colour behind an element: its own and its ancestors' backgrounds composited, or null when an image or gradient is involved.
  function background(el) {
    const layers = []
    for (let n = el; n; n = n.parentElement) {
      const s = getComputedStyle(n)
      if (s.backgroundImage && s.backgroundImage !== 'none') return null
      const c = rgba(s.backgroundColor)
      if (c[3] > 0) layers.push(c)
      if (c[3] >= 1) break
    }
    let base = rgba(getComputedStyle(document.documentElement).backgroundColor)
    if (base[3] < 1) base = over(base, [255, 255, 255, 1])
    return layers.reverse().reduce((acc, l) => over(l, acc), base)
  }

  function label(el) {
    if (!el) return ''
    const name = el.getAttribute('aria-label') || el.getAttribute('title') || el.getAttribute('placeholder') || (el.innerText || el.value || '').trim()
    const tag = el.tagName.toLowerCase()
    const cls = typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : ''
    return `${tag}${cls}${name ? ` "${name.replace(/\s+/g, ' ').slice(0, 40)}"` : ''}`
  }

  const textElements = () => {
    const out = new Set()
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
      acceptNode: t => t.nodeValue.trim() ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT,
    })
    for (let t = walker.nextNode(); t; t = walker.nextNode()) {
      const el = t.parentElement
      if (el && !['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE'].includes(el.tagName)) out.add(el)
    }
    return [...out]
  }

  function contrast(findings) {
    for (const el of textElements()) {
      if (!visible(el) || srOnly(el) || disabled(el) || el.closest('[aria-hidden="true"]')) continue
      const s = getComputedStyle(el)
      const bg = background(el)
      if (!bg) continue
      const fg = rgba(s.color)
      const o = opacityChain(el)
      const shown = over([fg[0], fg[1], fg[2], fg[3] * o], bg)
      const size = parseFloat(s.fontSize), bold = parseInt(s.fontWeight, 10) >= 700
      const large = size >= 24 || (bold && size >= 18.66)
      const need = large ? 3 : 4.5
      const got = ratio(shown, bg)
      if (got < need) findings.push({ check: 'contrast', level: 'fail', el, note: `${got.toFixed(2)}:1, needs ${need}:1 (${size}px${bold ? ' bold' : ''})`, data: { ratio: +got.toFixed(2), need } })
    }
    for (const el of document.querySelectorAll('input:not([type=hidden]),textarea')) {
      if (!visible(el) || !el.placeholder || el.value) continue
      const bg = background(el)
      if (!bg) continue
      const got = ratio(over(rgba(getComputedStyle(el, '::placeholder').color), bg), bg)
      if (got < 4.5) findings.push({ check: 'contrast', level: 'fail', el, note: `placeholder ${got.toFixed(2)}:1, needs 4.5:1`, data: { ratio: +got.toFixed(2), need: 4.5 } })
    }
  }

  const INTERACTIVE = 'a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button],[role=link],[role=tab],[role=menuitem],[role=checkbox],[role=radio],[role=switch],[role=option],[tabindex]:not([tabindex="-1"])'
  const inlineLink = el => el.tagName === 'A' && /^(P|LI|TD|SPAN|DD|BLOCKQUOTE)$/.test(el.parentElement?.tagName || '') && (el.parentElement.innerText || '').trim().length > (el.innerText || '').trim().length + 10

  function targets(findings, touch) {
    const els = [...document.querySelectorAll(INTERACTIVE)].filter(el => visible(el) && !srOnly(el) && !disabled(el) && !inlineLink(el))
    const rects = els.map(el => el.getBoundingClientRect())
    els.forEach((el, i) => {
      const r = rects[i]
      if (el.matches('input[type=checkbox],input[type=radio]') && el.closest('label')) return
      if (r.width < 24 || r.height < 24) {
        // WCAG 2.5.8 spacing exception: a 24px circle on the target's centre must not touch another target.
        const cx = r.left + r.width / 2, cy = r.top + r.height / 2
        const crowded = rects.some((o, j) => j !== i && !els[j].contains(el) && !el.contains(els[j]) &&
          Math.hypot(Math.max(o.left - cx, 0, cx - o.right), Math.max(o.top - cy, 0, cy - o.bottom)) < 12)
        if (crowded) findings.push({ check: 'target-size', level: 'fail', el, note: `${Math.round(r.width)}x${Math.round(r.height)} px, needs 24x24 (or space around it)`, data: { w: r.width, h: r.height } })
      } else if (touch && (r.width < 44 || r.height < 44) && !(r.width >= 88 && r.height >= 32)) {
        findings.push({ check: 'touch-target', level: 'warn', el, note: `${Math.round(r.width)}x${Math.round(r.height)} px on a touch screen, 44x44 recommended`, data: { w: r.width, h: r.height } })
      }
    })
  }

  // Text cut off by a box that hides overflow: compares each text line box with the clipping box.
  function clipped(findings, check = 'clipped-text', level = 'fail') {
    const seen = new Set()
    for (const el of textElements()) {
      if (!visible(el) || srOnly(el)) continue
      for (let box = el; box && box !== document.documentElement; box = box.parentElement) {
        const s = getComputedStyle(box)
        const hx = /hidden|clip/.test(s.overflowX), hy = /hidden|clip/.test(s.overflowY)
        // A box that scrolls ends the search: text past its scrolling edge can be scrolled to, so only a hidden axis cuts.
        if (!hx && !hy && !/auto|scroll/.test(s.overflowX + s.overflowY)) continue
        if (s.webkitLineClamp && s.webkitLineClamp !== 'none') break
        const b = box.getBoundingClientRect()
        const range = document.createRange()
        range.selectNodeContents(el)
        for (const r of range.getClientRects()) {
          if (!r.width || !r.height) continue
          const cutY = hy && (r.bottom > b.bottom + 1 || r.top < b.top - 1) && r.top < b.bottom && r.bottom > b.top
          const cutX = hx && s.textOverflow !== 'ellipsis' && getComputedStyle(el).textOverflow !== 'ellipsis' && (r.right > b.right + 1 || r.left < b.left - 1) && r.left < b.right
          if ((cutY || cutX) && !seen.has(box)) {
            seen.add(box)
            const px = cutY ? Math.round(Math.max(r.bottom - b.bottom, b.top - r.top)) : Math.round(Math.max(r.right - b.right, b.left - r.left))
            findings.push({ check, level, el, note: `text cut ${cutY ? 'vertically' : 'horizontally'} by ${px}px by ${label(box).slice(0, 60)}`, data: { px, axis: cutY ? 'y' : 'x' } })
          }
        }
        break
      }
    }
  }

  function reflow(findings) {
    const width = document.documentElement.clientWidth
    const over = document.documentElement.scrollWidth - width
    if (over > 1) {
      const culprit = [...document.body.querySelectorAll('*')].filter(e => visible(e) && e.getBoundingClientRect().right > width + 1)
        .sort((a, b) => b.getBoundingClientRect().right - a.getBoundingClientRect().right)[0]
      findings.push({ check: 'reflow', level: 'fail', el: culprit || document.body, note: `page scrolls sideways by ${over}px at ${width}px wide`, data: { px: over } })
    }
  }

  function typography(findings) {
    for (const el of textElements()) {
      if (!visible(el) || srOnly(el)) continue
      const s = getComputedStyle(el), size = parseFloat(s.fontSize)
      if (size < 12) findings.push({ check: 'small-text', level: 'warn', el, note: `${size}px text`, data: { px: size } })
      const text = (el.innerText || '').trim()
      if (text.length > 160 && /^(P|LI|DD|BLOCKQUOTE|DIV|SPAN)$/.test(el.tagName)) {
        const range = document.createRange(); range.selectNodeContents(el)
        const lines = new Set([...range.getClientRects()].map(r => Math.round(r.top))).size || 1
        const perLine = Math.round(text.length / lines)
        const cjk = /[\u3040-\u30ff\u3400-\u9fff]/.test(text)
        if (lines > 2 && perLine > (cjk ? 45 : 90)) findings.push({ check: 'line-length', level: 'warn', el, note: `about ${perLine} characters a line (keep under ${cjk ? 40 : 80})`, data: { perLine } })
        const lh = s.lineHeight === 'normal' ? 1.2 : parseFloat(s.lineHeight) / size
        if (lines > 2 && lh < 1.4) findings.push({ check: 'line-height', level: 'warn', el, note: `line height ${lh.toFixed(2)} on running text (1.5 recommended)`, data: { lh } })
      }
    }
  }

  // Fixed or sticky bars: the first and last thing drawn in a bar should sit as far from its two edges.
  function barEdges(findings) {
    for (const bar of document.querySelectorAll('body *')) {
      const s = getComputedStyle(bar)
      if (!/fixed|sticky/.test(s.position) || !visible(bar)) continue
      const b = bar.getBoundingClientRect()
      if (b.width < innerWidth * 0.6 || b.height > 140) continue
      const ink = []
      for (const e of bar.querySelectorAll('svg,img,canvas')) if (visible(e)) ink.push(e.getBoundingClientRect())
      const walker = document.createTreeWalker(bar, NodeFilter.SHOW_TEXT, { acceptNode: t => t.nodeValue.trim() ? 1 : 2 })
      for (let t = walker.nextNode(); t; t = walker.nextNode()) {
        if (!visible(t.parentElement) || srOnly(t.parentElement)) continue
        const range = document.createRange(); range.selectNodeContents(t)
        for (const r of range.getClientRects()) if (r.width) ink.push(r)
      }
      if (ink.length < 2) continue
      const left = Math.min(...ink.map(r => r.left)) - b.left, right = b.right - Math.max(...ink.map(r => r.right))
      if (Math.abs(left - right) > 4 && left < b.width / 3 && right < b.width / 3)
        findings.push({ check: 'bar-edges', level: 'warn', el: bar, note: `content starts ${Math.round(left)}px from the left edge but ends ${Math.round(right)}px from the right`, data: { left, right } })
    }
  }

  function bars(findings) {
    if (innerWidth > 700) return
    let covered = 0
    for (const bar of document.querySelectorAll('body *')) {
      const s = getComputedStyle(bar)
      if (s.position !== 'fixed' || !visible(bar)) continue
      const r = bar.getBoundingClientRect()
      if (r.width >= innerWidth * 0.8 && r.height < innerHeight * 0.5) covered += Math.min(r.bottom, innerHeight) - Math.max(r.top, 0)
    }
    if (covered > innerHeight * 0.25) findings.push({ check: 'persistent-bars', level: 'warn', el: document.body, note: `fixed bars cover ${Math.round(covered / innerHeight * 100)}% of the screen height`, data: { share: covered / innerHeight } })
  }

  function images(findings) {
    for (const img of document.images) {
      if (!visible(img) || !img.naturalWidth) continue
      const r = img.getBoundingClientRect()
      const need = r.width * devicePixelRatio
      if (img.naturalWidth > need * 2.5 && img.naturalWidth > 600) findings.push({ check: 'oversized-image', level: 'warn', el: img, note: `${img.naturalWidth}px wide image drawn ${Math.round(r.width)}px wide`, data: { natural: img.naturalWidth, drawn: r.width } })
      const s = getComputedStyle(img)
      if (!img.getAttribute('width') && !img.getAttribute('height') && s.aspectRatio === 'auto' && !img.complete)
        findings.push({ check: 'image-size-unset', level: 'warn', el: img, note: 'no width/height or aspect-ratio: the layout jumps when it loads' })
    }
  }

  function motion(findings) {
    for (const a of document.getAnimations()) {
      if (a.playState !== 'running') continue
      const t = a.effect?.getTiming?.() || {}
      const el = a.effect?.target
      if (t.iterations === Infinity) findings.push({ check: 'reduced-motion', level: 'fail', el: el instanceof Element ? el : document.body, note: `animation keeps running with reduced motion asked for (${a.animationName || a.transitionProperty || 'script'}, ${t.duration}ms, infinite)` })
    }
  }

  window.__ui = {
    rgba, ratio, background, label, visible, srOnly, INTERACTIVE,
    last: [],
    run(opts = {}) {
      const f = []
      const step = (name, fn) => { try { fn() } catch (e) { f.push({ check: 'probe-error', level: 'warn', el: document.body, note: `${name}: ${e.message}` }) } }
      if (opts.only) { step(opts.only, () => ({ clipped: () => clipped(f, 'text-spacing', 'warn'), motion: () => motion(f) })[opts.only]()); this.last = f; return f }
      step('contrast', () => contrast(f))
      step('targets', () => targets(f, opts.touch))
      step('clipped', () => clipped(f))
      step('reflow', () => reflow(f))
      step('typography', () => typography(f))
      step('bar-edges', () => barEdges(f))
      step('bars', () => bars(f))
      step('images', () => images(f))
      this.last = f
      return f
    },
    serialize() {
      return this.last.map((x, i) => {
        const r = x.el && x.el.getBoundingClientRect ? x.el.getBoundingClientRect() : null
        return { i, check: x.check, level: x.level, note: x.note, data: x.data || null, label: label(x.el),
          rect: r ? { x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height } : null }
      })
    },
    // What a focus ring can change, to compare before and after focus.
    look(el) {
      const s = getComputedStyle(el), a = getComputedStyle(el, '::after'), b = getComputedStyle(el, '::before')
      return [s.outlineStyle, s.outlineWidth, s.outlineColor, s.boxShadow, s.backgroundColor, s.borderTopColor, s.borderBottomColor,
        s.textDecorationLine, s.color, a.content, a.outlineStyle, a.boxShadow, a.borderTopColor, b.content, b.boxShadow].join('|')
    },
  }
})()
