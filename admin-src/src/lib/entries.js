// Reading all entries of a collection (for lists and relation pickers).
import { app } from './app.svelte.js'
import { entryPath } from './schema.js'

async function pool(items, size, fn) {
  const results = new Array(items.length)
  let next = 0
  async function worker() {
    while (next < items.length) {
      const index = next++
      results[index] = await fn(items[index]).catch(() => null)
    }
  }
  await Promise.all(Array.from({ length: Math.min(size, items.length) }, worker))
  return results
}

export function slugsOf(collection) {
  return app.repo
    .list(collection.folder + '/')
    .filter((path) => path.endsWith('/index.md') && path.split('/').length === collection.folder.split('/').length + 2)
    .map((path) => path.slice(collection.folder.length + 1, -'/index.md'.length))
}

/** [{ slug, path, meta, body, folder }] sorted like the collection's default sort. */
export async function loadEntries(collection) {
  const slugs = slugsOf(collection)
  const found = await pool(slugs, 8, async (slug) => {
    const path = entryPath(collection, slug)
    const entry = await app.repo.entry(path)
    return entry && { slug, path, folder: `${collection.folder}/${slug}`, meta: entry.meta, body: entry.body }
  })
  const entries = found.filter(Boolean)
  const sort = collection.sortable_fields?.default || { field: 'date', direction: 'descending' }
  const direction = sort.direction === 'ascending' ? 1 : -1
  return entries.sort((a, b) => {
    const x = a.meta[sort.field] ?? ''
    const y = b.meta[sort.field] ?? ''
    if (x === y) return String(a.meta.title).localeCompare(String(b.meta.title), 'ko')
    return (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y))) * direction
  })
}

/** Image file name used as an entry's thumbnail (cover, then first photo). */
export function thumbnailOf(collection, meta) {
  const keys = [].concat(collection.thumbnail || ['cover', 'photos.*', 'gallery.*'])
  for (const key of keys) {
    if (key.endsWith('.*')) {
      const list = meta[key.slice(0, -2)]
      if (Array.isArray(list) && list.length) return list[0]
    } else if (meta[key]) return meta[key]
  }
  for (const key of ['cover', 'photos', 'gallery']) {
    const value = meta[key]
    if (Array.isArray(value) ? value.length : value) return Array.isArray(value) ? value[0] : value
  }
  return ''
}
