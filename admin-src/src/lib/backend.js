// Where files are read from and saved to.
//  - LocalBackend: tools/serve.py on this PC (writes content/ directly, no Git).
//  - GitHubBackend: the GitHub repository, with a fine-grained token of someone
//    who has write access. One "게시" becomes one commit on the branch.

export function localToken() {
  return document.querySelector('meta[name="aiv-local"]')?.content || ''
}

/** Address of the published site (the admin page lives in its admin/ folder). */
export const siteRoot = new URL('../', location.href).href

function utf8ToBase64(text) {
  const bytes = new TextEncoder().encode(text)
  let binary = ''
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000))
  return btoa(binary)
}

export async function blobToBase64(blob) {
  const buffer = new Uint8Array(await blob.arrayBuffer())
  let binary = ''
  for (let i = 0; i < buffer.length; i += 0x8000) binary += String.fromCharCode(...buffer.subarray(i, i + 0x8000))
  return btoa(binary)
}

function encodePath(path) {
  return path.split('/').map(encodeURIComponent).join('/')
}

export class ConflictError extends Error {
  constructor(paths) {
    super('다른 사람이 같은 내용을 먼저 고쳤습니다.')
    this.paths = paths
  }
}

export class LocalBackend {
  kind = 'local'
  label = '이 PC'
  publishLabel = '저장'

  constructor(token) {
    this.token = token
  }

  async request(path, options = {}) {
    const response = await fetch(path, { ...options, headers: { 'X-AIV-Token': this.token, ...(options.headers || {}) } })
    const data = await response.json().catch(() => ({}))
    if (!response.ok) throw new Error(data.error || `미리보기 서버 오류 (${response.status})`)
    return data
  }

  async login() {
    await this.tree()
    return { name: '이 PC', avatar: '' }
  }

  async tree() {
    const { files } = await this.request(new URL('__admin/api/tree', siteRoot).pathname)
    return files
  }

  fileURL(path) {
    return new URL('__admin/file/' + encodePath(path), siteRoot).pathname
  }

  async readText(path) {
    const response = await fetch(this.fileURL(path), { cache: 'no-store' })
    if (!response.ok) throw new Error(`파일을 읽을 수 없습니다: ${path}`)
    return response.text()
  }

  async commit({ message, files, deletes }) {
    const payload = { message, deletes, files: [] }
    for (const file of files) {
      payload.files.push(file.blob ? { path: file.path, base64: await blobToBase64(file.blob) } : { path: file.path, text: file.text })
    }
    const before = await this.status()
    await this.request(new URL('__admin/api/commit', siteRoot).pathname, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    return { version: before.version }
  }

  async status() {
    const response = await fetch(new URL('__admin/api/status', siteRoot).pathname, { cache: 'no-store' })
    return response.json()
  }
}

export class GitHubBackend {
  kind = 'github'
  label = 'GitHub'
  publishLabel = '게시'

  constructor({ repo, branch, token }) {
    this.repo = repo
    this.branch = branch
    this.token = token
    this.head = ''
    this.shas = new Map()
  }

  async api(path, options = {}) {
    const response = await fetch('https://api.github.com' + path, {
      ...options,
      headers: {
        Authorization: `Bearer ${this.token}`,
        Accept: 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28',
        ...(options.headers || {}),
      },
    })
    if (response.status === 401) throw new Error('토큰이 올바르지 않거나 만료되었습니다. 새 토큰으로 다시 로그인해 주세요.')
    if (response.status === 403 || response.status === 404) {
      const data = await response.json().catch(() => ({}))
      throw new Error(data.message?.includes('rate limit') ? 'GitHub 요청 한도를 넘었습니다. 잠시 뒤 다시 시도해 주세요.' : '이 저장소에 접근할 권한이 없습니다.')
    }
    if (!response.ok) throw new Error(`GitHub 오류 (${response.status})`)
    return options.raw ? response : response.json()
  }

  async login() {
    const repo = await this.api(`/repos/${this.repo}`)
    if (!repo.permissions?.push) throw new Error('이 저장소에 쓰기 권한이 없습니다. 관리자에게 Write 권한을 요청해 주세요.')
    let user = { name: 'GitHub', avatar: '' }
    try {
      const me = await this.api('/user')
      user = { name: me.login, avatar: me.avatar_url }
    } catch { /* fine-grained tokens may not read the profile; not needed */ }
    await this.tree()
    return user
  }

  async headCommit() {
    const ref = await this.api(`/repos/${this.repo}/git/ref/heads/${encodeURIComponent(this.branch)}`)
    return ref.object.sha
  }

  async treeAt(commit) {
    const tree = await this.api(`/repos/${this.repo}/git/trees/${commit}?recursive=1`)
    const files = tree.tree.filter((item) => item.type === 'blob' && item.path.startsWith('content/'))
    return files.map((item) => ({ path: item.path, size: item.size, sha: item.sha }))
  }

  async tree() {
    this.head = await this.headCommit()
    const files = await this.treeAt(this.head)
    this.shas = new Map(files.map((file) => [file.path, file.sha]))
    return files
  }

  fileURL(path) {
    return `https://raw.githubusercontent.com/${this.repo}/${this.head}/${encodePath(path)}`
  }

  async readText(path) {
    const response = await this.api(`/repos/${this.repo}/contents/${encodePath(path)}?ref=${this.head}`, {
      headers: { Accept: 'application/vnd.github.raw+json' },
      raw: true,
    })
    return response.text()
  }

  async commit({ message, files, deletes }) {
    const current = await this.headCommit()
    if (current !== this.head) {
      // someone published in the meantime: fine unless they touched the same files
      const latest = new Map((await this.treeAt(current)).map((file) => [file.path, file.sha]))
      const touched = [...files.map((file) => file.path), ...deletes]
      const conflicts = touched.filter((path) => (latest.get(path) || '') !== (this.shas.get(path) || ''))
      if (conflicts.length) throw new ConflictError(conflicts)
    }
    const additions = []
    for (const file of files) {
      additions.push({ path: file.path, contents: file.blob ? await blobToBase64(file.blob) : utf8ToBase64(file.text) })
    }
    const query = `mutation ($input: CreateCommitOnBranchInput!) { createCommitOnBranch(input: $input) { commit { oid url } } }`
    const input = {
      branch: { repositoryNameWithOwner: this.repo, branchName: this.branch },
      message: { headline: message },
      expectedHeadOid: current,
      fileChanges: { additions, deletions: deletes.map((path) => ({ path })) },
    }
    const response = await this.api('/graphql', { method: 'POST', body: JSON.stringify({ query, variables: { input } }) })
    if (response.errors?.length) throw new Error(response.errors[0].message)
    const oid = response.data.createCommitOnBranch.commit.oid
    await this.tree()
    return { commit: oid }
  }
}
