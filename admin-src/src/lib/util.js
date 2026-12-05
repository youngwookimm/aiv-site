// Small helpers shared by the editor views.

/** Value at a dotted path such as "slides.0.alt" (numbers index arrays). */
export function getPath(object, path) {
  if (!path) return object
  return path.split('.').reduce((value, key) => (value == null ? undefined : value[key]), object)
}

/** Copy of object with the value at path replaced (creates objects/arrays on the way). */
export function setPath(object, path, value) {
  if (!path) return value
  const [key, ...rest] = path.split('.')
  const index = /^\d+$/.test(key) ? Number(key) : key
  const base = Array.isArray(object) ? [...object] : { ...(object || {}) }
  const next = base[index] ?? (/^\d+$/.test(rest[0] || '') ? [] : {})
  base[index] = rest.length ? setPath(next, rest.join('.'), value) : value
  return base
}

export function clone(value) {
  return value === undefined ? undefined : JSON.parse(JSON.stringify(value))
}

export function equal(a, b) {
  return JSON.stringify(a) === JSON.stringify(b)
}

/** Split an entry file (JSON front matter, then Markdown) into meta and body. */
export function parseEntry(text) {
  const source = text.replace(/^﻿/, '').trimStart()
  if (!source.startsWith('{')) return { meta: {}, body: source }
  // find the end of the first JSON object (strings may contain braces)
  let depth = 0
  let inString = false
  for (let i = 0; i < source.length; i++) {
    const char = source[i]
    if (inString) {
      if (char === '\\') i++
      else if (char === '"') inString = false
    } else if (char === '"') inString = true
    else if (char === '{') depth++
    else if (char === '}' && --depth === 0) {
      // CRLF files read the same as LF ones, so the editor never sees its own save as a change
      return { meta: JSON.parse(source.slice(0, i + 1)), body: source.slice(i + 1).replace(/\r\n?/g, '\n').replace(/^\n+/, '').replace(/\s+$/, '') }
    }
  }
  throw new Error('글 머리말을 읽을 수 없습니다')
}

export function serializeEntry(meta, body) {
  const text = (body || '').replace(/\s+$/, '')
  return JSON.stringify(meta, null, 2) + '\n' + (text ? text + '\n' : '')
}

export function today() {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
}

export function shortId(length = 6) {
  const alphabet = 'abcdefghijkmnpqrstuvwxyz23456789'
  const bytes = crypto.getRandomValues(new Uint8Array(length))
  return Array.from(bytes, (byte) => alphabet[byte % alphabet.length]).join('')
}

export function formatDate(value) {
  if (!value) return ''
  const [year, month, day] = String(value).slice(0, 10).split('-')
  return year && month && day ? `${year}.${month}.${day}` : String(value)
}

/** Fill a Sveltia-style summary template like "{{date}} · {{title}}" or "{{fields.title}}". */
export function fillTemplate(template, values) {
  return template.replace(/\{\{\s*(?:fields\.)?([\w.]+)\s*\}\}/g, (_, key) => {
    const value = getPath(values, key)
    return value == null ? '' : String(value)
  }).replace(/^[\s·]+|[\s·]+$/g, '')
}

/** Delayed call with .flush() (run a pending call now) and .cancel() (drop it). */
export function debounce(fn, wait) {
  let timer = null
  let pending = null
  const run = () => {
    timer = null
    const args = pending
    pending = null
    return args ? fn(...args) : undefined
  }
  const debounced = (...args) => {
    pending = args
    clearTimeout(timer)
    timer = setTimeout(run, wait)
  }
  debounced.flush = () => {
    clearTimeout(timer)
    return run()
  }
  debounced.cancel = () => {
    clearTimeout(timer)
    timer = null
    pending = null
  }
  return debounced
}

export function plural(count, word) {
  return `${word} ${count}건`
}
