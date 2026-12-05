<script>
  import { app, dismiss } from '../lib/app.svelte.js'
</script>

<div class="toast-stack" role="status" aria-live="polite">
  {#each app.toasts as item (item.id)}
    <div class="toast" class:error={item.error}>
      <span>{item.message}</span>
      {#if item.action}
        <button class="btn small" onclick={() => { item.action.run(); dismiss(item.id) }}>{item.action.label}</button>
      {/if}
    </div>
  {/each}
</div>
