# seoul.night.code — 무료 코드 아트 갤러리 (배포 직전 최종판 v2)

## 무엇인가
- `index.html` + `styles.css` + `app.js` + `assets/` 만으로 도는 **빌드 없는 정적 사이트**입니다. Vercel·GitHub Pages 어디에든 폴더째 올리면 그대로 동작합니다.
- 다크 네온 터미널 감성. 히어로(`@seoul.night.code` / `"I paint Seoul & sound with Python."`), 작품 카드 2개 + #03 Coming Soon 카드, 작품 클릭 시 라이트박스(실제 릴스 영상 재생 + 핵심 코드 스니펫 + **Copy Run Command**), 방법 안내, 푸터 순서입니다.
- **결제 코드 없음**: 장바구니·체크아웃·가격 버튼이 사이트 안에 없습니다. Pro Pack은 푸터의 외부 Gumroad 링크(placeholder `https://gumroad.com/YOUR_HANDLE`)뿐이며, 그 이유는 Vercel Hobby 약관 제4조(개인·비상업 전용) 때문입니다.
- **대가성 표시 자리**: 페이지 맨 위 `Referral link` 스트립과 푸터 맨 아래 1줄 배너에 공정위/FTC 기준 안내 문구가 있습니다. `SITE_CONFIG.referralUrl`은 2026-12-26에 채웠으나 Pickle 초대장이 모두 소진되어 2026-12-29에 비웠고, 이제 그 자리에 `SITE_CONFIG.referralStatus`의 마감 안내 문구(`Pickle invite link: currently full (all invites used) as of 2026-12-29.`)가 표시됩니다.

## 핸들·링크 바꾸는 곳 (한 곳)
`app.js` 맨 위 `SITE_CONFIG`:

```js
const SITE_CONFIG = {
  handle: "@seoul.night.code",          // ← 실제 핸들 확정 시 이 한 줄
  tagline: '"I paint Seoul & sound with Python."',
  instagramUrl: "https://www.instagram.com/seoul.night.code/",  // ← 핸들 바꾸면 같이
  gumroadUrl: "https://gumroad.com/YOUR_HANDLE",                 // Pro pack 외부 링크
  referralUrl: "",                                              // 2026-12-26 입력, 2026-12-29 모든 초대장 소진으로 마감되어 비움
  referralStatus: "Pickle invite link: currently full (all invites used) as of 2026-12-29.",
  referralDisclosure: "Referral link disclosure: ...",
};
```

바꾸면 헤더 브랜드, 히어로, 푸터, 탭 제목(`document.title`), `og:title`, 인스타그램 링크가 한 번에 바뀝니다.

## 배포 (0원)
- **GitHub Pages**: 이 저장소의 `main` 브랜치 `/` 경로를 그대로 서빙합니다. 빌드가 없어 `.nojekyll`만 두면 됩니다.
- 배포 주소: https://gu960913.github.io/seoul-night-code/

## 산출물·원본 대응 (최종 v2)
| `assets/` 파일 | 원본 위치 | 비고 |
|---|---|---|
| `seoul_namsan_preview_v2.png` | `downloads/k-night-code-art/seoul_namsan_preview_v2.png` | 1080×1920 표지 (v2, `@seoul.night.code` 워터마크) |
| `seoul_namsan_reel_v2.mp4` | `downloads/k-night-code-art/seoul_namsan_reel_v2.mp4` | 1080×1920 · 60fps · 7.5s · 스테레오 AAC · 3D 패럴랙스 |
| `seoul_namsan_ascii.py` | `downloads/k-night-code-art/seoul_namsan_ascii.py` | 무료 배포용(#01). 72×40 터미널판 7.0s 루프, 표준 라이브러리만 사용 |
| `music_wave_preview_pickle.png` | `music_wave_art.py` 재렌더 결과 | 1080×1920 표지, `seoul.night.code` 워터마크 |
| `music_wave_reel_pickle.mp4` | `music_wave_art.py` 재렌더 결과 | 1080×1920 · 7.5s · 60fps · 스테레오 AAC, `seoul.night.code` 워터마크 |
| `music_wave_art.py` | 수정 전 백업: `downloads/music-wave-code-art-pickle/` | 무료 배포용(#02). 워터마크를 `seoul.night.code`로 바꾼 소스. numpy·Pillow·ffmpeg 필요 |

- `#01` v2·`#02` 모두 사이트에는 사본만 넣었고, `downloads/k-night-code-art/`와 `downloads/music-wave-code-art-pickle/`의 원본은 손대지 않았습니다(단 `#02` 원본 폴더는 수정 전 워터마크 상태의 백업).
- 무료 렌더러(`render_reel.py`, `seoul_namsan_v2.py`)는 판매용으로 남기고 사이트에 넣지 않았습니다. `seoul_namsan_v2.py`는 `main` 진입부까지 완결된 파일이며 #01 v2 렌더에 사용했습니다. `render_reel.py`는 구버전 v1(30fps·무음) 렌더러입니다.
- 구버전 v1 `seoul_namsan_reel.mp4`(30fps·무음)·`seoul_namsan_preview.png`는 갤러리 `assets/`에서 제외했습니다(원본은 `downloads/k-night-code-art/`에 있음).
- 구버전 화면 캡처 6장(`preview_*.png`)은 옛 #01 문구와 #02의 이전 워터마크가 보여 배포 폴더에서 빼고 `downloads/code-art-gallery-previews-v1-backup/`으로 옮겼습니다. 최종 v2 화면 캡처는 아직 없습니다.

## 알아 둘 점
- **#02 표지·영상의 워터마크는 `seoul.night.code`로 통일 완료**: 상단 헤더·코드 창 제목·하단 상태줄 모두 `seoul.night.code`입니다(`music_wave_art.py` 895·953·1028·1031번째 줄 수정 후 재렌더). #01 v2 표지·영상도 `@seoul.night.code`입니다.
- `og:image`는 v2 표지 `assets/seoul_namsan_preview_v2.png` 상대 경로입니다. 배포 후 공유 카드 이미지가 안 뜨면 절대 주소로 바꿔 주세요.
- 외부 요청은 하나도 없습니다(웹폰트 CDN·분석 도구·트래커 없음). 글꼴은 방문자의 시스템 모노스페이스로 표시됩니다.
- 사이트에는 게시판·계정 연동·서버가 없습니다.

---

Built with Pickle AI assistant. Pickle invite link: currently full (all invites used) as of 2026-12-29.
