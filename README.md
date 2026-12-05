# 세종대학교 AIV 웹사이트

글과 사진은 사이트의 **편집실(`/admin`)** 에서 고칩니다. 개발을 몰라도 됩니다. 사용법은 [관리자 안내](docs/관리자-안내.md)에 있습니다. 이 문서는 사이트를 손보는 사람을 위한 기술 안내입니다.

## 구조 한눈에 보기

```text
편집실(/admin): 사이트 화면에서 바로 고치기 + 글 편집기
   │  게시 = GitHub 저장소에 커밋 1개
   ▼
content/  ──►  build.py  ──►  public/  ──►  GitHub Pages
(글·사진·설정)   (사이트 생성)     (생성물)       (main에 push되면 자동 배포)
```

- 편집실은 별도 서버가 없습니다. 브라우저에서 GitHub API로 저장소 파일을 읽고 커밋합니다. 그래서 서버 비용과 DB가 없고, 모든 수정 이력이 커밋으로 남아 언제든 되돌릴 수 있습니다.
- 게시하면 GitHub Actions가 테스트 → 빌드 → 배포를 실행합니다. 1~2분 뒤 사이트에 반영됩니다. 빌드가 `build.json`에 커밋 SHA를 적어 두고, 편집실은 그 값이 바뀔 때까지 기다렸다가 화면을 새로 고칩니다.

## 편집실 구조

참고한 방식: TinaCMS·CloudCannon의 "페이지에서 바로 고치기"(click-to-edit, editable regions), Notion·Ghost의 문서형 글 편집기.

- **페이지에서 바로 고치기**: 실제 사이트를 iframe으로 띄웁니다. `build.py`가 고칠 수 있는 요소에 `data-edit="<파일>#<필드 경로>"`와 `data-edit-kind`(text, multiline, image, entry, list, item)를 붙여 두고, 편집실이 그 표시를 읽어 글자는 그 자리에서(`contenteditable`), 사진과 목록은 옆 패널에서 고칩니다. 예: `settings/pages#home.hero_title`, `activity/<폴더>#title`, `settings/history#items.3`.
- **글 편집기**: [Milkdown Crepe](https://milkdown.dev)(ProseMirror 기반)로 마크다운을 쓰는 대로 보여 줍니다(`/` 메뉴, 사진 끌어 놓기, 캡션). 저장할 때 `admin-src/src/lib/md.js`가 사이트 마크다운 규칙(`sitegen/markdown.py`)에 맞게 되돌립니다: 한 줄 바꿈 = `<br>`, 목록은 `-`, 단독 `~`는 이스케이프(취소선은 `~~`만).
- **입력 칸 정의**: `admin/config.yml`(필드 이름, 라벨, 도움말, 사진 폴더). 화면을 바꾸지 않고 칸만 늘리려면 이 파일만 고치면 됩니다.
- **임시 저장**: 고친 내용은 게시 전까지 브라우저 IndexedDB에 보관합니다. 게시는 모든 변경을 GraphQL `createCommitOnBranch` 커밋 하나로 보내고, 그사이 다른 사람이 같은 파일을 바꿨으면 거절합니다.
- **사진**: 브라우저에서 WebP로 다시 인코딩(긴 변 2000px, 대문 3200px)해 EXIF를 지우고, HEIC는 heic2any로 바꿉니다.

소스는 `admin-src/`(Vite + Svelte 5)이고, 빌드 결과가 `admin/index.html`과 `admin/app/`에 들어갑니다. 빌드 결과도 커밋하므로 배포 때 Node가 필요 없습니다.

```powershell
cd admin-src
npm install
npm run build      # admin/ 갱신
npm run dev        # 고칠 때마다 다시 빌드 (serve.py와 함께)
```

Google Drive(G:) 같은 동기화 폴더에서는 `npm install`이 EBADF로 실패할 수 있습니다. 그때는 `admin-src`를 로컬 디스크(예: `C:\dev\aiv-admin`)에 복사해 설치하고, 사이트 폴더를 환경 변수로 알려 주세요: `$env:AIV_SITE = "<사이트 폴더>"; npx vite build`.

## 폴더 구조

- `content/` — 사이트 내용 전부. 관리자 화면이 고치는 곳입니다.
  - `activity/`, `news/`, `seminars/`, `recruit/`, `blog/`, `projects/` — 글 하나가 폴더 하나입니다. `index.md`(맨 위 `{ ... }` JSON 머리말 + 마크다운 본문)와 그 글의 사진이 함께 들어 있습니다.
  - `settings/*.json` — 홈·소개 문구(`pages`), 대문 사진(`hero`), 모집 안내(`recruitment`), FAQ, 연혁(`history`), 기수(`generations`), 장비, 부원, 언론 보도(`press`), 달력 일정(`events`), 세미나 자료 링크, 회칙.
  - `hero/`, `images/` — 대문 사진과 설정 화면에서 올린 사진.
- `admin/` — 편집실 빌드 결과(`index.html`, `app/`)와 `config.yml`(어떤 항목을 어떤 입력칸으로 고칠지).
- `admin-src/` — 편집실 소스(Vite + Svelte 5 + Milkdown Crepe).
- `build.py` — 사이트 생성기. `SiteBuilder` 클래스에 메뉴마다 메서드가 하나씩 있습니다.
- `sitegen/` — `content.py`(글·설정 읽기), `markdown.py`(본문 변환, HTML은 모두 이스케이프), `images.py`(사진 변환·캐시).
- `assets/` — CSS·JS·로고, 인스타그램 하이라이트(`media/highlights/`).
- `tools/serve.py` — 로컬 미리보기 서버(저장하면 자동으로 다시 빌드).
- `test_build.py` — 회귀 테스트.
- `.github/workflows/pages.yml` — 자동 배포.

## 로컬에서 보기

Python 3.10 이상과 Pillow가 필요합니다.

```powershell
pip install pillow
python -X utf8 tools/serve.py        # http://127.0.0.1:8000/
python -X utf8 -m unittest -v         # 테스트
```

`serve.py`는 `content/`, `admin/`, `assets/`, `sitegen/`, `build.py`가 바뀌면 다시 빌드합니다. 사진 변환 결과는 `.cache/media/`에 원본 파일 해시로 저장해 두므로 두 번째 빌드부터 빠릅니다.

### 편집실을 로컬에서 쓰기

1. `tools/serve.py`를 켜고 http://127.0.0.1:8000/admin/ 을 엽니다.
2. **이 PC에서 편집하기**를 누릅니다. GitHub 토큰이 필요 없습니다.
3. **저장**하면 파일이 바로 `content/`에 써지고 미리보기가 다시 빌드됩니다. 커밋은 직접 합니다.

`serve.py`는 실행할 때마다 임의의 토큰을 만들어 `/admin/` 페이지에만 넣어 줍니다. 쓰기 API(`/__admin/api/commit`)는 이 토큰과 `localhost` Host 헤더가 맞을 때만, 그리고 `content/` 아래의 정해진 확장자 파일만 받습니다.

## 사진 처리

- 관리자 화면에서 올린 사진은 브라우저에서 바로 WebP(긴 변 2000px, 대문은 3200px)로 바뀌고, 위치정보 등 EXIF가 지워진 뒤 저장됩니다. HEIC도 받습니다. 한 장 최대 30MB입니다.
- 빌드는 `content/`의 사진마다 원본(긴 변 ≤2000px)과 목록용(≤900px, `-s.webp`)을 만들어 `public/media/`에 둡니다.
- 대문 사진은 데스크톱 16:9, 모바일 4:5로 따로 자르고, 첫 장으로 링크 미리보기 이미지(`og-image.jpg`)를 만듭니다. 자를 위치는 관리자 화면의 "가로/세로 중심(%)"으로 정합니다.
- 저장소는 공개입니다. 전화번호·개인 연락처·지원서 링크가 보이는 사진은 가린 뒤 올립니다. 테스트가 본문의 전화번호를 검사합니다.

## 보안

외부인은 사이트 내용을 바꿀 수 없습니다.

- 관리자 화면(`/admin`) 자체는 누구나 열 수 있는 정적 페이지지만, **저장하려면 이 저장소에 쓰기 권한이 있는 GitHub 계정의 토큰**이 필요합니다. 권한이 없는 사람은 로그인 단계에서 막힙니다. 검색엔진에는 노출하지 않습니다(`noindex`, `robots.txt`).
- `admin/index.html`의 CSP가 이 사이트의 스크립트만 실행하고(외부 스크립트 없음), 데이터 전송은 이 사이트와 GitHub API로만 보냅니다.
- 본문 마크다운의 HTML 태그는 모두 글자로 바뀌고, 링크는 `http(s)`, `mailto`, 상대 경로만 허용합니다. 관리자 화면에서 스크립트를 심을 수 없습니다.
- 사진 경로는 프로젝트 폴더 밖을 가리킬 수 없습니다(`sitegen/images.py`).

### 편집자 추가와 토큰

1. 편집할 사람을 저장소 **Settings → Collaborators**(조직이면 팀)에 **Write** 권한으로 추가합니다.
2. 각자 GitHub **Settings → Developer settings → Fine-grained tokens → Generate new token**에서 토큰을 만듭니다.
   - Repository access: **Only select repositories** → 이 저장소 하나
   - Permissions: **Contents: Read and write** (Metadata는 자동)
   - 만료: 90일 권장. 만료되면 새로 만들어 다시 로그인합니다.
3. `/admin`에서 **액세스 토큰으로 로그인**을 누르고 붙여 넣습니다. 토큰은 그 브라우저에만 저장됩니다. 공용 PC에서는 쓰고 나서 오른쪽 위 메뉴에서 로그아웃합니다.
4. 사람이 나가면 Collaborators에서 빼면 그 사람의 토큰도 더 이상 쓸 수 없습니다.

### 나중에 고려할 것

- **검토 후 게시**: 게시를 `main` 대신 별도 브랜치 커밋 + PR로 바꾸면 검토 단계를 둘 수 있습니다(`admin-src/src/lib/backend.js`의 `GitHubBackend.commit`). 이때 토큰에 **Pull requests: Read and write**도 필요합니다.
- **"GitHub로 로그인" 버튼**: 토큰 대신 OAuth를 쓰려면 Cloudflare Workers 같은 곳에 토큰 교환용 작은 함수를 두어야 합니다(GitHub OAuth는 client secret이 필요).

## 배포

`main`에 push하면 `.github/workflows/pages.yml`이 테스트 → 빌드 → 배포를 실행합니다. 저장소 **Settings → Pages → Source**는 **GitHub Actions**여야 합니다.

- 사이트 주소(`SITE_URL`)는 워크플로가 배포 주소로 넣습니다. 링크 미리보기, `sitemap.xml`, `robots.txt`가 이 주소를 따릅니다.
- 사이트 안 링크는 모두 상대 경로라 `https://<계정>.github.io/<저장소>/` 하위 경로에서도 작동합니다.

### 조직 계정(Sejong-AIV)으로 옮길 때

1. GitHub에서 저장소를 Transfer합니다.
2. `admin/config.yml`의 `backend.repo`를 `Sejong-AIV/<저장소>`로 바꿉니다.
3. 편집자를 조직 팀에 Write로 넣고, 토큰은 Resource owner를 조직으로 골라 새로 만듭니다(조직 설정에서 fine-grained 토큰 허용 필요).

## 메뉴 구조

메뉴는 `build.py`의 `NAV`에서 바꿉니다.

- 소개: AIV 소개, 연혁, 부원, 보유 장비, 회칙
- 활동: 활동 기록, 기수별 기록, 프로젝트, 활동 일정
- 소식: 동아리 소식, 언론 보도, 영상
- 기술 자료: 기술 블로그, 세미나 자료
- 모집: 모집 안내, 지난 모집, 자주 묻는 질문
- 연락처
