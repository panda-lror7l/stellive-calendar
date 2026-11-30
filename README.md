# 📅 스텔라이브 캘린더 (비공식)

스텔라이브 멤버의 **생일 · 데뷔 기념일**과 공식 사이트에 올라오는 **굿즈·행사 일정**을
아이폰 캘린더와 구글 캘린더에 한 번에 구독하는 캘린더입니다.

> ⚠️ **비공식 팬 제작 캘린더입니다. 스텔라이브 공식 서비스가 아닙니다.**

**구독 페이지 → <https://panda-lror7l.github.io/stellive-calendar/>**

## 바로 구독하기

| 캘린더 | 아이폰 | 구글 | 파일 |
| --- | --- | --- | --- |
| 전체 (생일·기념일 + 굿즈·행사) | [구독](webcal://panda-lror7l.github.io/stellive-calendar/stellive-all.ics) | [추가](https://calendar.google.com/calendar/render?cid=https%3A%2F%2Fpanda-lror7l.github.io%2Fstellive-calendar%2Fstellive-all.ics) | `stellive-all.ics` |
| 생일 · 기념일만 | [구독](webcal://panda-lror7l.github.io/stellive-calendar/stellive-anniversary.ics) | [추가](https://calendar.google.com/calendar/render?cid=https%3A%2F%2Fpanda-lror7l.github.io%2Fstellive-calendar%2Fstellive-anniversary.ics) | `stellive-anniversary.ics` |
| 굿즈 · 행사만 | [구독](webcal://panda-lror7l.github.io/stellive-calendar/stellive-events.ics) | [추가](https://calendar.google.com/calendar/render?cid=https%3A%2F%2Fpanda-lror7l.github.io%2Fstellive-calendar%2Fstellive-events.ics) | `stellive-events.ics` |

- **아이폰**: 위 링크를 누르면 캘린더 앱이 열리고 "구독"을 누르면 끝. (Safari에서 열어 주세요)
- **구글 캘린더**: 버튼을 눌러 로그인 후 추가. 구글 쪽에서 “URL을 확인하세요” 오류가 뜨면(새로 만든 공개
  피드에서 가끔 발생) 카드 아래 **URL로 추가** 를 누르세요. 주소가 복사된 채 구글 캘린더의
  *다른 캘린더 → URL로 추가* 화면이 열리니 붙여넣고 **캘린더 추가**만 누르면 됩니다.
- **안드로이드/PC**: `.ics` 주소를 캘린더 앱의 "인터넷 캘린더"에 등록하면 됩니다.

## 담긴 내용

- **생일** — 2026년 12월 기준 활동 중인 14명 (1기 에버리스 2명, 2기 유니버스 4명,
  3기 클리셰 4명, 4기 어비스 4명). 매년 반복(`RRULE:FREQ=YEARLY`)되는 하루 종일 일정입니다.
- **기념일** — 스텔라이브 결성일(2022-12-28), 기수별 데뷔일(1·2·3·4기), 에버리스 재편일.
- **굿즈·행사** — `stellive.me/news` 공지에 적힌 판매 기간을 그대로 옮깁니다.
  (예: 생일 한정 굿즈 예약 판매, 크리스마스 굿즈, 팝업스토어 온라인 판매)

졸업 멤버(아이리 칸나, 2024-12-02 졸업)는 캘린더에서 제외했습니다. 데이터에는 남아 있어
`data/anniversaries.json` 의 `status` 를 `active` 로 바꾸면 다시 나옵니다.

## 자동 업데이트

`.github/workflows/update-calendar.yml` 이 **매일 09:00(KST)** 한 번씩

1. `stellive.me/news` RSS를 읽어 새 공지의 판매 기간을 뽑고 (`scripts/update_events.py`)
2. `.ics` 3종과 구독 페이지를 다시 만들고 (`scripts/generate_ics.py`)
3. 내용이 바뀌었을 때만 커밋합니다.

수동으로 돌리려면 Actions 탭 → **캘린더 자동 업데이트** → *Run workflow*.

## 구조

```
data/anniversaries.json   멤버 생일·데뷔일·기수 기념일 (출처 표기)
data/events.json          공지에서 뽑은 굿즈·행사 기간 (자동 생성)
data/news.json            구독 페이지에 보여 줄 최신 공지 (자동 생성)
data/manual_events.json   손으로 추가하는 일정 (지워지지 않음)
scripts/update_events.py  stellive.me/news → events.json
scripts/generate_ics.py   .ics 3종 + docs/index.html 생성
scripts/template_index.html  구독 페이지 템플릿
docs/                     GitHub Pages 로 배포되는 결과물
tests/                    기간 파싱·iCalendar 형식 테스트
```

직접 실행해 보기:

```bash
python3 scripts/update_events.py
python3 scripts/generate_ics.py
python3 -m unittest discover -s tests -v
```

## 데이터 출처

- 생일: `stellive.me` 공식 멤버 프로필 (2026-12-01 확인)
- 데뷔일·기념일: 스텔라이브 공식 공지, 한국어 위키백과 「스텔라이브」 연혁
- 굿즈·행사: `stellive.me/news` 공지 본문의 판매 일정

날짜가 틀렸거나 새 일정이 필요하면 이슈로 알려 주세요.

## 라이선스

MIT License. Copyright (c) 2026 panda-lror7l
