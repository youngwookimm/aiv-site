<script>
  // Renders a list of schema fields for one object value.
  import Field from './Field.svelte'

  let { fields, value = {}, onchange, context = {}, focus = '', skip = [] } = $props()

  const names = $derived(new Set(fields.map((field) => field.name)))
  // an image with focus_x/focus_y gets a click-to-set focus point instead of two number boxes
  const focusPicker = $derived(names.has('image') && names.has('focus_x') && names.has('focus_y'))

  function update(name, next) {
    onchange({ ...value, [name]: next })
  }

  function visible(field) {
    if (field.widget === 'hidden' || skip.includes(field.name)) return false
    if (focusPicker && (field.name === 'focus_x' || field.name === 'focus_y')) return false
    return true
  }
</script>

<div class="form">
  {#each fields.filter(visible) as field (field.name)}
    <Field
      {field}
      value={value?.[field.name]}
      onchange={(next) => update(field.name, next)}
      {context}
      focus={focus.split('.')[0] === field.name ? focus.split('.').slice(1).join('.') : ''}
      focusPoint={focusPicker && field.name === 'image' ? { x: value?.focus_x ?? 50, y: value?.focus_y ?? 50 } : null}
      onfocuspoint={(x, y) => onchange({ ...value, focus_x: x, focus_y: y })}
    />
  {/each}
</div>

<style>
  .form { display: grid; gap: 1.1rem; }
</style>
