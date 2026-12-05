<script>
  import Icon from './Icon.svelte'
  import PublishButton from './PublishButton.svelte'
  import FieldForm from './fields/FieldForm.svelte'
  import { app, navigate } from '../lib/app.svelte.js'
  import { mediaFolder, settingOf } from '../lib/schema.js'
  import { getPath, setPath } from '../lib/util.js'

  let { settingKey, focus = '', embedded = false, scope = '' } = $props()

  const setting = settingOf(app.schema, settingKey)
  const path = setting?.file
  const PAGES = {
    'settings/pages': 'index.html', 'settings/hero': 'index.html', 'settings/history': 'history.html', 'settings/members': 'people.html',
    'settings/equipment': 'equipment.html', 'settings/rules': 'rules.html', 'settings/recruitment': 'recruit.html', 'settings/faq': 'faq.html',
    'settings/press': 'press.html', 'settings/generations': 'generations.html', 'settings/events': 'schedule.html', 'settings/seminar-files': 'seminars.html',
  }

  let value = $state(null)
  let error = $state('')
  let written = ''

  async function load() {
    try {
      const text = await app.repo.text(path)
      written = (text || '').replace(/\r/g, '')
      value = text ? JSON.parse(text) : {}
    } catch (problem) {
      error = problem.message
    }
  }
  load()

  // reload when the draft is discarded or published elsewhere
  $effect(() => {
    void app.repo.rev
    app.repo.text(path).then((text) => {
      // the file may use CRLF while the editor writes LF; only a real change reloads the form
      if (text != null && text.replace(/\r/g, '') !== written) {
        written = text.replace(/\r/g, '')
        value = JSON.parse(text)
      }
    })
  })

  function change(next) {
    value = next
    written = JSON.stringify(next, null, 2) + '\n'
    app.repo.setJSON(path, next)
  }

  const context = { mediaFolder: mediaFolder(setting) }
  // embedded in the page editor: show only the field the click pointed at
  const scopeField = scope.split('.')[0]
  const fields = $derived(scopeField ? setting.fields.filter((field) => field.name === scopeField) : setting.fields)
  const focusPath = scope ? scope : focus
</script>

{#if !setting}
  <p class="missing">설정을 찾을 수 없습니다: {settingKey}</p>
{:else if embedded}
  {#if value}
    <FieldForm {fields} {value} onchange={change} {context} focus={focusPath} />
  {/if}
{:else}
  <header class="toolbar">
    <div class="title">
      <h1>{setting.label.replace(/\s*\(.*\)$/, '')}</h1>
    </div>
    <span class="spacer"></span>
    {#if PAGES[settingKey]}
      <button class="btn ghost view-btn" title="페이지에서 보기" onclick={() => navigate(`#/?page=${PAGES[settingKey]}`)}><Icon name="eye" /> <span>페이지에서 보기</span></button>
    {/if}
    <PublishButton />
  </header>
  <div class="scroll">
    <div class="sheet">
      {#if setting.description}<p class="lead muted">{setting.description}</p>{/if}
      {#if error}<p class="error-text">{error}</p>{/if}
      {#if value}
        <FieldForm fields={setting.fields} {value} onchange={change} {context} focus={focusPath} />
      {:else if !error}
        <p class="muted">불러오는 중…</p>
      {/if}
    </div>
  </div>
{/if}

<style>
  .toolbar { display: flex; align-items: center; gap: .5rem; height: 3.5rem; padding: 0 1rem 0 1.5rem; border-bottom: 1px solid var(--line); background: var(--surface); flex-shrink: 0; }
  .toolbar h1 { font-size: 16px; }
  .scroll { flex: 1; overflow-y: auto; }
  .sheet { width: min(44rem, 100%); margin: 0 auto; padding: 2rem 1.5rem 6rem; display: grid; gap: 1.25rem; }
  .lead { font-size: 13.5px; line-height: 1.6; }
  .missing { padding: 2rem; }
  @media (max-width: 52rem) { .toolbar { padding-left: 3rem; } }
  @media (max-width: 30rem) { .view-btn span { display: none; } }
</style>
