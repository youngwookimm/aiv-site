<script>
  // Live Markdown editor (Milkdown Crepe): formatting shows as you type,
  // "/" opens the block menu, photos are dropped in place with a caption.
  import { onMount } from 'svelte'
  import { Crepe } from '@milkdown/crepe'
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
  import { crepeOptions } from '../lib/crepe.js'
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
    crepe = new Crepe({
      root,
      defaultValue: toEditor(value),
      ...crepeOptions({ allowCode, upload, placeholder, proxyDomURL: (url) => (/^(https?:|blob:|data:)/.test(url) ? url : previewURL(imagePath(url, folder))) }),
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
</style>
