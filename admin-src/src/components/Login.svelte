<script>
  import Icon from './Icon.svelte'
  import { localToken } from '../lib/backend.js'
  import { app } from '../lib/app.svelte.js'

  let { onsignin, initialError = '' } = $props()

  const local = Boolean(localToken())
  let token = $state('')
  let remember = $state(false)
  let busy = $state('')
  let error = $state(initialError)
  let showHelp = $state(false)

  const repo = app.schema.backend.repo
  const tokenURL = 'https://github.com/settings/personal-access-tokens/new'

  async function run(mode) {
    error = ''
    busy = mode
    try {
      await onsignin({ mode, token: token.trim(), remember })
    } catch (problem) {
      error = problem.message
    } finally {
      busy = ''
    }
  }
</script>

<main class="login">
  <div class="column">
    <header>
      <img src="../assets/logo1_blue.svg" alt="AIV" width="96" height="40" />
      <h1>홈페이지 편집실</h1>
      <p class="muted">사이트 화면을 그대로 보면서 글자와 사진을 고치고, 활동 기록과 프로젝트 글을 씁니다.</p>
    </header>

    {#if local}
      <section class="option">
        <div class="option-head">
          <span class="option-icon"><Icon name="computer" size={18} /></span>
          <div>
            <h2>이 PC에서 편집</h2>
            <p class="muted">저장하면 이 컴퓨터의 content 폴더에 바로 써집니다. GitHub에는 올라가지 않습니다.</p>
          </div>
        </div>
        <button class="btn primary block" onclick={() => run('local')} disabled={Boolean(busy)}>
          {busy === 'local' ? '여는 중…' : '이 PC에서 편집하기'}
        </button>
      </section>
      <div class="or"><span>또는</span></div>
    {/if}

    <section class="option">
      <div class="option-head">
        <span class="option-icon"><Icon name="github" size={18} /></span>
        <div>
          <h2>GitHub 토큰으로 로그인</h2>
          <p class="muted"><code>{repo}</code> 저장소에 쓰기 권한이 있는 사람만 게시할 수 있습니다.</p>
        </div>
      </div>
      <form onsubmit={(event) => { event.preventDefault(); run('github') }}>
        <label class="field">
          <span class="field-label">액세스 토큰</span>
          <input class="input" type="password" autocomplete="off" spellcheck="false" placeholder="github_pat_로 시작하는 문자열" bind:value={token} />
        </label>
        <label class="switch remember">
          <input type="checkbox" bind:checked={remember} />
          <span class="track"></span>
          <span>이 브라우저에서 로그인 유지</span>
        </label>
        <button class="btn block" class:primary={!local} type="submit" disabled={!token.trim() || Boolean(busy)}>
          {busy === 'github' ? '확인하는 중…' : '로그인'}
        </button>
      </form>
      <button class="help-toggle" type="button" aria-expanded={showHelp} onclick={() => (showHelp = !showHelp)}>
        <Icon name={showHelp ? 'down' : 'right'} size={14} /> 토큰은 어떻게 만드나요?
      </button>
      {#if showHelp}
        <ol class="help">
          <li>GitHub에 로그인한 뒤 <a href={tokenURL} target="_blank" rel="noopener">토큰 만들기 페이지</a>를 엽니다.</li>
          <li>이름은 <b>AIV 홈페이지</b>, 만료는 <b>90일</b>로 둡니다.</li>
          <li><b>Repository access</b>에서 <b>Only select repositories</b>를 고르고 <code>{repo.split('/')[1]}</code> 하나만 고릅니다.</li>
          <li><b>Permissions → Contents</b>를 <b>Read and write</b>로 바꿉니다.</li>
          <li><b>Generate token</b>을 누르고 나온 문자열을 위 칸에 붙여 넣습니다.</li>
        </ol>
        <p class="hint">토큰은 비밀번호와 같습니다. 단톡방이나 노션에 올리지 말고, 공용 PC에서는 쓰고 나서 로그아웃하세요.</p>
      {/if}
    </section>

    {#if error}<p class="problem" role="alert">{error}</p>{/if}
  </div>
</main>

<style>
  .login { min-height: 100%; display: grid; place-items: center; padding: 3rem 1rem; }
  .column { width: min(26rem, 100%); display: grid; gap: 1.25rem; }
  header { display: grid; gap: .6rem; margin-bottom: .5rem; }
  header img { width: 84px; height: auto; }
  header h1 { font-size: 24px; letter-spacing: -.03em; }
  header p { font-size: 14px; line-height: 1.6; }
  .option { display: grid; gap: 1rem; padding: 1.25rem; background: var(--surface); border: 1px solid var(--line); border-radius: 12px; }
  .option-head { display: flex; gap: .8rem; align-items: flex-start; }
  .option-icon { display: grid; place-items: center; width: 2.25rem; height: 2.25rem; border-radius: 8px; background: var(--sunken); color: var(--ink); flex-shrink: 0; }
  .option h2 { font-size: 15px; margin-bottom: .2rem; }
  .option p { font-size: 13px; line-height: 1.55; }
  form { display: grid; gap: .8rem; }
  .remember { font-size: 13px; color: var(--muted); }
  .or { display: flex; align-items: center; gap: .75rem; color: var(--faint); font-size: 12.5px; }
  .or::before, .or::after { content: ""; flex: 1; height: 1px; background: var(--line); }
  .help-toggle { display: inline-flex; align-items: center; gap: .3rem; justify-self: start; border: 0; background: none; padding: 0; color: var(--muted); font-size: 13px; }
  .help-toggle:hover { color: var(--ink); }
  .help { margin: 0; padding-left: 1.2rem; display: grid; gap: .35rem; font-size: 13px; line-height: 1.55; color: var(--text); }
  code { font-size: 12.5px; background: var(--sunken); padding: .05rem .3rem; border-radius: 4px; }
  .problem { padding: .75rem 1rem; border-radius: var(--radius); background: var(--danger-soft); color: var(--danger); font-size: 13px; }
</style>
