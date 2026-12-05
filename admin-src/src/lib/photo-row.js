// Photos side by side in a post, edited in place (Milkdown node + node view).
//
// In the file a row is image lines with no blank line between them; "{width=40%}"
// after an image keeps the share it was given by hand (sitegen/markdown.py reads the same):
//
//   ![alt](a.webp "caption"){width=58.2%}
//   ![alt](b.webp){width=41.8%}
//
// Without widths every photo takes a share equal to its aspect ratio, so the row
// has one height (the rule of Flickr's justified layout). Dragging the gap between
// two photos moves width from one to the other; double-clicking it evens the heights
// again. A lone photo can be narrowed from its sides. Photos are dragged by hand
// (pointer events, not HTML drag and drop) to another place in the row, beside a
// photo of another row, or between paragraphs to stand on their own.
import { $ctx, $nodeSchema, $prose, $remark, $view } from '@milkdown/kit/utils'
import { Plugin, PluginKey, NodeSelection } from '@milkdown/kit/prose/state'
import { Decoration, DecorationSet } from '@milkdown/kit/prose/view'
import { commandsCtx, editorViewCtx } from '@milkdown/kit/core'
import { clearTextInCurrentBlockCommand } from '@milkdown/kit/preset/commonmark'

export const MAX_PER_ROW = 4
const NODE = 'aiv-photo-row'
const MDAST = 'aivPhotoRow'
const WIDTH_ATTR = /^\s*\{\s*width\s*=\s*(\d{1,3}(?:\.\d+)?)%\s*\}/
const MIN_SHARE = 15 // percent of the row a photo keeps while resizing
const aspects = new Map() // src -> natural width / height, once loaded

export const photoRowConfig = $ctx({ upload: null, proxy: (url) => url }, 'aivPhotoRowConfig')

// ---------------------------------------------------------------- markdown
const stripRatio = (alt) => String(alt || '').replace(/(^|\|)\d+\.\d{2}$/, '').trim()
const round = (value) => Math.round(value * 10) / 10

function photosOf(paragraph) {
  const photos = []
  for (const child of paragraph.children || []) {
    if (child.type === 'image') {
      photos.push({ src: child.url || '', alt: stripRatio(child.alt), caption: child.title || '', width: null })
    } else if (child.type === 'text') {
      let rest = child.value || ''
      while (rest.trim()) {
        const match = rest.match(WIDTH_ATTR)
        if (!match || !photos.length) return null // real text next to the image: an inline image, left alone
        photos[photos.length - 1].width = Number(match[1])
        rest = rest.slice(match[0].length)
      }
    } else if (child.type !== 'break') return null
  }
  return photos.length ? photos : null
}

function chunk(photos) {
  const rows = []
  for (let i = 0; i < photos.length; i += MAX_PER_ROW) rows.push(photos.slice(i, i + MAX_PER_ROW))
  if (rows.length > 1) rows.forEach((row) => row.forEach((photo) => (photo.width = null)))
  return rows
}

// Only photos at the top level of the post become rows; one inside a list or a quote
// stays an ordinary image there.
function transform(tree) {
  if (!Array.isArray(tree.children)) return
  tree.children = tree.children.flatMap((child) => {
    if (child.type === 'image-block') {
      return [{ type: MDAST, photos: [{ src: child.url || '', alt: stripRatio(child.alt), caption: child.title || '', width: null }] }]
    }
    if (child.type === 'paragraph') {
      const photos = photosOf(child)
      if (photos) return chunk(photos).map((row) => ({ type: MDAST, photos: row }))
    }
    return [child]
  })
}

export function rowMarkdown(photos) {
  const many = photos.length > 1
  return photos
    .map((photo) => {
      const alt = String(photo.alt || '').replace(/[[\]\n]/g, ' ').trim()
      const caption = String(photo.caption || '').replace(/\n/g, ' ').replace(/"/g, "'").trim()
      const width = photo.width && (many || photo.width < 100) ? `{width=${round(photo.width)}%}` : ''
      return `![${alt}](${photo.src}${caption ? ` "${caption}"` : ''})${width}`
    })
    .join('\n')
}

const remarkPhotoRow = $remark('aivPhotoRowRemark', () => () => transform)

export const photoRowSchema = $nodeSchema(NODE, () => ({
  group: 'block',
  atom: true,
  selectable: true,
  draggable: true,
  isolating: true,
  marks: '',
  attrs: { photos: { default: [] } },
  parseDOM: [{ tag: `div[data-type="${NODE}"]`, getAttrs: (dom) => ({ photos: safeJSON(dom.getAttribute('data-photos')) }) }],
  toDOM: (node) => ['div', { 'data-type': NODE, 'data-photos': JSON.stringify(node.attrs.photos) }],
  parseMarkdown: {
    match: (node) => node.type === MDAST,
    runner: (state, node, type) => state.addNode(type, { photos: node.photos }),
  },
  toMarkdown: {
    match: (node) => node.type.name === NODE,
    // written as raw lines so nothing in them is escaped; md.js and the site read them back
    runner: (state, node) => state.addNode('html', undefined, rowMarkdown(node.attrs.photos)),
  },
}))

function safeJSON(text) {
  try {
    const value = JSON.parse(text || '[]')
    return Array.isArray(value) ? value : []
  } catch {
    return []
  }
}

// ------------------------------------------- other image blocks become rows
// The editor's own photo block (slash menu "사진", upload placeholder) and a pasted
// image alone in a paragraph turn into a one-photo row once they have a file.
const adoptImages = $prose(() => new Plugin({
  key: new PluginKey('aivAdoptImages'),
  appendTransaction: (transactions, _old, state) => {
    if (!transactions.some((tr) => tr.docChanged)) return null
    const rowType = state.schema.nodes[NODE]
    const found = []
    state.doc.forEach((node, pos) => {
      if (node.type.name === 'image-block' && node.attrs.src) {
        found.push({ pos, size: node.nodeSize, photo: { src: node.attrs.src, alt: stripRatio(node.attrs.alt), caption: node.attrs.caption || '', width: null } })
      } else if (node.type.name === 'paragraph' && node.childCount === 1 && node.firstChild.type.name === 'image' && node.firstChild.attrs.src) {
        const image = node.firstChild.attrs
        found.push({ pos, size: node.nodeSize, photo: { src: image.src, alt: stripRatio(image.alt), caption: image.title || '', width: null } })
      }
    })
    if (!found.length) return null
    const tr = state.tr
    for (const item of found.reverse()) tr.replaceWith(item.pos, item.pos + item.size, rowType.create({ photos: [item.photo] }))
    return tr
  },
}))

// ---------------------------------------------------------------- the view
const icon = {
  x: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6 6 18M6 6l12 12"/></svg>',
  grip: '<svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor"><circle cx="9" cy="6" r="1.6"/><circle cx="15" cy="6" r="1.6"/><circle cx="9" cy="12" r="1.6"/><circle cx="15" cy="12" r="1.6"/><circle cx="9" cy="18" r="1.6"/><circle cx="15" cy="18" r="1.6"/></svg>',
  text: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M17 6H3M21 12H3M15 18H3"/></svg>',
  plus: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
}

function el(tag, className, attrs = {}) {
  const element = document.createElement(tag)
  if (className) element.className = className
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, value)
  return element
}

class PhotoRowView {
  constructor(node, view, getPos, config) {
    this.node = node
    this.view = view
    this.getPos = getPos
    this.config = config
    this.dom = el('div', 'aiv-row', { 'data-type': NODE, contenteditable: 'false' })
    this.dom.aivRow = this
    this.captioning = new Set() // photos whose empty caption box was opened
    this.dom.addEventListener('dragstart', (event) => event.preventDefault())
    // captions refit and narrow photos move their tools below when the column changes width
    this.resize = new ResizeObserver(() => this.fit())
    this.resize.observe(this.dom)
    // photo files dropped on a row join it beside the photo they land on
    const fileMarker = el('div', 'aiv-drop-marker')
    const hideMarker = () => fileMarker.remove()
    this.dom.addEventListener('dragover', (event) => {
      if (!hasImageFiles(event.dataTransfer) || !this.config.upload) return
      event.preventDefault()
      this.dom.classList.add('file-over')
      const figure = event.target instanceof Element ? event.target.closest('.aiv-photo') : null
      if (!figure) return hideMarker()
      const rect = figure.getBoundingClientRect()
      const image = figure.querySelector('.aiv-frame').getBoundingClientRect()
      const edge = event.clientX > rect.left + rect.width / 2 ? rect.right + 5 : rect.left - 5
      Object.assign(fileMarker.style, { left: `${edge - 2}px`, top: `${image.top}px`, width: '4px', height: `${image.height}px` })
      if (!fileMarker.isConnected) document.body.append(fileMarker)
    })
    this.dom.addEventListener('dragleave', (event) => {
      if (this.dom.contains(event.relatedTarget)) return
      this.dom.classList.remove('file-over')
      hideMarker()
    })
    this.dom.addEventListener('drop', (event) => {
      this.dom.classList.remove('file-over')
      hideMarker()
      const files = [...(event.dataTransfer?.files || [])].filter((file) => /^image\//.test(file.type) || /\.hei[cf]$/i.test(file.name))
      if (!files.length || !this.config.upload) return
      event.preventDefault()
      const figure = event.target instanceof Element ? event.target.closest('.aiv-photo') : null
      let at = this.photos.length
      if (figure) {
        const rect = figure.getBoundingClientRect()
        at = Number(figure.dataset.index) + (event.clientX > rect.left + rect.width / 2 ? 1 : 0)
      }
      this.addFiles(files, at)
    })
    this.render()
  }

  get photos() {
    return this.node.attrs.photos || []
  }

  // ------------------------------------------------------------ drawing
  fit() {
    for (const figure of this.dom.querySelectorAll(':scope > .aiv-photo')) {
      figure.classList.toggle('narrow', figure.getBoundingClientRect().width < 150)
      const box = figure.querySelector('.aiv-caption')
      if (box) {
        box.style.height = 'auto'
        box.style.height = box.scrollHeight + 'px'
      }
    }
  }

  /** Size every photo for the given shares (percent, or null for none set by hand).
   * No shares: each photo grows with its aspect ratio, so all have one height.
   * Shares: each photo is cropped to the height the row has without them (as on the site). */
  layout(shares = this.photos.map((photo) => photo.width)) {
    const figures = [...this.dom.querySelectorAll(':scope > .aiv-photo')]
    if (figures.length === 1) {
      const width = shares[0] && shares[0] < 100 ? shares[0] : 100
      figures[0].style.flex = `0 0 ${width}%`
      figures[0].querySelector('.aiv-frame').style.aspectRatio = ''
      return
    }
    const ratios = this.photos.map((photo) => aspects.get(photo.src) || 1.5)
    const total = ratios.reduce((sum, ratio) => sum + ratio, 0)
    const set = shares.every(Boolean)
    figures.forEach((figure, i) => {
      figure.style.flex = `${set ? shares[i] : ratios[i]} 1 0`
      const frame = figure.querySelector('.aiv-frame')
      frame.style.aspectRatio = set ? String((shares[i] / 100) * total) : ''
      frame.classList.toggle('crop', set)
    })
  }

  render() {
    const photos = this.photos
    const single = photos.length === 1
    this.dom.textContent = ''
    this.dom.classList.toggle('single', single)
    photos.forEach((photo, index) => {
      const figure = el('figure', 'aiv-photo' + (this.active === index ? ' active' : ''), { 'data-index': String(index) })

      const frame = el('div', 'aiv-frame')
      const image = el('img', '', { alt: photo.alt || '', draggable: 'false' })
      image.src = this.config.proxy(photo.src)
      image.addEventListener('load', () => {
        if (!image.naturalHeight) return
        const ratio = image.naturalWidth / image.naturalHeight
        const known = aspects.get(photo.src)
        aspects.set(photo.src, ratio)
        if (known !== ratio && !this.dom.classList.contains('resizing')) this.layout()
      })
      image.addEventListener('pointerdown', (event) => this.pressPhoto(event, index))
      // a finger tap selects the row, which shows its tools on a touch screen
      image.addEventListener('click', () => this.lastPointer === 'touch' && this.activate(index))
      frame.append(image)

      const tools = el('div', 'aiv-tools')
      const captionButton = el('button', 'aiv-tool', { type: 'button', title: '사진 설명 쓰기', 'aria-label': '사진 설명 쓰기' })
      captionButton.innerHTML = icon.text + '<span>설명</span>'
      captionButton.addEventListener('click', () => this.openCaption(index))
      const grip = el('button', 'aiv-tool aiv-grip', { type: 'button', title: '끌어서 옮기기 (다른 사진 옆에 놓으면 한 줄이 됩니다)', 'aria-label': '끌어서 옮기기' })
      grip.innerHTML = icon.grip
      grip.addEventListener('pointerdown', (event) => this.pressPhoto(event, index, true))
      const remove = el('button', 'aiv-tool', { type: 'button', title: '이 사진 빼기', 'aria-label': '이 사진 빼기' })
      remove.innerHTML = icon.x
      remove.addEventListener('click', () => this.removePhoto(index))
      tools.append(captionButton, grip)
      if (photos.length < MAX_PER_ROW && this.config.upload) {
        const add = el('button', 'aiv-tool', { type: 'button', title: '이 사진 옆에 사진 더하기', 'aria-label': '이 사진 옆에 사진 더하기' })
        add.innerHTML = icon.plus
        add.addEventListener('click', () => this.pickFiles(index + 1))
        tools.append(add)
      }
      tools.append(remove)
      frame.append(tools)

      // resize handles: the gap after each photo but the last; both sides of a lone photo
      if (single) {
        for (const side of ['left', 'right']) {
          const handle = el('span', `aiv-handle aiv-side ${side}`, { title: '끌어서 사진 폭 조절 · 두 번 누르면 원래 폭' })
          handle.addEventListener('pointerdown', (event) => this.resizeSingle(event, side))
          handle.addEventListener('dblclick', () => this.setPhotos(photos.map((item) => ({ ...item, width: null }))))
          frame.append(handle)
        }
      } else if (index < photos.length - 1) {
        const handle = el('span', 'aiv-handle aiv-gap', { title: '끌어서 두 사진의 폭 조절 · 두 번 누르면 높이 맞춤' })
        handle.addEventListener('pointerdown', (event) => this.resizeGap(event, index))
        handle.addEventListener('dblclick', () => this.setPhotos(photos.map((item) => ({ ...item, width: null }))))
        figure.append(handle)
      }

      figure.append(frame)
      if (photo.caption || this.captioning.has(index)) figure.append(this.captionBox(photo, index))
      this.dom.append(figure)
    })
    this.layout()
  }

  captionBox(photo, index) {
    const box = el('textarea', 'aiv-caption', { rows: '1', placeholder: '사진 설명 (사진 아래에 보입니다)', 'aria-label': '사진 설명' })
    box.value = photo.caption || ''
    let original = box.value
    box.addEventListener('focus', () => (original = this.photos[index]?.caption || ''))
    const fit = () => {
      box.style.height = 'auto'
      box.style.height = box.scrollHeight + 'px'
    }
    requestAnimationFrame(fit)
    let timer = null
    const commit = () => {
      clearTimeout(timer)
      const value = box.value.replace(/\s*\n\s*/g, ' ')
      const current = this.photos[index]
      if (!current || current.caption === value) return
      // alt text that only repeated the caption follows it
      const alt = !current.alt || current.alt === current.caption ? value : current.alt
      this.setPhotos(this.photos.map((item, i) => (i === index ? { ...item, caption: value, alt } : item)), { keepView: true })
    }
    box.addEventListener('input', () => {
      fit()
      clearTimeout(timer)
      timer = setTimeout(commit, 400)
    })
    box.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' && !event.isComposing) {
        event.preventDefault()
        box.blur()
      }
      if (event.key === 'Escape') {
        // Esc puts back what was there before
        event.preventDefault()
        event.stopPropagation()
        box.value = original
        box.blur()
      }
    })
    box.addEventListener('blur', () => {
      commit()
      if (!box.value.trim()) {
        this.captioning.delete(index)
        this.render()
      }
    })
    return box
  }

  openCaption(index) {
    this.captioning.add(index)
    this.render()
    this.dom.querySelector(`.aiv-photo[data-index="${index}"] .aiv-caption`)?.focus()
  }

  // ------------------------------------------------------------ editing
  setPhotos(photos, { keepView = false } = {}) {
    const pos = this.getPos()
    if (pos == null) return
    this.keepView = keepView
    const tr = photos.length
      ? this.view.state.tr.setNodeMarkup(pos, undefined, { photos })
      : this.view.state.tr.delete(pos, pos + this.node.nodeSize)
    this.view.dispatch(tr)
    this.keepView = false
  }

  removePhoto(index) {
    const rest = this.photos.filter((_, i) => i !== index)
    this.captioning.clear()
    this.setPhotos(rest.map((photo) => ({ ...photo, width: null })))
  }

  pickFiles(at) {
    const input = el('input', '', { type: 'file', accept: 'image/*,.heic,.heif', multiple: '' })
    input.addEventListener('change', () => this.addFiles([...input.files], at))
    input.click()
  }

  async addFiles(files, at = this.photos.length) {
    if (!files.length || !this.config.upload) return
    this.dom.classList.add('busy')
    this.dom.dataset.busy = `사진 ${files.length}장 올리는 중…`
    const added = []
    for (const file of files) {
      try {
        const src = await this.config.upload(file)
        if (src) added.push({ src, alt: '', caption: '', width: null })
      } catch {
        /* the upload already showed why */
      }
    }
    this.dom.classList.remove('busy')
    if (!added.length) return
    const pos = this.getPos()
    if (pos == null) return
    const current = this.view.state.doc.nodeAt(pos)
    const photos = [...current.attrs.photos]
    photos.splice(at, 0, ...added)
    const rows = chunk(photos.map((photo) => ({ ...photo, width: null })))
    const type = current.type
    const tr = this.view.state.tr.replaceWith(pos, pos + current.nodeSize, rows.map((row) => type.create({ photos: row })))
    this.view.dispatch(tr)
  }

  /** Select the row with this photo as the one whose tools a touch screen shows. */
  activate(index) {
    this.active = index
    this.dom.querySelectorAll(':scope > .aiv-photo').forEach((figure, i) => figure.classList.toggle('active', i === index))
    this.select()
  }

  select() {
    const pos = this.getPos()
    if (pos == null) return
    this.view.dispatch(this.view.state.tr.setSelection(NodeSelection.create(this.view.state.doc, pos)))
    this.view.focus()
  }

  // ------------------------------------------------------------ resizing
  resizeGap(event, index) {
    event.preventDefault()
    event.stopPropagation()
    const figures = [...this.dom.querySelectorAll(':scope > .aiv-photo')]
    const widths = figures.map((figure) => figure.getBoundingClientRect().width)
    const pair = widths[index] + widths[index + 1]
    const total = widths.reduce((sum, width) => sum + width, 0)
    const min = (total * MIN_SHARE) / 100
    const startLeft = widths[index]
    let moved = false
    const sharesOf = () => {
      const shares = widths.map((width) => round((width / total) * 100))
      shares[shares.length - 1] = round(100 - shares.slice(0, -1).reduce((sum, share) => sum + share, 0))
      return shares
    }
    const startX = event.clientX
    const handle = event.currentTarget
    handle.setPointerCapture(event.pointerId)
    this.dom.classList.add('resizing')
    const move = (moveEvent) => {
      if (!moved && Math.abs(moveEvent.clientX - startX) < 2) return
      moved = true
      const left = Math.min(pair - min, Math.max(min, startLeft + moveEvent.clientX - startX))
      widths[index] = left
      widths[index + 1] = pair - left
      this.layout(sharesOf())
    }
    const up = () => {
      handle.removeEventListener('pointermove', move)
      handle.removeEventListener('pointerup', up)
      handle.removeEventListener('pointercancel', up)
      this.dom.classList.remove('resizing')
      if (!moved) return // a click (or the first half of a double-click) changes nothing
      const shares = sharesOf()
      this.setPhotos(this.photos.map((photo, i) => ({ ...photo, width: shares[i] })))
    }
    handle.addEventListener('pointermove', move)
    handle.addEventListener('pointerup', up)
    handle.addEventListener('pointercancel', up)
  }

  resizeSingle(event, side) {
    event.preventDefault()
    event.stopPropagation()
    const figure = this.dom.querySelector(':scope > .aiv-photo')
    const rowWidth = this.dom.getBoundingClientRect().width
    const start = this.photos[0].width && this.photos[0].width < 100 ? this.photos[0].width : 100
    const startX = event.clientX
    const handle = event.currentTarget
    handle.setPointerCapture(event.pointerId)
    this.dom.classList.add('resizing')
    let width = start
    let moved = false
    const move = (moveEvent) => {
      if (!moved && Math.abs(moveEvent.clientX - startX) < 2) return
      moved = true
      // the photo stays centred, so each side moves half of the change
      const delta = ((moveEvent.clientX - startX) * (side === 'right' ? 2 : -2) * 100) / rowWidth
      width = Math.min(100, Math.max(25, start + delta))
      figure.style.flex = `0 0 ${width}%`
    }
    const up = () => {
      handle.removeEventListener('pointermove', move)
      handle.removeEventListener('pointerup', up)
      handle.removeEventListener('pointercancel', up)
      this.dom.classList.remove('resizing')
      if (!moved) return
      const value = width >= 99 ? null : round(width)
      this.setPhotos([{ ...this.photos[0], width: value }])
    }
    handle.addEventListener('pointermove', move)
    handle.addEventListener('pointerup', up)
    handle.addEventListener('pointercancel', up)
  }

  // ------------------------------------------------------------ moving
  // Press on a photo: a click selects the row, a drag moves the photo.
  pressPhoto(event, index, fromGrip = false) {
    this.lastPointer = event.pointerType
    if (event.button !== 0) return
    // on touch screens only the grip drags, so a finger on a photo still scrolls the page
    if (event.pointerType === 'touch' && !fromGrip) return
    event.preventDefault()
    event.stopPropagation()
    const startX = event.clientX
    const startY = event.clientY
    const source = event.currentTarget
    source.setPointerCapture(event.pointerId)
    let drag = null
    const move = (moveEvent) => {
      if (!drag) {
        if (Math.hypot(moveEvent.clientX - startX, moveEvent.clientY - startY) < 6) return
        drag = this.startDrag(index)
      }
      drag.move(moveEvent.clientX, moveEvent.clientY)
    }
    const end = (endEvent) => {
      source.removeEventListener('pointermove', move)
      source.removeEventListener('pointerup', end)
      source.removeEventListener('pointercancel', end)
      document.removeEventListener('keydown', cancel, true)
      if (drag) drag.finish(endEvent.type === 'pointerup')
      else if (!fromGrip) this.activate(index)
    }
    const cancel = (keyEvent) => {
      if (keyEvent.key !== 'Escape' || !drag) return
      keyEvent.preventDefault()
      drag.finish(false)
      drag = { move() {}, finish() {} }
    }
    source.addEventListener('pointermove', move)
    source.addEventListener('pointerup', end)
    source.addEventListener('pointercancel', end)
    document.addEventListener('keydown', cancel, true)
  }

  startDrag(index) {
    const view = this.view
    const photo = this.photos[index]
    const figure = this.dom.querySelector(`.aiv-photo[data-index="${index}"]`)
    figure?.classList.add('aiv-dragging')
    const ghost = el('div', 'aiv-ghost')
    const ghostImage = el('img', '', { alt: '' })
    ghostImage.src = this.config.proxy(photo.src)
    ghost.append(ghostImage)
    const marker = el('div', 'aiv-drop-marker')
    document.body.append(ghost, marker)
    document.body.classList.add('aiv-moving-photo')
    let target = null
    let last = null
    let frame = 0
    const scroller = scrollParent(view.dom)

    const place = (x, y) => {
      last = { x, y }
      ghost.style.transform = `translate(${x + 12}px, ${y + 12}px)`
      target = this.dropTarget(x, y, index)
      if (!target) {
        marker.hidden = true
        return
      }
      marker.hidden = false
      Object.assign(marker.style, target.marker)
      marker.classList.toggle('vertical', target.kind === 'row')
    }

    // near the top or bottom edge the page scrolls by itself, so a photo can travel
    // to a row that is off screen (Notion does the same)
    const EDGE = 80
    const tick = () => {
      frame = requestAnimationFrame(tick)
      if (!last) return
      const box = scroller === document.scrollingElement ? { top: 0, bottom: innerHeight } : scroller.getBoundingClientRect()
      const top = Math.max(box.top, 0)
      const bottom = Math.min(box.bottom, innerHeight)
      let speed = 0
      if (last.y < top + EDGE) speed = -Math.ceil(((top + EDGE - last.y) / EDGE) * 18)
      else if (last.y > bottom - EDGE) speed = Math.ceil(((last.y - (bottom - EDGE)) / EDGE) * 18)
      if (!speed) return
      const before = scroller.scrollTop
      scroller.scrollTop += speed
      if (scroller.scrollTop !== before) place(last.x, last.y)
    }
    frame = requestAnimationFrame(tick)

    return {
      move: place,
      finish: (drop) => {
        cancelAnimationFrame(frame)
        ghost.remove()
        marker.remove()
        document.body.classList.remove('aiv-moving-photo')
        figure?.classList.remove('aiv-dragging')
        if (drop && target) movePhoto(view, this, index, target)
      },
    }
  }

  dropTarget(x, y, from) {
    const view = this.view
    const hit = document.elementFromPoint(x, y)
    if (!hit || !view.dom.contains(hit)) return null
    const figure = hit.closest('.aiv-photo')
    const rowDom = figure?.closest('.aiv-row')
    if (figure && rowDom?.aivRow) {
      const row = rowDom.aivRow
      const rect = figure.getBoundingClientRect()
      const at = Number(figure.dataset.index) + (x > rect.left + rect.width / 2 ? 1 : 0)
      if (row !== this && row.photos.length >= MAX_PER_ROW) return null // full row
      if (row === this && (at === from || at === from + 1)) return null // where it already is
      const image = figure.querySelector('.aiv-frame').getBoundingClientRect()
      const edge = at > Number(figure.dataset.index) ? rect.right + 5 : rect.left - 5
      return {
        kind: 'row',
        row,
        at,
        marker: { left: `${edge - 2}px`, top: `${image.top}px`, width: '4px', height: `${image.height}px` },
      }
    }
    // between blocks: the photo stands on its own there (a lone photo next to itself goes nowhere)
    const gap = blockGap(view, y)
    const own = this.getPos()
    if (gap && this.photos.length === 1 && (gap.pos === own || gap.pos === own + this.node.nodeSize)) return null
    return gap
  }

  // ------------------------------------------------------------ PM hooks
  update(node) {
    if (node.type !== this.node.type) return false
    if (node === this.node || node.attrs.photos === this.node.attrs.photos) return true
    const typing = this.dom.contains(document.activeElement) && document.activeElement.classList.contains('aiv-caption')
    this.node = node
    // a caption being typed stays as it is; anything else (undo, a move) is drawn again,
    // and an empty caption box opened before is closed since its photo may have moved
    if (!(this.keepView || typing)) {
      this.captioning.clear()
      this.render()
    }
    return true
  }

  selectNode() {
    this.dom.classList.add('selected')
  }

  deselectNode() {
    this.dom.classList.remove('selected')
  }

  stopEvent(event) {
    // the editor leaves this block's own controls alone (typing a caption, pressing a button)
    const target = event.target
    if (!(target instanceof Element)) return false
    if (target.closest('.aiv-caption, .aiv-tool, .aiv-handle')) return true
    // presses and drags anywhere in the row are the row's own: a gap or the toolbar's
    // padding must not start the editor's drag of the whole row
    if (/^(pointerdown|mousedown|dragstart|drag)$/.test(event.type)) return true
    if (event.type === 'drop' || event.type === 'dragover' || event.type === 'dragenter') return Boolean(event.dataTransfer?.types?.includes('Files'))
    return false
  }

  ignoreMutation() {
    return true
  }

  destroy() {
    this.resize.disconnect()
    this.dom.aivRow = null
  }
}

/** The gap between top-level blocks nearest to height y: where a photo dropped there goes. */
function blockGap(view, y) {
  let best = null
  view.state.doc.forEach((node, offset) => {
    const dom = view.nodeDOM(offset)
    if (!(dom instanceof HTMLElement)) return
    const rect = dom.getBoundingClientRect()
    const distance = y < rect.top ? rect.top - y : y > rect.bottom ? y - rect.bottom : 0
    if (!best || distance < best.distance) best = { node, offset, rect, distance }
  })
  if (!best) return null
  const before = y < best.rect.top + best.rect.height / 2
  const pos = before ? best.offset : best.offset + best.node.nodeSize
  const line = before ? best.rect.top - 4 : best.rect.bottom + 4
  const area = view.dom.getBoundingClientRect()
  return {
    kind: 'block',
    pos,
    marker: { left: `${area.left}px`, top: `${line - 2}px`, width: `${area.width}px`, height: '4px' },
  }
}

/** True when a drag carries at least one photo file (HEIC files may come with no type). */
function hasImageFiles(dataTransfer) {
  if (!dataTransfer?.types?.includes('Files')) return false
  const items = [...(dataTransfer.items || [])].filter((item) => item.kind === 'file')
  return !items.length || items.some((item) => !item.type || item.type.startsWith('image/'))
}

function scrollParent(node) {
  for (let element = node.parentElement; element; element = element.parentElement) {
    const { overflowY } = getComputedStyle(element)
    if (/(auto|scroll)/.test(overflowY) && element.scrollHeight > element.clientHeight) return element
  }
  return document.scrollingElement || document.documentElement
}

/** Take photo `index` out of `source` and put it at `target` in one undoable step. */
function movePhoto(view, source, index, target) {
  const sourcePos = source.getPos()
  if (sourcePos == null) return
  const state = view.state
  const sourceNode = state.doc.nodeAt(sourcePos)
  const photos = [...sourceNode.attrs.photos]
  const [photo] = photos.splice(index, 1)
  const type = sourceNode.type
  const tr = state.tr

  if (target.kind === 'row' && target.row === source) {
    let at = target.at
    if (at > index) at -= 1
    if (at === index) return
    photos.splice(at, 0, photo) // shares travel with their photos
    view.dispatch(tr.setNodeMarkup(sourcePos, undefined, { photos }))
    return
  }
  if (target.kind === 'block' && photos.length === 0 && (target.pos === sourcePos || target.pos === sourcePos + sourceNode.nodeSize)) return

  // what stays behind evens out again; a row left empty goes away
  if (photos.length) tr.setNodeMarkup(sourcePos, undefined, { photos: photos.map((item) => ({ ...item, width: null })) })
  else tr.delete(sourcePos, sourcePos + sourceNode.nodeSize)

  const moved = { ...photo, width: null }
  if (target.kind === 'row') {
    const targetPos = tr.mapping.map(target.row.getPos())
    const targetNode = tr.doc.nodeAt(targetPos)
    if (!targetNode || targetNode.type !== type) return
    const list = [...targetNode.attrs.photos]
    list.splice(target.at, 0, moved)
    tr.setNodeMarkup(targetPos, undefined, { photos: list.map((item) => ({ ...item, width: null })) })
  } else {
    tr.insert(tr.mapping.map(target.pos), type.create({ photos: [moved] }))
  }
  view.dispatch(tr.scrollIntoView())
}

const photoRowView = $view(photoRowSchema.node, (ctx) => (node, view, getPos) => new PhotoRowView(node, view, getPos, ctx.get(photoRowConfig.key)))

/** Slash menu item: pick several photos and put them in one row (four or more wrap to the next row). */
export function insertPhotoRow(ctx) {
  const config = ctx.get(photoRowConfig.key)
  const view = ctx.get(editorViewCtx)
  if (!config.upload) return
  ctx.get(commandsCtx).call(clearTextInCurrentBlockCommand.key) // the "/" typed to open the menu
  const input = el('input', '', { type: 'file', accept: 'image/*,.heic,.heif', multiple: '' })
  input.addEventListener('change', async () => {
    const photos = []
    for (const file of input.files) {
      try {
        const src = await config.upload(file)
        if (src) photos.push({ src, alt: '', caption: '', width: null })
      } catch {
        /* the upload already showed why */
      }
    }
    if (!photos.length) return
    const type = view.state.schema.nodes[NODE]
    const rows = chunk(photos).map((row) => type.create({ photos: row }))
    const { $from } = view.state.selection
    const block = $from.depth ? $from.before($from.depth) : $from.pos
    const empty = $from.parent.isTextblock && !$from.parent.textContent
    const tr = empty ? view.state.tr.replaceWith(block, block + $from.parent.nodeSize, rows) : view.state.tr.insert($from.after($from.depth || 1), rows)
    view.dispatch(tr.scrollIntoView())
    view.focus()
  })
  input.click()
}

// ----------------------------------------- photo files dropped on the text
// The editor's own handling puts a dropped photo where the caret lands, splitting the
// paragraph in two. Here a photo file dropped anywhere in the text (not on a row: the
// row takes it beside its photos) goes between paragraphs like any other block, as in
// Notion, with a line showing where; several files at once make one row.
const pendingKey = new PluginKey('aivPhotoDrop')
// while dragging, only the kinds of the files are known, not their names
const imageFiles = (dataTransfer) =>
  [...(dataTransfer?.files || [])].filter((file) => /^image\//.test(file.type) || /\.hei[cf]$/i.test(file.name))

const dropFiles = $prose((ctx) => new Plugin({
  key: pendingKey,
  state: {
    init: () => [],
    // each upload in progress keeps its place while the text around it changes
    apply: (tr, pending) => {
      const meta = tr.getMeta(pendingKey)
      let next = pending.map((item) => ({ ...item, pos: tr.mapping.map(item.pos, -1) }))
      if (meta?.add) next = [...next, meta.add]
      if (meta?.remove) next = next.filter((item) => item.id !== meta.remove)
      return next
    },
  },
  props: {
    decorations: (state) => {
      const pending = pendingKey.getState(state)
      if (!pending.length) return null
      return DecorationSet.create(state.doc, pending.map((item) => Decoration.widget(item.pos, () => {
        const note = el('div', 'aiv-uploading')
        note.textContent = `사진 ${item.count}장 올리는 중…`
        return note
      }, { key: item.id, side: -1 })))
    },
  },
  view: (view) => {
    const marker = el('div', 'aiv-drop-marker')
    marker.hidden = true
    document.body.append(marker)
    const overRow = (event) => event.target instanceof Element && event.target.closest('.aiv-row')
    const wanted = (event) => hasImageFiles(event.dataTransfer) && !overRow(event) && ctx.get(photoRowConfig.key).upload
    // A block dragged by its handle (the editor's ⠿ on the left) and let go over a photo
    // row lands in the gap above or below the row; the editor alone would drop nothing
    // there, since a row has no place inside it for text.
    const movingBlock = (event) => view.dragging?.slice && overRow(event) && !event.dataTransfer?.types?.includes('Files')
    const over = (event) => {
      if (movingBlock(event)) {
        event.preventDefault()
        event.stopPropagation()
        const gap = blockGap(view, event.clientY)
        marker.hidden = !gap
        if (gap) Object.assign(marker.style, gap.marker)
        return
      }
      if (!wanted(event)) {
        marker.hidden = true
        return
      }
      event.preventDefault()
      event.stopPropagation()
      const gap = blockGap(view, event.clientY)
      marker.hidden = !gap
      if (gap) Object.assign(marker.style, gap.marker)
    }
    const leave = (event) => {
      if (!view.dom.contains(event.relatedTarget)) marker.hidden = true
    }
    const drop = async (event) => {
      marker.hidden = true
      if (movingBlock(event)) {
        event.preventDefault()
        event.stopPropagation()
        const dragging = view.dragging
        view.dragging = null
        const gap = blockGap(view, event.clientY)
        if (!gap) return
        const tr = view.state.tr
        if (dragging.node) dragging.node.replace(tr)
        else tr.deleteSelection()
        const at = tr.mapping.map(gap.pos)
        tr.replaceRange(at, at, dragging.slice)
        view.dispatch(tr.scrollIntoView())
        return
      }
      if (!wanted(event)) return
      const files = imageFiles(event.dataTransfer)
      if (!files.length) return
      event.preventDefault()
      event.stopPropagation()
      const gap = blockGap(view, event.clientY)
      const id = `drop-${Date.now()}-${Math.random()}`
      const start = gap ? gap.pos : view.state.doc.content.size
      view.dispatch(view.state.tr.setMeta(pendingKey, { add: { id, pos: start, count: files.length } }).setMeta('addToHistory', false))
      const upload = ctx.get(photoRowConfig.key).upload
      const photos = []
      for (const file of files) {
        try {
          const src = await upload(file)
          if (src) photos.push({ src, alt: '', caption: '', width: null })
        } catch {
          /* the upload already showed why */
        }
      }
      if (view.isDestroyed) return
      const item = pendingKey.getState(view.state).find((entry) => entry.id === id)
      const tr = view.state.tr.setMeta(pendingKey, { remove: id })
      if (item && photos.length) {
        const type = view.state.schema.nodes[NODE]
        const $pos = view.state.doc.resolve(Math.min(item.pos, view.state.doc.content.size))
        // the place may now be inside a paragraph someone typed into: go to the edge of its top block
        const at = $pos.depth ? $pos.before(1) : $pos.pos
        tr.insert(at, chunk(photos).map((row) => type.create({ photos: row })))
      }
      view.dispatch(tr.scrollIntoView())
    }
    view.dom.addEventListener('dragover', over, true)
    view.dom.addEventListener('dragleave', leave, true)
    view.dom.addEventListener('drop', drop, true)
    return {
      destroy: () => {
        view.dom.removeEventListener('dragover', over, true)
        view.dom.removeEventListener('dragleave', leave, true)
        view.dom.removeEventListener('drop', drop, true)
        marker.remove()
      },
    }
  },
}))

export const photoRow = [photoRowConfig, remarkPhotoRow, photoRowSchema, photoRowView, adoptImages, dropFiles].flat()
