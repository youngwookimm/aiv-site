// Files of the site plus the editor's unpublished changes ("drafts").
// Every edit becomes a draft right away and is kept in this browser (IndexedDB),
// so closing the tab loses nothing. "게시/저장" sends all drafts at once.
import { SvelteMap } from 'svelte/reactivity'
import { getPath, parseEntry, serializeEntry, setPath } from './util.js'

const DB = 'aiv-admin'

function openDB() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB, 1)
    request.onupgradeneeded = () => request.result.createObjectStore('drafts')
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}

export const storage = $state({ ok: true }) // false when this browser refuses IndexedDB (some private windows)

async function idb(mode, fn) {
  try {
    const db = await openDB()
    return await new Promise((resolve, reject) => {
      const tx = db.transaction('drafts', mode)
      const result = fn(tx.objectStore('drafts'))
      tx.oncomplete = () => resolve(result?.result)
      tx.onerror = () => reject(tx.error)
    })
  } catch {
    storage.ok = false // private windows may block storage; editing still works but closing the tab loses drafts
    return undefined
  }
}

/** "settings/pages#home.title" -> { path, field, type } */
export function resolveTarget(target) {
  const [file, field = ''] = target.split('#')
  if (file.startsWith('settings/')) return { path: `content/${file}.json`, field, type: 'json', file }
  return { path: `content/${file}/index.md`, field, type: 'entry', file }
}

export class Repo {
  files = new SvelteMap() // path -> { size, sha }
  drafts = new SvelteMap() // path -> { text } | { blob } | { deleted: true }
  rev = $state(0)
  cache = new Map() // path -> original text
  urls = new Map() // path -> object URL of a draft blob

  constructor(backend, key) {
    this.backend = backend
    this.key = key // separates drafts of the local folder and of each repository
  }

  async load() {
    const files = await this.backend.tree()
    this.files.clear()
    for (const file of files) this.files.set(file.path, file)
    const saved = (await idb('readonly', (store) => store.get(this.key))) || {}
    for (const [path, draft] of Object.entries(saved)) this.drafts.set(path, draft)
    this.rev++
  }

  async refresh() {
    const files = await this.backend.tree()
    this.files.clear()
    for (const file of files) this.files.set(file.path, file)
    this.cache.clear()
    this.rev++
  }

  // one IndexedDB write per pause in typing, not per key
  persist() {
    clearTimeout(this.persistTimer)
    this.persistTimer = setTimeout(() => {
      const plain = Object.fromEntries(this.drafts)
      idb('readwrite', (store) => store.put(plain, this.key))
    }, 300)
  }

  // ------------------------------------------------------------ reading
  exists(path) {
    const draft = this.drafts.get(path)
    if (draft) return !draft.deleted
    return this.files.has(path)
  }

  list(prefix) {
    const found = new Set()
    for (const path of this.files.keys()) if (path.startsWith(prefix)) found.add(path)
    for (const [path, draft] of this.drafts) {
      if (!path.startsWith(prefix)) continue
      if (draft.deleted) found.delete(path)
      else found.add(path)
    }
    return [...found].sort()
  }

  async original(path) {
    if (!this.files.has(path)) return null
    if (!this.cache.has(path)) this.cache.set(path, this.backend.readText(path))
    try {
      return await this.cache.get(path)
    } catch (error) {
      this.cache.delete(path)
      throw error
    }
  }

  async text(path) {
    const draft = this.drafts.get(path)
    if (draft?.deleted) return null
    if (draft && 'text' in draft) return draft.text
    return this.original(path)
  }

  async json(path, fallback = {}) {
    const text = await this.text(path)
    return text ? JSON.parse(text) : structuredClone(fallback)
  }

  async entry(path) {
    const text = await this.text(path)
    return text == null ? null : parseEntry(text)
  }

  url(path) {
    const draft = this.drafts.get(path)
    if (draft?.blob) {
      if (!this.urls.has(path)) this.urls.set(path, URL.createObjectURL(draft.blob))
      return this.urls.get(path)
    }
    return this.backend.fileURL(path)
  }

  // ------------------------------------------------------------ writing
  async setText(path, text) {
    const original = this.files.has(path) ? await this.original(path).catch(() => null) : null
    // keep the file's own line endings so a one-word edit is a one-line change in git
    if (original?.includes('\r\n')) text = text.replace(/\r?\n/g, '\r\n')
    if (original !== null && original === text) this.drafts.delete(path)
    else this.drafts.set(path, { text })
    this.rev++
    this.persist()
  }

  setJSON(path, value) {
    return this.setText(path, JSON.stringify(value, null, 2) + '\n')
  }

  setEntry(path, meta, body) {
    return this.setText(path, serializeEntry(meta, body))
  }

  setBlob(path, blob) {
    if (this.urls.has(path)) URL.revokeObjectURL(this.urls.get(path))
    this.urls.delete(path)
    this.drafts.set(path, { blob })
    this.rev++
    this.persist()
  }

  remove(path) {
    if (this.files.has(path)) this.drafts.set(path, { deleted: true })
    else this.drafts.delete(path)
    this.rev++
    this.persist()
  }

  discard(path) {
    if (this.urls.has(path)) URL.revokeObjectURL(this.urls.get(path))
    this.urls.delete(path)
    this.drafts.delete(path)
    this.rev++
    this.persist()
  }

  /** Move the unpublished files of a new post to another folder (its address changed before publishing). */
  moveFolder(from, to) {
    for (const [path, draft] of [...this.drafts]) {
      if (!path.startsWith(from + '/') || this.files.has(path)) continue
      const target = to + path.slice(from.length)
      this.drafts.delete(path)
      this.drafts.set(target, draft)
      if (this.urls.has(path)) {
        this.urls.set(target, this.urls.get(path))
        this.urls.delete(path)
      }
    }
    this.rev++
    this.persist()
  }

  /**
   * Photos uploaded into a post and then taken out of it again (a photo row's ×) are
   * kept until publishing so undo can bring them back; whatever the post no longer
   * names is dropped here instead of being published as a stray file.
   */
  dropStrayUploads() {
    for (const [path, draft] of [...this.drafts]) {
      if (!draft.blob || this.files.has(path)) continue
      const match = path.match(/^(content\/.+)\/([^/]+)$/)
      if (!match) continue
      const index = `${match[1]}/index.md`
      if (!this.files.has(index) && !this.drafts.has(index)) continue // not a post folder
      const text = this.drafts.get(index)?.text
      if (text == null || !text.includes(match[2])) this.discard(path)
    }
  }

  discardAll() {
    for (const path of [...this.drafts.keys()]) this.discard(path)
  }

  // ------------------------------------------------------- field access
  async getField(target) {
    const { path, field, type } = resolveTarget(target)
    if (type === 'json') return getPath(await this.json(path), field)
    const entry = await this.entry(path)
    return entry ? getPath(entry.meta, field) : undefined
  }

  async setField(target, value) {
    const { path, field, type } = resolveTarget(target)
    if (type === 'json') return this.setJSON(path, setPath(await this.json(path), field, value))
    const entry = await this.entry(path)
    return this.setEntry(path, setPath(entry.meta, field, value), entry.body)
  }

  // ------------------------------------------------------------ publish
  changes() {
    void this.rev
    return [...this.drafts].map(([path, draft]) => ({
      path,
      kind: draft.deleted ? 'deleted' : this.files.has(path) ? 'modified' : 'added',
      binary: Boolean(draft.blob),
    }))
  }

  async publish(message) {
    const files = []
    const deletes = []
    for (const [path, draft] of this.drafts) {
      if (draft.deleted) deletes.push(path)
      else files.push(draft.blob ? { path, blob: draft.blob } : { path, text: draft.text })
    }
    const result = await this.backend.commit({ message, files, deletes })
    const published = new Map(files.filter((file) => 'text' in file).map((file) => [file.path, file.text]))
    this.discardAll()
    await this.refresh()
    for (const [path, text] of published) this.cache.set(path, Promise.resolve(text))
    return result
  }
}
