#!/usr/bin/env python3
"""data/*.json 을 읽어 iCalendar(.ics) 피드와 구독 페이지(docs/index.html)를 만든다.

    python scripts/generate_ics.py

결과
    docs/stellive-all.ics          생일·기념일 + 굿즈·행사
    docs/stellive-anniversary.ics  생일·데뷔·기수 기념일만
    docs/stellive-birthdays.ics    활동 멤버 생일만
    docs/stellive-events.ics       공지·굿즈·행사만
    docs/schedules.ics             확정 방송 전체 (StelLight)
    docs/schedules/{member}.ics    멤버별 확정 방송 (활동 중 14명)
    docs/index.html                원클릭 구독 페이지
"""


from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DOCS = ROOT / "docs"
KST = timezone(timedelta(hours=9))

BASE_URL = "https://panda-lror7l.github.io/stellive-calendar"
SITE_TITLE = "스텔라이브 캘린더"
PRODID = "-//panda-lror7l//Stellive Calendar (unofficial fan project)//KO"
UID_DOMAIN = "stellive-calendar.panda-lror7l.github.io"

STELLIGHT_BASE = "https://stellight.fans"
BROADCAST_MINUTES = 60  # StelLight에는 종료 시각이 없어 1시간으로 표시한다.
WEEKDAYS = ("월", "화", "수", "목", "금", "토", "일")

BIRTHDAY_BASE_YEAR = 2020
DISCLAIMER = "비공식 팬 제작 캘린더입니다. 스텔라이브 공식 서비스가 아닙니다."


# ---------------------------------------------------------------- iCalendar


def esc(value: str) -> str:
    value = (value or "").replace("\\", "\\\\")
    value = value.replace(";", "\\;").replace(",", "\\,")
    value = value.replace("\r\n", "\n").replace("\n", "\\n")
    return value


def fold(line: str) -> str:
    """RFC 5545: 한 줄은 75옥텟을 넘지 않게 접고, 이어지는 줄은 공백으로 시작한다.

    가능하면 공백 자리에서 접어 원문이 읽히게 하고, 이스케이프(\\n) 중간은 자르지 않는다.
    """
    if len(line.encode("utf-8")) <= 75:
        return line
    parts: list[str] = []
    rest = line
    while len(rest.encode("utf-8")) > 75:
        size = 0
        cut = 0
        for index, char in enumerate(rest):
            char_size = len(char.encode("utf-8"))
            if size + char_size > 75:
                break
            size += char_size
            cut = index + 1
        while cut > 1 and rest[cut - 1] == "\\":
            cut -= 1
        window = rest[:cut]
        space = window.rfind(" ")
        if space >= max(10, cut - 30):
            cut = space
        if cut <= 0:
            cut = 1
        parts.append(rest[:cut])
        rest = " " + rest[cut:]
    parts.append(rest)
    return "\r\n".join(parts)


def stamp(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def date_line(name: str, value: date, params: str = "VALUE=DATE") -> str:
    return f"{name};{params}:{value.strftime('%Y%m%d')}" if params else f"{name}:{value.strftime('%Y%m%d')}"


def event_block(
    uid: str,
    summary: str,
    description: str,
    categories: str,
    dtstamp: str,
    dtstart: str,
    dtend: str,
    rrule: str | None = None,
    url: str | None = None,
) -> list[str]:
    lines = [
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{dtstamp}",
        dtstart,
        dtend,
    ]
    if rrule:
        lines.append(f"RRULE:{rrule}")
    lines += [
        f"SUMMARY:{esc(summary)}",
        f"DESCRIPTION:{esc(description)}",
        f"CATEGORIES:{esc(categories)}",
        "TRANSP:TRANSPARENT",
    ]
    if url:
        lines.append(f"URL:{url}")
    lines.append("END:VEVENT")
    return lines


def calendar(name: str, description: str, blocks: list[str]) -> str:
    header = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{esc(name)}",
        f"X-WR-CALDESC:{esc(description)}",
        "X-WR-TIMEZONE:Asia/Seoul",
        "REFRESH-INTERVAL;VALUE=DURATION:PT12H",
        "X-PUBLISHED-TTL:PT12H",
        "BEGIN:VTIMEZONE",
        "TZID:Asia/Seoul",
        "X-LIC-LOCATION:Asia/Seoul",
        "BEGIN:STANDARD",
        "DTSTART:19700101T000000",
        "TZOFFSETFROM:+0900",
        "TZOFFSETTO:+0900",
        "TZNAME:KST",
        "END:STANDARD",
        "END:VTIMEZONE",
    ]
    body = header + blocks + ["END:VCALENDAR"]
    return "\r\n".join(fold(line) if line.startswith(("SUMMARY", "DESCRIPTION", "X-WR-CALDESC", "X-WR-CALNAME")) else line for line in body) + "\r\n"


def active_members(anniversaries: dict) -> list[dict]:
    """지금 활동 중인 멤버만. 졸업한 멤버는 반복 일정에서 완전히 빠진다."""
    return [m for m in anniversaries.get("members", []) if m.get("status", "active") == "active"]


def recurring_units(anniversaries: dict) -> list[dict]:
    """해체한 유닛(past_units·status=disbanded)은 빼고, 지금 이어지는 기념일만."""
    return [
        u
        for u in anniversaries.get("units", [])
        if u.get("recurring", True) and u.get("status") != "disbanded"
    ]


def recurring_generations(anniversaries: dict) -> list[dict]:
    """기수 데뷔 기념일. 데뷔일이 확인된 기수(1~4기)를 모두 해마다 반복한다."""
    return [
        g
        for g in anniversaries.get("generations", [])
        if g.get("date") and g.get("status") != "disbanded"
    ]


def anniversary_entries(anniversaries: dict) -> list[dict]:
    """구독 페이지가 쓰는 기념일 목록. 설립·재편 기념일과 기수 데뷔 기념일을 한 줄로 맞춘다."""
    entries = []
    for unit in recurring_units(anniversaries):
        entries.append(
            {
                "id": unit["id"],
                "name": unit["name"],
                "short": unit.get("short", unit["name"]),
                "date": unit["date"],
                "note": unit.get("note", ""),
                "kind": "unit",
            }
        )
    for gen in recurring_generations(anniversaries):
        entries.append(
            {
                "id": gen["id"],
                "name": gen["name"],
                "short": gen.get("short", gen["name"]),
                "date": gen["date"],
                "note": gen.get("note", ""),
                "kind": "generation",
            }
        )
    return entries


def birthday_blocks(anniversaries: dict, dtstamp: str) -> list[str]:
    """활동 중인 멤버의 생일만. 데뷔일·기념일은 들어가지 않는다."""
    blocks: list[str] = []
    for member in active_members(anniversaries):
        month, day = (int(part) for part in member["birthday"].split("-"))
        start = date(BIRTHDAY_BASE_YEAR, month, day)
        end = start + timedelta(days=1)
        description = (
            f"{member['name']} ({member['generation']} {member['unit']}) 생일\n"
            f"데뷔: {member['debut']}\n"
            f"공식 프로필: {member['profile']}\n{DISCLAIMER}"
        )
        blocks += event_block(
            uid=f"birthday-{member['id']}@{UID_DOMAIN}",
            summary=f"🎂 {member['name']} 생일",
            description=description,
            categories="생일",
            dtstamp=dtstamp,
            dtstart=date_line("DTSTART", start),
            dtend=date_line("DTEND", end),
            rrule="FREQ=YEARLY",
            url=member["profile"],
        )
    return blocks


def anniversary_blocks(anniversaries: dict, dtstamp: str) -> list[str]:
    blocks = birthday_blocks(anniversaries, dtstamp)
    for unit in recurring_units(anniversaries):
        start = date.fromisoformat(unit["date"])
        description = f"{unit['name']} ({unit['date']})\n{unit.get('note', '')}\n{DISCLAIMER}"
        blocks += event_block(
            uid=f"anniversary-{unit['id']}@{UID_DOMAIN}",
            summary=f"✨ {unit['name']}",
            description=description,
            categories="기념일",
            dtstamp=dtstamp,
            dtstart=date_line("DTSTART", start),
            dtend=date_line("DTEND", start + timedelta(days=1)),
            rrule="FREQ=YEARLY",
            url="https://stellive.me/talents",
        )
    return blocks


def generation_blocks(anniversaries: dict, dtstamp: str) -> list[str]:
    """기수 데뷔 기념일. 멤버 한 명이 아니라 기수 전체의 데뷔 날이라 데뷔일 기준으로 매년 반복한다."""
    blocks: list[str] = []
    for gen in recurring_generations(anniversaries):
        start = date.fromisoformat(gen["date"])
        rows = [f"{gen['name']} · {start.year}.{start.month:02d}.{start.day:02d}"]
        for member in gen.get("members", []):
            when = date.fromisoformat(member["debut"])
            line = f"{member['name']} {when.year}.{when.month:02d}.{when.day:02d} 데뷔"
            if member.get("graduated"):
                ended = date.fromisoformat(member["graduated"])
                line += f" ({ended.year}.{ended.month:02d}.{ended.day:02d} 졸업)"
            rows.append(line)
        if gen.get("sources"):
            rows.append(f"출처: {gen['sources'][0]}")
        rows.append(DISCLAIMER)
        blocks += event_block(
            uid=f"generation-{gen['id']}@{UID_DOMAIN}",
            summary=f"✨ {gen['name']}",
            description="\n".join(rows),
            categories="기수 기념일",
            dtstamp=dtstamp,
            dtstart=date_line("DTSTART", start),
            dtend=date_line("DTEND", start + timedelta(days=1)),
            rrule="FREQ=YEARLY",
            url="https://stellive.me/talents",
        )
    return blocks


def debut_blocks(anniversaries: dict, dtstamp: str) -> list[str]:
    """활동 멤버의 데뷔 기념일. 데뷔한 날을 시작으로 매년 같은 날짜에 반복한다."""
    blocks: list[str] = []
    for member in active_members(anniversaries):
        start = date.fromisoformat(member["debut"])
        description = (
            f"{member['name']} ({member['generation']} {member['unit']}) 데뷔 기념일\n"
            f"데뷔: {start.year}.{start.month:02d}.{start.day:02d}\n"
            f"공식 프로필: {member['profile']}\n{DISCLAIMER}"
        )
        blocks += event_block(
            uid=f"debut-{member['id']}@{UID_DOMAIN}",
            summary=f"🎉 {member['name']} 데뷔 기념일",
            description=description,
            categories="데뷔 기념일",
            dtstamp=dtstamp,
            dtstart=date_line("DTSTART", start),
            dtend=date_line("DTEND", start + timedelta(days=1)),
            rrule="FREQ=YEARLY",
            url=member["profile"],
        )
    return blocks


def parse_local(value: str) -> datetime:
    """StelLight는 오프셋 없는 KST 로컬 시각을 준다."""
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=KST)
    return parsed.astimezone(KST)


def parse_dt(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=KST)
    return parsed.astimezone(KST)


def event_blocks(events: list[dict], dtstamp: str) -> list[str]:
    blocks: list[str] = []
    for event in events:
        start = parse_dt(event["start"])
        end = parse_dt(event["end"])
        category = event.get("category", "EVENT")
        icon = {"GOODS": "🛍️", "EVENT": "📢", "MUSIC": "🎵", "CONTENTS": "🎬"}.get(category, "📢")
        label = {"GOODS": "굿즈·판매", "EVENT": "행사·공지", "MUSIC": "음악", "CONTENTS": "콘텐츠"}.get(category, "공지")
        description = (
            f"{event['title']}\n"
            f"기간: {start:%Y.%m.%d %H:%M} ~ {end:%Y.%m.%d %H:%M} (KST)\n"
            f"공지: {event.get('url', '')}\n{DISCLAIMER}"
        )
        blocks += event_block(
            uid=event["uid"],
            summary=f"{icon} {event['title']}",
            description=description,
            categories=label,
            dtstamp=dtstamp,
            dtstart=f"DTSTART;TZID=Asia/Seoul:{start:%Y%m%dT%H%M%S}",
            dtend=f"DTEND;TZID=Asia/Seoul:{end:%Y%m%dT%H%M%S}",
            url=event.get("url"),
        )
    return blocks


def count_events(blocks: list[str]) -> int:
    return sum(1 for line in blocks if line == "BEGIN:VEVENT")


def broadcast_blocks(
    broadcasts: list[dict], dtstamp: str, member_name: str | None = None
) -> list[str]:
    """확정 방송 VEVENT. member_name 을 주면 그 멤버 방송만 만든다."""
    blocks: list[str] = []
    for item in broadcasts:
        if member_name and item.get("member") != member_name:
            continue
        start = parse_local(item["start"])
        end = start + timedelta(minutes=BROADCAST_MINUTES)
        emoji = item.get("emoji") or "🎥"
        summary = (
            f"{emoji} {item['title']}"
            if member_name
            else f"{emoji} {item['member']} · {item['title']}"
        )
        rows = [f"{item['member']} 확정 방송", item["title"]]
        if item.get("remark"):
            rows.append(f"비고: {item['remark']}")
        rows.append(f"시작: {start:%Y.%m.%d} ({WEEKDAYS[start.weekday()]}) {start:%H:%M} KST")
        rows.append(f"종료 시각은 StelLight에 없어 {BROADCAST_MINUTES}분으로 표시합니다.")
        rows.append(f"출처: StelLight ({STELLIGHT_BASE}, MIT)")
        rows.append(DISCLAIMER)
        blocks += event_block(
            uid=f"stellight-{item['id']}@{UID_DOMAIN}",
            summary=summary,
            description="\n".join(rows),
            categories="확정 방송",
            dtstamp=dtstamp,
            dtstart=f"DTSTART;TZID=Asia/Seoul:{start:%Y%m%dT%H%M%S}",
            dtend=f"DTEND;TZID=Asia/Seoul:{end:%Y%m%dT%H%M%S}",
            url=STELLIGHT_BASE,
        )
    return blocks


# ---------------------------------------------------------------- 웹페이지


def upcoming_birthdays(members: list[dict], today: date, limit: int = 6) -> list[dict]:
    items = []
    for member in members:
        if member.get("status", "active") != "active":
            continue
        month, day = (int(part) for part in member["birthday"].split("-"))
        for year in (today.year, today.year + 1):
            try:
                when = date(year, month, day)
            except ValueError:
                continue
            if when >= today:
                items.append(
                    {
                        "name": member["name"],
                        "kind": "생일",
                        "unit": f"{member['generation']} {member['unit']}",
                        "date": when.isoformat(),
                        "days": (when - today).days,
                        "url": member["profile"],
                    }
                )
                break
    items.sort(key=lambda item: item["days"])
    return items[:limit]


def upcoming_broadcasts(broadcasts: list[dict], now: datetime, limit: int = 8) -> list[dict]:
    soon = []
    for item in broadcasts:
        try:
            start = parse_local(item["start"])
        except (KeyError, ValueError):
            continue
        if start + timedelta(minutes=BROADCAST_MINUTES) < now:
            continue
        soon.append(
            {
                "id": item.get("id"),
                "member": item.get("member", ""),
                "emoji": item.get("emoji", "🎥"),
                "title": item.get("title", ""),
                "remark": item.get("remark", ""),
                "start": start.isoformat(),
            }
        )
    soon.sort(key=lambda item: item["start"])
    return soon[:limit]


def render_page(payload: dict, template: str, generated_at: datetime) -> str:
    data_json = json.dumps(payload, ensure_ascii=False, indent=2)
    html_text = template
    html_text = html_text.replace("__DATA_JSON__", data_json)
    html_text = html_text.replace("__UPDATED__", f"{generated_at:%Y.%m.%d %H:%M} KST")
    return html_text


def load_json(path: Path, fallback):
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return fallback


def main() -> int:
    now = datetime.now(KST)
    DOCS.mkdir(exist_ok=True)

    anniversaries = load_json(DATA / "anniversaries.json", {"units": [], "members": []})
    events_payload = load_json(DATA / "events.json", {"events": []})
    news_payload = load_json(DATA / "news.json", {"items": []})
    events = events_payload.get("events", [])

    # 자료가 실제로 바뀔 때만 결과물이 바뀌도록, 생성 시각은 data/events.json 의
    # generated 값을 따른다(같은 자료로 다시 돌려도 파일이 달라지지 않음).
    generated_at = now
    raw_generated = events_payload.get("generated")
    if raw_generated:
        try:
            generated_at = datetime.fromisoformat(raw_generated)
            if generated_at.tzinfo is None:
                generated_at = generated_at.replace(tzinfo=KST)
        except ValueError:
            generated_at = now

    schedules_payload = load_json(
        DATA / "schedules.json", {"schedules": [], "members": []}
    )
    broadcasts = schedules_payload.get("schedules", [])
    broadcast_generated = schedules_payload.get("generated")
    if broadcast_generated:
        try:
            stamp_dt = datetime.fromisoformat(broadcast_generated)
            if stamp_dt.tzinfo is None:
                stamp_dt = stamp_dt.replace(tzinfo=KST)
            generated_at = max(generated_at, stamp_dt)
        except ValueError:
            pass
    dtstamp = stamp(generated_at)

    birthdays = birthday_blocks(anniversaries, dtstamp)
    anniversary_list = anniversary_blocks(anniversaries, dtstamp)
    generations = generation_blocks(anniversaries, dtstamp)
    debuts = debut_blocks(anniversaries, dtstamp)
    event_list = event_blocks(events, dtstamp)
    broadcast_list = broadcast_blocks(broadcasts, dtstamp)

    active = active_members(anniversaries)
    member_feeds = []
    for member in active:
        member_broadcasts = broadcast_blocks(broadcasts, dtstamp, member_name=member["name"])
        member_feeds.append((member, member_broadcasts))

    files = {
        "stellive-all.ics": calendar(
            "스텔라이브 전체 캘린더",
            "스텔라이브 멤버 생일·데뷔 기념일, 1기 에버리스·2~4기 기수 데뷔 기념일과 공지·굿즈 일정. " + DISCLAIMER,
            anniversary_list + generations + event_list,
        ),
        "stellive-anniversary.ics": calendar(
            "스텔라이브 생일·기념일",
            "스텔라이브 멤버 생일과 데뷔 기념일, 1기 에버리스·2~4기 기수 데뷔 기념일. " + DISCLAIMER,
            anniversary_list + generations,
        ),
        "stellive-birthdays.ics": calendar(
            "스텔라이브 생일만",
            f"활동 중인 멤버 {len(active)}명의 생일만 매년 반복합니다. 데뷔·기수 기념일과 굿즈·방송은 들어가지 않습니다. "
            + DISCLAIMER,
            birthdays,
        ),
        "stellive-events.ics": calendar(
            "스텔라이브 굿즈·행사",
            "스텔라이브 공지 기반 굿즈 판매·행사 일정. " + DISCLAIMER,
            event_list,
        ),
        # 확정 방송 피드에도 생일·데뷔 기념일을 함께 담는다. 30분 크론이 다시 만들어도
        # 이 함수가 매번 같은 블록을 넣으므로 사라지지 않는다.
        "schedules.ics": calendar(
            "스텔라이브 확정 방송 (전체)",
            f"StelLight에 시간이 확정된 방송 일정 {count_events(broadcast_list)}개와 "
            f"멤버 생일·데뷔·기수 기념일 {count_events(birthdays) + count_events(generations) + count_events(debuts)}개. "
            + DISCLAIMER,
            birthdays + generations + debuts + broadcast_list,
        ),
    }
    for member, blocks in member_feeds:
        files[f"schedules/{member['id']}.ics"] = calendar(
            f"스텔라이브 확정 방송 · {member['name']}",
            f"{member['name']}의 확정 방송 일정 {count_events(blocks)}개. StelLight({STELLIGHT_BASE}) 기준. "
            + DISCLAIMER,
            blocks,
        )
    for name, content in files.items():
        target = DOCS / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="")
        print(f"docs/{name} · {len(content.encode('utf-8')):,} bytes")

    units = anniversary_entries(anniversaries)
    broadcast_members = []
    emoji_by_name = {
        m.get("name"): m.get("emoji") for m in schedules_payload.get("members", []) if m.get("name")
    }
    for member, blocks in member_feeds:
        broadcast_members.append(
            {
                "id": member["id"],
                "name": member["name"],
                "unit": f"{member['generation']} {member['unit']}",
                "emoji": emoji_by_name.get(member["name"])
                or next((b for b in broadcasts if b.get("member") == member["name"] and b.get("emoji")), {}).get("emoji", "🎥"),
                "file": f"schedules/{member['id']}.ics",
                "count": count_events(blocks),
            }
        )
    payload = {
        "updated": generated_at.isoformat(timespec="seconds"),
        "baseUrl": BASE_URL,
        "siteTitle": SITE_TITLE,
        "disclaimer": DISCLAIMER,
        "counts": {
            "members": len(active),
            "birthdays": len(active),
            "anniversaries": len(units),
            "events": len(events),
            "broadcasts": len(broadcasts),
        },
        "calendars": [
            {
                "key": "all",
                "title": "전체 캘린더",
                "desc": "생일·기념일 + 굿즈·행사 전부",
                "file": "stellive-all.ics",
            },
            {
                "key": "birthdays",
                "title": "생일만",
                "desc": f"활동 중인 멤버 {len(active)}명의 생일만",
                "file": "stellive-birthdays.ics",
            },
            {
                "key": "anniversary",
                "title": "생일 · 기념일",
                "desc": "멤버 생일과 데뷔 기념일만",
                "file": "stellive-anniversary.ics",
            },
            {
                "key": "events",
                "title": "굿즈 · 행사",
                "desc": "공지에 올라온 판매·행사 기간만",
                "file": "stellive-events.ics",
            },
        ],
        "members": active,
        "units": units,
        "events": events,
        "news": news_payload.get("items", []),
        "upcoming": upcoming_birthdays(anniversaries["members"], generated_at.date(), 6),
        "broadcast": {
            "site": STELLIGHT_BASE,
            "file": "schedules.ics",
            "count": len(broadcasts),
            "members": broadcast_members,
            "upcoming": upcoming_broadcasts(broadcasts, generated_at, 6),
        },
    }

    template = (ROOT / "scripts" / "template_index.html").read_text(encoding="utf-8")
    page = render_page(payload, template, generated_at)
    (DOCS / "index.html").write_text(page, encoding="utf-8")
    print(f"docs/index.html · {len(page.encode('utf-8')):,} bytes")

    # .nojekyll : GitHub Pages 가 파일을 그대로 서빙하도록
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
