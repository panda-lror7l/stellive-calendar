#!/usr/bin/env python3
"""update_events.py 의 기간 파싱을 실제 공지 문구로 확인하는 테스트.

    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import sys
import unittest
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import update_events as ue  # noqa: E402

KST = ue.KST


class PeriodParsingTest(unittest.TestCase):
    def test_christmas_goods(self):
        text = (
            "[판매 페이지]\n스텔라이브 스토어 페이지 바로가기\n[판매 상품]\n"
            "2026 Our Little Christmas 오너먼트 아크릴 키링\n[판매 일정]\n"
            "2026년 12월 1일 (화) 12시 정오부터 2027년 1월 1일 (금) 23시 59분까지\n"
            "[예상 배송 일정]\n2027년 4월 중으로 순차 출고 예정"
        )
        periods = ue.find_periods(text)
        self.assertEqual(len(periods), 1, periods)
        start, end = periods[0]
        self.assertEqual(start, datetime(2026, 12, 1, 12, 0, tzinfo=KST))
        self.assertEqual(end, datetime(2027, 1, 1, 23, 59, tzinfo=KST))

    def test_toa_birthday_goods_multiline(self):
        text = (
            "지금부터 2026 시즈키 토아 생일 굿즈 예약 판매가 시작됩니다.\n"
            "[판매 일정]\n2026년 11월 22일 (일) 19시 00분부터\n"
            "2026년 12월 22일 (화) 23시 59분까지\n[예상 배송 일정]\n"
            "2027년 5월 중순부터 순차 출고 예정"
        )
        periods = ue.find_periods(text)
        self.assertEqual(len(periods), 1, periods)
        start, end = periods[0]
        self.assertEqual(start, datetime(2026, 11, 22, 19, 0, tzinfo=KST))
        self.assertEqual(end, datetime(2026, 12, 22, 23, 59, tzinfo=KST))

    def test_popup_online_sale(self):
        text = (
            "지금부터 <2026 STELLIVE POP-UP STELLA MODE:ON> 온라인 판매가 시작됩니다!\n"
            "[판매 일정]\n2026년 11월 3일 (화) 12시부터\n"
            "2026년 12월 3일 (목) 23시 59분까지\n"
            "추가로 궁금하신 사항은 팬딩 고객센터로 문의해 주세요."
        )
        periods = ue.find_periods(text)
        self.assertEqual(len(periods), 1, periods)
        self.assertEqual(periods[0][0], datetime(2026, 11, 3, 12, 0, tzinfo=KST))
        self.assertEqual(periods[0][1], datetime(2026, 12, 3, 23, 59, tzinfo=KST))

    def test_tilde_range(self):
        text = "판매 기간 : 2026년 12월 1일 ~ 2027년 1월 1일"
        periods = ue.find_periods(text)
        self.assertEqual(len(periods), 1, periods)
        self.assertEqual(periods[0][0], datetime(2026, 12, 1, 0, 0, tzinfo=KST))
        self.assertEqual(periods[0][1], datetime(2027, 1, 1, 23, 59, tzinfo=KST))

    def test_shipping_text_is_not_a_period(self):
        text = (
            "발매 결정! 앨범 예약 판매 시작 안내\n[예상 배송 일정]\n"
            "2027년 4월 중으로 순차 출고 예정\n감사합니다."
        )
        self.assertEqual(ue.find_periods(text), [])

    def test_single_date_is_not_a_period(self):
        text = "스텔라이브 4기생 ABYSS 시즈키 토아, 코가네랑 데뷔 D-day! 2026년 10월 17일"
        self.assertEqual(ue.find_periods(text), [])


class FeedTest(unittest.TestCase):
    def test_feed_and_dedupe(self):
        feed = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel>
  <item>
    <title>2026 아라하시 타비 생일 한정 굿즈 예약 판매 선안내</title>
    <link>https://stellive.me/news/16000</link>
    <category>NEWS</category><category>GOODS</category><category>스텔라이브</category>
    <pubDate>Mon, 07 Sep 2026 12:00:00 +0900</pubDate>
    <description><![CDATA[<p>판매 일정</p><p>2026년 9월 7일 (월) 12시부터 2026년 10월 7일 (수) 23시 59분까지</p>]]></description>
  </item>
  <item>
    <title>2026 아라하시 타비 생일 한정 굿즈 예약 판매 오픈!</title>
    <link>https://stellive.me/news/16010</link>
    <category>GOODS</category>
    <pubDate>Mon, 07 Sep 2026 18:00:00 +0900</pubDate>
    <description><![CDATA[<p>2026년 9월 7일 (월) 12시부터 2026년 10월 7일 (수) 23시 59분까지</p>]]></description>
  </item>
</channel></rss>"""
        entries = ue.parse_feed(feed.encode("utf-8"))
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0]["category"], "GOODS")
        self.assertEqual(entries[0]["news_id"], "16000")
        now = datetime(2026, 9, 7, 20, 0, tzinfo=KST)
        events = ue.build_events(entries, now)
        merged = ue.dedupe(events, set())
        self.assertEqual(len(merged), 1, merged)
        self.assertIn("16010", merged[0]["uid"])


if __name__ == "__main__":
    unittest.main()
