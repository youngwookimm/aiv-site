# AGENTS.md

AI 코딩 도구용 요약입니다. 작업 전에 **[docs/개발-안내.md](docs/개발-안내.md)를 끝까지 읽으세요.** 특히 1장(규칙)과 15장(겪었던 문제)을 지키세요.

## 프로젝트

- 세종대학교 AIV 동아리 정적 사이트. `content/` → `build.py`(Python + Pillow) → `public/` → GitHub Pages.
- 편집실 `/admin`: `admin-src/`(Svelte 5, Vite 8, Milkdown Crepe) 소스를 빌드해 `admin/`에 둠. 브라우저가 GitHub API로 `main`에 직접 커밋.

## 명령

```powershell
python -X utf8 -m unittest -q test_build   # 테스트 (작업 후 필수)
python -X utf8 build.py                     # 전체 빌드 + 내부 링크 검사 (작업 후 필수)
python -X utf8 tools/serve.py               # 미리보기 http://localhost:8000/ , 편집실 /admin/
cd admin-src; npm install; npm run build    # 편집실 빌드 → admin/
```

## 반드시 지킬 것

- Python은 항상 `-X utf8`로 실행.
- `admin-src/`를 고치면 `npm run build` 후 `admin/`도 함께 커밋.
- 로컬 편집실("이 PC에서 편집")에서 **저장 버튼 금지**(content/를 바로 덮어씀). 테스트 초안은 지우기.
- `git add -A` 금지. 바꾼 파일만 add. 의도하지 않은 `content/` 변경은 커밋하지 않기.
- push = 배포. 사람의 확인 없이 push하지 않기. 강제 push 금지(편집실 커밋이 사라짐). push 전 `git pull`.
- 파일의 줄바꿈(CRLF/LF)을 바꾸지 않기. 파일을 다시 쓰는 스크립트는 먼저 읽고 나서 쓰기.
- 저장소는 공개: 전화번호, 생년월일, 개인 이메일, 지원서·구글폼 링크, 토큰을 넣지 않기. 부원 정보는 이름·기수·파트·학과까지.
- 페이지에 새 문구를 넣으면 `edit()`로 `data-edit` 표시를 붙여 편집실에서 고칠 수 있게 하기.
- 마크다운 규칙을 바꾸면 `sitegen/markdown.py`, `admin-src/src/lib/md.js`(사진 줄이면 `photo-row.js`, `build.py`의 `body_figure`)와 테스트를 함께 고치기.
- 편집실(CSP)에 외부 스크립트/CDN 추가 금지. npm 패키지로 번들.
