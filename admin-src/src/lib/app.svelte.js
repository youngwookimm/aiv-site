// Global state of the editor: who is signed in, the repository, the current view.
import { siteRoot } from './backend.js'

export const app = $state({
  schema: null,
  repo: null,
  backend: null,
  user: null,
  route: parseRoute(location.hash),
  toasts: [],
  publishing: false,
  pendingBuild: null, // { commit, version, since } after publishing, until the site is rebuilt
})

export function parseRoute(hash) {
  const [path, query = ''] = hash.replace(/^#/, '').split('?')
  const parts = path.split('/').filter(Boolean).map(decodeURIComponent)
  const params = Object.fromEntries(new URLSearchParams(query))
  if (parts[0] === 'c' && parts[1]) return { view: parts[2] ? 'entry' : 'list', collection: parts[1], slug: parts[2] || '', params }
  if (parts[0] === 's' && parts[1]) return { view: 'setting', key: 'settings/' + parts[1], params }
  return { view: 'site', page: params.page || 'index.html', params }
}

export function navigate(hash) {
  if (location.hash === hash) app.route = parseRoute(hash)
  else location.hash = hash
}

window.addEventListener('hashchange', () => {
  app.route = parseRoute(location.hash)
})

let toastId = 0
export function toast(message, options = {}) {
  const id = ++toastId
  app.toasts = [...app.toasts, { id, message, error: Boolean(options.error), action: options.action }]
  setTimeout(() => dismiss(id), options.duration || (options.error ? 7000 : options.action ? 6000 : 3500)) // time to reach "되돌리기"
  return id
}

export function dismiss(id) {
  app.toasts = app.toasts.filter((item) => item.id !== id)
}

/** URL to show a repository file in an <img>: drafts and content/ via the backend, assets/ from the site. */
export function previewURL(path) {
  if (!path) return ''
  if (path.startsWith('content/')) return app.repo.url(path)
  return siteRoot + path
}

// Editors with a delayed save register it here, so publishing never misses the last keystrokes.
export const pendingSaves = new Set()

export async function flushSaves() {
  await Promise.all([...pendingSaves].map((save) => save.flush()))
}
