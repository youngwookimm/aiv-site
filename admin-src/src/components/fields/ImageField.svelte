<script>
  import Icon from '../Icon.svelte'
  import { app, previewURL, toast } from '../../lib/app.svelte.js'
  import { imagePath, releaseUpload, uploadEntryImage, uploadSettingImage } from '../../lib/uploads.js'

  let { field = {}, value, onchange, context = {}, focusPoint = null, onfocuspoint = () => {}, wide = false } = $props()

  let busy = $state(false)
  let dragging = $state(false)
  let input

  const path = $derived(imagePath(value, context.folder))
  const src = $derived((void app.repo.rev, path ? previewURL(path) : ''))
  const transform = $derived(field.media_libraries?.default?.config?.transformations?.raster_image)
  const options = $derived(transform ? { edge: transform.width || 2000, quality: (transform.quality || 85) / 100 } : context.imageOptions)

  async function upload(file) {
    if (!file) return
    busy = true
    try {
      const name = context.folder
        ? await uploadEntryImage(app.repo, context.folder, file, options)
        : await uploadSettingImage(app.repo, context.mediaFolder || 'content/images', file, options)
      const previous = value
      await onchange(name)
      releaseUpload(app.repo, previous, context)
    } catch (error) {
      toast(error.message, { error: true })
    } finally {
      busy = false
    }
  }

  async function takeOut() {
    const previous = value
    await onchange('')
    releaseUpload(app.repo, previous, context)
  }

  function drop(event) {
    event.preventDefault()
    dragging = false
    upload(event.dataTransfer.files[0])
  }

  function setFocus(event) {
    if (!focusPoint) return
    const rect = event.currentTarget.getBoundingClientRect()
    const x = Math.round(((event.clientX - rect.left) / rect.width) * 100)
    const y = Math.round(((event.clientY - rect.top) / rect.height) * 100)
    onfocuspoint(Math.max(0, Math.min(100, x)), Math.max(0, Math.min(100, y)))
  }
</script>

<div
  class="image-field"
  class:wide
  class:dragging
  role="group"
  ondragover={(event) => { event.preventDefault(); dragging = true }}
  ondragleave={() => (dragging = false)}
  ondrop={drop}
>
  {#if src}
    <div class="preview" class:focusable={Boolean(focusPoint)}>
      <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
      <img {src} alt="" onclick={setFocus} />
      {#if focusPoint}
        <span class="focus-dot" style:left={`${focusPoint.x}%`} style:top={`${focusPoint.y}%`}></span>
      {/if}
      {#if busy}<span class="busy">사진 줄이는 중…</span>{/if}
    </div>
    <div class="actions">
      <button type="button" class="btn small" onclick={() => input.click()} disabled={busy}><Icon name="upload" size={14} /> 바꾸기</button>
      {#if field.required === false}
        <button type="button" class="btn ghost small" onclick={takeOut}><Icon name="trash" size={14} /> 빼기</button>
      {/if}
      {#if focusPoint}<span class="hint">사진을 누르면 화면이 좁을 때도 남길 위치(●)가 바뀝니다.</span>{/if}
    </div>
  {:else}
    <button type="button" class="empty" onclick={() => input.click()} disabled={busy}>
      <Icon name="image" size={20} />
      <span>{busy ? '사진 줄이는 중…' : '사진을 끌어다 놓거나 눌러서 고르세요'}</span>
    </button>
  {/if}
  <input bind:this={input} type="file" accept="image/*,.heic,.heif" hidden onchange={(event) => { upload(event.currentTarget.files[0]); event.currentTarget.value = '' }} />
</div>

<style>
  .image-field { display: grid; gap: .5rem; }
  .preview { position: relative; width: min(100%, 22rem); border-radius: var(--radius); overflow: hidden; background: var(--sunken); border: 1px solid var(--line); }
  .wide .preview { width: 100%; }
  .preview img { display: block; width: 100%; max-height: 16rem; object-fit: contain; }
  .preview.focusable img { cursor: crosshair; object-fit: cover; max-height: none; }
  .focus-dot { position: absolute; width: 18px; height: 18px; margin: -9px 0 0 -9px; border-radius: 50%; border: 2px solid #fff; background: var(--accent); box-shadow: 0 0 0 1px rgb(0 0 0 / 30%); pointer-events: none; }
  .busy { position: absolute; inset: 0; display: grid; place-items: center; background: rgb(255 255 255 / 75%); font-size: 13px; color: var(--ink); }
  .actions { display: flex; align-items: center; gap: .4rem; flex-wrap: wrap; }
  .empty {
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: .4rem; width: min(100%, 22rem); min-height: 7rem;
    border: 1px dashed var(--line-strong); border-radius: var(--radius); background: var(--surface); color: var(--muted); font-size: 13px;
  }
  .wide .empty { width: 100%; }
  .empty:hover, .dragging .empty { border-color: var(--focus); color: var(--accent); background: var(--accent-soft); }
</style>
