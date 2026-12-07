import sys
import time
import supervisor

# 1. 最優先でPC接続チェック（他のライブラリを読む前に判定）
time.sleep(1.0)
if (
    supervisor.runtime.run_reason == supervisor.RunReason.STARTUP
    and supervisor.runtime.usb_connected
):
    print("PC接続を検知：自動停止しました（起動するには Ctrl+D を入力）")
    sys.exit()

# 2. 給電のみの場合、ここから下のライブラリ群を読み込む
import os
import time
import wifi
import socketpool
import ssl
import adafruit_requests
import board
import busio
import displayio
import fourwire
import adafruit_uc8253
from adafruit_bitmap_font import bitmap_font
from jma_weather import JMAWeatherClient
from weather_view import build_weather_group
from icloud_calendar import ICloudCalendarClient
from calendar_view import build_calendar_group
from oled_clock import OLEDClock

NTP_SYNC_CYCLES = 120       # NTP同期頻度（180秒 × 120回 = 約6時間ごと）
CALENDAR_SYNC_CYCLES = 5    # iCloud予定の取得頻度（180秒 × 5回 = 約15分ごと）

NIGHT_START = int(os.getenv("NIGHT_START_HOUR", 23))
NIGHT_END = int(os.getenv("NIGHT_END_HOUR", 6))

def is_night_mode():
    """現在の時刻が夜間モード時間帯かどうか判定"""
    if NIGHT_START == NIGHT_END:
        return False
    h = time.localtime().tm_hour
    if NIGHT_START > NIGHT_END:
        return h >= NIGHT_START or h < NIGHT_END
    return NIGHT_START <= h < NIGHT_END

# 1. ディスプレイバスの解放
displayio.release_displays()

# 2. 電子ペーパーの初期化（SPI0: GP17〜GP22, rotation=270 で横向き 416x240）
spi = busio.SPI(clock=board.GP18, MOSI=board.GP19)
epd_bus = fourwire.FourWire(
    spi, command=board.GP20, chip_select=board.GP17, reset=board.GP21, baudrate=1000000
)
epd = adafruit_uc8253.UC8253(
    epd_bus, width=416, height=240, busy_pin=board.GP22, rotation=270
)

# 3. フォントと 0.91インチOLED時計の初期化（I2C0: GP4=SDA, GP5=SCL）
font = bitmap_font.load_font("/fonts/shinonome-12.pcf")
oled_clock = OLEDClock(font, sda_pin=board.GP4, scl_pin=board.GP5)

# 4. Wi-Fi & HTTPセッション初期化
ssid = os.getenv("CIRCUITPY_WIFI_SSID")
password = os.getenv("CIRCUITPY_WIFI_PASSWORD")

def ensure_wifi():
    if not wifi.radio.connected:
        wifi.radio.connect(ssid, password)

ensure_wifi()
pool = socketpool.SocketPool(wifi.radio)
ssl_context = ssl.create_default_context()
ssl_context.check_hostname = False
requests = adafruit_requests.Session(pool, ssl_context)

# 5. クライアント初期化と初回NTP時刻同期
weather_client = JMAWeatherClient(requests)
calendar_client = ICloudCalendarClient(pool, requests)
calendar_client.sync_ntp()

def build_blank_white_group():
    g = displayio.Group()
    bmp = displayio.Bitmap(416, 240, 1)
    pal = displayio.Palette(1)
    pal[0] = 0xFFFFFF
    g.append(displayio.TileGrid(bmp, pixel_shader=pal))
    return g

cycle_count = 0
epd_is_cleared_for_night = False
first_boot = True

# 予定データのキャッシュ保持用変数
cached_events = ["今日の予定はありません"]
last_fetched_ymd = ""

# 6. メインループ
while True:
    night = is_night_mode()

    # OLED時計の更新（0.5秒点滅・夜間は自動消灯）
    oled_clock.update(is_night=night)

    # 電子ペーパーの更新判定（初回起動時、またはepd側の180秒カウントダウンが0になった時）
    if first_boot or epd.time_to_refresh <= 0:
        if night:
            if not epd_is_cleared_for_night and epd.time_to_refresh <= 0:
                epd.root_group = build_blank_white_group()
                epd.refresh()
                epd_is_cleared_for_night = True
                print("[夜間モード] 電子ペーパーを白画面にして更新停止")
        else:
            ensure_wifi()
            if cycle_count > 0 and cycle_count % NTP_SYNC_CYCLES == 0:
                calendar_client.sync_ntp()

            now = time.localtime()
            updated_str = f"{now.tm_hour:02d}:{now.tm_min:02d}"
            cal_info = calendar_client.get_today_info()

            # 5回に1回、または日付が変わった時だけiCloudへ予定を取りに行く
            need_cal_sync = (
                (cycle_count % CALENDAR_SYNC_CYCLES == 0)
                or (cal_info["ymd_str"] != last_fetched_ymd)
            )
            if need_cal_sync:
                cached_events = calendar_client.fetch_today_events(cal_info["ymd_str"])
                last_fetched_ymd = cal_info["ymd_str"]
                print(f"[{updated_str}] iCloud予定を取得しました")
            else:
                print(f"[{updated_str}] iCloud予定はキャッシュを使用 ({cycle_count % CALENDAR_SYNC_CYCLES}/{CALENDAR_SYNC_CYCLES})")

            cycle_count += 1

            # 天気・アメダスは毎回（180秒ごと）最新を取得
            weather_data = weather_client.fetch_weather_data()

            main_group = build_blank_white_group()
            main_group.append(build_calendar_group(font, cal_info, cached_events))
            main_group.append(build_weather_group(font, weather_data, x_offset=230, updated_str=updated_str))

            if epd.time_to_refresh > 0:
                time.sleep(epd.time_to_refresh + 1.0)

            epd.root_group = main_group
            epd.refresh()
            epd_is_cleared_for_night = False
            first_boot = False
            print(f"[{updated_str}] 電子ペーパー更新完了")

    time.sleep(0.1)
