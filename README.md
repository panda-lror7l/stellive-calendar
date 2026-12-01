# 📅 스텔라이브 캘린더 (비공식 팬 제작)

스텔라이브 멤버의 **생일 · 데뷔 기념일**과 공식 사이트의 **굿즈·행사 일정**을
아이폰 캘린더 · 구글 캘린더 · 아웃룩에 한 번에 구독하는 캘린더입니다.
한 번 구독하면 매일 자동으로 갱신되어, 새 공지가 알아서 들어옵니다.

> ⚠️ **비공식 팬 제작 캘린더입니다. 스텔라이브 공식 서비스가 아닙니다.**
> 일정의 원문은 항상 [stellive.me 공지](https://stellive.me/news)를 확인해 주세요.

**구독 페이지 → <https://panda-lror7l.github.io/stellive-calendar/>**

---

## 구독 링크

| 캘린더 | 아이폰 | 구글 캘린더 | 파일 |
| --- | --- | --- | --- |
| **전체** (생일·기념일 + 굿즈·행사) | [구독](webcal://panda-lror7l.github.io/stellive-calendar/stellive-all.ics) | [추가](https://calendar.google.com/calendar/render?cid=https%3A%2F%2Fpanda-lror7l.github.io%2Fstellive-calendar%2Fstellive-all.ics) | `stellive-all.ics` |
| **생일 · 기념일**만 | [구독](webcal://panda-lror7l.github.io/stellive-calendar/stellive-anniversary.ics) | [추가](https://calendar.google.com/calendar/render?cid=https%3A%2F%2Fpanda-lror7l.github.io%2Fstellive-calendar%2Fstellive-anniversary.ics) | `stellive-anniversary.ics` |
| **굿즈 · 행사**만 | [구독](webcal://panda-lror7l.github.io/stellive-calendar/stellive-events.ics) | [추가](https://calendar.google.com/calendar/render?cid=https%3A%2F%2Fpanda-lror7l.github.io%2Fstellive-calendar%2Fstellive-events.ics) | `stellive-events.ics` |

### 아이폰 · 아이패드
1. 이 페이지를 **사파리**로 엽니다. (카톡·인스타 안의 브라우저에서는 열리지 않을 수 있어요)
2. **아이폰 캘린더** 버튼 → “캘린더 구독” 화면에서 **구독** → 이름 확인 후 **저장**
3. 캘린더 앱 아래쪽 **캘린더** 목록에서 방금 추가한 캘린더를 체크

새로고침 주기는 *설정 → 캘린더 → 계정 → 구독한 캘린더*에서 바꿀 수 있습니다.

### 구글 캘린더
1. **구글 캘린더** 버튼을 누르고 로그인되어 있으면 바로 추가됩니다.
2. “URL을 확인하세요” 오류가 뜨면 카드 아래 **URL로 추가**를 누르세요.
   주소가 복사된 채 *다른 캘린더 → URL로 추가* 화면이 열리니 붙여넣고 **캘린더 추가**만 누르면 됩니다.
   (새로 만든 공개 피드에서 구글이 가끔 내는 오류로, 피드 자체는 정상입니다)
3. 구글은 구독 캘린더를 12~24시간 간격으로 가져갑니다. 추가 직후에는 조금 늦게 보일 수 있어요.

### 안드로이드 · PC · 아웃룩
- **링크 복사** 후 캘린더 앱의 “인터넷 캘린더 / URL로 추가”에 붙여넣습니다.
- 삼성 캘린더: 캘린더 → 캘린더 추가 → **인터넷 캘린더**
- 아웃룩: 캘린더 → 캘린더 추가 → **웹에서 구독**

---

## 담긴 내용

- **생일** — 활동 중인 14명 (1기 에버리스 2명, 2기 유니버스 4명, 3기 클리셰 4명, 4기 어비스 4명).
  매년 반복(`RRULE:FREQ=YEARLY`)되는 하루 종일 일정입니다.
- **기념일** — 스텔라이브를 만든 날(2022-12-28), 2·3·4기 데뷔일, 에버리스 재편일(2025-09-20).
  해체한 1기(미스틱) 데뷔 기념일은 반복 일정으로 넣지 않았고, 1기는 현재 유닛명인 **에버리스** 기준만 남겼습니다.
- **굿즈·행사** — `stellive.me/news` 공지에 **기간**이 적힌 일정만 옮깁니다.
  (예: 생일 한정 굿즈 예약 판매, 크리스마스 한정 굿즈, 팝업스토어 온라인 판매)

졸업한 멤버(아이리 칸나, 2024-12-02 졸업)와 해체한 유닛(1기 미스틱)은 `.ics`·다가오는 기념일에서
빠집니다. 그래서 12월 2일 칸나 생일이나 1월 7일 1기 기념일 같은 **지나간 사람·유닛의 미래 일정은 뜨지 않습니다**.
기록은 `data/anniversaries.json`의 `past_units`·`status` 값으로 남아 있어, 필요하면 다시 켤 수 있습니다.
(칸나는 `members`의 `status`를 `active`로, 1기는 `past_units`에서 `units`로 옮기면 됩니다.)

## 자동 업데이트

`.github/workflows/update-calendar.yml`이 **매일 09:00(KST)** 한 번씩

1. `stellive.me/news` RSS를 읽어 새 공지의 판매 기간을 뽑고 (`scripts/update_events.py`)
2. `.ics` 3종과 구독 페이지를 다시 만들고 (`scripts/generate_ics.py`)
3. 내용이 실제로 바뀌었을 때만 커밋합니다.

수동 실행은 Actions 탭 → **캘린더 자동 업데이트** → *Run workflow*.
피드를 못 받아오면 기존 일정을 그대로 두기 때문에, 사이트가 잠깐 막혀도 캘린더가 비지 않습니다.

## 자주 묻는 질문

- **일정이 안 보여요** — 캘린더 앱의 캘린더 목록에서 새 캘린더가 켜져 있는지 확인하세요.
- **업데이트가 늦어요** — 파일은 매일 새로 만들어지지만, 캘린더 앱이 다시 가져가는 주기는 앱마다 다릅니다(아이폰 몇 시간, 구글 12~24시간).
- **알림은 오나요?** — 기본은 알림 없음입니다. 하루 종일 일정으로만 표시되고, 원하면 캘린더 앱에서 직접 알림을 추가할 수 있습니다.
- **날짜가 틀렸어요** — 이슈로 알려 주세요. 생일은 공식 프로필, 데뷔일은 공식 공지와 위키를 대조해 넣었습니다.

## 구조

```
data/anniversaries.json      멤버 생일·데뷔일·기수 기념일 (출처 표기)
data/events.json             공지에서 뽑은 굿즈·행사 기간 (자동 생성)
data/news.json               구독 페이지에 보여 줄 최신 공지 (자동 생성)
data/manual_events.json      손으로 추가하는 일정 (자동 갱신에도 지워지지 않음)
scripts/update_events.py     stellive.me/news → events.json
scripts/generate_ics.py      .ics 3종 + docs/index.html 생성
scripts/template_index.html  구독 페이지 템플릿
docs/                        GitHub Pages 로 배포되는 결과물
tests/                       기간 파싱·iCalendar 형식 테스트 (14개)
```

직접 실행해 보기:

```bash
python3 scripts/update_events.py     # 새 공지 확인 (인터넷 필요)
python3 scripts/generate_ics.py      # .ics + 페이지 생성
python3 -m unittest discover -s tests -v
```

## 데이터 출처

- 생일: `stellive.me` 공식 멤버 프로필 (2026-12-01 확인)
- 데뷔일·기념일: 스텔라이브 공식 공지, 한국어 위키백과 「스텔라이브」 연혁
- 굿즈·행사: `stellive.me/news` 공지 본문의 판매 일정

## 라이선스

MIT License · Copyright (c) 2026 panda-lror7l
