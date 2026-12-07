# Weather_Monitor

Raspberry Pi Pico 2 W (CircuitPython) と 3.7インチ電子ペーパー、0.91インチOLEDを組み合わせた卓上天気・カレンダー・時計モニターです。

## 主な機能
- **天気予報（気象庁JSON）**: 今日・明日の天気アイコン、現在の気温・湿度（アメダス軽量JSON）、明日の最高/最低気温、週間予報、降水確率を表示
- **カレンダー＆予定（NTP + iCloud）**: 月間カレンダー（当日反転表示）と iCloud 公開カレンダー（`.ics`）からの当日予定表示
- **0.91インチ OLED 時計**: 日付・曜日、7セグメント `HH:MM`（0.5秒コロン点滅）、60秒プログレスバー、焼き付き防止ピクセルシフト＆夜間自動減光
- **夜間ゴースト対策**: 夜間時間帯は電子ペーパーを白画面にして更新停止、OLEDを消灯
- **メンテナンスモード**: PCへのUSB接続起動時は自動停止し、`CIRCUITPY` ドライブの書き込み保護を回避（`Ctrl + D` で通常起動）

## ハードウェア構成・配線

- **マイコン**: Raspberry Pi Pico 2 W (CircuitPython 10.x)
- **電子ペーパー**: WeAct Studio 3.7" ePaper (416×240, UC8253)
- **サブディスプレイ**: 0.91" OLED (128×32, SSD1306, I2C `0x3C`)

| モジュール | ピン名 | Pico 2 W 接続先 |
| :--- | :--- | :--- |
| **3.7" ePaper** | VCC / GND | 3V3(OUT) / GND |
| | SDA (MOSI) | GP19 (SPI0 TX) |
| | SCL (SCK) | GP18 (SPI0 SCK) |
| | CS / DC | GP17 / GP20 |
| | RES / BUSY | GP21 / GP22 |
| **0.91" OLED** | VCC / GND | 3V3(OUT) / GND |
| | SDA / SCK(SCL) | GP4 / GP5 (I2C0) |

## ファイル構成
- `code.py`: メインループ・画面統合・PC接続時自動停止制御
- `jma_weather.py`: 気象庁予報JSON・アメダス観測データの取得・解析
- `weather_view.py`: 電子ペーパー右側（天気アイコン・週間予報・更新時刻）の描画
- `icloud_calendar.py`: NTP時刻同期・iCloud `.ics` ストリーミング解析
- `calendar_view.py`: 電子ペーパー左側（月間カレンダー・当日予定）の描画
- `oled_clock.py`: 0.91インチOLEDの7セグ時計・日付曜日・焼き付き防止制御
- `settings.toml`: 環境設定（Git管理外、`settings.toml.example` をコピーして作成）

## 必要なライブラリ（`/lib`）
- `adafruit_uc8253.mpy`
- `adafruit_bitmap_font/`
- `adafruit_display_text/`
- `adafruit_requests.mpy`
- `adafruit_connection_manager.mpy`
- `adafruit_ntp.mpy`
- `adafruit_ssd1306.mpy`
- `adafruit_framebuf.mpy`

## フォント・アイコン
- `/fonts/shinonome-12.pcf`: 東雲フォント（12ドット）を `web-bdftopcf` で変換して配置
- `/icons/`: 1bit白黒BMP（`sunny`, `cloudy`, `rain`, `snow` の `_32.bmp` と `_16.bmp`）を配置
