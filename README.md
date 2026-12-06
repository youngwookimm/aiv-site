<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/logo-white.svg">
  <img src="assets/logo1_blue.svg" alt="AIV" width="180">
</picture>

<h1>세종대학교 AIV 웹사이트</h1>

<p>
  자율주행 동아리 AIV의 공식 사이트입니다.<br>
  서버 없이 정적 사이트로 배포하고, 편집은 페이지 화면에서 바로 합니다.
</p>

<p>
  <a href="https://github.com/youngwookimm/aiv-site/actions/workflows/pages.yml"><img src="https://github.com/youngwookimm/aiv-site/actions/workflows/pages.yml/badge.svg" alt="Deploy"></a>
  <img src="https://img.shields.io/badge/Python-3.12-0c2958?style=flat-square&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Svelte-5-0c2958?style=flat-square&logo=svelte&logoColor=white" alt="Svelte 5">
  <img src="https://img.shields.io/badge/Vite-8-0c2958?style=flat-square&logo=vite&logoColor=white" alt="Vite 8">
  <img src="https://img.shields.io/badge/Milkdown-Crepe-0c2958?style=flat-square" alt="Milkdown Crepe">
  <img src="https://img.shields.io/badge/GitHub%20Pages-hosted-0c2958?style=flat-square&logo=github&logoColor=white" alt="GitHub Pages">
</p>

<p>
  <a href="https://youngwookimm.github.io/aiv-site/"><b>사이트 열기</b></a>
  &nbsp;·&nbsp;
  <a href="https://youngwookimm.github.io/aiv-site/admin/"><b>편집실</b></a>
  &nbsp;·&nbsp;
  <a href="docs/관리자-안내.md"><b>관리자 안내</b></a>
  &nbsp;·&nbsp;
  <a href="docs/개발-안내.md"><b>개발 안내</b></a>
</p>

<br>

<img src="docs/readme/home.webp" alt="데스크톱 홈 화면" width="74%">
&nbsp;
<img src="docs/readme/mobile.webp" alt="모바일 홈 화면" width="20%">

</div>

## 소개

세종대학교 자율주행 동아리 AIV의 활동, 프로젝트, 기술 자료, 모집 소식을 모은 사이트입니다.

- **정적 사이트**: Python 생성기가 HTML을 만들어 GitHub Pages로 배포합니다. 서버와 DB가 없습니다.
- **편집실(`/admin`)**: 부원이 사이트 화면에서 바로 글과 사진을 고칩니다. 게시하면 저장소에 커밋이 하나 생기고 자동으로 배포됩니다.
- **노션처럼 쓰는 글 편집기**: 블록을 끌어 옮기고, 사진을 나란히 끌어 놓으면 한 줄에 맞춰 배치됩니다.

## 기술 스택

| 영역 | 사용 기술 |
| --- | --- |
| 사이트 생성 | Python 3.12, Pillow |
| 화면 | HTML · CSS · JavaScript, Pretendard |
| 편집실 | Svelte 5, Vite 8 |
| 글 편집기 | Milkdown Crepe (ProseMirror) |
| 저장 | GitHub GraphQL API, IndexedDB 초안 |
| 배포 | GitHub Actions → GitHub Pages |

## 아키텍처

```mermaid
flowchart LR
  A["편집실 /admin<br/>(Svelte · Milkdown)"] -- "게시 = 커밋 1개<br/>GitHub API" --> B["content/<br/>글 · 사진 · 설정"]
  B --> C["build.py<br/>정적 사이트 생성"]
  C --> D["GitHub Actions<br/>테스트 → 빌드"]
  D --> E["GitHub Pages"]
```

내용은 모두 `content/`에 마크다운과 JSON으로 있고, `build.py`가 이를 HTML로 만듭니다. 편집실은 브라우저에서 GitHub API로 직접 커밋하므로 별도 백엔드가 필요 없습니다.

## 실행

```powershell
pip install pillow
python -X utf8 tools/serve.py   # http://127.0.0.1:8000/
```

## 문서

- [관리자 안내](docs/관리자-안내.md): 편집실에서 글과 사진을 고치는 방법
- [개발 안내](docs/개발-안내.md): 인수인계 문서. 개발 환경, 구조, 자주 하는 작업, 배포, 겪었던 문제와 해결법
- [AGENTS.md](AGENTS.md): AI 코딩 도구용 규칙 요약

<br>

<div align="center">
  <sub>© Sejong University AIV · <a href="mailto:sejong.aiv@gmail.com">sejong.aiv@gmail.com</a></sub>
</div>
