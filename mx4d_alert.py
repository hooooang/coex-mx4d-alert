#!/usr/bin/env python3
"""메가박스 코엑스 MX4D 예매 오픈 알리미 (Discord 웹훅).

0w0i0n0g0/megabox-open-push (AGPL-3.0) 를 바탕으로 한 파생 작업입니다.

  python mx4d_alert.py --dump   # 코엑스 전체 상영관 종류와 MX4D 매칭 여부 확인
  python mx4d_alert.py --test   # 디스코드 테스트 메시지
  python mx4d_alert.py --once   # 한 번만 확인 (cron / 작업 스케줄러용)
  python mx4d_alert.py          # 계속 감시
"""
import argparse
import html
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

BASE = "https://www.megabox.co.kr"
SCHEDULE_URL = f"{BASE}/on/oh/ohc/Brch/schedulePage.do"
BRANCH = "1351"  # 코엑스
KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parent


def load_dotenv(path=ROOT / ".env"):
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def log(message):
    print(f"[{datetime.now(KST):%Y-%m-%d %H:%M:%S}] {message}", flush=True)


def today():
    return datetime.now(KST).strftime("%Y%m%d")


def clean(value):
    return html.unescape(str(value or "")).strip()


# ---------------------------------------------------------------- 메가박스 조회
def fetch_day(session, play_de, first):
    response = session.post(
        SCHEDULE_URL,
        json={
            "masterType": "brch", "detailType": "spcl", "theabKindCd": "",
            "brchNo": BRANCH, "brchNo1": BRANCH, "firstAt": "Y" if first else "N",
            "crtDe": today(), "playDe": play_de,
        },
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": f"{BASE}/theater/time?brchNo={BRANCH}",
        },
        timeout=20,
    )
    response.raise_for_status()
    data = json.loads(response.content.decode("utf-8-sig"))
    mega_map = data.get("megaMap")
    # 형식이 바뀐 응답을 '상영 없음'으로 오해하지 않도록 실패 처리
    if not isinstance(mega_map, dict) or "movieFormList" not in mega_map:
        raise RuntimeError(f"예상과 다른 응답: {str(data)[:200]}")
    return mega_map


def fetch_showtimes(session):
    """코엑스에서 상영일정이 열려 있는 모든 날짜의 전체 회차."""
    first = fetch_day(session, today(), first=True)
    dates = [d["playDe"] for d in first.get("movieFormDeList") or []
             if d.get("formAt") == "Y" and d["playDe"] >= today()]
    if not dates:
        raise RuntimeError("열려 있는 상영일이 하나도 없습니다. 응답 형식을 확인하세요.")
    shows = []
    for date in dates:
        if date == first.get("playDe"):
            day = first
        else:
            time.sleep(1)  # 서버 부담을 줄이기 위한 간격
            day = fetch_day(session, date, first=False)
        shows.extend(day.get("movieFormList") or [])
    return shows


# ---------------------------------------------------------------- 필터와 비교
def is_mx4d(show):
    fields = ("theabKindCd", "theabExpoNm", "theabEngNm", "playKindNm")
    return any("MX4D" in clean(show.get(f)).upper() for f in fields)


def matches_keywords(show, keywords):
    squash = lambda s: "".join(c for c in s.lower() if c.isalnum())
    title = squash(clean(show.get("movieNm"))) + "|" + squash(clean(show.get("movieEngNm")))
    return not keywords or any(squash(k) in title for k in keywords if squash(k))


def group(shows, keywords=()):
    """(날짜, 영화, 상영 포맷) 단위로 묶는다."""
    groups = {}
    for s in shows:
        if not (is_mx4d(s) and matches_keywords(s, keywords)):
            continue
        kind = clean(s.get("playKindNm"))
        key = f"{s['playDe']}|{s['movieNo']}|{kind}"
        g = groups.setdefault(key, {"date": s["playDe"], "movie": clean(s.get("movieNm")),
                                    "kind": kind, "times": set()})
        g["times"].add(clean(s.get("playStartTime")))
    return groups


def format_message(new_groups):
    lines = ["🎬 **코엑스 MX4D 예매 오픈 알림**"]
    for g in sorted(new_groups, key=lambda g: (g["date"], g["movie"])):
        day = datetime.strptime(g["date"], "%Y%m%d")
        weekday = "월화수목금토일"[day.weekday()]
        kind = f" ({g['kind']})" if g["kind"] else ""
        lines.append(f"• {day:%m/%d}({weekday}) {g['movie']}{kind}: {', '.join(sorted(g['times']))}")
    lines.append(f"<{BASE}/theater/time?brchNo={BRANCH}>")
    return "\n".join(lines)


# ---------------------------------------------------------------- 알림과 상태
def send_discord(text):
    url = os.environ.get("DISCORD_WEBHOOK_URL")
    if not url:
        raise RuntimeError("DISCORD_WEBHOOK_URL 이 설정되지 않았습니다.")
    mention = os.environ.get("DISCORD_MENTION", "")
    chunks, chunk = [], mention
    for line in text.split("\n"):  # 디스코드는 메시지당 2000자 제한
        if chunk and len(chunk) + len(line) + 1 > 1900:
            chunks.append(chunk)
            chunk = ""
        chunk = f"{chunk}\n{line}" if chunk else line[:1900]
    chunks.append(chunk)
    for content in chunks:
        try:
            requests.post(url, json={"content": content}, timeout=20).raise_for_status()
        except requests.RequestException as e:
            # 예외 메시지에 웹훅 주소(비밀값)가 섞이지 않게 한다
            status = getattr(e.response, "status_code", None)
            raise RuntimeError(f"디스코드 전송 실패 ({type(e).__name__}, HTTP {status})") from None


def state_path():
    return Path(os.environ.get("STATE_FILE") or ROOT / "state.json")


def check(session):
    keywords = [k.strip() for k in os.environ.get("MOVIE_KEYWORDS", "").split(",") if k.strip()]
    path = state_path()
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    shows = fetch_showtimes(session)
    current = group(shows, keywords)
    log(f"전체 {len(shows)}회차, 알림 대상 {len(current)}건")

    if state is None:
        send_discord(f"✅ 코엑스 MX4D 감시를 시작합니다. 현재 열려 있는 항목: {len(current)}건")
        seen = set()
    else:
        seen = {k for k in state["seen"] if k[:8] >= today()}
        new = [g for k, g in current.items() if k not in seen]
        if new:
            send_discord(format_message(new))  # 실패하면 저장하지 않아 다음에 재시도
            log(f"새 알림 {len(new)}건 전송")

    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"seen": sorted(seen | current.keys())}), encoding="utf-8")
    tmp.replace(path)


def dump(session):
    kinds = {}
    for s in fetch_showtimes(session):
        key = (clean(s.get("theabKindCd")), clean(s.get("theabExpoNm")), clean(s.get("playKindNm")))
        kinds[key] = (kinds.get(key, (0, False))[0] + 1, is_mx4d(s))
    for (code, name, kind), (count, hit) in sorted(kinds.items()):
        print(f"{'[MX4D]' if hit else '      '} code={code} 상영관={name} 포맷={kind} {count}회차")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    group_ = parser.add_mutually_exclusive_group()
    for flag in ("--once", "--test", "--dump"):
        group_.add_argument(flag, action="store_true")
    args = parser.parse_args()
    load_dotenv()
    session = requests.Session()

    if args.test:
        return send_discord("🔔 코엑스 MX4D 알리미 테스트 메시지")
    if args.dump:
        return dump(session)
    if args.once:
        return check(session)

    interval = max(60, int(os.environ.get("INTERVAL_SECONDS") or 300))
    failures = 0
    while True:
        try:
            check(session)
            failures = 0
        except Exception as e:
            failures += 1
            log(f"확인 실패 {failures}회: {e}")
            if failures == 3:  # 연속 실패는 한 번만 알린다
                try:
                    send_discord("⚠️ MX4D 알리미가 3회 연속 확인에 실패했습니다. 로그를 확인해 주세요.")
                except Exception as send_error:
                    log(send_error)
        time.sleep(interval)


if __name__ == "__main__":
    main()
