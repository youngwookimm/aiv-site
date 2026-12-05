<script>
  // All posts of one collection as cards with their photo, newest first.
  import Icon from './Icon.svelte'
  import PublishButton from './PublishButton.svelte'
  import { app, navigate, previewURL } from '../lib/app.svelte.js'
  import { loadEntries, thumbnailOf } from '../lib/entries.js'
  import { imagePath } from '../lib/uploads.js'
  import { formatDate } from '../lib/util.js'

  let { collectionName } = $props()
  const collection = app.schema.collections.find((item) => item.name === collectionName)

  let entries = $state(null)
  let query = $state('')

  $effect(() => {
    void app.repo.rev
    loadEntries(collection).then((list) => (entries = list))
  })

  const shown = $derived.by(() => {
    if (!entries) return []
    const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean)
    if (!words.length) return entries
    return entries.filter((entry) => {
      const meta = entry.meta
      const hay = [meta.title, meta.summary, meta.place, meta.location, meta.date, meta.part, meta.author, meta.competition, meta.vehicle, meta.result, entry.slug]
        .filter(Boolean).join(' ').toLowerCase()
      return words.every((word) => hay.includes(word))
    })
  })

  function changed(entry) {
    void app.repo.rev
    return [...app.repo.drafts.keys()].some((key) => key.startsWith(entry.folder + '/'))
  }

  function thumb(entry) {
    const name = thumbnailOf(collection, entry.meta)
    return name ? (void app.repo.rev, previewURL(imagePath(name, entry.folder))) : ''
  }

  function meta(entry) {
    const parts = []
    if (entry.meta.date) parts.push(formatDate(entry.meta.date))
    if (entry.meta.period) parts.push(entry.meta.period)
    if (entry.meta.place) parts.push(entry.meta.place)
    if (entry.meta.part) parts.push(entry.meta.part)
    if (collection.name === 'projects' && entry.meta.featured) parts.push('홈 화면에 나옴')
    return parts.join(' · ')
  }
</script>

<header class="toolbar">
  <h1>{collection.label}</h1>
  <span class="spacer"></span>
  <PublishButton />
</header>

<div class="scroll">
  <div class="page">
    {#if collection.description}<p class="lead muted">{collection.description.replace(/ 저장하면.*$/, '')}</p>{/if}
    <div class="bar">
      <label class="search">
        <Icon name="search" size={15} />
        <input type="search" placeholder="제목, 장소, 날짜로 찾기" bind:value={query} />
      </label>
      <button class="btn primary" onclick={() => navigate(`#/c/${collection.name}/new`)}><Icon name="plus" /> 새 {collection.label_singular || collection.label}</button>
    </div>

    {#if !entries}
      <p class="muted">불러오는 중…</p>
    {:else if !shown.length}
      <div class="empty">
        <p>{query ? '찾는 글이 없습니다.' : '아직 글이 없습니다.'}</p>
      </div>
    {:else}
      <ul class="grid">
        {#each shown as entry (entry.slug)}
          {@const src = thumb(entry)}
          <li>
            <a class="card" href={`#/c/${collection.name}/${encodeURIComponent(entry.slug)}`}>
              <span class="thumb">
                {#if src}<img {src} alt="" loading="lazy" />{:else}<Icon name="image" size={22} />{/if}
              </span>
              <span class="text">
                <strong>{entry.meta.title || '제목 없음'}</strong>
                <span class="faint">{meta(entry)}</span>
              </span>
              {#if changed(entry)}<span class="pending" title="고친 내용이 아직 {app.backend.publishLabel}되지 않았습니다">{app.backend.publishLabel} 전</span>{/if}
            </a>
          </li>
        {/each}
      </ul>
    {/if}
  </div>
</div>

<style>
  .toolbar { display: flex; align-items: center; gap: .5rem; height: 3.5rem; padding: 0 1rem 0 1.5rem; border-bottom: 1px solid var(--line); background: var(--surface); flex-shrink: 0; }
  .toolbar h1 { font-size: 16px; }
  .scroll { flex: 1; overflow-y: auto; }
  .page { width: min(68rem, 100%); margin: 0 auto; padding: 1.75rem 1.5rem 5rem; display: grid; gap: 1.25rem; }
  .lead { font-size: 13.5px; max-width: 46rem; }
  .bar { display: flex; gap: .6rem; align-items: center; }
  .search { flex: 1; display: flex; align-items: center; gap: .5rem; height: 2.25rem; padding: 0 .75rem; border: 1px solid var(--line-strong); border-radius: var(--radius-sm); background: var(--surface); color: var(--faint); max-width: 26rem; }
  .search:focus-within { border-color: var(--focus); box-shadow: 0 0 0 3px rgb(91 143 214 / 18%); }
  .search input { flex: 1; min-width: 0; border: 0; outline: none; background: none; color: var(--ink); }
  .bar .btn { margin-left: auto; }
  .grid { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr)); gap: 1rem; }
  .card { position: relative; display: grid; grid-template-rows: auto 1fr; grid-template-columns: minmax(0, 1fr); height: 100%; border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); text-decoration: none; color: inherit; overflow: hidden; transition: border-color 140ms var(--ease), box-shadow 140ms var(--ease); }
  .card:hover { border-color: var(--line-strong); box-shadow: 0 4px 14px rgb(14 26 47 / 8%); }
  .thumb { display: grid; place-items: center; aspect-ratio: 16 / 10; min-height: 0; overflow: hidden; background: var(--sunken); color: var(--faint); }
  .thumb img { display: block; width: 100%; height: 100%; object-fit: cover; }
  .text { display: grid; gap: .25rem; padding: .75rem .85rem .9rem; align-content: start; }
  .text strong { color: var(--ink); font-size: 14.5px; line-height: 1.4; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .text span { font-size: 12.5px; }
  .pending { position: absolute; top: .5rem; left: .5rem; padding: .1rem .45rem; border-radius: 4px; background: var(--warn-soft); color: var(--warn); font-size: 11.5px; font-weight: 600; }
  .empty { padding: 3rem 1rem; text-align: center; color: var(--muted); border: 1px dashed var(--line-strong); border-radius: var(--radius); }
  @media (max-width: 52rem) {
    .toolbar { padding-left: 3rem; }
    .page { padding: 1.25rem 1rem 4rem; }
    .bar { flex-wrap: wrap; }
    .search { max-width: none; flex-basis: 100%; }
    .bar .btn { margin-left: 0; width: 100%; }
    .grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .6rem; }
    .text { padding: .55rem .6rem .7rem; }
    .text strong { font-size: 13.5px; }
  }
</style>
