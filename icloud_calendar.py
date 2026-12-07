import os
import gc
import time
import rtc
import traceback
import adafruit_ntp

def _is_leap_year(year):
    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)

def _days_in_month(year, month):
    days = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    if month == 2 and _is_leap_year(year):
        return 29
    return days[month - 1]

def _add_hours_jst(y, m, d, hh, mm, add_h=9):
    hh += add_h
    if hh >= 24:
        hh -= 24
        d += 1
        if d > _days_in_month(y, m):
            d = 1
            m += 1
            if m > 12:
                m = 1
                y += 1
    return y, m, d, hh, mm

def _parse_ics_dt(val):
    clean = val.strip()
    if "T" not in clean:
        return clean[:8], "終日"

    y = int(clean[0:4])
    m = int(clean[4:6])
    d = int(clean[6:8])
    hh = int(clean[9:11])
    mm = int(clean[11:13])

    if clean.endswith("Z"):
        y, m, d, hh, mm = _add_hours_jst(y, m, d, hh, mm, 9)

    return f"{y:04d}{m:02d}{d:02d}", f"{hh:02d}:{mm:02d}"

def _unescape_ics_text(text):
    return (
        text.replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\n", " ")
        .replace("\\N", " ")
        .strip()
    )

def _iter_response_lines(res, chunk_size=512):
    """どのバージョンのadafruit_requestsでも動くストリーミング行イテレータ"""
    buf = b""
    for chunk in res.iter_content(chunk_size=chunk_size):
        if not chunk:
            continue
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            yield line.rstrip(b"\r")
    if buf:
        yield buf.rstrip(b"\r")

class ICloudCalendarClient:
    def __init__(self, socket_pool, requests_session):
        self.pool = socket_pool
        self.requests = requests_session
        self.ics_url = os.getenv("ICLOUD_ICS_URL", "").strip()
        self.headers = {"User-Agent": "Mozilla/5.0 (Pico2W CircuitPython)"}
        self.last_events = None  # 前回成功時の予定を保持

    def sync_ntp(self):
        try:
            ntp = adafruit_ntp.NTP(self.pool, tz_offset=9, server="ntp.nict.jp")
            rtc.RTC().datetime = ntp.datetime
            return True
        except Exception as e:
            print("NTP同期エラー:", repr(e))
            return False

    def get_today_info(self):
        now = time.localtime()
        year, month, day, wday = now.tm_year, now.tm_mon, now.tm_mday, now.tm_wday
        first_wday = (wday - (day - 1)) % 7
        total_days = _days_in_month(year, month)
        return {
            "year": year,
            "month": month,
            "day": day,
            "wday": wday,
            "first_wday": first_wday,
            "total_days": total_days,
            "ymd_str": f"{year:04d}{month:02d}{day:02d}",
        }
    def fetch_today_events(self, target_ymd):
        if not self.ics_url:
            return ["(ICLOUD_ICS_URL未設定)"]

        # 最大2回まで試行（古いソケット切れ対策）
        for attempt in range(2):
            res = None
            try:
                gc.collect()
                res = self.requests.get(self.ics_url, headers=self.headers)
                if res.status_code != 200:
                    code = res.status_code
                    res.close()
                    raise RuntimeError(f"HTTP {code}")

                events = []
                in_event = False
                ev_date = ""
                ev_time = ""
                ev_summary = ""
                last_prop = ""

                for raw_line in _iter_response_lines(res):
                    if not raw_line:
                        continue
                    line = raw_line.decode("utf-8", "ignore")

                    if line.startswith(" ") or line.startswith("\t"):
                        if in_event and last_prop == "SUMMARY":
                            ev_summary += _unescape_ics_text(line[1:])
                        continue

                    if line == "BEGIN:VEVENT":
                        in_event = True
                        ev_date, ev_time, ev_summary, last_prop = "", "", "", ""
                    elif line == "END:VEVENT":
                        if in_event and ev_date == target_ymd and ev_summary:
                            events.append((ev_time, ev_summary))
                        in_event = False
                    elif in_event:
                        if line.startswith("DTSTART") and ":" in line:
                            _, val = line.split(":", 1)
                            ev_date, ev_time = _parse_ics_dt(val)
                            last_prop = "DTSTART"
                        elif line.startswith("SUMMARY") and ":" in line:
                            _, val = line.split(":", 1)
                            ev_summary = _unescape_ics_text(val)
                            last_prop = "SUMMARY"
                        else:
                            last_prop = ""

                res.close()
                gc.collect()

                if not events:
                    result = ["今日の予定はありません"]
                else:
                    events.sort(key=lambda x: ("00:00" if x[0] == "終日" else x[0]))
                    result = [f"{t} {s}" for t, s in events]

                self.last_events = result
                return result

            except Exception as e:
                if res:
                    try:
                        res.close()
                    except Exception:
                        pass
                gc.collect()
                print(f"iCloud取得リトライ ({attempt + 1}/2):", repr(e))
                time.sleep(2)

        # 2回とも失敗した場合は、前回取得できた予定があればそれを維持
        if self.last_events is not None:
            return self.last_events
        return ["予定を一時取得できませんでした"]
