#!/usr/bin/env python3
"""확정 방송 일정 필터링과 방송 .ics 피드를 확인한다.

    python -m unittest discover -s tests -v

API 는 부르지 않고, 응답 모양을 흉내 낸 자료로만 검사한다.
"""

from __future__ import annotations

import json
import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import generate_ics as gen  # noqa: E402
import update_schedules as us  # noqa: E402

KST = gen.KST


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


STELLARS = [
    {"id": 1, "nameKor": "아이리 칸나", "generation": 1, "debutOrder": 1, "isGraduated": True, "emoji": "🐉"},
    {"id": 2, "nameKor": "아야츠노 유니", "generation": 1, "debutOrder": 2, "isGraduated": False, "emoji": "☪️"},
    {"id": 6, "nameKor": "아라하시 타비", "generation": 2, "debutOrder": 4, "isGraduated": False, "emoji": "🧭"},
    {"id": 7, "nameKor": "강지", "generation": 0, "debutOrder": 1, "isGraduated": False, "emoji": "🥔"},
    {"id": 12, "nameKor": "이브", "generation": 0, "debutOrder": 2, "isGraduated": True, "emoji": "🐦‍⬛"},
]

RAW = [
    {  # 확정 방송 — 남는다
        "id": 101,
        "stellarId": 6,
        "stellarNameKor": "아라하시 타비",
        "isFixedTime": True,
        "startDateTime": "2026-12-02T20:00:00",
        "title": "저챗 + 스텔 마크 서버 방송",
        "remark": "",
    },
    {  # 시간 미확정 — 뺀다
        "id": 102,
        "stellarId": 2,
        "stellarNameKor": "아야츠노 유니",
        "isFixedTime": False,
        "startDateTime": "2026-12-03T00:00:00",
        "title": "방송 예정",
        "remark": "",
    },
    {  # 휴방 — 뺀다
        "id": 103,
        "stellarId": 2,
        "stellarNameKor": "아야츠노 유니",
        "isFixedTime": True,
        "startDateTime": "2026-12-04T19:00:00",
        "title": "휴방",
        "remark": "",
    },
    {  # 졸업 멤버 — 뺀다
        "id": 104,
        "stellarId": 1,
        "stellarNameKor": "아이리 칸나",
        "isFixedTime": True,
        "startDateTime": "2026-12-05T19:00:00",
        "title": "생일 방송",
        "remark": "",
    },
    {  # 졸업한 스태프 — 뺀다
        "id": 105,
        "stellarId": 12,
        "stellarNameKor": "이브",
        "isFixedTime": True,
        "startDateTime": "2026-12-06T19:00:00",
        "title": "복귀 방송",
        "remark": "",
    },
    {  # 활동 중 스태프(강지) — 전체 피드에는 넣는다
        "id": 106,
        "stellarId": 7,
        "stellarNameKor": "강지",
        "isFixedTime": True,
        "startDateTime": "2026-12-20T19:00:00",
        "title": "'OUR LITTLE CHRISTMAS' 콘서트",
        "remark": "",
    },
]


class BuildRecordsTest(unittest.TestCase):
    def setUp(self):
        self.records = us.build_records(RAW, STELLARS)

    def test_only_fixed_time(self):
        self.assertEqual([r["id"] for r in self.records], [101, 106])

    def test_excludes_holiday_and_graduated(self):
        titles = [r["title"] for r in self.records]
        members = [r["member"] for r in self.records]
        self.assertNotIn("휴방", titles)
        self.assertNotIn("아이리 칸나", members)
        self.assertNotIn("이브", members)

    def test_keeps_active_staff(self):
        self.assertIn("강지", [r["member"] for r in self.records])

    def test_carries_emoji_and_start(self):
        tabi = next(r for r in self.records if r["member"] == "아라하시 타비")
        self.assertEqual(tabi["emoji"], "🧭")
        self.assertEqual(tabi["start"], "2026-12-02T20:00:00")

    def test_sorted_by_start(self):
        starts = [r["start"] for r in self.records]
        self.assertEqual(starts, sorted(starts))

    def test_duplicate_ids_collapse(self):
        records = us.build_records(RAW + RAW, STELLARS)
        self.assertEqual(len(records), 2)

    def test_without_stellar_list_still_drops_graduated_names(self):
        records = us.build_records(RAW, None)
        self.assertNotIn("아이리 칸나", [r["member"] for r in records])
        self.assertNotIn("이브", [r["member"] for r in records])


class WindowTest(unittest.TestCase):
    def test_window_is_yesterday_to_30_days(self):
        after, before = us.window(datetime(2026, 12, 2, 6, 49, tzinfo=KST))
        self.assertEqual(after, "2026-12-01T00:00:00")
        self.assertEqual(before, "2027-01-01T23:59:59")


class BroadcastFeedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        gen.main()
        cls.raw_all = (ROOT / "docs" / "schedules.ics").read_bytes().decode("utf-8")

    def test_uid_prefix_and_stability(self):
        lines = unfold(self.raw_all)
        uids = [line for line in lines if line.startswith("UID:")]
        self.assertTrue(uids)
        prefixes = ("stellight-", "birthday-", "debut-", "anniversary-", "generation-")
        for uid in uids:
            self.assertTrue(any(uid.startswith("UID:" + p) for p in prefixes), uid)
            self.assertTrue(uid.endswith("@" + gen.UID_DOMAIN), uid)
        self.assertEqual(len(uids), len(set(uids)))

    def test_includes_member_birthdays_and_debut_anniversaries(self):
        lines = unfold(self.raw_all)
        joined = "\n".join(lines)
        self.assertIn("UID:birthday-tabi@" + gen.UID_DOMAIN, joined)
        self.assertIn("SUMMARY:🎂 아라하시 타비 생일", joined)
        self.assertIn("UID:debut-tabi@" + gen.UID_DOMAIN, joined)
        self.assertIn("SUMMARY:🎉 아라하시 타비 데뷔 기념일", joined)
        # 생일·데뷔 기념일은 종일 일정(VALUE=DATE)이고 매년 반복된다.
        events: list[list[str]] = []
        current: list[str] = []
        for line in lines:
            if line == "BEGIN:VEVENT":
                current = []
            elif line == "END:VEVENT":
                events.append(current)
            else:
                current.append(line)
        anniversary = [e for e in events if any(l.startswith("UID:birthday-") or l.startswith("UID:debut-") for l in e)]
        self.assertEqual(len(anniversary), 28)
        for event in anniversary:
            self.assertIn("DTSTART;VALUE=DATE:", "\n".join(event))
            self.assertIn("RRULE:FREQ=YEARLY", event)
            self.assertIn("DTEND;VALUE=DATE:", "\n".join(event))

    def test_birthdays_survive_on_every_run(self):
        # 크론이 위에서 덮어씌워도 생일·기념일이 빠지지 않는다.
        first = (ROOT / "docs" / "schedules.ics").read_bytes().decode("utf-8")
        gen.main()
        second = (ROOT / "docs" / "schedules.ics").read_bytes().decode("utf-8")
        self.assertEqual(first, second)
        self.assertIn("UID:birthday-yuni@" + gen.UID_DOMAIN, "\n".join(unfold(second)))

    def test_seoul_times_and_one_hour(self):
        lines = unfold(self.raw_all)
        starts = [l for l in lines if l.startswith("DTSTART;TZID=Asia/Seoul:")]
        ends = [l for l in lines if l.startswith("DTEND;TZID=Asia/Seoul:")]
        self.assertTrue(starts)
        self.assertEqual(len(starts), len(ends))
        for start, end in zip(starts, ends):
            start_dt = datetime.strptime(start.split(":", 1)[1], "%Y%m%dT%H%M%S")
            end_dt = datetime.strptime(end.split(":", 1)[1], "%Y%m%dT%H%M%S")
            self.assertEqual((end_dt - start_dt).total_seconds(), gen.BROADCAST_MINUTES * 60)

    def test_description_names_member_and_source(self):
        joined = "\n".join(unfold(self.raw_all))
        self.assertIn("출처: StelLight (https://stellight.fans", joined)
        self.assertIn("확정 방송", joined)

    def test_no_holiday_or_graduated(self):
        joined = "\n".join(unfold(self.raw_all))
        # 졸업 멤버의 생일·데뷔·방송은 넣지 않는다.
        self.assertNotIn("UID:birthday-kanna", joined)
        self.assertNotIn("UID:debut-kanna", joined)
        self.assertNotIn("SUMMARY:🎂 아이리 칸나 생일", joined)
        self.assertNotIn("1기 데뷔 기념일", joined)
        self.assertNotIn("SUMMARY:🎥 휴방", joined)
        summary_lines = [l for l in unfold(self.raw_all) if l.startswith("SUMMARY:")]
        self.assertTrue(all(not s.endswith(" 휴방") for s in summary_lines))

    def test_member_feeds_exist_for_active_members(self):
        data = json.loads((ROOT / "data" / "anniversaries.json").read_text(encoding="utf-8"))
        active = [m for m in data["members"] if m.get("status", "active") == "active"]
        for member in active:
            path = ROOT / "docs" / "schedules" / f"{member['id']}.ics"
            self.assertTrue(path.exists(), path)
            raw = path.read_bytes().decode("utf-8")
            self.assertIn(f"X-WR-CALNAME:스텔라이브 확정 방송 · {member['name']}", raw)
            joined = "\n".join(unfold(raw))
            for line in unfold(raw):
                if line.startswith("DESCRIPTION:"):
                    self.assertIn(f"{member['name']} 확정 방송", line)

    def test_tabi_feed_only_has_tabi(self):
        raw = (ROOT / "docs" / "schedules" / "tabi.ics").read_bytes().decode("utf-8")
        lines = unfold(raw)
        starts = [l for l in lines if l.startswith("DTSTART;TZID=Asia/Seoul:")]
        for line in lines:
            if line.startswith("DESCRIPTION:"):
                self.assertIn("아라하시 타비 확정 방송", line)

    def test_page_payload_has_broadcast(self):
        page = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        self.assertIn('"broadcast"', page)
        self.assertIn('schedules.ics', page)
        self.assertIn("renderBroadcast()", page)


if __name__ == "__main__":
    unittest.main()
