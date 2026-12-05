<script>
  import Sortable from 'sortablejs'
  import Icon from '../Icon.svelte'
  import FieldForm from './FieldForm.svelte'
  import Field from './Field.svelte'
  import { app, previewURL } from '../../lib/app.svelte.js'
  import { fillTemplate } from '../../lib/util.js'
  import { imagePath } from '../../lib/uploads.js'

  let { field, value, onchange, context = {}, focus = '', bare = false } = $props()

  const list = $derived(Array.isArray(value) ? value : [])
  const single = $derived(Boolean(field.field)) // list of plain values (e.g. strings)
  const focusIndex = focus === '' ? -1 : Number(focus.split('.')[0])
  // which items are expanded; the focused one starts open
  let open = $state(new Set(focusIndex >= 0 ? [focusIndex] : []))
  let container = $state()
  let dragged = false
  // long lists (members, history) get a search box; dragging pauses while it filters
  let query = $state('')
  const filtering = $derived(query.trim() !== '')
  function matches(item, index) {
    const words = query.trim().toLowerCase().split(/\s+/)
    const hay = (single ? String(item ?? '') : `${summary(item, index)} ${JSON.stringify(item ?? '')}`).toLowerCase()
    return words.every((word) => hay.includes(word))
  }

  $effect(() => {
    if (!container || single) return
    const sortable = Sortable.create(container, {
      disabled: filtering,
      animation: 160,
      handle: '.item-head', // the whole row: a click opens it, a drag moves it
      draggable: '.item',
      ghostClass: 'drag-ghost',
      chosenClass: 'drag-chosen',
      delayOnTouchOnly: true,
      delay: 180,
      onStart: () => (dragged = true),
      onEnd: (event) => {
        setTimeout(() => (dragged = false)) // the click that ends a drag does not open the row
        if (event.oldIndex === event.newIndex) return
        event.from.removeChild(event.item)
        event.from.insertBefore(event.item, event.from.children[event.oldIndex] || null)
        const next = [...list]
        const [moved] = next.splice(event.oldIndex, 1)
        next.splice(event.newIndex, 0, moved)
        open = new Set()
        onchange(next)
      },
    })
    return () => sortable.destroy()
  })

  $effect(() => {
    if (focusIndex < 0 || !container) return
    const element = container.children[focusIndex]
    element?.scrollIntoView({ block: 'center' })
  })

  function summary(item, index) {
    if (single) return String(item ?? '')
    if (field.summary) {
      // a choice shows its label ("활동 부원"), not its stored value ("member")
      const shown = { ...(item || {}) }
      for (const sub of field.fields || []) {
        if (sub.widget !== 'select' || shown[sub.name] == null) continue
        const option = (sub.options || []).find((choice) => typeof choice === 'object' && choice.value === shown[sub.name])
        if (option) shown[sub.name] = option.label
      }
      const text = fillTemplate(field.summary, shown)
      if (text) return text
    }
    const first = (field.fields || []).find((sub) => ['string', 'text'].includes(sub.widget || 'string'))
    return (first && item?.[first.name]) || `${field.label_singular || '항목'} ${index + 1}`
  }

  function thumb(item) {
    if (!field.thumbnail || !item?.[field.thumbnail]) return ''
    return previewURL(imagePath(item[field.thumbnail], context.folder))
  }

  function emptyItem() {
    if (single) return ''
    const item = {}
    for (const sub of field.fields || []) {
      if (sub.default !== undefined) item[sub.name] = sub.default
      else if (sub.widget === 'boolean') item[sub.name] = false
      else if (sub.multiple || sub.widget === 'list') item[sub.name] = []
      else if (sub.widget !== 'hidden') item[sub.name] = sub.widget === 'number' ? null : ''
    }
    return item
  }

  function add() {
    const top = Boolean(field.add_to_top)
    const next = top ? [emptyItem(), ...list] : [...list, emptyItem()]
    open = new Set([top ? 0 : next.length - 1])
    onchange(next)
  }

  const atMin = $derived(field.min != null && list.length <= field.min)
  const atMax = $derived(field.max != null && list.length >= field.max)

  function remove(index) {
    if (atMin) return
    open = new Set()
    onchange(list.filter((_, i) => i !== index))
  }

  function move(index, delta) {
    const target = index + delta
    if (target < 0 || target >= list.length) return
    const next = [...list]
    ;[next[index], next[target]] = [next[target], next[index]]
    // the expanded state follows the items, not the positions
    const swapped = new Set()
    for (const i of open) swapped.add(i === index ? target : i === target ? index : i)
    open = swapped
    onchange(next)
  }

  function toggle(index) {
    if (dragged) return
    const next = new Set(open)
    next.has(index) ? next.delete(index) : next.add(index)
    open = next
  }
</script>

<div class="list-field">
  <div class="list-head">
    {#if !bare}<span class="field-label">{field.label}</span>{/if}
    <span class="faint count">{list.length}개</span>
    <span class="spacer"></span>
    <button type="button" class="btn small" onclick={add} disabled={atMax}><Icon name="plus" size={14} /> 추가</button>
  </div>
  {#if field.hint}<p class="hint">{field.hint}</p>{/if}
  {#if list.length >= 10}
    <label class="search">
      <Icon name="search" size={14} />
      <input type="search" placeholder="{field.label}에서 찾기" bind:value={query} aria-label="{field.label}에서 찾기" />
    </label>
  {/if}

  <div class="items" bind:this={container}>
    {#each list as item, index (index)}
      {#if filtering && !matches(item, index)}
        <!-- hidden by the search box -->
      {:else if single}
        <div class="item simple">
          <input class="input" value={item ?? ''} oninput={(event) => onchange(list.map((old, i) => (i === index ? event.currentTarget.value : old)))} />
          <button type="button" class="icon-btn" aria-label="위로" title="위로" onclick={() => move(index, -1)} disabled={index === 0}><Icon name="up" size={14} /></button>
          <button type="button" class="icon-btn" aria-label="아래로" title="아래로" onclick={() => move(index, 1)} disabled={index === list.length - 1}><Icon name="down" size={14} /></button>
          <button type="button" class="icon-btn" aria-label="지우기" title="지우기" onclick={() => remove(index)} disabled={atMin}><Icon name="trash" size={14} /></button>
        </div>
      {:else}
        <div class="item" class:open={open.has(index)} class:focused={index === focusIndex}>
          <div class="item-head">
            <span class="grip" title="끌어서 순서 바꾸기" aria-hidden="true"><Icon name="grip" size={14} /></span>
            <button type="button" class="item-toggle" aria-expanded={open.has(index)} onclick={() => toggle(index)}>
              {#if thumb(item)}<img class="item-thumb" src={(void app.repo.rev, thumb(item))} alt="" />{/if}
              <span class="item-title">{summary(item, index)}</span>
              <Icon name={open.has(index) ? 'down' : 'right'} size={14} />
            </button>
          </div>
          {#if open.has(index)}
            <div class="item-body">
              <FieldForm fields={field.fields} value={item || {}} onchange={(next) => onchange(list.map((old, i) => (i === index ? next : old)))} {context}
                focus={index === focusIndex ? focus.split('.').slice(1).join('.') : ''} />
              <div class="item-foot">
                <button type="button" class="btn ghost small" onclick={() => move(index, -1)} disabled={index === 0}>위로</button>
                <button type="button" class="btn ghost small" onclick={() => move(index, 1)} disabled={index === list.length - 1}>아래로</button>
                <span class="spacer"></span>
                <button type="button" class="btn danger small" onclick={() => remove(index)} disabled={atMin} title={atMin ? `최소 ${field.min}개는 있어야 합니다` : ''}><Icon name="trash" size={14} /> 이 항목 지우기</button>
              </div>
            </div>
          {/if}
        </div>
      {/if}
    {/each}
  </div>
  {#if filtering && !list.some((item, index) => matches(item, index))}<p class="empty muted">찾는 항목이 없습니다.</p>{/if}
  {#if !list.length}<p class="empty muted">아직 항목이 없습니다. "추가"를 눌러 시작하세요.</p>{/if}
</div>

<style>
  .list-field { display: grid; gap: .5rem; }
  .list-head { display: flex; align-items: center; gap: .5rem; }
  .count { font-size: 12.5px; }
  .items { display: grid; grid-template-columns: minmax(0, 1fr); border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); overflow: hidden; }
  .items:empty { display: none; }
  .item { min-width: 0; }
  .item + .item { border-top: 1px solid var(--line); }
  .item.focused:not(.open) { background: var(--accent-soft); }
  .item-head { display: flex; align-items: center; min-width: 0; cursor: grab; }
  .item-head:hover { background: var(--hover); }
  .item-head:hover .grip { color: var(--muted); }
  .grip { display: grid; place-items: center; width: 2rem; align-self: stretch; color: var(--faint); }
  .item:global(.drag-chosen) { box-shadow: inset 0 0 0 2px var(--focus); }
  .item-toggle { flex: 1; min-width: 0; display: flex; align-items: center; gap: .6rem; padding: .6rem .75rem .6rem 0; border: 0; background: none; text-align: left; color: var(--ink); }
  .item-toggle:hover .item-title { color: var(--accent); }
  .item-title { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 13.5px; }
  .item-thumb { width: 2.75rem; height: 1.85rem; object-fit: cover; border-radius: 4px; flex-shrink: 0; background: var(--sunken); }
  .item-body { padding: .5rem 1rem 1rem 1.75rem; display: grid; gap: 1rem; background: #fbfbfc; border-top: 1px solid var(--line); }
  .item-foot { display: flex; gap: .3rem; align-items: center; }
  .simple { display: flex; align-items: center; gap: .25rem; padding: .4rem; }
  .simple .input { border-color: transparent; }
  .simple .input:hover { border-color: var(--line); }
  .empty { font-size: 13px; padding: .5rem 0; }
  .search { display: flex; align-items: center; gap: .45rem; height: 2.1rem; padding: 0 .65rem; border: 1px solid var(--line-strong); border-radius: var(--radius-sm); background: var(--surface); color: var(--faint); }
  .search:focus-within { border-color: var(--focus); }
  .search input { flex: 1; min-width: 0; border: 0; outline: none; background: none; color: var(--ink); font-size: 13px; }
</style>
