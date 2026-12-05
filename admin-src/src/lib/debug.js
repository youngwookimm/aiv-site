// Development build only: window.__aivRoundTrip() opens every post body in the
// editor and reports the ones whose Markdown would change without any edit.
import { Crepe } from '@milkdown/crepe'
import { crepeOptions } from './crepe.js'
import { fromEditor, toEditor } from './md.js'
import { app } from './app.svelte.js'
import { slugsOf } from './entries.js'
import { entryPath } from './schema.js'

async function roundTrip(markdown, allowCode) {
  const root = document.createElement('div')
  root.style.cssText = 'position:fixed;left:-9999px;top:0;width:600px'
  document.body.append(root)
  const crepe = new Crepe({ root, defaultValue: toEditor(markdown), ...crepeOptions({ allowCode, upload: async () => '', proxyDomURL: (url) => url }) })
  await crepe.create()
  const out = fromEditor(crepe.getMarkdown())
  crepe.destroy()
  root.remove()
  return out
}

window.__aivRoundTrip = async () => {
  const report = []
  for (const collection of app.schema.collections) {
    for (const slug of slugsOf(collection)) {
      const entry = await app.repo.entry(entryPath(collection, slug))
      if (!entry?.body?.trim()) continue
      const before = entry.body.replace(/\r\n?/g, '\n').trim()
      const after = await roundTrip(before, collection.name === 'blog')
      if (after !== before) {
        const a = before.split('\n')
        const b = after.split('\n')
        const lines = []
        for (let i = 0; i < Math.max(a.length, b.length); i++) if (a[i] !== b[i]) lines.push({ i, before: a[i], after: b[i] })
        report.push({ path: `${collection.name}/${slug}`, lines: lines.slice(0, 12), count: lines.length })
      }
    }
  }
  return report
}
