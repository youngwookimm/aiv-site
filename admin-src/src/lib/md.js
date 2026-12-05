// Bridge between the site's Markdown (sitegen/markdown.py) and the live editor.
// The site turns a single line break inside a paragraph into <br>; CommonMark
// treats it as a space. So line breaks become explicit hard breaks while editing
// and plain line breaks again when saving, and the editor shows what the site shows.

const FENCE = /^\s{0,3}(```+|~~~+)/
const BLOCK_START = /^\s*(#{1,6}\s|>|[-*+]\s|\d{1,3}[.)]\s|!\[|<figure|```|~~~|\||(?:[-*_]\s*){3,}$)/
const FIGURE = /<figure>\s*<img\s+src="([^"]+)"(?:\s+alt="([^"]*)")?(?:\s+title="([^"]*)")?\s*\/?>\s*(?:<figcaption>([\s\S]*?)<\/figcaption>\s*)?<\/figure>/g

function unescapeHTML(text) {
  return text.replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&')
}

function mapOutsideCode(text, fn) {
  const lines = text.split('\n')
  let fence = null
  return lines.map((line, index) => {
    const match = line.match(FENCE)
    if (fence) {
      if (match && line.trim().startsWith(fence)) fence = null
      return line
    }
    if (match) {
      fence = match[1]
      return line
    }
    return fn(line, index, lines)
  }).join('\n')
}

// inline code spans are left alone
function mapOutsideInlineCode(line, fn) {
  return line.split(/(`+[^`]*`+)/).map((part, index) => (index % 2 ? part : fn(part))).join('')
}

// The site only knows ~~strike~~; the editor (GFM) also reads a single ~ as strike,
// which would turn "16~17일 ... 60~70cm" into struck-through text.
const escapeTilde = (text) => text.replace(/(?<![~\\])~(?!~)/g, '\\~')
const unescapeTilde = (text) => text.replace(/(?<!~)\\~(?![~\\])/g, '~')

export function toEditor(markdown) {
  let text = (markdown || '').replace(/\r\n?/g, '\n')
  text = text.replace(FIGURE, (_, src, alt = '', title = '', caption = '') => {
    const label = unescapeHTML(caption || title || '').replace(/"/g, "'")
    return `![${unescapeHTML(alt)}](${unescapeHTML(src)}${label ? ` "${label}"` : ''})`
  })
  return mapOutsideCode(text, (line, index, lines) => {
    const next = lines[index + 1]
    const isText = (value) => value != null && value.trim() !== '' && !BLOCK_START.test(value) && !FENCE.test(value)
    const escaped = mapOutsideInlineCode(line, escapeTilde)
    if (isText(line) && isText(next) && !/\\$|\s{2}$/.test(line)) return escaped + '\\'
    return escaped
  })
}

export function fromEditor(markdown) {
  let text = (markdown || '').replace(/\r\n?/g, '\n')
  // the editor writes valid Markdown with its own habits; put back the way the site's files are written
  const tidy = (part) =>
    unescapeTilde(part)
      .replace(/\\\[([^\]\n]*)\](?!\()/g, '[$1]') // "\[대회명]" -> "[대회명]" when it is not a link
      .replace(/<(https?:\/\/[^\s<>]+)>/g, '$1') // <https://...> -> bare link
      .replace(/<br\s*\/?>/g, '\n') // a hard break the editor wrote as HTML (code keeps its own <br>)
  text = mapOutsideCode(text, (line) =>
    mapOutsideInlineCode(line.replace(/\\$/, '').replace(/ {2,}$/, ''), tidy).replace(/^(\s*)\* /, '$1- '),
  )
  return text.replace(/\n{3,}/g, '\n\n').trim()
}
