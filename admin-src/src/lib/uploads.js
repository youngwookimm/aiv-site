// Naming and storing uploaded files.
import { checkVideo, prepareImage } from './images.js'
import { shortId, today } from './util.js'

const NUMBERED = /^(\d+)\.(webp|jpe?g|png|mp4)$/i

/** Next free "07.webp"-style name inside an entry folder. */
function nextNumber(repo, folder) {
  let highest = 0
  for (const path of repo.list(folder + '/')) {
    const match = path.slice(folder.length + 1).match(NUMBERED)
    if (match) highest = Math.max(highest, Number(match[1]))
  }
  return highest + 1
}

/** Store a photo next to an entry's index.md. Returns the file name used in the entry ("07.webp"). */
export async function uploadEntryImage(repo, folder, file, options) {
  const { blob, ext } = await prepareImage(file, options)
  const name = `${String(nextNumber(repo, folder)).padStart(2, '0')}.${ext}`
  repo.setBlob(`${folder}/${name}`, blob)
  return name
}

export async function uploadEntryVideo(repo, folder, file) {
  checkVideo(file)
  const name = `${String(nextNumber(repo, folder)).padStart(2, '0')}.mp4`
  repo.setBlob(`${folder}/${name}`, file)
  return name
}

/** Store a photo for a settings file. Returns the site path ("/content/images/press/20261205-ab12cd.webp"). */
export async function uploadSettingImage(repo, folder, file, options) {
  const { blob, ext } = await prepareImage(file, options)
  const path = `${folder}/${today().replaceAll('-', '')}-${shortId()}.${ext}`
  repo.setBlob(path, blob)
  return '/' + path
}

/** Repository path of an image value: entry-relative ("03.webp") or site path ("/content/..."). */
export function imagePath(value, folder) {
  if (!value) return ''
  const text = String(value)
  if (text.startsWith('/')) return text.slice(1)
  if (text.startsWith('assets/')) return text.endsWith('.webp') ? text : text + '.webp'
  return folder ? `${folder}/${text.replace(/^\.\//, '')}` : text
}

/**
 * A photo or clip uploaded in this session and then replaced or taken out again
 * should not be published as a stray file. Only unpublished uploads are dropped,
 * and in a post only when nothing else (text, gallery, cover) still uses them.
 */
export function releaseUpload(repo, previous, context = {}) {
  const path = imagePath(previous, context.folder)
  if (!path || repo.files.has(path) || !repo.drafts.get(path)?.blob) return
  if (context.folder && !context.isUnused?.(previous)) return
  repo.discard(path)
}
