<script>
  import { onMount } from 'svelte'
  import { app } from './lib/app.svelte.js'
  import { loadSchema } from './lib/schema.js'
  import { GitHubBackend, LocalBackend, localToken } from './lib/backend.js'
  import { Repo } from './lib/repo.svelte.js'
  import Login from './components/Login.svelte'
  import Shell from './components/Shell.svelte'
  import Toasts from './components/Toasts.svelte'

  let status = $state('loading') // loading | login | ready | error
  let problem = $state('')

  const TOKEN_KEY = 'aiv-github-token'

  function savedToken() {
    try {
      return sessionStorage.getItem(TOKEN_KEY) || localStorage.getItem(TOKEN_KEY) || ''
    } catch {
      return ''
    }
  }

  async function start(backend) {
    app.user = await backend.login()
    const key = backend.kind === 'local' ? 'local' : `github:${backend.repo}:${backend.branch}`
    const repo = new Repo(backend, key)
    await repo.load()
    app.backend = backend
    app.repo = repo
    status = 'ready'
  }

  async function signIn({ mode, token, remember }) {
    if (mode === 'local') {
      await start(new LocalBackend(localToken()))
      try { sessionStorage.setItem('aiv-mode', 'local') } catch { /* storage blocked */ }
      return
    }
    const { repo, branch } = app.schema.backend
    await start(new GitHubBackend({ repo, branch: branch || 'main', token }))
    try {
      sessionStorage.setItem('aiv-mode', 'github')
      ;(remember ? localStorage : sessionStorage).setItem(TOKEN_KEY, token)
    } catch { /* storage blocked: stays signed in until the tab closes */ }
  }

  function signOut() {
    try {
      localStorage.removeItem(TOKEN_KEY)
      sessionStorage.removeItem(TOKEN_KEY)
      sessionStorage.removeItem('aiv-mode')
    } catch { /* ignore */ }
    app.repo = null
    app.backend = null
    app.user = null
    status = 'login'
  }

  onMount(async () => {
    try {
      app.schema = await loadSchema()
    } catch (error) {
      problem = error.message
      status = 'error'
      return
    }
    let mode = ''
    try { mode = sessionStorage.getItem('aiv-mode') || '' } catch { /* ignore */ }
    try {
      if (mode === 'local' && localToken()) return await signIn({ mode: 'local' })
      const token = savedToken()
      if (token && mode !== 'local') {
        const { repo, branch } = app.schema.backend
        return await start(new GitHubBackend({ repo, branch: branch || 'main', token }))
      }
    } catch (error) {
      problem = error.message
    }
    status = 'login'
  })
</script>

{#if status === 'loading'}
  <div class="boot" aria-busy="true"><span class="boot-mark"></span></div>
{:else if status === 'error'}
  <div class="boot"><p class="muted">{problem}</p></div>
{:else if status === 'login'}
  <Login onsignin={signIn} initialError={problem} />
{:else}
  <Shell onsignout={signOut} />
{/if}
<Toasts />

<style>
  .boot { height: 100%; display: grid; place-items: center; }
  .boot-mark { width: 28px; height: 28px; border-radius: 50%; border: 2px solid var(--line-strong); border-top-color: var(--accent); animation: spin 800ms linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
