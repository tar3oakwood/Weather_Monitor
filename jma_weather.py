import os
import gc

def code_to_icon_key(code):
    c = str(code)
    if c.startswith("1"):
        return "sunny"
    if c.startswith("2"):
        return "cloudy"
    if c.startswith("3"):
        return "rain"
    if c.startswith("4"):
        return "snow"
    return "cloudy"

class JMAWeatherClient:
    def __init__(self, requests_session):
        self.requests = requests_session
        self.headers = {"User-Agent": "Mozilla/5.0 (Pico2W CircuitPython)"}

        base_url = os.getenv("JMA_BASE_URL", "").rstrip("/")
        pref_code = os.getenv("JMA_PREF_CODE", "170000")
        self.area_idx = int(os.getenv("JMA_AREA_INDEX", 0))
        self.forecast_url = f"{base_url}/forecast/{pref_code}.json" if base_url else None

        amedas_base = os.getenv("JMA_AMEDAS_BASE", "").rstrip("/")
        self.amedas_base = amedas_base
        self.amedas_stn = str(os.getenv("JMA_AMEDAS_STN", "56227"))

    def _fetch_current_amedas(self):
        """1地点専用の軽量JSON(point)から現在の気温と湿度を取得"""
        if not self.amedas_base:
            return "--", "--"
        try:
            gc.collect()
            # 1. 最新観測時刻を取得（例: "2026-12-05T15:30:00+09:00"）
            res_t = self.requests.get(f"{self.amedas_base}/latest_time.txt", headers=self.headers)
            if res_t.status_code != 200:
                res_t.close()
                return "--", "--"
            latest_str = res_t.text.strip().replace("-", "").replace(":", "").replace("T", "")[:14]
            res_t.close()

            # 日付(YYYYMMDD) と 3時間区切り(00, 03, 06, 09, 12, 15, 18, 21) を算出
            ymd = latest_str[:8]
            hh = int(latest_str[8:10])
            h3 = f"{(hh // 3) * 3:02d}"

            # 2. 1地点分の軽量JSONを取得（約2KB）
            point_url = f"{self.amedas_base}/point/{self.amedas_stn}/{ymd}_{h3}.json"
            res_d = self.requests.get(point_url, headers=self.headers)
            if res_d.status_code != 200:
                res_d.close()
                return "--", "--"
            p_data = res_d.json()
            res_d.close()

            # 最新の観測タイムスタンプから気温・湿度を抽出
            temp_val = None
            hum_val = None
            for ts_key in sorted(p_data.keys(), reverse=True):
                entry = p_data[ts_key]
                if temp_val is None and "temp" in entry and entry["temp"][0] is not None:
                    temp_val = entry["temp"][0]
                if hum_val is None and "humidity" in entry and entry["humidity"][0] is not None:
                    hum_val = entry["humidity"][0]
                if temp_val is not None and hum_val is not None:
                    break

            del p_data
            gc.collect()

            cur_temp = f"{temp_val:.1f}" if temp_val is not None else "--"
            cur_hum = f"{int(hum_val)}" if hum_val is not None else "--"
            return cur_temp, cur_hum
        except Exception as e:
            print("アメダス取得エラー:", repr(e))
            gc.collect()
            return "--", "--"

    def fetch_weather_data(self):
        if not self.forecast_url:
            return {"error": "URL未設定"}

        try:
            # 1. 現在の気温・湿度を取得
            cur_temp, cur_hum = self._fetch_current_amedas()

            # 2. 予報JSONを取得
            res = self.requests.get(self.forecast_url, headers=self.headers)
            if res.status_code != 200:
                code = res.status_code
                res.close()
                return {"error": f"HTTP {code}"}
            f_data = res.json()
            res.close()

            ts0 = f_data[0]["timeSeries"][0]
            areas0 = ts0["areas"]
            idx = self.area_idx if self.area_idx < len(areas0) else 0
            area_name = areas0[idx]["area"]["name"]
            today_codes = areas0[idx]["weatherCodes"]

            ts1 = f_data[0]["timeSeries"][1]
            pops = ts1["areas"][idx]["pops"]
            pop_now = f"{pops[0]}%" if pops else "--%"

            tom_min = "--"
            tom_max = "--"
            weekly = []

            if len(f_data) > 1:
                w_ts0 = f_data[1]["timeSeries"][0]
                w_dates = w_ts0["timeDefines"]
                w_codes = w_ts0["areas"][idx]["weatherCodes"]
                w_pops = w_ts0["areas"][idx]["pops"]

                w_ts1 = f_data[1]["timeSeries"][1]
                t_mins = w_ts1["areas"][idx]["tempsMin"]
                t_maxs = w_ts1["areas"][idx]["tempsMax"]

                if len(t_mins) > 1 and t_mins[1] != "":
                    tom_min = t_mins[1]
                if len(t_maxs) > 1 and t_maxs[1] != "":
                    tom_max = t_maxs[1]

                for i in range(1, min(len(w_dates), 5)):
                    weekly.append({
                        "date": w_dates[i][5:10],
                        "icon": code_to_icon_key(w_codes[i]),
                        "pop": f"{w_pops[i]}%" if w_pops[i] != "" else "--",
                        "tmin": t_mins[i] if i < len(t_mins) and t_mins[i] != "" else "-",
                        "tmax": t_maxs[i] if i < len(t_maxs) and t_maxs[i] != "" else "-",
                    })

            del f_data
            gc.collect()

            return {
                "area": area_name,
                "today_icon": code_to_icon_key(today_codes[0]),
                "tomorrow_icon": code_to_icon_key(today_codes[1]) if len(today_codes) > 1 else "cloudy",
                "pop_now": pop_now,
                "cur_temp": cur_temp,
                "cur_hum": cur_hum,
                "tom_max": tom_max,
                "tom_min": tom_min,
                "weekly": weekly,
            }

        except Exception as e:
            gc.collect()
            return {"error": repr(e)}
