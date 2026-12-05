<script>
  import Icon from './Icon.svelte'
  import { app, toast } from '../lib/app.svelte.js'
  import { describePath } from '../lib/schema.js'
  import { ConflictError, siteRoot } from '../lib/backend.js'

  let open = $state(false)
  let message = $state('')
  let busy = $state(false)

  const changes = $derived(app.repo.changes())
  const local = app.backend.kind === 'local'

  // group files by entry/settings so a post with 5 new photos shows as one change
  const groups = $derived.by(() => {
    const map = new Map()
    for (const change of changes) {
      const info = describePath(app.schema, change.path)
      const key = info.collection ? `${info.collection.name}/${info.slug}` : change.path
      if (!map.has(key)) map.set(key, { key, info, files: [], kind: 'modified' })
      const group = map.get(key)
      group.files.push(change)
      if (change.path.endsWith('index.md') || !info.collection) group.kind = change.kind
    }
    return [...map.values()]
  })

  function title(group) {
    const { info } = group
    if (info.collection) return `${info.collection.label_singular || info.collection.label} · ${info.slug}`
    return info.name
  }

  function kindLabel(kind) {
    return kind === 'added' ? '새로 만듦' : kind === 'deleted' ? '삭제' : '수정'
  }

  function defaultMessage() {
    if (!groups.length) return ''
    const first = title(groups[0]).replace(/ · [\w-]+$/, '')
    return `[관리자] ${first} ${kindLabel(groups[0].kind)}${groups.length > 1 ? ` 외 ${groups.length - 1}건` : ''}`
  }

  function openDialog() {
    message = defaultMessage()
    open = true
  }

  async function waitForSite(result) {
    if (local) {
      app.pendingBuild = { version: result.version, since: Date.now() }
      for (let i = 0; i < 120; i++) {
        await new Promise((resolve) => setTimeout(resolve, 1000))
        const status = await app.backend.status().catch(() => null)
        if (status && status.version > result.version && !status.building) {
          app.pendingBuild = null
          if (status.error) toast(`미리보기를 만들지 못했습니다: ${status.error}`, { error: true })
          return
        }
      }
      app.pendingBuild = null
      return
    }
    app.pendingBuild = { commit: result.commit, since: Date.now() }
    for (let i = 0; i < 120; i++) {
      await new Promise((resolve) => setTimeout(resolve, 5000))
      try {
        const response = await fetch(siteRoot + 'build.json', { cache: 'no-store' })
        const build = await response.json()
        if (build.commit === result.commit) {
          app.pendingBuild = null
          toast('사이트에 반영되었습니다.')
          return
        }
      } catch { /* not built yet */ }
    }
    app.pendingBuild = null
    toast('사이트 반영이 늦어지고 있습니다. GitHub의 Actions 탭을 확인해 주세요.', { error: true })
  }

  async function publish() {
    busy = true
    try {
      const result = await app.repo.publish(message.trim() || defaultMessage())
      open = false
      toast(local ? '저장했습니다. 미리보기를 다시 만드는 중입니다.' : '게시했습니다. 1~2분 뒤 사이트에 반영됩니다.')
      waitForSite(result)
    } catch (error) {
      if (error instanceof ConflictError) {
        toast('다른 사람이 같은 글이나 설정을 먼저 고쳤습니다. 변경을 다른 곳에 적어 두고 새로고침해 주세요.', { error: true, duration: 12000 })
      } else toast(error.message, { error: true })
    } finally {
      busy = false
    }
  }
</script>

<div class="publish">
  {#if app.pendingBuild}
    <span class="building"><span class="spinner"></span>{local ? '미리보기 만드는 중' : '사이트에 반영 중'}</span>
  {/if}
  <button class="btn" class:primary={changes.length > 0} disabled={!changes.length} onclick={openDialog}>
    {app.backend.publishLabel}{#if changes.length}<span class="badge">{groups.length}</span>{/if}
  </button>
</div>

{#if open}
  <div class="dialog-backdrop" role="presentation" onclick={(event) => { if (event.target === event.currentTarget) open = false }}>
    <div class="dialog" role="dialog" aria-modal="true" aria-labelledby="publish-title">
      <div class="dialog-head">
        <h2 id="publish-title">{local ? '이 PC에 저장' : '사이트에 게시'}</h2>
        <p class="muted sub">{local ? '아래 변경이 content 폴더에 저장되고 미리보기가 다시 만들어집니다.' : '아래 변경이 한 번에 GitHub에 올라가고 1~2분 뒤 사이트에 반영됩니다.'}</p>
      </div>
      <div class="dialog-body">
        <ul class="change-list">
          {#each groups as group (group.key)}
            <li>
              <span class="kind" data-kind={group.kind}>{kindLabel(group.kind)}</span>
              <span class="what"><strong>{title(group)}</strong>{#if group.files.length > 1}<span class="faint"> · 파일 {group.files.length}개</span>{/if}</span>
              <button class="btn ghost small" onclick={() => group.files.forEach((file) => app.repo.discard(file.path))} title="이 변경 되돌리기">
                <Icon name="undo" size={14} /> 되돌리기
              </button>
            </li>
          {/each}
        </ul>
        {#if !local}
          <label class="field">
            <span class="field-label">변경 설명 <span class="optional">기록에 남습니다</span></span>
            <input class="input" bind:value={message} />
          </label>
        {/if}
      </div>
      <div class="dialog-foot">
        <button class="btn ghost" onclick={() => (open = false)}>닫기</button>
        <button class="btn primary" onclick={publish} disabled={busy || !groups.length}>
          {busy ? (local ? '저장하는 중…' : '게시하는 중…') : local ? '저장' : '게시'}
        </button>
      </div>
    </div>
  </div>
{/if}

<style>
  .publish { display: flex; align-items: center; gap: .6rem; }
  .badge { display: inline-grid; place-items: center; min-width: 1.25rem; height: 1.25rem; padding: 0 .3rem; border-radius: 99px; background: rgb(255 255 255 / 22%); font-size: 12px; }
  .building { display: inline-flex; align-items: center; gap: .4rem; color: var(--muted); font-size: 12.5px; }
  .spinner { width: 12px; height: 12px; border-radius: 50%; border: 2px solid var(--line-strong); border-top-color: var(--accent); animation: spin 800ms linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .sub { margin-top: .35rem; font-size: 13px; }
  .change-list { list-style: none; margin: 0; padding: 0; border: 1px solid var(--line); border-radius: var(--radius); }
  .change-list li { display: flex; align-items: center; gap: .6rem; padding: .55rem .5rem .55rem .75rem; }
  .change-list li + li { border-top: 1px solid var(--line); }
  .what { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 13px; }
  .what strong { font-weight: 600; color: var(--ink); }
  .kind { flex-shrink: 0; font-size: 11.5px; font-weight: 600; padding: .1rem .4rem; border-radius: 4px; background: var(--sunken); color: var(--muted); }
  .kind[data-kind="added"] { background: var(--ok-soft); color: var(--ok); }
  .kind[data-kind="deleted"] { background: var(--danger-soft); color: var(--danger); }
</style>
