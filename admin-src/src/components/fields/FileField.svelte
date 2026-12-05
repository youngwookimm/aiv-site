<script>
  // Short mp4 clip stored next to an entry.
  import Icon from '../Icon.svelte'
  import { app, previewURL, toast } from '../../lib/app.svelte.js'
  import { imagePath, releaseUpload, uploadEntryVideo } from '../../lib/uploads.js'

  let { field, value, onchange, context = {} } = $props()
  let input

  async function upload(file) {
    if (!file) return
    try {
      const previous = value
      await onchange(await uploadEntryVideo(app.repo, context.folder, file))
      releaseUpload(app.repo, previous, context)
    } catch (error) {
      toast(error.message, { error: true })
    }
  }
</script>

<div class="file-field">
  {#if value}
    <video src={(void app.repo.rev, previewURL(imagePath(value, context.folder)))} controls preload="metadata" playsinline></video>
    <div class="row">
      <button type="button" class="btn small" onclick={() => input.click()}><Icon name="upload" size={14} /> 바꾸기</button>
      <button type="button" class="btn ghost small" onclick={async () => { const previous = value; await onchange(''); releaseUpload(app.repo, previous, context) }}><Icon name="trash" size={14} /> 빼기</button>
    </div>
  {:else}
    <button type="button" class="btn" onclick={() => input.click()} disabled={!context.folder}><Icon name="video" size={14} /> 영상 고르기</button>
  {/if}
  <input bind:this={input} type="file" accept={field.accept || 'video/mp4'} hidden onchange={(event) => { upload(event.currentTarget.files[0]); event.currentTarget.value = '' }} />
</div>

<style>
  .file-field { display: grid; gap: .5rem; justify-items: start; }
  video { width: min(100%, 16rem); max-height: 18rem; border-radius: var(--radius); background: #000; }
</style>
