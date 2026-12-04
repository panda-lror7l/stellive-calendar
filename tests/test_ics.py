#!/usr/bin/env python3
"""생성된 .ics 가 RFC 5545 형식에 맞는지 확인한다.

    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import generate_ics as gen  # noqa: E402

FILES = ["stellive-all.ics", "stellive-anniversary.ics", "stellive-birthdays.ics", "stellive-events.ics"]


def unfold(raw: str) -> list[str]:
    logical: list[str] = []
    for line in raw.split("\r\n"):
        if line.startswith(" ") and logical:
            logical[-1] += line[1:]
        elif line == "":
            continue
        else:
            logical.append(line)
    return logical


def event_map(raw: str) -> dict[str, str]:
    """UID 를 키로 VEVENT 본문을 모은다."""
    events: dict[str, str] = {}
    current: list[str] = []
    for line in unfold(raw):
        if line == "BEGIN:VEVENT":
            current = []
        elif line == "END:VEVENT":
            uid = next((l for l in current if l.startswith("UID:")), "")
            events[uid] = "\n".join(current)
        else:
            current.append(line)
    return events


class IcsFormatTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        gen.main()
        # newline="" 로 읽어야 \r\n 이 보존된다 (read_text 는 개행을 변환한다).
        cls.raw = {name: (ROOT / "docs" / name).read_bytes().decode("utf-8") for name in FILES}

    def test_every_line_within_75_octets(self):
        for name, raw in self.raw.items():
            for line in raw.split("\r\n"):
                self.assertLessEqual(len(line.encode("utf-8")), 75, f"{name}: {line!r}")

    def test_crlf_only(self):
        for name, raw in self.raw.items():
            self.assertNotIn("\n", raw.replace("\r\n", ""), name)

    def test_balanced_components(self):
        for name, raw in self.raw.items():
            lines = unfold(raw)
            self.assertEqual(lines.count("BEGIN:VCALENDAR"), 1, name)
            self.assertEqual(lines.count("END:VCALENDAR"), 1, name)
            self.assertEqual(lines.count("BEGIN:VTIMEZONE"), 1, name)
            self.assertEqual(lines.count("BEGIN:VEVENT"), lines.count("END:VEVENT"), name)

    def test_required_vevent_properties(self):
        for name, raw in self.raw.items():
            lines = unfold(raw)
            event: list[str] = []
            for line in lines:
                if line == "BEGIN:VEVENT":
                    event = []
                elif line == "END:VEVENT":
                    joined = "\n".join(event)
                    for prop in ("UID:", "DTSTAMP:", "DTSTART", "SUMMARY:"):
                        self.assertIn(prop, joined, f"{name}: {prop} missing")
                    event = []
                else:
                    event.append(line)

    def test_unfolding_keeps_korean_text(self):
        lines = unfold(self.raw["stellive-anniversary.ics"])
        summaries = [line for line in lines if line.startswith("SUMMARY:")]
        self.assertTrue(any("아라하시 타비 생일" in s for s in summaries), summaries[:5])
        self.assertTrue(all(len(s) > len("SUMMARY:") for s in summaries))

    def test_birthdays_repeat_yearly(self):
        lines = unfold(self.raw["stellive-anniversary.ics"])
        # 활동 멤버 14명 생일 + 설립·1기 에버리스 기념일 2개 + 2~4기 데뷔 기념일 3개
        self.assertEqual(sum(1 for line in lines if line == "RRULE:FREQ=YEARLY"), 19)

    def test_birthday_only_feed(self):
        raw = self.raw["stellive-birthdays.ics"]
        events = event_map(raw)
        self.assertEqual(len(events), 14)
        for uid, body in events.items():
            self.assertTrue(uid.startswith("UID:birthday-"), uid)
            self.assertIn("RRULE:FREQ=YEARLY", body)
            self.assertIn("DTSTART;VALUE=DATE:", body)
            self.assertIn("CATEGORIES:생일", body)
        joined = "\n".join(unfold(raw))
        self.assertNotIn("UID:debut-", joined)
        self.assertNotIn("UID:anniversary-", joined)
        self.assertNotIn("UID:generation-", joined)
        self.assertNotIn("데뷔 기념일", joined)
        self.assertIn("SUMMARY:🎂 아라하시 타비 생일", joined)

    def test_generation_debut_anniversaries(self):
        # 2~4기 기수 데뷔 기념일은 전체·생일 기념일·확정 방송 피드에 모두 하루 종일로 들어간다.
        expected = {
            "gen2": ("20230610", "✨ 2기 유니버스 데뷔 기념일"),
            "gen3": ("20240518", "✨ 3기 클리셰 데뷔 기념일"),
            "gen4": ("20261017", "✨ 4기 어비스 데뷔 기념일"),
        }
        raw = dict(self.raw)
        raw["schedules.ics"] = (ROOT / "docs" / "schedules.ics").read_bytes().decode("utf-8")
        for name in ("stellive-all.ics", "stellive-anniversary.ics", "schedules.ics"):
            events = event_map(raw[name])
            for gen_id, (day, summary) in expected.items():
                uid = f"UID:generation-{gen_id}@{gen.UID_DOMAIN}"
                self.assertIn(uid, events, name)
                body = events[uid]
                self.assertIn(f"DTSTART;VALUE=DATE:{day}", body, name)
                self.assertIn("RRULE:FREQ=YEARLY", body, name)
                self.assertIn(f"SUMMARY:{summary}", body, name)
            self.assertNotIn(f"UID:generation-gen1@{gen.UID_DOMAIN}", events, name)
            self.assertNotIn("1기 데뷔 기념일", "\n".join(unfold(raw[name])), name)

    def test_no_disbanded_or_graduated_future_events(self):
        for name in ("stellive-all.ics", "stellive-anniversary.ics", "stellive-birthdays.ics", "schedules.ics"):
            raw = self.raw.get(name) or (ROOT / "docs" / name).read_bytes().decode("utf-8")
            joined = "\n".join(unfold(raw))
            # 해체한 유닛 자체도, 1기 해체 데뷔일 기념일도 공개 피드에는 넣지 않는다.
            self.assertNotIn("anniversary-mystic", joined, name)
            self.assertNotIn("Mystic", joined, name)
            self.assertNotIn("미스틱", joined, name)
            self.assertNotIn("1기 데뷔 기념일", joined, name)
            self.assertNotIn("generation-gen1", joined, name)
            # 졸업한 멤버의 생일은 넣지 않는다.
            self.assertNotIn("birthday-kanna", joined, name)
            self.assertNotIn("🎂 아이리 칸나 생일", joined, name)
        summaries = [l for l in unfold(self.raw["stellive-all.ics"]) if l.startswith("SUMMARY:")]
        self.assertTrue(any("에버리스" in s for s in summaries), summaries)

    def test_parses_with_icalendar(self):
        try:
            from icalendar import Calendar
        except ImportError:  # pragma: no cover
            self.skipTest("icalendar 를 설치하지 않았습니다")
        for name, raw in self.raw.items():
            cal = Calendar.from_ical(raw)
            self.assertEqual(cal.name, "VCALENDAR", name)
            events = [c for c in cal.walk("VEVENT")]
            self.assertTrue(events, name)
            for event in events:
                self.assertIn("UID", event, name)
                self.assertIn("DTSTART", event, name)

    def test_recurring_units_and_active_members(self):
        data = json.loads((ROOT / "data" / "anniversaries.json").read_text(encoding="utf-8"))
        units = {u["id"]: u for u in gen.recurring_units(data)}
        self.assertNotIn("mystic", units)
        self.assertIn("everys", units)
        self.assertIn("에버리스", units["everys"]["name"])
        generations = {g["id"]: g["date"] for g in gen.recurring_generations(data)}
        self.assertEqual(
            generations,
            {"gen2": "2023-06-10", "gen3": "2024-05-18", "gen4": "2026-10-17"},
        )
        member_ids = [m["id"] for m in gen.active_members(data)]
        self.assertNotIn("kanna", member_ids)
        self.assertEqual(len(member_ids), 14)
        self.assertTrue(data.get("past_units"), "해체 유닛 기록이 past_units 에 남아 있어야 합니다")

    def test_event_times_use_seoul(self):
        lines = unfold(self.raw["stellive-events.ics"])
        starts = [line for line in lines if line.startswith("DTSTART;")]
        self.assertTrue(starts)
        for line in starts:
            self.assertIn("TZID=Asia/Seoul", line)


class PageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        gen.main()
        cls.page = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        cls.readme = (ROOT / "README.md").read_text(encoding="utf-8")

    def test_birthday_only_card_and_copy(self):
        self.assertIn('"key": "birthdays"', self.page)
        self.assertIn("stellive-birthdays.ics", self.page)
        self.assertIn("생일만", self.page)
        self.assertIn(
            'data-copy="${icsUrl(cal.file)}"',
            self.page,
        )
        self.assertIn("webcalUrl(cal.file)", self.page)

    def test_year_section_dims_past_days(self):
        self.assertIn('id="year-list"', self.page)
        self.assertIn(".yrow.past", self.page)
        self.assertIn("renderYear()", self.page)
        self.assertIn("지난 날은 흐리게", self.page)

    def test_page_hides_disbanded_unit_and_gen1(self):
        for text in (self.page, self.readme):
            self.assertNotIn("미스틱", text)
            self.assertNotIn("1기 데뷔 기념일", text)
        self.assertNotIn("pastUnits", self.page)
        self.assertIn("1기 에버리스 기념일", self.page)
        self.assertIn("stellive-birthdays.ics", self.readme)


if __name__ == "__main__":
    unittest.main()
