<script>
  // Live Markdown editor (Milkdown Crepe): formatting shows as you type,
  // "/" opens the block menu, photos are dropped in place with a caption.
  import { onMount } from 'svelte'
  import '@milkdown/crepe/theme/common/prosemirror.css'
  import '@milkdown/crepe/theme/common/reset.css'
  import '@milkdown/crepe/theme/common/block-edit.css'
  import '@milkdown/crepe/theme/common/code-mirror.css'
  import '@milkdown/crepe/theme/common/cursor.css'
  import '@milkdown/crepe/theme/common/image-block.css'
  import '@milkdown/crepe/theme/common/link-tooltip.css'
  import '@milkdown/crepe/theme/common/list-item.css'
  import '@milkdown/crepe/theme/common/placeholder.css'
  import '@milkdown/crepe/theme/common/toolbar.css'
  import '@milkdown/crepe/theme/frame.css'
  import { app, previewURL, toast } from '../lib/app.svelte.js'
  import { fromEditor, toEditor } from '../lib/md.js'
  import { makeCrepe } from '../lib/crepe.js'
  import { uploadEntryImage, imagePath } from '../lib/uploads.js'

  let { value = '', onchange, folder, allowCode = false, placeholder = '' } = $props()

  let root
  let crepe

  async function upload(file) {
    try {
      return await uploadEntryImage(app.repo, folder, file)
    } catch (error) {
      toast(error.message, { error: true })
      throw error
    }
  }

  onMount(() => {
    crepe = makeCrepe({
      root,
      defaultValue: toEditor(value),
      allowCode,
      upload,
      placeholder,
      proxyDomURL: (url) => (/^(https?:|blob:|data:)/.test(url) ? url : previewURL(imagePath(url, folder))),
    })
    crepe.on((listener) => {
      listener.markdownUpdated((_, markdown, previous) => {
        if (markdown !== previous) onchange(fromEditor(markdown))
      })
    })
    crepe.create()
    return () => crepe.destroy()
  })
</script>

<div class="md-editor" bind:this={root}></div>

<style>
  .md-editor :global(.milkdown) {
    --crepe-color-background: transparent;
    --crepe-color-on-background: var(--ink);
    --crepe-color-surface: #ffffff;
    --crepe-color-surface-low: var(--sunken);
    --crepe-color-on-surface: var(--text);
    --crepe-color-on-surface-variant: var(--muted);
    --crepe-color-outline: var(--faint);
    --crepe-color-primary: var(--accent);
    --crepe-color-secondary: var(--accent-soft);
    --crepe-color-on-secondary: var(--accent);
    --crepe-color-inverse: var(--ink);
    --crepe-color-on-inverse: #fff;
    --crepe-color-inline-code: #9a3412;
    --crepe-color-error: var(--danger);
    --crepe-color-hover: var(--hover);
    --crepe-color-selected: #dfe6f2;
    --crepe-color-inline-area: var(--sunken);
    --crepe-font-title: inherit;
    --crepe-font-default: inherit;
    --crepe-font-code: ui-monospace, "Cascadia Code", Menlo, Consolas, monospace;
    --crepe-base-font-size: 17px;
    --crepe-shadow-1: 0 1px 2px rgb(14 26 47 / 8%), 0 4px 12px rgb(14 26 47 / 10%);
    --crepe-shadow-2: var(--shadow-pop);
    font-family: inherit;
  }
  /* body text styled like the site's .prose so it reads the same */
  .md-editor :global(.milkdown .ProseMirror) { padding: .5rem 0 4rem 0; min-height: 18rem; color: var(--text); line-height: 1.8; word-break: keep-all; outline: none; }
  .md-editor :global(.milkdown .ProseMirror p) { font-size: 17px; margin: 0 0 1em; padding: 0; }
  .md-editor :global(.milkdown .ProseMirror h2) { font-size: 24px; font-weight: 750; letter-spacing: -.03em; color: var(--ink); margin: 2em 0 .6em; line-height: 1.3; padding: 0; }
  .md-editor :global(.milkdown .ProseMirror h3) { font-size: 19px; font-weight: 700; color: var(--ink); margin: 1.6em 0 .5em; line-height: 1.35; padding: 0; }
  .md-editor :global(.milkdown .ProseMirror blockquote) { border-left: 3px solid var(--line-strong); padding-left: 1rem; color: var(--muted); margin: 1em 0; }
  .md-editor :global(.milkdown .ProseMirror a) { color: var(--accent); text-underline-offset: .2em; }
  .md-editor :global(.milkdown .ProseMirror .milkdown-image-block .caption-input),
  .md-editor :global(.milkdown .ProseMirror .milkdown-image-block .caption) { font-size: 14px; color: var(--muted); text-align: center; }
  .md-editor :global(.milkdown .milkdown-block-handle) { z-index: 5; }
  /* the slash menu fits above or below the line on any screen instead of running off the edge */
  .md-editor :global(.milkdown .milkdown-slash-menu .menu-groups) { max-height: min(420px, 38vh); }
  .md-editor :global(.milkdown .milkdown-slash-menu) { z-index: 30; }

  /* photo rows (lib/photo-row.js): photos side by side at one height, like the site's .photo-row */
  .md-editor :global(.aiv-row) { display: flex; align-items: flex-start; gap: 10px; margin: 1rem 0 1.75rem; padding: 3px; border-radius: 8px; position: relative; }
  .md-editor :global(.aiv-row.single) { justify-content: center; }
  .md-editor :global(.aiv-row.selected) { box-shadow: 0 0 0 2px var(--focus); }
  .md-editor :global(.aiv-row.file-over) { box-shadow: 0 0 0 2px var(--accent); background: var(--accent-soft); }
  .md-editor :global(.aiv-row.busy) { pointer-events: none; }
  .md-editor :global(.aiv-row.busy .aiv-photo) { opacity: .45; }
  .md-editor :global(.aiv-row.busy::after) { content: attr(data-busy); position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); padding: .35rem .75rem; border-radius: 999px; background: rgb(255 255 255 / 94%); box-shadow: var(--crepe-shadow-1); color: var(--text); font-size: 13px; white-space: nowrap; }
  .md-editor :global(.aiv-row.resizing) { user-select: none; cursor: col-resize; }
  .md-editor :global(.aiv-photo) { flex: 1 1 0; min-width: 0; margin: 0; position: relative; transition: opacity .15s ease-out; }
  .md-editor :global(.aiv-row:not(.resizing) .aiv-photo) { transition: flex-grow .18s cubic-bezier(.22, 1, .36, 1), flex-basis .18s cubic-bezier(.22, 1, .36, 1), opacity .15s ease-out; }
  .md-editor :global(.aiv-photo.aiv-dragging) { opacity: .3; }
  .md-editor :global(.aiv-frame) { position: relative; }
  .md-editor :global(.aiv-frame img) { display: block; width: 100%; height: auto; border-radius: 6px; background: var(--sunken); cursor: grab; user-select: none; -webkit-user-drag: none; }
  .md-editor :global(.aiv-frame.crop img) { height: 100%; object-fit: cover; }
  .md-editor :global(.aiv-tools) { position: absolute; top: 6px; right: 6px; max-width: calc(100% - 12px); display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 1px; padding: 2px; border-radius: 7px; background: rgb(255 255 255 / 94%); box-shadow: var(--crepe-shadow-1); opacity: 0; transition: opacity .15s ease-out; }
  .md-editor :global(.aiv-photo:hover .aiv-tools), .md-editor :global(.aiv-photo:focus-within .aiv-tools) { opacity: 1; }
  .md-editor :global(.aiv-tool) { display: inline-flex; align-items: center; gap: 3px; height: 26px; min-width: 26px; justify-content: center; padding: 0 5px; border: 0; border-radius: 5px; background: none; color: var(--text); font: inherit; font-size: 12px; line-height: 1; cursor: pointer; }
  .md-editor :global(.aiv-tool:hover) { background: var(--hover); }
  .md-editor :global(.aiv-grip) { cursor: grab; touch-action: none; }
  .md-editor :global(.aiv-handle) { position: absolute; z-index: 2; touch-action: none; }
  .md-editor :global(.aiv-gap) { top: 0; bottom: 0; right: -10px; width: 10px; cursor: col-resize; }
  .md-editor :global(.aiv-gap::after) { content: ""; position: absolute; top: 20%; bottom: 20%; left: 3.5px; width: 3px; border-radius: 2px; background: var(--accent); opacity: 0; transition: opacity .15s ease-out; }
  .md-editor :global(.aiv-gap:hover::after), .md-editor :global(.aiv-row.resizing .aiv-gap::after) { opacity: .7; }
  .md-editor :global(.aiv-side) { top: 50%; width: 6px; height: 44px; max-height: 40%; transform: translateY(-50%); border-radius: 4px; background: rgb(20 24 31 / 55%); box-shadow: 0 0 0 1px rgb(255 255 255 / 80%); cursor: ew-resize; opacity: 0; transition: opacity .15s ease-out; }
  .md-editor :global(.aiv-side.left) { left: 6px; }
  .md-editor :global(.aiv-side.right) { right: 6px; }
  .md-editor :global(.aiv-photo:hover .aiv-side), .md-editor :global(.aiv-row.resizing .aiv-side) { opacity: 1; }
  .md-editor :global(.aiv-caption) { display: block; width: 100%; margin: 6px 0 0; padding: 2px 4px; border: 0; border-radius: 4px; resize: none; overflow: hidden; background: transparent; color: var(--muted); font: inherit; font-size: 14px; line-height: 1.5; text-align: left; outline: none; }
  .md-editor :global(.aiv-caption:focus) { background: var(--sunken); }
  /* a photo too narrow for its tools shows them just below it */
  .md-editor :global(.aiv-photo.narrow .aiv-tools) { top: calc(100% + 4px); right: 0; max-width: none; flex-wrap: nowrap; z-index: 4; }
  .md-editor :global(.aiv-photo.narrow:first-child .aiv-tools) { right: auto; left: 0; }
  .md-editor :global(.aiv-photo.narrow .aiv-tool span) { display: none; }
  /* with a mouse the photo itself is dragged; the grip is for touch screens */
  @media (hover: hover) {
    .md-editor :global(.aiv-grip) { display: none; }
  }
  @media (hover: none) {
    /* on a touch screen a tap selects the row and the photo; only that photo shows its tools */
    .md-editor :global(.aiv-photo:hover .aiv-tools), .md-editor :global(.aiv-photo:hover .aiv-side) { opacity: 0; }
    .md-editor :global(.aiv-row.selected .aiv-photo.active .aiv-tools), .md-editor :global(.aiv-row.selected .aiv-side) { opacity: 1; }
    .md-editor :global(.aiv-row:not(.selected) .aiv-tools), .md-editor :global(.aiv-photo:not(.active) .aiv-tools), .md-editor :global(.aiv-row:not(.selected) .aiv-handle) { pointer-events: none; }
    .md-editor :global(.aiv-tool span) { display: none; }
  }
  @media (max-width: 40rem) {
    .md-editor :global(.aiv-row) { gap: 6px; }
    .md-editor :global(.aiv-gap) { right: -8px; width: 10px; }
  }
  .md-editor :global(.aiv-uploading) { margin: .75rem 0; padding: .9rem 1rem; border: 1px dashed var(--line-strong); border-radius: 8px; color: var(--muted); font-size: 14px; text-align: center; background: var(--sunken); }
  /* while a photo is being moved: the photo under the pointer and where it will land */
  :global(.aiv-ghost) { position: fixed; left: 0; top: 0; z-index: 1000; width: 112px; border-radius: 6px; overflow: hidden; opacity: .9; box-shadow: var(--shadow-pop); pointer-events: none; }
  :global(.aiv-ghost img) { display: block; width: 100%; height: auto; }
  :global(.aiv-drop-marker) { position: fixed; z-index: 999; border-radius: 2px; background: var(--accent); pointer-events: none; }
  :global(body.aiv-moving-photo), :global(body.aiv-moving-photo *) { cursor: grabbing !important; user-select: none; }
  @media (prefers-reduced-motion: reduce) {
    .md-editor :global(.aiv-photo) { transition: none !important; }
  }
</style>
