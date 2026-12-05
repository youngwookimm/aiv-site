<script>
  // Pick one or more entries of another collection (stored as their folder names).
  import Icon from '../Icon.svelte'
  import { app } from '../../lib/app.svelte.js'
  import { loadEntries } from '../../lib/entries.js'
  import { formatDate } from '../../lib/util.js'

  let { field, value, onchange } = $props()

  const collection = app.schema.collections.find((item) => item.name === field.collection)
  let entries = $state([])
  let query = $state('')
  let open = $state(false)

  // read once (and again when the picker opens), not on every edit elsewhere in the form
  function refresh() {
    if (collection) loadEntries(collection).then((found) => (entries = found))
  }
  refresh()

  const selected = $derived(field.multiple ? (Array.isArray(value) ? value : []) : value ? [value] : [])
  const byslug = $derived(new Map(entries.map((entry) => [entry.slug, entry])))
  const matches = $derived(
    entries
      .filter((entry) => !selected.includes(entry.slug))
      .filter((entry) => !query.trim() || query.trim().toLowerCase().split(/\s+/).every((word) => `${entry.meta.title} ${entry.meta.date || ''} ${entry.slug}`.toLowerCase().includes(word)))
      .slice(0, 30),
  )

  function label(slug) {
    const entry = byslug.get(slug)
    if (!entry) return slug
    return entry.meta.date ? `${formatDate(entry.meta.date)} · ${entry.meta.title}` : entry.meta.title
  }

  function pick(slug) {
    onchange(field.multiple ? [...selected, slug] : slug)
    query = ''
    open = field.multiple
  }

  function unpick(slug) {
    onchange(field.multiple ? selected.filter((item) => item !== slug) : '')
  }
</script>

<div class="relation">
  {#if selected.length}
    <ul class="picked">
      {#each selected as slug (slug)}
        <li>
          <span>{label(slug)}</span>
          <button type="button" class="icon-btn" aria-label="빼기" onclick={() => unpick(slug)}><Icon name="x" size={14} /></button>
        </li>
      {/each}
    </ul>
  {/if}
  {#if field.multiple || !selected.length}
    <div class="search">
      <Icon name="search" size={14} />
      <input class="input" placeholder={`${collection?.label || ''}에서 찾기`} bind:value={query}
        onfocus={() => { open = true; refresh() }} onblur={() => setTimeout(() => (open = false), 150)} />
    </div>
    {#if open && (matches.length || query.trim())}
      <!-- mousedown on the list (its scrollbar too) keeps the picker open -->
      <ul class="options" role="listbox" tabindex="-1" onmousedown={(event) => event.preventDefault()}>
        {#if !matches.length}<li class="none">찾는 글이 없습니다.</li>{/if}
        {#each matches as entry (entry.slug)}
          <li><button type="button" role="option" aria-selected="false" onmousedown={(event) => event.preventDefault()} onclick={() => pick(entry.slug)}>{label(entry.slug)}</button></li>
        {/each}
      </ul>
    {/if}
  {/if}
</div>

<style>
  .relation { display: grid; gap: .4rem; }
  .picked { list-style: none; margin: 0; padding: 0; display: grid; gap: .3rem; }
  .picked li { display: flex; align-items: center; gap: .4rem; padding: .25rem .25rem .25rem .7rem; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface); font-size: 13px; }
  .picked span { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .search { position: relative; }
  .search :global(.icon) { position: absolute; left: .65rem; top: 50%; transform: translateY(-50%); color: var(--faint); }
  .search .input { padding-left: 2rem; }
  .options { list-style: none; margin: 0; padding: .25rem; max-height: 15rem; overflow: auto; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface); box-shadow: var(--shadow-pop); }
  .options button { width: 100%; text-align: left; padding: .45rem .6rem; border: 0; border-radius: 4px; background: none; font-size: 13px; }
  .options button:hover { background: var(--hover); }
  .none { padding: .45rem .6rem; color: var(--muted); font-size: 13px; }
</style>
