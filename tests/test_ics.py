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

FILES = ["stellive-all.ics", "stellive-anniversary.ics", "stellive-events.ics"]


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
        # 활동 멤버 14명 생일 + 이어지는 기념일 5개 (해체한 1기 기념일 제외)
        self.assertEqual(sum(1 for line in lines if line == "RRULE:FREQ=YEARLY"), 19)

    def test_no_disbanded_or_graduated_future_events(self):
        for name in ("stellive-all.ics", "stellive-anniversary.ics"):
            joined = "\n".join(unfold(self.raw[name]))
            self.assertNotIn("1기 데뷔 기념일", joined, name)
            self.assertNotIn("anniversary-gen1", joined, name)
            self.assertNotIn("아이리 칸나", joined, name)
            self.assertNotIn("Mystic", joined, name)
            self.assertNotIn("birthday-kanna", joined, name)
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
        unit_ids = [u["id"] for u in gen.recurring_units(data)]
        self.assertNotIn("gen1", unit_ids)
        self.assertIn("everys", unit_ids)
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


if __name__ == "__main__":
    unittest.main()
