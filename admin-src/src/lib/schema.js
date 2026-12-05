// The editing schema lives in admin/config.yml (collections, settings files,
// field labels, hints). This module turns it into what the views need.
import { load as loadYAML } from 'js-yaml'

const ICONS = { activity: 'car', projects: 'flag', blog: 'pen', seminars: 'slides', news: 'bell', recruit: 'users' }

export async function loadSchema() {
  const response = await fetch('config.yml', { cache: 'no-store' })
  if (!response.ok) throw new Error('편집 설정(config.yml)을 불러오지 못했습니다.')
  const config = loadYAML(await response.text())
  const collections = config.collections.filter((item) => item.folder).map((item) => ({ ...item, icon: ICONS[item.name] || 'file' }))
  const site = config.collections.find((item) => item.files)
  const settings = (site?.files || []).map((item) => ({ ...item, key: item.file.replace(/^content\//, '').replace(/\.json$/, '') }))
  return { config, collections, settings, backend: config.backend }
}

/** Collection that a content path belongs to, e.g. content/activity/x/index.md -> activity */
export function collectionOf(schema, path) {
  return schema.collections.find((item) => path.startsWith(item.folder + '/'))
}

export function settingOf(schema, key) {
  return schema.settings.find((item) => item.key === key || item.file === key)
}

export function entryPath(collection, slug) {
  return `${collection.folder}/${slug}/index.md`
}

export function entryPage(collection, slug) {
  return (collection.preview_path || '').replace('{{slug}}', slug)
}

/** Field definitions by name for a collection or a settings file. */
export function fieldMap(fields) {
  return Object.fromEntries((fields || []).map((field) => [field.name, field]))
}

/** Where uploaded images of a settings file go, as a repository folder. */
export function mediaFolder(setting) {
  const folder = setting?.media_folder || '/content/images'
  return folder.replace(/^\//, '')
}

/** Human label of a content path, for the list of changes. */
export function describePath(schema, path) {
  const collection = collectionOf(schema, path)
  if (collection) {
    const rest = path.slice(collection.folder.length + 1)
    const [slug, ...file] = rest.split('/')
    return { group: collection.label, name: slug, file: file.join('/'), collection, slug }
  }
  const setting = schema.settings.find((item) => item.file === path)
  if (setting) return { group: '사이트 정보', name: setting.label, file: '', setting }
  const name = path.replace(/^content\//, '')
  return { group: '파일', name, file: '' }
}

/**
 * Problems that would break the site or the build, checked before publishing:
 * an empty title or date, a value that does not match the field's pattern, a list below its minimum.
 * Returns [{ label, message }].
 */
// widgets whose empty value is a real gap (a switch is never "empty"; lists have their own minimum)
const MUST_FILL = new Set(['string', 'text', 'image', 'number', 'select', 'datetime'])

export function validate(fields, value, prefix = '') {
  const problems = []
  for (const field of fields || []) {
    const current = value?.[field.name]
    const label = prefix + field.label
    const empty = current == null || (typeof current === 'string' && !current.trim()) || (Array.isArray(current) && !current.length)
    if (field.required !== false && empty && (field.name === 'title' || MUST_FILL.has(field.widget || 'string'))) {
      problems.push({ label, message: '비어 있습니다.' })
    }
    if (field.pattern && typeof current === 'string' && current) {
      const [source, message] = Array.isArray(field.pattern) ? field.pattern : [field.pattern, '형식이 올바르지 않습니다.']
      if (!new RegExp(source).test(current)) problems.push({ label, message })
    }
    if (field.widget === 'list') {
      const list = Array.isArray(current) ? current : []
      if (field.min != null && list.length < field.min) problems.push({ label, message: `최소 ${field.min}개가 필요합니다.` })
      if (field.fields) list.forEach((item, index) => problems.push(...validate(field.fields, item, `${label} ${index + 1}번 · `)))
    }
    if (field.widget === 'object' && field.fields) problems.push(...validate(field.fields, current || {}, `${label} · `))
  }
  // an end date before the start date
  const names = new Set((fields || []).map((field) => field.name))
  if (names.has('date') && names.has('end') && value?.date && value?.end && String(value.end).slice(0, 10) < String(value.date).slice(0, 10)) {
    const end = fields.find((field) => field.name === 'end')
    problems.push({ label: prefix + end.label, message: '시작일보다 앞섭니다.' })
  }
  return problems
}
