# 세종대학교 AIV 웹사이트

## 로컬에서 열기

Python 3.10 이상이 필요합니다. 프로젝트 폴더에서 실행합니다.

```powershell
python -X utf8 build.py
python -m http.server 8000 --bind 127.0.0.1 --directory public
```

브라우저에서 http://127.0.0.1:8000/ 을 엽니다. 내용을 바꾸면 빌드를 다시 실행한 뒤 새로고침합니다. `public/`은 생성물 전용입니다. 빌드할 때 내부 링크와 이미지를 확인하고, 이전 빌드에만 있던 파일을 정리합니다.

빌드와 회귀 테스트는 `python -X utf8 -m unittest -v`로 실행합니다. 테스트는 모든 메뉴 페이지, 수집한 사진의 게시 여부, 전화번호 노출 여부, 링크를 확인합니다.

## 폴더 구조

- `build.py`: 사이트 생성기(Python 표준 라이브러리만 사용). `SiteBuilder` 클래스에 상위 메뉴마다 메서드가 하나씩 있습니다(`home`, `about`, `activity`, `news`, `library`, `recruit`, `contact`, 게시물 상세는 `post_pages`).
- `content.json`, `press.json`, `posts/*.md`: 사이트 내용. 아래 "내용 편집"을 참고합니다.
- `assets/`: 사이트에 그대로 복사되는 CSS·JS·로고·사진. `assets/media/`와 `assets/hero/`는 `tools/import_media.py`가 만듭니다.
- `data/media.json`: 가져온 사진 목록과 캡션(자동 생성, 직접 고치지 않음).
- `media.json`: 사진 가져오기 설정(회전, 제외, 대문 사진, 추가 사진).
- `sources/`: 인스타그램 밖에서 받은 원본 사진. `sources/hero/`는 대문용, `sources/photos/`는 포스터·단체사진 등입니다.
- `tools/import_media.py`: 사진 변환 스크립트.
- `test_build.py`: 회귀 테스트.
- `.github/workflows/pages.yml`: GitHub Pages 자동 배포.

## 메뉴 구조

상위 메뉴에 마우스를 올리면 하위 메뉴가 열리고, 하위 메뉴마다 별도 페이지가 있습니다. 메뉴는 `build.py`의 `NAV`에서 바꿉니다.

- 소개: AIV 소개, 연혁, 부원, 보유 장비, 회칙
- 활동: 활동 기록, 기수별 기록, 프로젝트, 활동 일정
- 소식: 동아리 소식, 언론 보도, 영상
- 기술 자료: 기술 블로그, 세미나 자료
- 모집: 모집 안내, 지난 모집, 자주 묻는 질문
- 연락처

## 사진 가져오기

인스타그램 게시물은 `instagram-archive/<날짜>_<코드>/`, 하이라이트는 `instagram-highlights/AIV-<기수>/`에 둡니다. 새 사진을 넣은 뒤 다음 명령을 실행합니다.

```powershell
pip install pillow
python -X utf8 tools/import_media.py
```

- 사진을 WebP로 변환해 `assets/media/`에 저장합니다. 원본은 긴 변 2000px, 목록용은 900px입니다. 작은 원본은 Lanczos로 키우고 약하게 선명도를 보정합니다. 영상 파일은 가져오지 않습니다.
- 캡션의 전화번호와 구글 폼 주소는 지웁니다. 결과 목록은 `data/media.json`에 기록됩니다.
- `media.json`에서 사진 회전(`rotate`), 공개 제외(`exclude`), 홈 대문 사진(`hero`)을 정합니다. 대문 사진은 데스크톱(16:9)과 모바일(4:5)용으로 따로 자르고, 첫 장으로 링크 미리보기 이미지(`assets/og-image.jpg`)를 만듭니다. 이미 변환한 사진은 건너뛰며, 다시 만들려면 `--force`를 붙입니다.
- 인스타그램 밖에서 받은 사진은 `sources/`에 두고 `media.json`에 연결합니다. `prepend`는 특정 게시물의 첫 사진으로 넣을 때(예: 모집 포스터), `photos`는 `build.py`에서 경로로 직접 쓰는 사진(예: 소개 페이지 단체사진)입니다. 대문 사진의 `box`(0~1 비율의 x0, y0, x1, y1)로 먼저 잘라 제목과 겹치지 않게 구도를 옮길 수 있습니다.
- 전화번호 등 개인정보가 보이는 원본은 가린 사본만 `sources/`에 둡니다. 저장소는 공개됩니다.
- `instagram-archive/`와 `instagram-highlights/`는 원본 보관용이라 저장소에 올리지 않습니다. 사이트에는 변환된 `assets/media/`와 `data/media.json`만 필요합니다.

## 내용 편집

모든 날짜는 `YYYY-MM-DD`로 씁니다. 기간이 있으면 `end`를 추가합니다.

- `content.json`의 `posts`: 인스타그램 게시물을 사이트 글로 엽니다. `code`(게시물 코드), `kind`(`activity` 활동 기록, `news` 동아리 소식, `seminar` 세미나 자료, `recruit` 지난 모집), `title`, `date`, 선택 항목 `end`, `place`, `summary`, `cover`(대표 사진 파일명), `photosFrom`(사진을 함께 쓸 다른 게시물 코드)을 입력합니다. 본문은 게시물 캡션에서 가져옵니다.
- `history`: 연혁입니다. `title`, `date` 또는 `year`, 선택 항목 `end`, `url`, `award`(수상이면 `true`)를 입력합니다. 수상 기록은 홈의 "대회에서 증명한 기록"에도 나옵니다. 날짜가 있는 기록은 활동 일정 달력에 표시됩니다. 달력에만 넣을 일정은 `events`에 씁니다.
- `generations`: 기수별 기록입니다. `number`, `folder`(하이라이트 폴더명), `year`, `summary`를 입력합니다.
- `members`: `role`(`advisor`, `member`, `alumni`)과 `name`, 선택 항목 `department`, `generation`, `part`, `photo`, `interests`, `bio`를 입력합니다.
- `equipment`: `group`(차량 플랫폼, 센서), `title`, `purpose`를 입력합니다. 차량 사진은 `build.py`의 `equipment_photos`에서 장비 이름에 연결합니다.
- `blog`: `slug`, `title`, `date`, `author`, `part`, `summary`를 입력하고 본문은 `posts/<slug>.md`에 씁니다. 소제목은 `## `로 시작하며 목차가 자동으로 만들어집니다.
- `recruitment`: 현재 모집입니다. `post`(포스터 게시물 코드), `start`, `end`, `eligibility`, `teams`, `steps`, `url`(지원서 주소), `next`(마감 뒤 보여 줄 다음 모집 안내)를 입력합니다. 지원 버튼은 한국 시간 접수 기간에만, 다음 모집 안내는 마감 뒤에만 보입니다.
- `faq`: `question`과 `answer`. 회칙이 확정되면 `rules`를 `title`과 `url`이 있는 객체로 바꿉니다.
- `press.json`: `articles`에는 기사의 `title`, `url`, `outlet`, `date`, `image`(확장자를 뺀 썸네일 경로)를, `videos`에는 `title`, `url`, `channel`, `date`, `image`를 입력합니다.

## GitHub Pages 배포

`main` 브랜치에 push하면 `.github/workflows/pages.yml`이 테스트 → 빌드 → 배포를 자동으로 실행합니다. 저장소 **Settings → Pages → Source**는 **GitHub Actions**여야 합니다.

- 사이트 주소(`SITE_URL`)는 워크플로가 배포 주소로 자동 설정합니다. 그래서 개인 계정에서 조직 계정으로 옮기거나 저장소 이름을 바꿔도 링크 미리보기(`og:image`)와 `sitemap.xml`, `robots.txt`가 새 주소를 따라갑니다. 로컬 빌드에서는 비어 있어 이 파일들을 만들지 않습니다.
- 사이트 안 링크는 모두 상대 경로라 `https://<계정>.github.io/<저장소>/` 같은 하위 경로에서도 작동합니다.
- 배포 뒤 네이버 서치어드바이저와 Google Search Console에 사이트를 등록하고 `sitemap.xml`을 제출합니다.

[GitHub Pages 워크플로 안내](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
