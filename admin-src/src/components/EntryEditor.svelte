<script>
  // A post as a document: cover, title, a few properties, the body, the photo album.
  import Icon from './Icon.svelte'
  import PublishButton from './PublishButton.svelte'
  import MarkdownEditor from './MarkdownEditor.svelte'
  import Field from './fields/Field.svelte'
  import GalleryField from './fields/GalleryField.svelte'
  import ImageField from './fields/ImageField.svelte'
  import { onDestroy } from 'svelte'
  import { app, navigate, pendingSaves, previewURL, toast } from '../lib/app.svelte.js'
  import { entryPage, entryPath } from '../lib/schema.js'
  import { debounce, serializeEntry, shortId, today } from '../lib/util.js'
  import { imagePath } from '../lib/uploads.js'

  let { collectionName, slug: initialSlug } = $props()

  const collection = app.schema.collections.find((item) => item.name === collectionName)
  const isNew = initialSlug === 'new'
  let slug = $state(isNew ? makeSlug() : initialSlug)
  let slugError = $state('')
  const folder = $derived(`${collection.folder}/${slug}`)
  const path = $derived(entryPath(collection, slug))

  let meta = $state(null)
  let body = $state('')
  let loaded = $state(false)
  let missing = $state(false)
  let confirmDelete = $state(false)
  let showMore = $state(false)
  let editorKey = $state(0)
  let written = '' // the post as this editor last saved it (same form as the file, LF)
  const snapshotText = () => serializeEntry($state.snapshot(meta), body)

  const fields = collection.fields
  const byName = Object.fromEntries(fields.map((field) => [field.name, field]))
  const galleryField = fields.find((field) => field.widget === 'image' && field.multiple)
  const coverField = byName.cover
  const mediaNames = new Set(['video', 'video_poster', 'youtube'])
  const mediaFields = fields.filter((field) => mediaNames.has(field.name))
  const skip = new Set(['title', 'body', 'cover', galleryField?.name, ...mediaNames])
  const properties = fields.filter((field) => !skip.has(field.name) && field.widget !== 'hidden')
  // the first few properties are always visible; rarely used ones fold away
  const rare = new Set(['instagram', 'order', 'note', 'links', 'author'])
  const mainProps = properties.filter((field) => !rare.has(field.name))
  const moreProps = properties.filter((field) => rare.has(field.name))

  function makeSlug() {
    const [year, month, day] = today().split('-')
    const template = collection.slug?.template || '{{year}}{{month}}{{day}}-{{uuid_shorter}}'
    return template.replace('{{year}}', year).replace('{{month}}', month).replace('{{day}}', day).replace('{{uuid_shorter}}', shortId(6))
  }

  function defaults() {
    const value = { title: '' }
    for (const field of fields) {
      if (field.name === 'title' || field.name === 'body') continue
      if (field.default !== undefined) value[field.name] = field.default
      else if (field.widget === 'datetime') value[field.name] = field.required === false ? '' : today()
      else if (field.multiple || field.widget === 'list') value[field.name] = []
      else if (field.widget === 'boolean') value[field.name] = false
      else if (field.widget !== 'hidden') value[field.name] = ''
    }
    return value
  }

  async function load() {
    if (isNew) {
      meta = defaults()
      body = ''
      loaded = true
      return
    }
    const entry = await app.repo.entry(path)
    if (!entry) {
      missing = true
      return
    }
    meta = entry.meta
    body = entry.body
    written = serializeEntry(entry.meta, entry.body)
    loaded = true
  }
  load()

  // the draft was discarded or published from the publish dialog: show the file again
  $effect(() => {
    void app.repo.rev
    if (!loaded || (isNew && !app.repo.exists(path))) return
    app.repo.entry(path).then((entry) => {
      if (!entry) return
      // only a change made elsewhere (discarded or published) reloads; this editor's own saves,
      // and text typed since then, are left alone so the caret stays where it is
      const now = serializeEntry(entry.meta, entry.body)
      if (now === written || now === snapshotText()) return
      written = now
      meta = entry.meta
      if (entry.body !== body.replace(/\s+$/, '')) {
        body = entry.body
        editorKey++
      }
    })
  })

  const save = debounce(() => {
    written = snapshotText()
    app.repo.setEntry(path, $state.snapshot(meta), body)
    // the address bar points at the real post from now on, so reloading keeps the draft
    if (isNew && location.hash.endsWith('/new')) history.replaceState(null, '', `#/c/${collection.name}/${encodeURIComponent(slug)}`)
  }, 250)
  pendingSaves.add(save)
  onDestroy(() => {
    save.flush() // leaving the page right after typing keeps the last keystrokes
    pendingSaves.delete(save)
  })

  function set(name, value) {
    meta = { ...meta, [name]: value }
    save()
  }

  function setBody(markdown) {
    body = markdown
    save()
  }

  function checkSlug(value) {
    slugError = ''
    const pattern = collection.slug?.pattern
    if (value === slug) return
    if (pattern && !new RegExp(pattern[0]).test(value)) slugError = pattern[1]
    else if (app.repo.exists(entryPath(collection, value))) slugError = '이미 있는 주소입니다.'
    if (slugError) return
    // what was already saved under the old address (text and uploaded photos) moves along
    save.flush()
    app.repo.moveFolder(folder, `${collection.folder}/${value}`)
    slug = value
    if (location.hash.includes('/c/')) history.replaceState(null, '', `#/c/${collection.name}/${encodeURIComponent(value)}`)
  }
  const [slugBefore = '', slugAfter = ''] = (collection.preview_path || '{{slug}}').split('{{slug}}')

  function isUnused(name) {
    const inMeta = JSON.stringify(meta).includes(`"${name}"`)
    return !inMeta && !body.includes(`(${name}`)
  }

  function remove() {
    save.cancel() // a pending save must not bring the post back
    const published = app.repo.files.has(path)
    for (const file of app.repo.list(folder + '/')) app.repo.remove(file)
    confirmDelete = false
    const undo = () => [...app.repo.drafts.keys()].filter((key) => key.startsWith(folder + '/')).forEach((key) => app.repo.discard(key))
    if (published) toast(`글을 지웠습니다. ${app.backend.publishLabel}하면 사이트에서도 사라집니다.`, { action: { label: '되돌리기', run: undo } })
    else toast('쓰던 글을 지웠습니다.')
    navigate(`#/c/${collection.name}`)
  }

  const status = $derived.by(() => {
    void app.repo.rev
    const changed = [...app.repo.drafts.keys()].some((key) => key.startsWith(folder + '/'))
    if (!app.repo.files.has(path)) return changed ? '새 글 · 아직 게시 전' : '새 글'
    return changed ? `고친 내용이 있습니다 · ${app.backend.publishLabel} 전` : '게시된 내용과 같습니다'
  })
  const published = $derived((void app.repo.rev, app.repo.files.has(path)))
  const context = $derived({ folder, isUnused })

  function propIcon(field) {
    const name = field.name
    if (/location|place|venue/.test(name)) return 'pin'
    if (/instagram|url|link|youtube/.test(name)) return 'link'
    const byWidget = { datetime: 'calendar', relation: 'link', image: 'image', file: 'video', boolean: 'check', select: 'sliders', list: 'menu', number: 'hash' }
    return byWidget[field.widget] || 'text'
  }

  function onKey(event) {
    if (event.key !== 'Escape') return
    if (confirmDelete) confirmDelete = false
  }
  // grow the title box with its text (field-sizing is not in every browser yet)
  function autosize(element) {
    const fit = () => {
      element.style.height = 'auto'
      element.style.height = element.scrollHeight + 'px'
    }
    fit()
    element.addEventListener('input', fit)
    const observer = new ResizeObserver(fit)
    observer.observe(element.parentElement)
    return { destroy: () => observer.disconnect() }
  }

  function focusBody(event) {
    if (event.key === 'Enter' && !event.isComposing) {
      event.preventDefault()
      document.querySelector('.md-editor .ProseMirror')?.focus()
    }
  }
</script>

<svelte:window onkeydown={onKey} />

<header class="toolbar">
  <a class="btn ghost back" href={`#/c/${collection.name}`}><Icon name="back" /> {collection.label}</a>
  {#if !missing}<span class="status faint">{status}</span>{/if}
  <span class="spacer"></span>
  {#if published && collection.preview_path}
    <button class="btn ghost view-btn" title="페이지에서 보기" onclick={() => navigate(`#/?page=${entryPage(collection, slug)}`)}><Icon name="eye" /> <span>페이지에서 보기</span></button>
  {/if}
  {#if !missing}<button class="btn ghost delete-btn" title="이 글 지우기" onclick={() => (confirmDelete = true)}><Icon name="trash" size={15} /> <span>지우기</span></button>{/if}
  <PublishButton />
</header>

<div class="scroll">
  {#if missing}
    <div class="sheet"><p class="muted">이 글을 찾을 수 없습니다. 이미 지워졌을 수 있습니다.</p></div>
  {:else if !loaded}
    <div class="sheet"><p class="muted">불러오는 중…</p></div>
  {:else}
    <article class="sheet">
      {#if coverField}
        <section class="cover">
          {#if meta.cover}
            <div class="cover-image">
              <img src={(void app.repo.rev, previewURL(imagePath(meta.cover, folder)))} alt="" />
              <div class="cover-actions">
                <ImageField field={coverField} value={meta.cover} onchange={(value) => set('cover', value)} {context} />
              </div>
            </div>
          {:else}
            <details class="add-cover">
              <summary><Icon name="image" size={14} /> 대표 사진 {galleryField ? '고르기 (비워 두면 첫 번째 사진)' : '추가'}</summary>
              <ImageField field={coverField} value="" onchange={(value) => set('cover', value)} {context} wide />
            </details>
          {/if}
        </section>
      {/if}

      {#if isNew && collection.slug?.editable}
        <label class="slug">
          <span class="faint">주소</span>
          <span class="slug-input">
            {#if slugBefore}<code>{slugBefore}</code>{/if}
            <input class="input" value={slug} onchange={(event) => checkSlug(event.currentTarget.value.trim())} spellcheck="false" aria-label="페이지 주소" />
            {#if slugAfter}<code>{slugAfter}</code>{/if}
          </span>
          {#if slugError}<span class="error-text">{slugError}</span>{:else if collection.slug.hint}<span class="hint">{collection.slug.hint}</span>{/if}
        </label>
      {/if}

      <textarea class="title" rows="1" placeholder="제목" value={meta.title} onkeydown={focusBody} use:autosize aria-label="제목"
        oninput={(event) => set('title', event.currentTarget.value.replace(/\n/g, ' '))}></textarea>

      <dl class="props">
        {#each mainProps as field (field.name)}
          <div class="prop">
            <dt title={field.hint || ''}><Icon name={propIcon(field)} size={14} /> {field.label}</dt>
            <dd><Field {field} value={meta[field.name]} onchange={(value) => set(field.name, value)} {context} bare /></dd>
          </div>
        {/each}
        {#if showMore}
          {#each moreProps as field (field.name)}
            <div class="prop">
              <dt title={field.hint || ''}><Icon name={propIcon(field)} size={14} /> {field.label}</dt>
              <dd><Field {field} value={meta[field.name]} onchange={(value) => set(field.name, value)} {context} bare /></dd>
            </div>
          {/each}
        {/if}
      </dl>
      {#if moreProps.length}
        <button class="more" onclick={() => (showMore = !showMore)}>
          <Icon name={showMore ? 'down' : 'right'} size={14} /> {showMore ? '접기' : `속성 더 보기 (${moreProps.map((field) => field.label).join(', ')})`}
        </button>
      {/if}

      {#if mediaFields.length}
        <details class="media" open={Boolean(meta.video || meta.youtube)}>
          <summary><Icon name="video" size={14} /> 영상</summary>
          <div class="media-body">
            {#each mediaFields as field (field.name)}
              <Field {field} value={meta[field.name]} onchange={(value) => set(field.name, value)} {context} />
            {/each}
          </div>
        </details>
      {/if}

      {#if byName.body}
        <div class="body">
          {#key editorKey}
            <MarkdownEditor value={body} onchange={setBody} {folder} allowCode={collection.name === 'blog'} />
          {/key}
        </div>
      {/if}

      {#if galleryField}
        <section class="album">
          <h2>{galleryField.label}</h2>
          {#if galleryField.hint}<p class="hint">{galleryField.hint}</p>{/if}
          <GalleryField field={galleryField} value={meta[galleryField.name]} onchange={(value) => set(galleryField.name, value)} {context}
            cover={coverField ? meta.cover || (meta[galleryField.name] || [])[0] : ''} oncover={coverField ? (name) => set('cover', name) : null} />
        </section>
      {/if}
    </article>
  {/if}
</div>

{#if confirmDelete}
  <div class="dialog-backdrop" role="presentation" onclick={(event) => { if (event.target === event.currentTarget) confirmDelete = false }}>
    <div class="dialog" role="alertdialog" aria-modal="true" aria-labelledby="delete-title">
      <div class="dialog-head"><h2 id="delete-title">이 글을 지울까요?</h2></div>
      <div class="dialog-body"><p class="muted">"{meta?.title || '제목 없음'}"과 사진이 함께 지워집니다. {app.backend.publishLabel}하기 전에는 되돌릴 수 있습니다.</p></div>
      <div class="dialog-foot">
        <button class="btn ghost" onclick={() => (confirmDelete = false)}>취소</button>
        <button class="btn primary danger-fill" onclick={remove}>지우기</button>
      </div>
    </div>
  </div>
{/if}

<style>
  .toolbar { display: flex; align-items: center; gap: .5rem; height: 3.5rem; padding: 0 1rem; border-bottom: 1px solid var(--line); background: var(--surface); flex-shrink: 0; }
  .back { padding-left: .4rem; }
  .status { font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .delete-btn:hover { color: var(--danger); }
  .danger-fill { background: var(--danger) !important; border-color: var(--danger) !important; }
  .scroll { flex: 1; overflow-y: auto; background: var(--surface); }
  .sheet { width: min(46rem, 100%); margin: 0 auto; padding: 2rem 1.5rem 8rem; }
  .cover { margin-bottom: 1.25rem; }
  .cover-image { position: relative; border-radius: var(--radius); overflow: hidden; background: var(--sunken); }
  .cover-image > img { display: block; width: 100%; aspect-ratio: 21 / 9; object-fit: cover; }
  .cover-actions { position: absolute; right: .75rem; bottom: .75rem; opacity: 0; transition: opacity 160ms var(--ease); }
  .cover-image:hover .cover-actions, .cover-image:focus-within .cover-actions { opacity: 1; }
  .cover-actions :global(.preview), .cover-actions :global(.hint) { display: none; }
  @media (hover: none) { .cover-actions { opacity: 1; } }
  .add-cover summary, .media summary { display: inline-flex; align-items: center; gap: .4rem; color: var(--muted); font-size: 13px; cursor: pointer; list-style: none; padding: .3rem .5rem; margin-left: -.5rem; border-radius: var(--radius-sm); }
  .add-cover summary::-webkit-details-marker, .media summary::-webkit-details-marker { display: none; }
  .add-cover summary:hover, .media summary:hover { background: var(--hover); color: var(--ink); }
  .add-cover[open] summary { margin-bottom: .6rem; }
  .slug { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: center; gap: .4rem .6rem; margin-bottom: 1rem; font-size: 13px; }
  .slug-input { display: flex; align-items: center; gap: .3rem; min-width: 0; }
  .slug-input .input { flex: 1; min-width: 0; }
  .slug code { color: var(--muted); }
  .slug .error-text, .slug .hint { grid-column: 1 / -1; }
  .title {
    width: 100%; border: 0; padding: 0; resize: none; overflow: hidden; field-sizing: content; background: none;
    font-size: 34px; font-weight: 750; letter-spacing: -.035em; line-height: 1.25; color: var(--ink); margin-bottom: 1.25rem;
  }
  .title:focus { outline: none; }
  .title::placeholder { color: var(--line-strong); }
  .props { display: grid; gap: .1rem; margin: 0 -.5rem; }
  .prop { display: grid; grid-template-columns: 8rem minmax(0, 1fr); gap: 0 .75rem; align-items: start; padding: 0 .5rem; border-radius: var(--radius-sm); transition: background-color 120ms var(--ease); }
  .prop:hover, .prop:focus-within { background: var(--bg); }
  .props dt { display: flex; align-items: center; gap: .45rem; padding-top: .55rem; color: var(--muted); font-size: 13px; cursor: default; }
  .props dt :global(.icon) { color: var(--faint); flex-shrink: 0; }
  .props dd { margin: 0; min-width: 0; }
  .props :global(.input), .props :global(.textarea) { border-color: transparent; background: transparent; }
  .props :global(.input:hover), .props :global(.textarea:hover) { background: transparent; }
  .props :global(.input:focus), .props :global(.textarea:focus) { background: var(--surface); border-color: var(--focus); }
  /* inside a list (related articles…) the boxes are a small form again, with visible borders */
  .props :global(.list-field .input), .props :global(.list-field .textarea),
  .props :global(.list-field .input:hover), .props :global(.list-field .textarea:hover) { border-color: var(--line-strong); background: var(--surface); }
  .props :global(.list-field .input:focus), .props :global(.list-field .textarea:focus) { border-color: var(--focus); }
  .props :global(.switch) { min-height: 2.25rem; }
  .props :global(.chips) { padding-top: .2rem; }
  .more { display: inline-flex; align-items: center; gap: .35rem; margin: .5rem 0 0 -.5rem; padding: .3rem .5rem; border: 0; border-radius: var(--radius-sm); background: none; color: var(--faint); font-size: 12.5px; }
  .more:hover { background: var(--hover); color: var(--ink); }
  .media { margin-top: 1rem; }
  .media-body { display: grid; gap: 1rem; padding: .75rem 0 0; }
  .body { margin-top: 1.75rem; padding-top: 1.25rem; border-top: 1px solid var(--line); }
  .album { margin-top: 2rem; padding-top: 1.5rem; border-top: 1px solid var(--line); display: grid; gap: .6rem; }
  .album h2 { font-size: 17px; }
  @media (max-width: 52rem) {
    .toolbar { padding-left: 3rem; }
    .delete-btn span { display: none; }
    .status { display: none; }
    .sheet { padding: 1.25rem 1rem 6rem; }
    .title { font-size: 26px; }
    .prop { grid-template-columns: 1fr; }
    .props dt { padding-top: .6rem; }
  }
  @media (max-width: 30rem) {
    /* a phone: the view button keeps only its icon so 저장 and its count fit */
    .view-btn span { display: none; }
  }
</style>
