<script>
  import Icon from './Icon.svelte'
  import SiteEditor from './SiteEditor.svelte'
  import EntryList from './EntryList.svelte'
  import EntryEditor from './EntryEditor.svelte'
  import SettingView from './SettingView.svelte'
  import { app, navigate } from '../lib/app.svelte.js'
  import { storage } from '../lib/repo.svelte.js'

  let { onsignout } = $props()

  const schema = app.schema
  const route = $derived(app.route)

  function count(collection) {
    void app.repo.rev
    return app.repo.list(collection.folder + '/').filter((path) => path.endsWith('/index.md')).length
  }

  // a mark beside menu items with changes that are not published yet
  function changed(prefix) {
    void app.repo.rev
    for (const path of app.repo.drafts.keys()) if (path.startsWith(prefix)) return true
    return false
  }

  // this browser could not keep drafts (private window): warn before the tab closes
  function beforeUnload(event) {
    if (!storage.ok && app.repo.drafts.size) event.preventDefault()
  }

  const settingGroups = [
    { label: '홈·소개', keys: ['settings/pages', 'settings/hero', 'settings/history', 'settings/members', 'settings/equipment', 'settings/rules'] },
    { label: '모집', keys: ['settings/recruitment', 'settings/faq'] },
    { label: '기록·자료', keys: ['settings/press', 'settings/generations', 'settings/events', 'settings/seminar-files'] },
  ]
  function setting(key) {
    return schema.settings.find((item) => item.key === key)
  }

  let menuOpen = $state(false)
  $effect(() => {
    void app.route
    menuOpen = false
  })
</script>

<svelte:window onbeforeunload={beforeUnload} />

<div class="shell" class:menu-open={menuOpen}>
  <aside class="sidebar" aria-label="편집 메뉴">
    <div class="brand">
      <img src="../assets/logo1_blue.svg" alt="AIV" width="56" height="23" />
      <span>편집실</span>
      <button class="icon-btn close-menu" aria-label="메뉴 닫기" onclick={() => (menuOpen = false)}><Icon name="x" /></button>
    </div>

    <nav>
      <a class="nav-item" href="#/" aria-current={route.view === 'site' ? 'page' : undefined}>
        <Icon name="cursor" /> <span>페이지에서 바로 고치기</span>
      </a>

      <p class="nav-group">글</p>
      {#each schema.collections as collection (collection.name)}
        <a class="nav-item" href={`#/c/${collection.name}`} aria-current={(route.view === 'list' || route.view === 'entry') && route.collection === collection.name ? 'page' : undefined}>
          <Icon name={collection.icon} /> <span>{collection.label}</span>
          {#if changed(collection.folder + '/')}<span class="changed" title="게시하지 않은 변경이 있습니다"></span>{/if}
          <span class="count">{count(collection)}</span>
        </a>
      {/each}

      {#each settingGroups as group (group.label)}
        <p class="nav-group">{group.label}</p>
        {#each group.keys as key (key)}
          {@const item = setting(key)}
          {#if item}
            <a class="nav-item" href={`#/s/${key.replace('settings/', '')}`} aria-current={route.view === 'setting' && route.key === key ? 'page' : undefined}>
              <span class="dot" class:has-changes={changed(`content/${key}.json`)} title={changed(`content/${key}.json`) ? '게시하지 않은 변경이 있습니다' : undefined}></span> <span>{item.label.replace(/\s*\(.*\)$/, '')}</span>
            </a>
          {/if}
        {/each}
      {/each}
    </nav>

    <div class="account">
      {#if app.backend.kind === 'local'}
        <span class="account-icon"><Icon name="computer" /></span>
        <span class="account-text"><strong>이 PC에서 편집 중</strong><span>content 폴더에 저장</span></span>
      {:else}
        {#if app.user.avatar}<img class="avatar" src={app.user.avatar} alt="" width="28" height="28" />{:else}<span class="account-icon"><Icon name="github" /></span>{/if}
        <span class="account-text"><strong>{app.user.name}</strong><span>{app.backend.repo}</span></span>
      {/if}
      <button class="icon-btn" title="로그아웃" aria-label="로그아웃" onclick={onsignout}><Icon name="logout" /></button>
    </div>
  </aside>

  <button class="scrim" aria-label="메뉴 닫기" tabindex="-1" onclick={() => (menuOpen = false)}></button>

  <main class="main">
    <button class="icon-btn open-menu" aria-label="메뉴 열기" onclick={() => (menuOpen = true)}><Icon name="menu" /></button>
    {#if route.view === 'site'}
      <SiteEditor page={route.page} />
    {:else if (route.view === 'list' || route.view === 'entry') && !schema.collections.some((item) => item.name === route.collection)}
      <div class="not-found">
        <p><strong>없는 메뉴입니다.</strong> 주소가 바뀌었거나 잘못 입력된 것 같습니다.</p>
        <a class="btn" href="#/">페이지에서 바로 고치기로 가기</a>
      </div>
    {:else if route.view === 'list'}
      {#key route.collection}<EntryList collectionName={route.collection} />{/key}
    {:else if route.view === 'entry'}
      {#key `${route.collection}/${route.slug}`}<EntryEditor collectionName={route.collection} slug={route.slug} />{/key}
    {:else if route.view === 'setting'}
      {#key route.key}<SettingView settingKey={route.key} focus={route.params.focus || ''} />{/key}
    {/if}
  </main>
</div>

<style>
  .not-found { margin: auto; display: grid; gap: .9rem; justify-items: center; padding: 2rem 1rem; text-align: center; color: var(--muted); }
  .not-found strong { color: var(--ink); }
  .shell { display: grid; grid-template-columns: var(--sidebar) minmax(0, 1fr); height: 100%; }
  .sidebar { display: flex; flex-direction: column; min-height: 0; background: var(--surface); border-right: 1px solid var(--line); }
  .brand { display: flex; align-items: center; gap: .55rem; height: 3.5rem; padding: 0 1rem; border-bottom: 1px solid var(--line); flex-shrink: 0; }
  .brand img { width: 52px; height: auto; }
  .brand span { font-weight: 700; color: var(--ink); font-size: 14px; }
  .close-menu { display: none; margin-left: auto; }
  nav { flex: 1; overflow-y: auto; padding: .6rem .5rem 1rem; }
  .nav-group { margin: 1rem .6rem .3rem; color: var(--faint); font-size: 12px; font-weight: 600; }
  .nav-item {
    display: flex; align-items: center; gap: .6rem; height: 2rem; padding: 0 .6rem; border-radius: var(--radius-sm);
    color: var(--text); text-decoration: none; transition: background-color 140ms var(--ease);
  }
  .nav-item:hover { background: var(--hover); }
  .nav-item[aria-current="page"] { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
  .nav-item > :global(.icon) { color: var(--muted); }
  .nav-item[aria-current="page"] > :global(.icon) { color: var(--accent); }
  .nav-item span:nth-of-type(1) { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .count { color: var(--faint); font-size: 12px; flex: 0 !important; }
  .dot { width: 16px; display: grid; place-items: center; flex: 0 0 16px !important; }
  .dot::before { content: ""; width: 4px; height: 4px; border-radius: 50%; background: var(--line-strong); }
  .dot.has-changes::before { width: 7px; height: 7px; background: var(--warn); }
  .changed { width: 7px; height: 7px; border-radius: 50%; background: var(--warn); flex: 0 0 7px !important; }
  .account { display: flex; align-items: center; gap: .6rem; padding: .75rem 1rem; border-top: 1px solid var(--line); }
  .account-icon { display: grid; place-items: center; width: 28px; height: 28px; border-radius: 50%; background: var(--sunken); color: var(--muted); flex-shrink: 0; }
  .avatar { border-radius: 50%; flex-shrink: 0; }
  .account-text { display: grid; flex: 1; min-width: 0; line-height: 1.3; }
  .account-text strong { font-size: 13px; color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .account-text span { font-size: 12px; color: var(--faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .main { position: relative; min-width: 0; min-height: 0; overflow: hidden; display: flex; flex-direction: column; }
  .open-menu, .scrim { display: none; }

  @media (max-width: 52rem) {
    .shell { grid-template-columns: 1fr; }
    .sidebar { position: fixed; inset: 0 auto 0 0; width: min(18rem, 86vw); z-index: 60; transform: translateX(-100%); transition: transform 200ms var(--ease); }
    .menu-open .sidebar { transform: none; box-shadow: var(--shadow-pop); }
    .close-menu { display: inline-grid; }
    .scrim { position: fixed; inset: 0; z-index: 55; border: 0; background: rgb(14 26 47 / 30%); }
    .menu-open .scrim { display: block; }
    .open-menu { display: inline-grid; position: absolute; top: .75rem; left: .5rem; z-index: 5; }
  }
</style>
