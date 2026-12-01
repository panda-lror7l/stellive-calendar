#!/usr/bin/env python3
"""stellive.me/news 를 읽어 굿즈·행사 판매 기간을 data/events.json 으로 정리한다.

- 공식 뉴스 RSS(https://stellive.me/news/rss)를 우선 사용한다. RSS 본문에 판매 기간이
  그대로 들어 있어 글마다 다시 받아올 필요가 없다.
- RSS가 막히거나 비어 있으면 기존 data/events.json 을 그대로 둔다(캘린더를 비우지 않음).
- data/manual_events.json 의 손으로 넣은 일정은 항상 합쳐진다.
"""

from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RSS_URL = "https://stellive.me/news/rss"
KST = timezone(timedelta(hours=9))

# "2026년 12월 1일 (화) 12시 정오부터" 처럼 요일·시각이 붙는 표기를 모두 받는다.
DATE_RE = re.compile(
    r"(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일"
    r"(?:\s*\([^)]{1,4}\))?"
    r"(?:\s*(?:"
    r"(?P<noon>정오)"
    r"|(?P<hour>\d{1,2})\s*시(?:\s*(?P<minute>\d{1,2})\s*분)?"
    r"|(?P<hour2>\d{1,2}):(?P<minute2>\d{2})"
    r"))?"
)

CATEGORY_ORDER = ["GOODS", "EVENT", "MUSIC", "CONTENTS", "OTHERS"]
TITLE_NOISE = [
    "예약 판매 선안내",
    "예약 판매 오픈",
    "예약 판매 마감 임박",
    "판매 오픈 안내",
    "판매 마감 임박",
    "판매 오픈",
    "예약 판매",
    "선안내",
    "마감 임박",
    "오픈",
    "안내",
]


def log(message: str) -> None:
    print(message, flush=True)


def fetch(url: str, attempts: int = 3) -> bytes | None:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
        ),
        "Accept": "application/rss+xml, application/xml, text/xml, */*",
        "Accept-Language": "ko-KR,ko;q=0.9",
    }
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as error:
            log(f"  {url} 요청 실패 ({attempt}/{attempts}): {error}")
            if attempt < attempts:
                time.sleep(5 * attempt)
    return None


def strip_html(raw: str) -> str:
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(p|div|li|tr|h[1-6]|hr)>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def parse_date_match(match: re.Match) -> dict:
    hour = minute = None
    if match.group("noon"):
        hour, minute = 12, 0
    elif match.group("hour"):
        hour = int(match.group("hour"))
        minute = int(match.group("minute") or 0)
    elif match.group("hour2"):
        hour = int(match.group("hour2"))
        minute = int(match.group("minute2"))
    return {
        "y": int(match.group(1)),
        "m": int(match.group(2)),
        "d": int(match.group(3)),
        "hh": hour,
        "mm": minute,
    }


def to_datetime(parts: dict, default_hour: int = 0, default_minute: int = 0) -> datetime | None:
    try:
        return datetime(
            parts["y"], parts["m"], parts["d"],
            parts["hh"] if parts["hh"] is not None else default_hour,
            parts["mm"] if parts["mm"] is not None else default_minute,
            tzinfo=KST,
        )
    except ValueError:
        return None


def find_periods(text: str) -> list[tuple[datetime, datetime]]:
    """'A부터 ... B까지' 또는 'A ~ B' 형태의 기간만 뽑는다."""
    periods: list[tuple[datetime, datetime]] = []

    for end_word in re.finditer("까지", text):
        window_start = max(0, end_word.start() - 140)
        before = text[window_start:end_word.start()]
        start_word = before.rfind("부터")
        if start_word == -1:
            continue
        start_text = before[:start_word]
        middle = before[start_word + 2:]

        starts = list(DATE_RE.finditer(start_text))
        ends = list(DATE_RE.finditer(middle))
        if not starts or not ends:
            continue

        start_parts = parse_date_match(starts[-1])
        end_parts = parse_date_match(ends[-1])
        start_dt = to_datetime(start_parts)
        end_dt = to_datetime(end_parts, default_hour=23, default_minute=59)
        if not start_dt or not end_dt:
            continue
        if end_parts["hh"] is None:
            end_dt = end_dt.replace(hour=23, minute=59)
        if end_dt < start_dt or end_dt - start_dt > timedelta(days=400):
            continue
        periods.append((start_dt, end_dt))

    if not periods:
        # "2026년 12월 1일 ~ 2027년 1월 1일" 처럼 물결표로 이어진 기간
        matches = list(DATE_RE.finditer(text))
        for first, second in zip(matches, matches[1:]):
            gap = text[first.end(): second.start()]
            if not re.fullmatch(r"[\s~\-–—]*", gap):
                continue
            start_dt = to_datetime(parse_date_match(first))
            end_parts = parse_date_match(second)
            end_dt = to_datetime(end_parts, default_hour=23, default_minute=59)
            if not start_dt or not end_dt:
                continue
            if end_parts["hh"] is None:
                end_dt = end_dt.replace(hour=23, minute=59)
            if timedelta(0) < end_dt - start_dt <= timedelta(days=400):
                periods.append((start_dt, end_dt))

    return periods


def normalize_title(title: str) -> str:
    value = title
    for noise in TITLE_NOISE:
        value = value.replace(noise, " ")
    value = re.sub(r"<[^>]*>", " ", value)
    return re.sub(r"[^0-9A-Za-z가-힣]+", "", value).lower()


def item_category(item: ET.Element) -> str:
    names = [(c.text or "").strip().upper() for c in item.findall("category")]
    for name in CATEGORY_ORDER:
        if name in names:
            return name
    return "OTHERS"


def news_id_of(link: str) -> str:
    match = re.search(r"/news/(\d+)", link or "")
    return match.group(1) if match else ""


def parse_feed(raw: bytes) -> list[dict]:
    root = ET.fromstring(raw)
    entries = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        description = item.findtext("description") or ""
        published = (item.findtext("pubDate") or "").strip()
        try:
            published_dt = parsedate_to_datetime(published)
            if published_dt.tzinfo is None:
                published_dt = published_dt.replace(tzinfo=KST)
        except (TypeError, ValueError):
            published_dt = None
        entries.append(
            {
                "title": html.unescape(title),
                "link": link,
                "text": strip_html(description),
                "published": published_dt,
                "category": item_category(item),
                "news_id": news_id_of(link),
            }
        )
    return entries


def build_events(entries: list[dict], now: datetime) -> list[dict]:
    candidates: dict[str, dict] = {}
    for entry in entries:
        if entry["category"] not in ("GOODS", "EVENT") or not entry["news_id"]:
            continue
        for start_dt, end_dt in find_periods(entry["text"]):
            if end_dt < now - timedelta(days=1):
                continue
            period = f"{start_dt:%Y.%m.%d %H:%M} ~ {end_dt:%Y.%m.%d %H:%M}"
            uid = f"news-{entry['news_id']}@stellive-calendar"
            candidates[uid] = {
                "uid": uid,
                "title": entry["title"],
                "start": start_dt.isoformat(),
                "end": end_dt.isoformat(),
                "all_day": False,
                "category": entry["category"],
                "url": entry["link"],
                "summary": f"{entry['title']} ({period})",
                "_news_id": int(entry["news_id"]),
            }
    return list(candidates.values())


def uid_news_id(uid: str) -> int:
    match = re.match(r"news-(\d+)@", uid or "")
    return int(match.group(1)) if match else 0


def dedupe(events: list[dict], manual_uids: set[str]) -> list[dict]:
    """같은 UID 는 하나만, 같은 기간을 알리는 다른 글은 가장 최근 글만 남긴다.

    `events` 는 우선순위가 낮은 것부터 높은 것 순서로 넘긴다(뒤에 오는 것이 이김).
    """
    by_uid: dict[str, dict] = {}
    for event in events:
        by_uid[event["uid"]] = event

    best: dict[str, tuple[int, dict]] = {}
    for event in by_uid.values():
        key = f"{normalize_title(event.get('title', ''))}|{event.get('start')}|{event.get('end')}"
        score = 10**9 if event["uid"] in manual_uids else uid_news_id(event["uid"])
        if key not in best or score >= best[key][0]:
            best[key] = (score, event)
    result = []
    for _, event in best.values():
        event = {k: v for k, v in event.items() if not k.startswith("_")}
        result.append(event)
    result.sort(key=lambda e: (e.get("start", ""), e.get("title", "")))
    return result


def load_json(path: Path, fallback):
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return fallback


def end_in_future(event: dict, now: datetime) -> bool:
    raw = event.get("end") or event.get("start") or ""
    try:
        end_dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return False
    if end_dt.tzinfo is None:
        end_dt = end_dt.replace(tzinfo=KST)
    if event.get("all_day") and len(raw) == 10:
        end_dt = end_dt.replace(hour=23, minute=59)
    return end_dt >= now - timedelta(days=1)


def news_main() -> int:
    now = datetime.now(KST)
    DATA.mkdir(exist_ok=True)
    events_path = DATA / "events.json"
    news_path = DATA / "news.json"

    previous = load_json(events_path, {"events": []})
    previous_events = previous.get("events", []) if isinstance(previous, dict) else []

    raw = fetch(RSS_URL)
    entries: list[dict] = []
    if raw:
        try:
            entries = parse_feed(raw)
        except ET.ParseError as error:
            log(f"RSS 파싱 실패: {error}")

    if not entries:
        log("새 공지를 받지 못했습니다. 기존 일정을 그대로 둡니다.")
        return 0

    log(f"공지 {len(entries)}건을 읽었습니다.")
    fresh = build_events(entries, now)

    manual_payload = load_json(DATA / "manual_events.json", {"events": []})
    manual_events = []
    for event in manual_payload.get("events", []):
        uid = event.get("uid") or f"manual-{normalize_title(event.get('title', ''))}@stellive-calendar"
        manual_events.append({**event, "uid": uid, "category": event.get("category", "EVENT")})
    manual_uids = {event["uid"] for event in manual_events}

    # RSS에서 밀려난 예전 일정도 아직 안 끝났으면 유지한다.
    kept = [event for event in previous_events if end_in_future(event, now)]
    all_events = dedupe(kept + fresh + manual_events, manual_uids)

    payload = {
        "generated": (
            previous.get("generated")
            if previous_events == all_events and previous.get("generated")
            else now.isoformat(timespec="seconds")
        ),
        "source": f"{RSS_URL} + data/manual_events.json",
        "events": all_events,
    }
    with events_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    log(f"일정 {len(all_events)}건을 data/events.json 에 저장했습니다.")

    news_items = []
    for entry in entries:
        published = entry["published"]
        news_items.append(
            {
                "title": entry["title"],
                "date": published.strftime("%Y.%m.%d") if published else "",
                "url": entry["link"],
                "category": entry["category"],
            }
        )
        if len(news_items) >= 6:
            break
    if news_items and news_items != (load_json(news_path, {}) or {}).get("items"):
        with news_path.open("w", encoding="utf-8") as handle:
            json.dump({"generated": now.isoformat(timespec="seconds"), "items": news_items}, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        log(f"최신 공지 {len(news_items)}건을 data/news.json 에 저장했습니다.")
    return 0


def main() -> int:
    """공지 확인 + 확정 방송 확인을 한 번에.

    워크플로가 `update_events.py` 한 단계만 돌려도 방송 일정이 함께 갱신되도록
    여기서 `update_schedules` 를 이어서 돌린다. 방송 쪽이 실패해도 공지 결과는 그대로 둔다.
    """
    code = news_main()
    try:
        import update_schedules

        update_schedules.main()
    except Exception as error:  # noqa: BLE001 - 방송 실패가 캘린더 생성을 막지 않게
        log(f"방송 일정 확인 실패: {error}")
    return code


if __name__ == "__main__":
    sys.exit(main())
