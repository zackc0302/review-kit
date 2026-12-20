// Page inventory for the UX review: forms, destructive controls, labels used for actions, and the dialog checks.
(() => {
  const visible = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility === 'visible' && s.display !== 'none' }
  const nameOf = el => (el.getAttribute('aria-label') || el.innerText || el.value || el.getAttribute('title') || '').trim().replace(/\s+/g, ' ').slice(0, 60)
  const tag = el => {
    const cls = el.id ? '#' + el.id : typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/)[0] : ''
    const n = nameOf(el) || el.getAttribute('placeholder') || ''
    return `${el.tagName.toLowerCase()}${cls}${n ? ` "${n.slice(0, 40)}"` : ''}`
  }
  const rect = el => { const r = el.getBoundingClientRect(); return { x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height } }
  const DESTRUCTIVE = /\b(delete|remove|discard|erase|destroy|clear all|reset)\b|刪除|移除|清除|清空|重設|捨棄/i
  const PURPOSE = [
    [/e-?mail|信箱|郵件/i, 'email'], [/pass(word)?|密碼/i, 'current-password'], [/user ?name|帳號|account/i, 'username'],
    [/phone|tel|電話|手機/i, 'tel'], [/^name$|full name|姓名/i, 'name'],
  ]

  function labelText(el) {
    if (el.labels && el.labels.length) return [...el.labels].map(l => l.innerText.trim()).join(' ')
    const by = el.getAttribute('aria-labelledby')
    if (by) return by.split(/\s+/).map(id => document.getElementById(id)?.innerText || '').join(' ').trim()
    return ''
  }

  function forms() {
    const out = []
    for (const el of document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=submit]):not([type=button]),textarea,select')) {
      if (!visible(el)) continue
      const visibleLabel = labelText(el)
      const aria = el.getAttribute('aria-label') || ''
      const hint = [visibleLabel, aria, el.placeholder, el.name, el.id, el.type].join(' ')
      const issues = []
      if (!visibleLabel && el.placeholder && (!aria || aria === el.placeholder)) issues.push('placeholder is the only label')
      if (!visibleLabel && !aria && !el.placeholder) issues.push('no label at all')
      const ac = el.getAttribute('autocomplete')
      for (const [re, want] of PURPOSE) {
        if (re.test(hint) && !ac && el.tagName === 'INPUT') { issues.push(`no autocomplete (expected something like "${want}")`); break }
      }
      if (el.type === 'number') issues.push('type=number (use inputmode="numeric" for codes and IDs)')
      if (el.type === 'password' && el.maxLength > 0) issues.push(`password maxlength ${el.maxLength}`)
      if (el.type === 'password' || /email|user/i.test(hint)) {
        if (el.spellcheck !== false && el.type !== 'password' && el.type !== 'email') issues.push('spellcheck not turned off')
      }
      const ev = new ClipboardEvent('paste', { bubbles: true, cancelable: true, clipboardData: new DataTransfer() })
      el.dispatchEvent(ev)
      if (ev.defaultPrevented) issues.push('blocks paste (fails WCAG 3.3.8 for passwords and codes)')
      out.push({ label: tag(el), visibleLabel, type: el.type || el.tagName.toLowerCase(), autocomplete: ac, required: el.required, issues, rect: rect(el) })
    }
    return out
  }

  function actions() {
    const seen = new Map()
    for (const el of document.querySelectorAll('button,[role=button],a[href],[role=menuitem],[role=tab]')) {
      if (!visible(el)) continue
      const n = nameOf(el)
      if (!n) continue
      seen.set(n, (seen.get(n) || 0) + 1)
    }
    return [...seen.entries()].map(([name, count]) => ({ name, count }))
  }

  function destructive() {
    return [...document.querySelectorAll('button,[role=button],[role=menuitem],a')].filter(el => visible(el) && (DESTRUCTIVE.test(nameOf(el)) || /trash|delete/i.test(el.innerHTML.slice(0, 400))))
      .map(el => ({ label: tag(el), rect: rect(el) }))
  }

  function text() {
    return (document.querySelector('main') || document.body).innerText.replace(/\n{3,}/g, '\n\n').slice(0, 6000)
  }

  const openDialogs = () => [...document.querySelectorAll('[role=dialog],[role=alertdialog],dialog[open]')].filter(visible)

  function dialogState() {
    const d = openDialogs().at(-1)
    if (!d) return null
    const labelled = d.getAttribute('aria-labelledby') ? (document.getElementById(d.getAttribute('aria-labelledby'))?.innerText || '').trim() : (d.getAttribute('aria-label') || '')
    return {
      label: tag(d), name: labelled,
      // aria-modal, a modal <dialog>, or the rest of the page hidden from assistive tech (how Radix and others do it).
      modal: d.getAttribute('aria-modal') === 'true' || (d.tagName === 'DIALOG' && d.matches(':modal')) ||
        [...document.body.children].some(c => !c.contains(d) && (c.getAttribute('aria-hidden') === 'true' || c.inert)),
      focusInside: d.contains(document.activeElement), focus: document.activeElement ? tag(document.activeElement) : null,
      rect: rect(d),
    }
  }
  const focusInLastDialog = () => { const d = openDialogs().at(-1); return !!d && d.contains(document.activeElement) }

  window.__ux = { forms, actions, destructive, text, dialogState, focusInLastDialog, openCount: () => openDialogs().length,
    active: () => document.activeElement ? tag(document.activeElement) : null }
})()
