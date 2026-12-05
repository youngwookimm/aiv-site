<script>
  // The real site in a frame. Text marked with data-edit is edited in place,
  // photos and lists open a side panel. Same idea as TinaCMS click-to-edit and
  // CloudCannon editable regions, on top of the pages build.py already makes.
  import { onDestroy, tick, untrack } from 'svelte'
  import Icon from './Icon.svelte'
  import PublishButton from './PublishButton.svelte'
  import SettingView from './SettingView.svelte'
  import ImageField from './fields/ImageField.svelte'
  import { app, navigate, parseRoute, previewURL, toast } from '../lib/app.svelte.js'
  import { siteRoot } from '../lib/backend.js'
  import { resolveTarget } from '../lib/repo.svelte.js'
  import { mediaFolder, settingOf } from '../lib/schema.js'
  import { imagePath } from '../lib/uploads.js'
  import { getPath } from '../lib/util.js'

  let { page = 'index.html' } = $props()

  const PAGES = [
    { label: '홈', items: [['index.html', '홈']] },
    { label: '소개', items: [['about.html', 'AIV 소개'], ['history.html', '연혁'], ['people.html', '부원'], ['equipment.html', '보유 장비'], ['rules.html', '회칙']] },
    { label: '활동', items: [['activity.html', '활동 기록'], ['generations.html', '기수별 기록'], ['projects.html', '프로젝트'], ['schedule.html', '활동 일정']] },
    { label: '소식', items: [['news.html', '동아리 소식'], ['press.html', '언론 보도'], ['videos.html', '영상']] },
    { label: '기술 자료', items: [['library.html', '기술 블로그'], ['seminars.html', '세미나 자료']] },
    { label: '모집', items: [['recruit.html', '모집 안내'], ['recruit-history.html', '지난 모집'], ['faq.html', '자주 묻는 질문']] },
    { label: '기타', items: [['contact.html', '연락처']] },
  ]
  const KIND_LABEL = { text: '글자 고치기', multiline: '글 고치기', image: '사진 바꾸기', entry: '글 편집', list: '목록 고치기', item: '항목 고치기' }

  let frame
  let src = $state(siteRoot + page)
  let current = $state(page)
  let device = $state('desktop')
  let editing = $state(true)
  let outlines = $state(false)
  let loading = $state(true)
  let panel = $state(null) // { kind, target, ... }
  let popover = $state(null) // { x, y, target, href, collection, slug }
  let hint = $state(readHint())
  const touched = new Set() // files changed from this view, re-applied after reloads
  let cleanup = () => {}

  function readHint() {
    try {
      return localStorage.getItem('aiv-site-hint') !== 'done'
    } catch {
      return true
    }
  }
  function closeHint() {
    hint = false
    try {
      localStorage.setItem('aiv-site-hint', 'done')
    } catch { /* storage blocked */ }
  }

  // a page picked from the menu or the URL
  $effect(() => {
    if (page !== current) {
      current = page
      src = siteRoot + page
      loading = true
      panel = null // a panel belongs to the page it was opened on
      popover = null
    }
  })

  // the preview was rebuilt after saving: show the new pages
  let wasPending = false
  $effect(() => {
    const pending = Boolean(app.pendingBuild)
    if (wasPending && !pending) reload()
    wasPending = pending
  })

  // drafts changed elsewhere (discarded in the publish dialog, edited in a panel)
  $effect(() => {
    void app.repo.rev
    const doc = frameDoc()
    if (doc) applyDrafts(doc)
    // an open photo panel follows undo and discards too
    const open = untrack(() => panel)
    if (open?.kind === 'image') {
      app.repo.getField(open.target).then((value) => {
        if (panel?.target === open.target && panel.value !== value) panel = { ...panel, value: value ?? '' }
      }).catch(() => {})
      if (open.alt && document.activeElement?.id !== 'alt-input') { // never while it is being typed
        app.repo.getField(`${open.target.split('#')[0]}#${open.alt.key}`).then((value) => {
          if (panel?.target === open.target && panel.alt && panel.alt.value !== (value ?? '')) panel = { ...panel, alt: { ...panel.alt, value: value ?? '' } }
        }).catch(() => {})
      }
    }
  })

  $effect(() => {
    const doc = frameDoc()
    if (!doc) return
    doc.documentElement.classList.toggle('aiv-editing', editing)
    doc.documentElement.classList.toggle('aiv-outlines', editing && outlines)
    if (!editing) hideBox(doc)
  })

  function frameDoc() {
    void loading
    try {
      return frame?.contentDocument?.querySelector('[data-edit], body') ? frame.contentDocument : null
    } catch {
      return null // left the site (external link)
    }
  }

  function reload() {
    panel = null
    popover = null
    loading = true
    try {
      frame.contentWindow.location.reload()
    } catch {
      src = siteRoot + current + '#'
      tick().then(() => (src = siteRoot + current))
    }
  }

  function pickPage(event) {
    navigate(`#/?page=${event.currentTarget.value}`)
  }

  // ---------------------------------------------------------- frame setup
  const STYLE = `
    html.aiv-editing [data-edit] { cursor: pointer; }
    html.aiv-editing [data-edit] a, html.aiv-editing [data-edit] button { cursor: pointer; }
    html.aiv-outlines [data-edit] { outline: 1px dashed rgb(91 143 214 / 70%); outline-offset: 2px; }
    [data-edit][contenteditable] { cursor: text !important; outline: 2px solid #5b8fd6 !important; outline-offset: 4px; border-radius: 2px; caret-color: auto; }
    @media (hover: none) { html.aiv-editing [data-edit] { outline: 1px dashed rgb(91 143 214 / 70%); outline-offset: 2px; } }
    .aiv-box { position: fixed; z-index: 2147483646; pointer-events: none; border: 2px solid #5b8fd6; border-radius: 4px; transition: top 80ms, left 80ms, width 80ms, height 80ms; }
    .aiv-label { position: fixed; z-index: 2147483647; pointer-events: none; padding: 3px 8px; border-radius: 4px; background: #0c2958; color: #fff; font: 600 12px/1.4 Pretendard, system-ui, sans-serif; white-space: nowrap; }
    .aiv-box[hidden], .aiv-label[hidden] { display: none; }
    @media (prefers-reduced-motion: reduce) { .aiv-box { transition: none; } }
  `

  function onFrameLoad() {
    cleanup()
    loading = false
    panel = null // links inside the page change pages too
    popover = null
    let doc
    try {
      doc = frame.contentDocument
      const path = frame.contentWindow.location.pathname
      const root = new URL(siteRoot).pathname
      if (!path.startsWith(root) || path.includes('/admin/')) throw new Error('outside')
      const next = path.slice(root.length) || 'index.html'
      if (next !== current) {
        current = next
        const hash = `#/?page=${next}`
        history.replaceState(null, '', hash)
        app.route = parseRoute(hash)
      }
    } catch {
      toast('편집할 수 없는 바깥 페이지입니다. 홈으로 돌아갑니다.')
      src = siteRoot + 'index.html'
      return
    }
    const style = doc.createElement('style')
    style.textContent = STYLE
    doc.head.append(style)
    const box = doc.createElement('div')
    box.className = 'aiv-box'
    box.hidden = true
    const label = doc.createElement('div')
    label.className = 'aiv-label'
    label.hidden = true
    doc.body.append(box, label)
    doc.documentElement.classList.toggle('aiv-editing', editing)
    doc.documentElement.classList.toggle('aiv-outlines', editing && outlines)

    const win = frame.contentWindow
    const over = (event) => hover(doc, event.target)
    const scroll = () => {
      const active = doc.querySelector('[data-edit][contenteditable]')
      if (active) placeHint(doc, active)
      else hideBox(doc)
    }
    const click = (event) => onClick(doc, event)
    const key = (event) => {
      if ((event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === 's') {
        // Ctrl+S inside the page: keep what is being typed, then open the save dialog
        event.preventDefault()
        doc.querySelector('[data-edit][contenteditable]')?.blur()
        setTimeout(() => window.dispatchEvent(new KeyboardEvent('keydown', { key: 's', ctrlKey: true })), 250)
        return
      }
      if (event.key === 'Escape' && !doc.querySelector('[contenteditable]')) {
        panel = null
        popover = null
      }
    }
    doc.addEventListener('mouseover', over)
    doc.addEventListener('click', click, true)
    doc.addEventListener('keydown', key)
    win.addEventListener('scroll', scroll, { passive: true })
    cleanup = () => {
      try {
        doc.removeEventListener('mouseover', over)
        doc.removeEventListener('click', click, true)
        doc.removeEventListener('keydown', key)
        win.removeEventListener('scroll', scroll)
      } catch { /* frame already gone */ }
      cleanup = () => {}
    }
    applyDrafts(doc)
  }
  onDestroy(() => cleanup())

  function kindOf(element) {
    return element.dataset.editKind || 'text'
  }

  function hover(doc, target) {
    if (doc.querySelector('[contenteditable]')) return // the typing hint stays put
    if (!editing) return hideBox(doc)
    const element = target.closest?.('[data-edit]')
    if (!element) return hideBox(doc)
    const box = doc.querySelector('.aiv-box')
    const label = doc.querySelector('.aiv-label')
    const rect = element.getBoundingClientRect()
    Object.assign(box.style, { top: `${rect.top - 4}px`, left: `${rect.left - 4}px`, width: `${rect.width + 8}px`, height: `${rect.height + 8}px` })
    label.textContent = KIND_LABEL[kindOf(element)] || '고치기'
    const above = rect.top > 30
    Object.assign(label.style, { top: `${above ? rect.top - 28 : rect.bottom + 6}px`, left: `${Math.max(4, rect.left - 4)}px` })
    box.hidden = false
    label.hidden = false
  }

  // "Enter 확정 · Esc 취소" next to the text being typed
  function placeHint(doc, element, text) {
    const label = doc.querySelector('.aiv-label')
    if (!label) return
    if (text) label.textContent = text
    const rect = element.getBoundingClientRect()
    const above = rect.top > 34
    Object.assign(label.style, { top: `${above ? rect.top - 32 : rect.bottom + 8}px`, left: `${Math.max(4, rect.left - 4)}px` })
    label.hidden = false
  }

  function hideBox(doc) {
    const box = doc?.querySelector('.aiv-box')
    if (box) box.hidden = true
    const label = doc?.querySelector('.aiv-label')
    if (label) label.hidden = true
  }

  function onClick(doc, event) {
    if (!editing) return
    const target = event.target
    if (target.closest('[contenteditable]')) {
      // a heading inside a link or an FAQ question: typing there must not follow the link or fold the answer
      if (target.closest('a[href], summary')) event.preventDefault()
      return
    }
    const element = target.closest('[data-edit]')
    const control = target.closest('a[href], button, summary, input, select, label')
    if (!element) {
      // plain links move between pages; leaving the site is blocked
      const anchor = target.closest('a[href]')
      if (anchor && (anchor.target === '_blank' || new URL(anchor.href).origin !== location.origin)) {
        event.preventDefault()
        toast('바깥 링크는 둘러보기 모드에서 새 창으로 열 수 있습니다.')
      }
      return
    }
    const kind = kindOf(element)
    // buttons and links inside a photo or list area keep working (slider arrows, "더 보기");
    // a single item (a member card, a history row) opens its editor instead of the site's own dialog or link
    if (control && control !== element && element.contains(control) && ['image', 'list', 'entry'].includes(kind)) {
      if (!(control.matches('a[href]') && (control.target === '_blank' || new URL(control.href).origin !== location.origin))) return
    }
    event.preventDefault()
    event.stopPropagation()
    popover = null
    const editTarget = element.dataset.edit
    if (kind === 'text' || kind === 'multiline') startText(doc, element, kind === 'multiline', event)
    else if (kind === 'image') openImage(editTarget, element)
    else if (kind === 'entry') openEntry(editTarget, element, event)
    else openList(editTarget, kind)
  }

  // ---------------------------------------------------------- inline text
  function readText(element) {
    return element.innerText.replace(/\r/g, '').replace(/\n+$/, '')
  }

  function writeText(element, value) {
    if (readText(element) === value) return
    element.textContent = ''
    value.split('\n').forEach((line, index) => {
      if (index) element.append(element.ownerDocument.createElement('br'))
      element.append(line)
    })
  }

  function startText(doc, element, multiline, event) {
    hideBox(doc)
    panel = null
    const original = readText(element)
    // a short heading in a wide block: the edit frame hugs the text instead of running to the edge
    const savedStyle = element.getAttribute('style')
    const computed = doc.defaultView.getComputedStyle(element)
    if (computed.display === 'block') {
      Object.assign(element.style, { width: 'fit-content', maxWidth: '100%', minWidth: '4ch', boxSizing: 'border-box' })
      if (computed.textAlign === 'center') Object.assign(element.style, { marginLeft: 'auto', marginRight: 'auto' })
      else if (computed.textAlign === 'right' || computed.textAlign === 'end') element.style.marginLeft = 'auto'
    }
    element.contentEditable = 'plaintext-only'
    if (element.contentEditable !== 'plaintext-only') element.contentEditable = 'true'
    element.spellcheck = false
    element.focus()
    placeHint(doc, element, multiline ? "Enter 확정 · Shift+Enter 줄바꿈 · Esc 취소" : "Enter 확정 · Esc 취소")
    // caret where the user clicked
    const selection = doc.getSelection()
    const range = doc.caretRangeFromPoint?.(event.clientX, event.clientY)
    if (range && element.contains(range.startContainer)) {
      selection.removeAllRanges()
      selection.addRange(range)
    } else {
      const position = doc.caretPositionFromPoint?.(event.clientX, event.clientY)
      if (position && element.contains(position.offsetNode)) selection.collapse(position.offsetNode, position.offset)
      else {
        // clicked past the end of a heading that is now narrower
        selection.selectAllChildren(element)
        selection.collapseToEnd()
      }
    }

    let done = false
    function finish(save) {
      if (done) return
      done = true
      element.removeEventListener('keydown', keydown)
      element.removeEventListener('blur', blur)
      element.removeAttribute('contenteditable')
      if (savedStyle == null) element.removeAttribute('style')
      else element.setAttribute('style', savedStyle)
      hideBox(doc)
      let value = readText(element)
      if (!multiline) value = value.replace(/\s*\n\s*/g, ' ')
      value = value.replace(/[ \t]+$/gm, '').trim()
      if (!save || value === original) {
        writeText(element, original)
        return
      }
      if (!value && !multiline) {
        writeText(element, original)
        toast('이 글자는 비워 둘 수 없습니다. 원래대로 두었습니다.', { error: true })
        return
      }
      saveField(element.dataset.edit, value)
    }
    function keydown(keyEvent) {
      if (keyEvent.isComposing || keyEvent.keyCode === 229) return
      if (keyEvent.key === 'Escape') {
        keyEvent.preventDefault()
        keyEvent.stopPropagation()
        finish(false)
        element.blur()
      } else if (keyEvent.key === 'Enter' && (!multiline || !keyEvent.shiftKey)) {
        keyEvent.preventDefault()
        finish(true)
        element.blur()
      }
    }
    const blur = () => finish(true)
    element.addEventListener('keydown', keydown)
    element.addEventListener('blur', blur)
  }

  async function saveField(target, value) {
    const { path } = resolveTarget(target)
    try {
      const before = await app.repo.getField(target)
      await app.repo.setField(target, value)
      touched.add(path)
      const doc = frameDoc()
      if (doc) for (const other of doc.querySelectorAll('[data-edit]')) if (other.dataset.edit === target && !other.isContentEditable) writeText(other, value)
      toast(`고쳤습니다. ${app.backend.publishLabel}하면 사이트에 반영됩니다.`, { action: { label: '되돌리기', run: () => app.repo.setField(target, before) } })
    } catch (error) {
      toast(`저장하지 못했습니다: ${error.message}`, { error: true })
    }
  }

  // ---------------------------------------------------------- drafts on the page
  async function applyDrafts(doc) {
    const files = new Set([...app.repo.drafts.keys(), ...touched])
    if (!files.size) return
    for (const element of doc.querySelectorAll('[data-edit]')) {
      if (element.isContentEditable) continue
      const target = element.dataset.edit
      const { path, field } = resolveTarget(target)
      if (!field || !files.has(path)) continue
      const kind = kindOf(element)
      if (kind !== 'text' && kind !== 'multiline' && kind !== 'image') continue
      let value
      try {
        value = await app.repo.getField(target)
      } catch {
        continue
      }
      if (kind === 'image') showImage(element, target, value)
      else if (typeof value === 'string') writeText(element, value)
    }
  }

  function showImage(element, target, value) {
    if (!value) return
    const { path, type, file } = resolveTarget(target)
    const repoPath = imagePath(value, type === 'entry' ? `content/${file}` : '')
    const image = element.matches('img') ? element : element.querySelector('img')
    if (!image) return
    // untouched photos keep the site's own responsive versions; a photo swapped here and then undone goes back too
    if (!app.repo.drafts.has(repoPath) && !app.repo.drafts.has(path) && !image.dataset.aivImage) return
    if (image.dataset.aivImage === repoPath) return
    image.dataset.aivImage = repoPath
    image.closest('picture')?.querySelectorAll('source').forEach((source) => source.remove())
    image.removeAttribute('srcset')
    image.src = previewURL(repoPath)
  }

  // ---------------------------------------------------------- panels
  function altKey(field) {
    const parts = field.split('.')
    const last = parts.pop()
    const candidates = last.endsWith('_image') ? [last.replace(/_image$/, '_alt')] : last === 'image' ? ['image_alt', 'alt'] : last === 'photo' ? ['alt'] : []
    return candidates.map((name) => [...parts, name].join('.'))
  }

  async function openImage(target, element) {
    const { field, type, file } = resolveTarget(target)
    const value = await app.repo.getField(target)
    let alt = null
    for (const key of altKey(field)) {
      const altValue = await app.repo.getField(`${target.split('#')[0]}#${key}`)
      if (typeof altValue === 'string') {
        alt = { key, value: altValue }
        break
      }
    }
    const context = type === 'entry' ? { folder: `content/${file}` } : { mediaFolder: mediaFolder(settingOf(app.schema, file)) }
    const hero = target.startsWith('settings/hero')
    if (hero) context.imageOptions = { edge: 3200, quality: 0.92 }
    hideBox(frameDoc())
    panel = { kind: 'image', target, value, alt, context, title: element.closest('section')?.querySelector('h2, h1')?.textContent?.trim() || '' }
  }

  async function setImage(value) {
    panel = { ...panel, value }
    await app.repo.setField(panel.target, value)
    touched.add(resolveTarget(panel.target).path)
    const doc = frameDoc()
    if (doc) for (const element of doc.querySelectorAll('[data-edit]')) if (element.dataset.edit === panel.target) showImage(element, panel.target, value)
  }

  function setAlt(value) {
    panel = { ...panel, alt: { ...panel.alt, value } }
    app.repo.setField(`${panel.target.split('#')[0]}#${panel.alt.key}`, value)
  }

  function collectionFor(file) {
    const [folder, slug] = file.split('/')
    const collection = app.schema.collections.find((item) => item.folder === `content/${folder}`)
    return collection ? { collection, slug } : null
  }

  function openEntry(target, element, event) {
    const { file } = resolveTarget(target)
    const found = collectionFor(file)
    if (!found) return
    const href = element.matches('a[href]') ? element.getAttribute('href') : ''
    if (!href) {
      navigate(`#/c/${found.collection.name}/${encodeURIComponent(found.slug)}`)
      return
    }
    const rect = frame.getBoundingClientRect()
    hideBox(frameDoc())
    popover = { x: rect.left + event.clientX, y: rect.top + event.clientY, href, ...found, title: element.querySelector('h3, h2, strong')?.textContent?.trim() || '' }
  }

  function openList(target, kind) {
    const { file, field, type } = resolveTarget(target)
    if (type === 'entry') {
      const found = collectionFor(file)
      if (found) navigate(`#/c/${found.collection.name}/${encodeURIComponent(found.slug)}`)
      return
    }
    const setting = settingOf(app.schema, file)
    if (!setting) return
    const scopeName = field.split('.')[0]
    const fieldLabel = setting.fields.find((item) => item.name === scopeName)?.label || setting.label
    hideBox(frameDoc())
    panel = { kind: 'list', target, settingKey: file, scope: field, title: kind === 'item' ? `${fieldLabel} 항목` : fieldLabel, setting }
  }

  function followPopover() {
    const href = popover.href
    popover = null
    frame.contentWindow.location.href = new URL(href, frame.contentWindow.location.href).href
  }

  function closePanel() {
    panel = null
  }

  const pageLabel = $derived(PAGES.flatMap((group) => group.items).find(([file]) => file === current)?.[1] || current.replace(/\.html$/, ''))
</script>

<header class="toolbar">
  <label class="page-pick">
    <span class="sr-only">페이지</span>
    <select class="select" value={current} onchange={pickPage}>
      {#if !PAGES.some((group) => group.items.some(([file]) => file === current))}<option value={current}>{pageLabel}</option>{/if}
      {#each PAGES as group (group.label)}
        <optgroup label={group.label}>
          {#each group.items as [file, label] (file)}<option value={file}>{label}</option>{/each}
        </optgroup>
      {/each}
    </select>
  </label>

  <div class="segmented" role="radiogroup" aria-label="모드">
    <button role="radio" aria-checked={editing} onclick={() => (editing = true)}><Icon name="cursor" size={14} /> 편집</button>
    <button role="radio" aria-checked={!editing} onclick={() => { editing = false; panel = null; popover = null }}><Icon name="eye" size={14} /> 둘러보기</button>
  </div>

  <div class="segmented devices" role="radiogroup" aria-label="화면 크기">
    <button role="radio" aria-checked={device === 'desktop'} aria-label="컴퓨터 화면" title="컴퓨터 화면" onclick={() => (device = 'desktop')}><Icon name="monitor" size={15} /></button>
    <button role="radio" aria-checked={device === 'mobile'} aria-label="휴대폰 화면" title="휴대폰 화면" onclick={() => (device = 'mobile')}><Icon name="phone" size={15} /></button>
  </div>

  <label class="switch outline-toggle" title="고칠 수 있는 곳을 점선으로 모두 표시합니다">
    <input type="checkbox" bind:checked={outlines} disabled={!editing} />
    <span class="track"></span>
    <span>고칠 곳 표시</span>
  </label>

  <span class="spacer"></span>
  <button class="icon-btn" title="새로 고침" aria-label="새로 고침" onclick={reload}><Icon name="refresh" /></button>
  <PublishButton />
</header>

{#if hint && editing}
  <div class="hint-bar">
    <Icon name="cursor" size={15} />
    <p><strong>글자를 누르면 그 자리에서 고칩니다.</strong> Enter로 확정, Esc로 취소합니다. 사진은 누르면 바꿀 수 있고, 카드는 눌러서 글 편집으로 갑니다. 다른 페이지는 메뉴를 눌러 이동하세요.</p>
    <button class="icon-btn" aria-label="안내 닫기" onclick={closeHint}><Icon name="x" size={15} /></button>
  </div>
{/if}

<div class="stage" class:mobile={device === 'mobile'}>
  <div class="frame-wrap">
    <iframe bind:this={frame} {src} title="사이트 미리보기: {pageLabel}" onload={onFrameLoad}></iframe>
    {#if loading}<div class="loading"><span class="spinner"></span></div>{/if}
  </div>

  {#if panel}
    <aside class="panel" aria-label="편집 패널">
      <header>
        <h2>{panel.kind === 'image' ? '사진 바꾸기' : panel.title}</h2>
        <button class="icon-btn" aria-label="닫기" onclick={closePanel}><Icon name="x" /></button>
      </header>
      <div class="panel-body">
        {#if panel.kind === 'image'}
          {#if panel.title}<p class="faint">{panel.title}</p>{/if}
          <ImageField value={panel.value} onchange={setImage} context={panel.context} wide />
          {#if panel.alt}
            <div class="field">
              <label class="field-label" for="alt-input">사진 설명</label>
              <input id="alt-input" class="input" value={panel.alt.value} oninput={(event) => setAlt(event.currentTarget.value)} />
              <p class="hint">화면을 읽어 주는 프로그램이 이 문장을 읽습니다. 사진에 무엇이 있는지 한 문장으로 적어 주세요.</p>
            </div>
          {/if}
          <p class="hint">사진은 올릴 때 크기를 줄이고 위치 정보를 지웁니다.</p>
        {:else}
          {#key panel.target}
            <SettingView settingKey={panel.settingKey} scope={panel.scope} embedded />
          {/key}
          <p class="hint note">목록을 바꾸면 {app.backend.publishLabel}한 뒤 페이지에 반영됩니다. 전체 항목은 <a href={`#/s/${panel.settingKey.replace('settings/', '')}`}>{panel.setting.label.replace(/\s*\(.*\)$/, '')}</a>에서 볼 수 있습니다.</p>
        {/if}
      </div>
    </aside>
  {/if}
</div>

{#if popover}
  <div class="popover-backdrop" role="presentation" onclick={() => (popover = null)}></div>
  <div class="popover" style:left={`min(${popover.x}px, calc(100vw - 15rem))`} style:top={`min(${popover.y + 8}px, calc(100vh - 8rem))`} role="menu">
    {#if popover.title}<p class="popover-title">{popover.title}</p>{/if}
    <button role="menuitem" onclick={() => navigate(`#/c/${popover.collection.name}/${encodeURIComponent(popover.slug)}`)}><Icon name="pen" size={14} /> 이 글 편집하기</button>
    <button role="menuitem" onclick={followPopover}><Icon name="external" size={14} /> 페이지로 이동</button>
  </div>
{/if}

<style>
  .toolbar { display: flex; align-items: center; gap: .6rem; height: 3.5rem; padding: 0 1rem; border-bottom: 1px solid var(--line); background: var(--surface); flex-shrink: 0; }
  .page-pick .select { height: 2.125rem; min-width: 10rem; font-weight: 600; color: var(--ink); }
  .segmented { display: inline-flex; padding: 2px; border: 1px solid var(--line-strong); border-radius: var(--radius-sm); background: var(--sunken); }
  .segmented button { display: inline-flex; align-items: center; gap: .3rem; height: 1.85rem; padding: 0 .65rem; border: 0; border-radius: 4px; background: none; color: var(--muted); font-weight: 600; font-size: 13px; transition: background-color 140ms var(--ease), color 140ms var(--ease); }
  .segmented button[aria-checked="true"] { background: var(--surface); color: var(--ink); box-shadow: 0 1px 2px rgb(14 26 47 / 10%); }
  .devices button { padding: 0 .5rem; }
  .outline-toggle { font-size: 13px; color: var(--muted); white-space: nowrap; }
  .spinner { width: 14px; height: 14px; border: 2px solid var(--line-strong); border-top-color: var(--accent); border-radius: 50%; animation: spin 800ms linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .hint-bar { display: flex; align-items: center; gap: .6rem; padding: .55rem 1rem; background: var(--accent-soft); color: var(--accent); border-bottom: 1px solid var(--line); flex-shrink: 0; }
  .hint-bar p { flex: 1; font-size: 13px; color: var(--text); }
  .hint-bar strong { color: var(--accent); }
  .stage { position: relative; flex: 1; min-height: 0; display: flex; background: var(--sunken); }
  .frame-wrap { position: relative; flex: 1; min-width: 0; display: flex; justify-content: center; }
  iframe { width: 100%; height: 100%; border: 0; background: #fff; display: block; }
  .mobile .frame-wrap { padding: 1.25rem 0; }
  .mobile iframe { width: 390px; max-width: 100%; border-radius: 14px; box-shadow: 0 0 0 1px var(--line-strong), 0 12px 32px rgb(14 26 47 / 14%); }
  .loading { position: absolute; inset: 0; display: grid; place-items: center; background: rgb(255 255 255 / 55%); pointer-events: none; }
  .loading .spinner { width: 22px; height: 22px; }
  .panel { position: absolute; top: 0; right: 0; bottom: 0; z-index: 10; width: 24rem; display: flex; flex-direction: column; min-height: 0; background: var(--surface); border-left: 1px solid var(--line); box-shadow: -8px 0 24px rgb(14 26 47 / 10%); }
  .panel header { display: flex; align-items: center; gap: .5rem; height: 3rem; padding: 0 .75rem 0 1.1rem; border-bottom: 1px solid var(--line); flex-shrink: 0; }
  .panel h2 { flex: 1; font-size: 14.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .panel-body { flex: 1; overflow-y: auto; overflow-x: hidden; padding: 1.1rem; display: grid; grid-template-columns: minmax(0, 1fr); gap: 1rem; align-content: start; }
  .panel-body > :global(*) { min-width: 0; }
  .note { padding-top: .75rem; border-top: 1px solid var(--line); }
  .popover-backdrop { position: fixed; inset: 0; z-index: 40; }
  .popover { position: fixed; z-index: 41; min-width: 13rem; max-width: 18rem; padding: .3rem; background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); box-shadow: var(--shadow-pop); }
  .popover-title { padding: .45rem .6rem .35rem; font-size: 12.5px; color: var(--faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .popover button { display: flex; align-items: center; gap: .5rem; width: 100%; padding: .55rem .6rem; border: 0; border-radius: 4px; background: none; text-align: left; font-size: 13.5px; color: var(--ink); }
  .popover button:hover { background: var(--hover); }
  @media (max-width: 64rem) {
    .outline-toggle span:last-child { display: none; }
  }
  @media (max-width: 52rem) {
    .toolbar { padding-left: 3rem; gap: .4rem; }
    .page-pick .select { min-width: 0; max-width: 8.5rem; }
    .devices, .outline-toggle { display: none; }
    .segmented button { padding: 0 .5rem; }
    .hint-bar p { font-size: 12.5px; }
    .mobile .frame-wrap { padding: 0; }
    .mobile iframe { width: 100%; border-radius: 0; box-shadow: none; }
    .panel { position: fixed; left: 0; right: 0; bottom: 0; width: auto; max-height: 72vh; z-index: 50; border-left: 0; border-top: 1px solid var(--line); border-radius: 14px 14px 0 0; box-shadow: var(--shadow-pop); }
  }
</style>
