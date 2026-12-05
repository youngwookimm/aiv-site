<script>
  import Sortable from 'sortablejs'
  import Icon from '../Icon.svelte'
  import { app, previewURL, toast } from '../../lib/app.svelte.js'
  import { imagePath, releaseUpload, uploadEntryImage, uploadSettingImage } from '../../lib/uploads.js'

  let { field = {}, value, onchange, context = {}, cover = '', oncover = null } = $props()

  const list = $derived(Array.isArray(value) ? value : [])
  let busy = $state(0)
  let dragging = $state(false)
  let grid = $state()
  let input

  $effect(() => {
    if (!grid) return
    const sortable = Sortable.create(grid, {
      animation: 160,
      draggable: '.thumb',
      filter: '.thumb-actions, .thumb-order',
      preventOnFilter: false,
      ghostClass: 'drag-ghost',
      chosenClass: 'drag-chosen',
      delayOnTouchOnly: true, // a finger can still scroll the page; hold briefly to pick a photo up
      delay: 180,
      onEnd: (event) => {
        if (event.oldIndex === event.newIndex) return
        // put the element back; Svelte redraws the list from the new order
        event.from.removeChild(event.item)
        event.from.insertBefore(event.item, event.from.children[event.oldIndex] || null)
        const next = [...list]
        const [moved] = next.splice(event.oldIndex, 1)
        next.splice(event.newIndex, 0, moved)
        onchange(next)
      },
    })
    return () => sortable.destroy()
  })

  function shift(index, step) {
    const target = index + step
    if (target < 0 || target >= list.length) return
    const next = [...list]
    ;[next[index], next[target]] = [next[target], next[index]]
    onchange(next)
  }

  async function upload(files) {
    const added = []
    busy = files.length
    for (const file of files) {
      try {
        added.push(context.folder
          ? await uploadEntryImage(app.repo, context.folder, file, context.imageOptions)
          : await uploadSettingImage(app.repo, context.mediaFolder || 'content/images', file, context.imageOptions))
      } catch (error) {
        toast(error.message, { error: true })
      }
      busy--
    }
    if (added.length) onchange([...list, ...added])
  }

  function remove(index) {
    const name = list[index]
    onchange(list.filter((_, i) => i !== index))
    // a photo only this gallery used is removed from the folder too
    const path = imagePath(name, context.folder)
    if (context.folder && path.startsWith(context.folder + '/') && context.isUnused?.(name)) app.repo.remove(path)
    else if (!context.folder) releaseUpload(app.repo, name, context) // a settings page: drop a photo uploaded just now
  }
</script>

<div
  class="gallery-field"
  class:dragging
  role="group"
  aria-label={field.label}
  ondragover={(event) => { if (event.dataTransfer.types.includes('Files')) { event.preventDefault(); dragging = true } }}
  ondragleave={() => (dragging = false)}
  ondrop={(event) => { if (event.dataTransfer.files.length) { event.preventDefault(); dragging = false; upload([...event.dataTransfer.files]) } }}
>
  <div class="grid" bind:this={grid}>
    {#each list as name, index (name + index)}
      <figure class="thumb" class:is-cover={cover && cover === name}>
        <img src={(void app.repo.rev, previewURL(imagePath(name, context.folder)))} alt="" loading="lazy" />
        {#if cover && cover === name}<span class="cover-tag">대표</span>{/if}
        <div class="thumb-actions">
          {#if oncover && cover !== name}
            <button type="button" class="mini" title="대표 사진으로" aria-label="대표 사진으로" onclick={() => oncover(name)}><Icon name="star" size={13} /></button>
          {/if}
          <button type="button" class="mini" title="빼기" aria-label="사진 빼기" onclick={() => remove(index)}><Icon name="x" size={13} /></button>
        </div>
        <div class="thumb-order">
          <button type="button" class="mini" title="앞으로" aria-label="앞으로" onclick={() => shift(index, -1)} disabled={index === 0}><Icon name="left" size={13} /></button>
          <button type="button" class="mini" title="뒤로" aria-label="뒤로" onclick={() => shift(index, 1)} disabled={index === list.length - 1}><Icon name="right" size={13} /></button>
        </div>
      </figure>
    {/each}
    <button type="button" class="add" onclick={() => input.click()} disabled={busy > 0}>
      <Icon name="plus" size={18} />
      <span>{busy ? `줄이는 중 (${busy})` : '사진 추가'}</span>
    </button>
  </div>
  <p class="hint">{list.length ? '사진을 끌거나 ‹ › 버튼으로 순서를 바꿉니다. 새 사진은 여러 장을 한 번에 끌어다 놓을 수 있습니다.' : '사진을 여러 장 한 번에 끌어다 놓거나 "사진 추가"를 누르세요.'}</p>
  <input bind:this={input} type="file" accept="image/*,.heic,.heif" multiple hidden onchange={(event) => { upload([...event.currentTarget.files]); event.currentTarget.value = '' }} />
</div>

<style>
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(7.5rem, 1fr)); gap: .5rem; }
  .thumb, .add { position: relative; aspect-ratio: 1; margin: 0; border-radius: var(--radius-sm); overflow: hidden; }
  .thumb { background: var(--sunken); border: 1px solid var(--line); cursor: grab; }
  .thumb img { width: 100%; height: 100%; object-fit: cover; display: block; pointer-events: none; }
  .thumb.is-cover { outline: 2px solid var(--accent); outline-offset: 1px; }
  .cover-tag { position: absolute; left: .35rem; bottom: .35rem; padding: .05rem .35rem; border-radius: 4px; background: var(--accent); color: #fff; font-size: 11px; font-weight: 600; }
  .thumb-actions { position: absolute; top: .3rem; right: .3rem; display: flex; gap: .25rem; opacity: 0; transition: opacity 140ms var(--ease); }
  .thumb-order { position: absolute; right: .3rem; bottom: .3rem; display: flex; gap: .25rem; opacity: 0; transition: opacity 140ms var(--ease); }
  .thumb:hover .thumb-actions, .thumb:focus-within .thumb-actions, .thumb:hover .thumb-order, .thumb:focus-within .thumb-order { opacity: 1; }
  .thumb:hover { border-color: var(--line-strong); }
  .thumb:global(.drag-chosen) { box-shadow: 0 0 0 2px var(--focus); }
  .mini:disabled { opacity: .35; }
  .mini { display: grid; place-items: center; width: 1.6rem; height: 1.6rem; border: 0; border-radius: 4px; background: rgb(14 26 47 / 72%); color: #fff; }
  .mini:hover { background: var(--ink); }
  .add { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: .3rem; border: 1px dashed var(--line-strong); background: var(--surface); color: var(--muted); font-size: 12.5px; }
  .add:hover, .dragging .add { border-color: var(--focus); color: var(--accent); background: var(--accent-soft); }
  .hint { margin-top: .4rem; }
  @media (hover: none) { .thumb-actions, .thumb-order { opacity: 1; } }
</style>
