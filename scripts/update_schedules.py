#!/usr/bin/env python3
"""StelLight(https://stellight.fans) API 에서 확정 방송 일정만 받아 data/schedules.json 으로 정리한다.

- API: `GET /api/v1/schedules?startDateTimeAfter=...&startDateTimeBefore=...&size=1000`
  (doras/stellight-api 의 SchedulesController. 날짜 필터는 위 두 파라미터의 이름 그대로 쓴다.)
- `isFixedTime` 이 true 인 일정만 남긴다. false 는 날짜만 있는 "방송 예정"이라 시간이 없다.
- 제목이 "휴방" 인 항목, 졸업한 멤버(아이리 칸나·이브)의 일정은 뺀다.
- API 가 실패하면 기존 data/schedules.json 을 그대로 둔다(캘린더를 비우지 않음).
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
KST = timezone(timedelta(hours=9))

BASE_URL = "https://stellight.fans"
SCHEDULES_URL = f"{BASE_URL}/api/v1/schedules"
STELLARS_URL = f"{BASE_URL}/api/v1/stellars"

# 창: 어제 0시 ~ 30일 뒤 23:59:59 (KST)
WINDOW_BEFORE_DAYS = 1
WINDOW_AFTER_DAYS = 30
PAGE_SIZE = 1000
MAX_PAGES = 5

# 졸업한 멤버. stellars 목록을 못 받았을 때도 이 사람들 일정은 넣지 않는다.
GRADUATED_NAMES = {"아이리 칸나", "이브"}
EXCLUDED_TITLES = {"휴방"}
SPACE = re.compile(r"[\s\u00a0]+")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Accept-Language": "ko-KR,ko;q=0.9",
}


def log(message: str) -> None:
    print(message, flush=True)


def fetch_json(url: str, attempts: int = 3):
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, json.JSONDecodeError) as error:
            log(f"  {url} 요청 실패 ({attempt}/{attempts}): {error}")
            if attempt < attempts:
                time.sleep(5 * attempt)
    return None


def window(now: datetime) -> tuple[str, str]:
    """API 가 받는 형식(오프셋 없는 로컬 시각)으로 창을 만든다."""
    today = now.date()
    after = datetime.combine(today - timedelta(days=WINDOW_BEFORE_DAYS), datetime.min.time())
    before = datetime.combine(today + timedelta(days=WINDOW_AFTER_DAYS), datetime.max.time().replace(microsecond=0))
    return after.strftime("%Y-%m-%dT%H:%M:%S"), before.strftime("%Y-%m-%dT%H:%M:%S")


def fetch_schedules(after: str, before: str) -> list[dict] | None:
    collected: list[dict] = []
    for page in range(MAX_PAGES):
        url = (
            f"{SCHEDULES_URL}?startDateTimeAfter={after}"
            f"&startDateTimeBefore={before}&page={page}&size={PAGE_SIZE}"
        )
        payload = fetch_json(url)
        if payload is None:
            return None
        content = payload.get("content") or []
        collected.extend(content)
        total_pages = payload.get("totalPages") or 1
        if page + 1 >= total_pages or not content:
            break
    return collected


def fetch_stellars() -> list[dict] | None:
    payload = fetch_json(STELLARS_URL)
    return payload if isinstance(payload, list) else None


def build_records(raw_schedules: list[dict], stellars: list[dict] | None) -> list[dict]:
    """확정 방송만 골라 캘린더에 넣을 형태로 다듬는다."""
    info = {s["id"]: s for s in (stellars or []) if isinstance(s, dict) and "id" in s}
    graduated = {s.get("nameKor") for s in (stellars or []) if s.get("isGraduated")}
    graduated |= GRADUATED_NAMES

    records: dict[int, dict] = {}
    for item in raw_schedules:
        if not item.get("isFixedTime"):
            continue
        title = (item.get("title") or "").strip()
        name = (item.get("stellarNameKor") or "").strip()
        title = SPACE.sub(" ", title).strip()
        if not title or title in EXCLUDED_TITLES or name in graduated:
            continue
        start = (item.get("startDateTime") or "").strip()
        try:
            datetime.fromisoformat(start)
        except ValueError:
            continue
        stellar = info.get(item.get("stellarId")) or {}
        records[int(item["id"])] = {
            "id": int(item["id"]),
            "stellarId": item.get("stellarId"),
            "member": name,
            "emoji": stellar.get("emoji", ""),
            "title": title,
            "remark": SPACE.sub(" ", (item.get("remark") or "")).strip(),
            "start": start,
        }

    return sorted(records.values(), key=lambda r: (r["start"], r["member"], r["title"]))


def members_of(stellars: list[dict] | None) -> list[dict]:
    """구독 페이지에서 쓸 활동 중 멤버 목록(졸업생 제외)."""
    result = []
    for stellar in stellars or []:
        if stellar.get("isGraduated") or stellar.get("nameKor") in GRADUATED_NAMES:
            continue
        result.append(
            {
                "stellarId": stellar.get("id"),
                "name": stellar.get("nameKor", ""),
                "emoji": stellar.get("emoji", ""),
                "generation": stellar.get("generation", 0),
                "debutOrder": stellar.get("debutOrder", 0),
            }
        )
    result.sort(key=lambda m: (m["generation"] == 0, m["generation"], m["debutOrder"]))
    return result


def load_json(path: Path, fallback):
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return fallback


def main() -> int:
    now = datetime.now(KST)
    DATA.mkdir(exist_ok=True)
    path = DATA / "schedules.json"
    previous = load_json(path, {"schedules": []})

    after, before = window(now)
    raw = fetch_schedules(after, before)
    if raw is None:
        log("StelLight 일정을 받지 못했습니다. 기존 방송 일정을 그대로 둡니다.")
        return 0

    stellars = fetch_stellars()
    if stellars is None:
        log("StelLight 멤버 목록을 받지 못했습니다. 졸업 멤버 이름으로만 거릅니다.")

    records = build_records(raw, stellars)
    log(f"받은 일정 {len(raw)}건 → 확정 방송 {len(records)}건")

    previous_records = previous.get("schedules", []) if isinstance(previous, dict) else []
    same = previous_records == records
    members = members_of(stellars) if stellars is not None else previous.get("members", [])

    payload = {
        "generated": previous.get("generated") if same and previous.get("generated") else now.isoformat(timespec="seconds"),
        "source": f"{SCHEDULES_URL} (StelLight, MIT)",
        "site": BASE_URL,
        "window": {"after": after, "before": before},
        "members": members,
        "schedules": records,
    }
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    log(f"확정 방송 {len(records)}건을 data/schedules.json 에 저장했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
