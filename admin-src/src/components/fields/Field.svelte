<script>
  // One schema field (widget names follow admin/config.yml).
  import ImageField from './ImageField.svelte'
  import GalleryField from './GalleryField.svelte'
  import ListField from './ListField.svelte'
  import RelationField from './RelationField.svelte'
  import FileField from './FileField.svelte'
  import FieldForm from './FieldForm.svelte'

  let { field, value, onchange, context = {}, focus = '', focusPoint = null, onfocuspoint = () => {}, compact = false, bare = false } = $props()

  const id = `f-${Math.random().toString(36).slice(2, 9)}`
  const optional = $derived(field.required === false)
  const pattern = $derived(Array.isArray(field.pattern) ? field.pattern : field.pattern ? [field.pattern, '형식이 올바르지 않습니다.'] : null)
  const invalid = $derived(Boolean(pattern && value && !new RegExp(pattern[0]).test(String(value))))
  // without a label (property rows of a post) the example in the hint becomes the placeholder
  const example = $derived(field.hint?.match(/예\)\s*(.+)$/)?.[1]?.trim() || '')
  const ariaLabel = $derived(bare ? field.label : undefined)
  const options = $derived((field.options || []).map((option) => (typeof option === 'object' ? option : { label: option, value: option })))

  // a property's text box grows with its text, like a Notion property
  function grow(element, active) {
    if (!active) return
    const fit = () => {
      element.style.height = 'auto'
      element.style.height = element.scrollHeight + 2 + 'px'
    }
    requestAnimationFrame(fit)
    element.addEventListener('input', fit)
    return { destroy: () => element.removeEventListener('input', fit) }
  }

  function toggle(option) {
    const list = Array.isArray(value) ? value : []
    onchange(list.includes(option) ? list.filter((item) => item !== option) : [...list, option])
  }
</script>

{#if field.widget === 'list'}
  <ListField {field} {value} {onchange} {context} {focus} {bare} />
{:else if field.widget === 'object'}
  <fieldset class="group">
    <legend>{field.label}</legend>
    {#if field.hint}<p class="hint">{field.hint}</p>{/if}
    <FieldForm fields={field.fields} value={value || {}} {onchange} {context} {focus} />
  </fieldset>
{:else}
  <div class="field" class:compact>
    {#if field.widget === 'boolean'}
      <label class="switch">
        <input type="checkbox" aria-label={ariaLabel} checked={Boolean(value)} onchange={(event) => onchange(event.currentTarget.checked)} />
        <span class="track"></span>
        {#if !bare}<span class="field-label">{field.label}</span>{/if}
      </label>
    {:else}
      {#if !bare}<label class="field-label" for={id}>{field.label}{#if optional}<span class="optional">선택</span>{/if}</label>{/if}
      {#if field.widget === 'text'}
        <textarea {id} class="textarea" class:grow={bare} use:grow={bare} aria-label={ariaLabel} placeholder={bare ? example || field.hint || field.label : ''} rows={bare ? 1 : 3} value={value ?? ''} oninput={(event) => onchange(event.currentTarget.value)}></textarea>
      {:else if field.widget === 'datetime'}
        <input {id} class="input date" aria-label={ariaLabel} type="date" value={value ? String(value).slice(0, 10) : ''} oninput={(event) => onchange(event.currentTarget.value)} />
      {:else if field.widget === 'number'}
        <input {id} class="input number" aria-label={ariaLabel} type="number" min={field.min} max={field.max} step={field.step || 1} value={value ?? ''}
          oninput={(event) => onchange(event.currentTarget.value === '' ? null : Number(event.currentTarget.value))} />
      {:else if field.widget === 'select'}
        {#if field.multiple}
          <div class="chips" role="group" aria-label={field.label}>
            {#each options as option (option.value)}
              <button type="button" class="chip" aria-pressed={Array.isArray(value) && value.includes(option.value)} onclick={() => toggle(option.value)}>{option.label}</button>
            {/each}
          </div>
        {:else}
          <div class="chips" role="radiogroup" aria-label={field.label}>
            {#if optional}
              <button type="button" class="chip" role="radio" aria-checked={!value} onclick={() => onchange('')}>없음</button>
            {/if}
            {#each options as option (option.value)}
              <button type="button" class="chip" role="radio" aria-checked={value === option.value} onclick={() => onchange(option.value)}>{option.label}</button>
            {/each}
          </div>
        {/if}
      {:else if field.widget === 'relation'}
        <RelationField {field} {value} {onchange} />
      {:else if field.widget === 'image'}
        {#if field.multiple}
          <GalleryField {field} {value} {onchange} {context} />
        {:else}
          <ImageField {field} {value} {onchange} {context} {focusPoint} {onfocuspoint} />
        {/if}
      {:else if field.widget === 'file'}
        <FileField {field} {value} {onchange} {context} />
      {:else}
        <input {id} class="input" class:invalid aria-label={ariaLabel} value={value ?? ''} placeholder={bare ? example || field.label : ''} oninput={(event) => onchange(event.currentTarget.value)} />
      {/if}
    {/if}
    {#if invalid}<p class="error-text">{pattern[1]}</p>{:else if field.hint && !bare}<p class="hint">{field.hint}</p>{/if}
  </div>
{/if}

<style>
  .group { margin: 0; padding: 1rem; border: 1px solid var(--line); border-radius: var(--radius); display: grid; gap: .8rem; }
  .group legend { padding: 0 .35rem; font-weight: 700; color: var(--ink); font-size: 13px; }
  .date { width: 11rem; }
  .number { width: 8rem; }
  .textarea.grow { resize: none; overflow: hidden; min-height: 2.25rem; }
</style>
