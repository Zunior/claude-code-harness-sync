/* Harness sync report: the answer controls. Inline this whole file, unchanged, in a <script> at the end of the
   report page's <body> (step 7 of SKILL.md).

   The page marks each proposal row, security rows included, with data-row="<its number>" and
   data-title="<its plain title>"; a shared-skill row also with data-kind="skill"; a group of rows that work
   together with data-bundle="<bundle id>" on the element around them; part 2 of the report (the advanced
   changes) with data-part="advanced" on the element around it; and it ends with an empty
   <section id="answers"></section>. This script adds a tick box (shared-skill rows: three ways) and a note box to
   each row, a "tick all" button to each group and to part 2, and the closing section: a note for anything else,
   Tick all (part 1 only, when there is a part 2), Untick all and Send. Each answer row says its tier. Send saves
   the answers in the page's db at answers/latest, where Claude reads them, and sends Claude one short comment on the
   page, which wakes the session that made it; where no comment can be sent, it asks the person to type "sent" in the
   chat. Where the page can't save (no db), it opens the same answers as text to copy into the chat. An unsent draft
   is kept in this browser only. Every value is set as text, never as markup. */
{
  const DOC = 'answers/latest'
  const WAYS = [['use', 'Use the shared skill'], ['add', "Add what's missing to mine"], ['keep', 'Keep mine']]
  const draftKey = 'harness-answers:' + location.pathname + ':' + document.title
  const el = (tag, props = {}, kids = []) => {
    const n = Object.assign(document.createElement(tag), props)
    for (const k of kids) n.append(k)
    return n
  }
  const later = (p, ms) => Promise.race([p, new Promise(done => setTimeout(() => done(null), ms))])

  document.head.append(el('style', { textContent: `
:where(.ans){display:grid;gap:8px;margin-top:12px;padding:12px;border:1px solid color-mix(in srgb,currentColor 25%,transparent);border-radius:8px}
:where(.ans label){display:flex;align-items:center;gap:10px;min-height:44px;cursor:pointer}
:where(.ans input[type=checkbox],.ans input[type=radio]){width:22px;height:22px;flex:none;margin:0}
:where(.ans fieldset){border:0;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:0 20px}
:where(.ans legend){padding:0;font-weight:600}
:where(.ans textarea,#answers textarea){display:block;box-sizing:border-box;width:100%;font:inherit;font-size:16px;padding:8px 10px;border-radius:6px;border:1px solid color-mix(in srgb,currentColor 35%,transparent);background:transparent;color:inherit}
:where(#answers){display:grid;gap:12px}
:where(#answers .bar){display:flex;flex-wrap:wrap;gap:8px;align-items:center}
:where(#answers button,.ans-group){font:inherit;min-height:44px;padding:0 16px;border-radius:6px;border:1px solid currentColor;background:transparent;color:inherit;cursor:pointer}
:where(#answers .send){font-weight:700}
:where(.ans :focus-visible,#answers :focus-visible,.ans-group:focus-visible){outline:2px solid currentColor;outline-offset:2px}
` }))

  // One set of controls per row, placed before the row's collapsed details so they show without opening them.
  const rows = new Map()
  for (const row of document.querySelectorAll('[data-row]')) {
    const n = row.dataset.row
    const skill = row.dataset.kind === 'skill'
    const tier = row.closest('[data-part="advanced"]') ? 'advanced' : 'baseline'
    const box = el('div', { className: 'ans' })
    let apply = null
    const ways = []
    if (skill) {
      const set = el('fieldset', {}, [el('legend', { textContent: 'Which way?' })])
      for (const [value, label] of WAYS) {
        const r = el('input', { type: 'radio', name: 'way-' + n, value })
        ways.push(r)
        set.append(el('label', {}, [r, label]))
      }
      box.append(set)
    } else {
      apply = el('input', { type: 'checkbox' })
      box.append(el('label', {}, [apply, 'Apply this change']))
    }
    const note = el('textarea', { rows: 2, placeholder: 'Anything specific for this one? (optional)' })
    note.setAttribute('aria-label', 'Note for change ' + n)
    box.append(note)
    const details = [...row.children].find(c => c.tagName === 'DETAILS')
    row.insertBefore(box, details || null)
    rows.set(n, { row, skill, apply, ways, note, tier })
  }

  for (const group of document.querySelectorAll('[data-bundle], [data-part="advanced"]')) {
    const members = [...group.querySelectorAll('[data-row]')].map(r => rows.get(r.dataset.row)).filter(c => c && !c.skill)
    if (!members.length) continue
    const label = group.matches('[data-part]')
      ? `Tick all ${members.length} advanced changes` : `Tick all ${members.length} in this group`
    const all = el('button', { type: 'button', className: 'ans-group', textContent: label })
    all.addEventListener('click', () => {
      for (const c of members) c.apply.checked = true
      changed()
    })
    // A heading that opens a collapsed section sits in its <summary>: the button goes under it, not into it.
    const head = group.querySelector('h2, h3, h4')
    const above = head?.closest('summary') || head
    above ? above.after(all) : group.prepend(all)
  }

  // The closing section.
  let end = document.getElementById('answers')
  if (!end) document.body.append((end = el('section', { id: 'answers' })))
  const general = el('textarea', { rows: 3, placeholder: 'Anything else you want changed, or a question (optional)' })
  general.setAttribute('aria-label', 'Anything else')
  const count = el('span')
  // With a part 2, Tick all takes part 1 only: advanced changes are ticked on purpose, with their own button.
  const hasAdvanced = [...rows.values()].some(c => c.tier === 'advanced' && !c.skill)
  const tickAll = el('button', { type: 'button', textContent: hasAdvanced ? 'Tick all in part 1' : 'Tick all' })
  const untickAll = el('button', { type: 'button', textContent: 'Untick all' })
  const send = el('button', { type: 'button', className: 'send', textContent: 'Send my answers to Claude' })
  const status = el('p')
  status.setAttribute('role', 'status')
  const text = el('textarea', { rows: 6, readOnly: true })
  text.setAttribute('aria-label', 'Your answers as text')
  const copy = el('button', { type: 'button', textContent: 'Copy' })
  const copyBox = el('details', {}, [el('summary', { textContent: 'Or copy your answers and paste them into the chat' }), text, el('div', { className: 'bar' }, [copy])])
  end.append(
    el('h2', { textContent: 'Your answers' }),
    el('p', { textContent: 'Nothing changes yet. Claude reads your answers, sums them up in the chat and asks before it changes anything.' }),
    general,
    el('div', { className: 'bar' }, [tickAll, untickAll, count]),
    el('div', { className: 'bar' }, [send]),
    status,
    copyBox,
  )

  const collect = () => ({
    report: document.title,
    rows: [...rows].map(([n, c]) => {
      const way = c.skill ? c.ways.find(r => r.checked)?.value || null : null
      return {
        n: Number(n) || n,
        title: c.row.dataset.title || '',
        tier: c.tier,
        apply: c.skill ? way === 'use' || way === 'add' : c.apply.checked,
        way,
        note: c.note.value.trim(),
      }
    }),
    general: general.value.trim(),
  })

  const asText = a => {
    const picked = a.rows.filter(r => r.apply).map(r => (r.way ? `${r.n} ${r.way}` : String(r.n)))
    const kept = a.rows.filter(r => r.way === 'keep').map(r => `${r.n} keep`)
    const lines = [`Answers to ${a.report}`, `Apply: ${picked.length ? picked.join(', ') : 'none'}`]
    if (kept.length) lines.push(`Keep my own skill: ${kept.join(', ')}`)
    for (const r of a.rows) if (r.note) lines.push(`${r.n}${r.apply ? '' : ' (not ticked)'}: ${r.note}`)
    if (a.general) lines.push(`Also: ${a.general}`)
    return lines.join('\n')
  }

  const fill = a => {
    for (const r of Array.isArray(a.rows) ? a.rows : []) {
      const c = rows.get(String(r.n))
      if (!c) continue
      if (c.skill) for (const w of c.ways) w.checked = w.value === r.way
      else c.apply.checked = r.apply === true
      c.note.value = typeof r.note === 'string' ? r.note : ''
    }
    general.value = typeof a.general === 'string' ? a.general : ''
  }

  let touched = false
  function changed(save = true) {
    const a = collect()
    count.textContent = `${a.rows.filter(r => r.apply).length} of ${a.rows.length} ticked`
    text.value = asText(a)
    if (!save) return
    touched = true
    try {
      localStorage.setItem(draftKey, JSON.stringify({ ...a, savedAt: Date.now() }))
    } catch {}
  }

  document.addEventListener('input', ev => {
    if (ev.target.closest('.ans, #answers') && ev.target !== text) changed()
  })
  tickAll.addEventListener('click', () => {
    for (const c of rows.values()) if (!c.skill && c.tier !== 'advanced') c.apply.checked = true
    changed()
  })
  untickAll.addEventListener('click', () => {
    for (const c of rows.values()) if (!c.skill) c.apply.checked = false
    changed()
  })

  let draft = null
  try {
    draft = JSON.parse(localStorage.getItem(draftKey) || 'null')
  } catch {}
  if (draft) fill(draft)
  changed(false)

  const ready = name => (async () => {
    try {
      return (await window.claude?.use?.(name)) || null
    } catch {
      return null
    }
  })()
  const dbReady = ready('db')
  const commentsReady = ready('comments')

  // After the answers are saved, one short comment sent to Claude wakes the session that made the report. It holds
  // no answers: people who may read the page's comments may not read its data. True when the comment was posted.
  let threadId = null
  async function tellClaude() {
    try {
      const comments = await later(commentsReady, 3000)
      if (!comments || (await later(comments.canSendToClaude(), 5000)) !== 'available') return false
      const text = 'I sent my answers. They are saved in this page.'
      const target = threadId ? { threadId, text } : { anchor: await later(comments.anchorFor(send), 5000), text }
      status.textContent = 'Saved. Telling Claude… If claude.ai asks whether this page may comment as you, allow it.'
      // The first time, claude.ai asks the person; the call waits for their answer.
      const posted = await later(comments.sendToClaude(target), 120000)
      if (posted) threadId = posted.threadId
      return !!posted
    } catch {
      return false
    }
  }

  // What was sent last time comes back, unless this browser holds a newer draft or the person has started.
  later(dbReady, 10000).then(async db => {
    if (!db) return
    try {
      const snap = await later(db.doc(DOC).get(), 10000)
      if (!snap || !snap.exists) return
      const sent = snap.data()
      if (typeof sent.submittedAt === 'number') status.textContent = `Last sent ${new Date(sent.submittedAt).toLocaleString()}.`
      if (!touched && (!draft || (sent.submittedAt || 0) > (draft.savedAt || 0))) {
        fill(sent)
        changed(false)
      }
    } catch {}
  })

  send.addEventListener('click', async () => {
    const a = { ...collect(), submittedAt: Date.now() }
    text.value = asText(a)
    send.disabled = true
    status.textContent = 'Sending…'
    try {
      const db = await later(dbReady, 15000)
      if (!db) throw new Error('no db')
      await db.doc(DOC).set(a)
      try {
        localStorage.removeItem(draftKey)
      } catch {}
      draft = null
      const at = new Date(a.submittedAt).toLocaleTimeString()
      status.textContent = (await tellClaude())
        ? `Sent at ${at}. Claude answers in the chat. If nothing happens there within a minute, type: sent`
        : `Saved at ${at}. Go back to the chat with Claude and type: sent`
    } catch {
      copyBox.open = true
      status.textContent = "This page couldn't send them. Copy your answers below and paste them into the chat with Claude."
    } finally {
      send.disabled = false
    }
  })

  copy.addEventListener('click', async () => {
    text.value = asText(collect())
    try {
      await navigator.clipboard.writeText(text.value)
      copy.textContent = 'Copied'
    } catch {
      text.select()
      copy.textContent = 'Press Ctrl+C to copy'
    }
    setTimeout(() => (copy.textContent = 'Copy'), 2500)
  })
}
