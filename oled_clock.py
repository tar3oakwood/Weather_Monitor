import time
import board
import busio
import adafruit_ssd1306

# 7セグメント数字のビットマスク（0〜9）
_DIGIT_MASKS = (0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F)

# 日付・曜日用の軽量5x7ドットフォント
_MINI_FONT = {
    "0": (0x3E, 0x51, 0x49, 0x45, 0x3E),
    "1": (0x00, 0x42, 0x7F, 0x40, 0x00),
    "2": (0x42, 0x61, 0x51, 0x49, 0x46),
    "3": (0x21, 0x41, 0x45, 0x4B, 0x31),
    "4": (0x18, 0x14, 0x12, 0x7F, 0x10),
    "5": (0x27, 0x45, 0x45, 0x45, 0x39),
    "6": (0x3C, 0x4A, 0x49, 0x49, 0x30),
    "7": (0x01, 0x71, 0x09, 0x05, 0x03),
    "8": (0x36, 0x49, 0x49, 0x49, 0x36),
    "9": (0x06, 0x49, 0x49, 0x29, 0x1E),
    "/": (0x20, 0x10, 0x08, 0x04, 0x02),
    "S": (0x46, 0x49, 0x49, 0x49, 0x31),
    "U": (0x3F, 0x40, 0x40, 0x40, 0x3F),
    "N": (0x7F, 0x04, 0x08, 0x10, 0x7F),
    "M": (0x7F, 0x02, 0x0C, 0x02, 0x7F),
    "O": (0x3E, 0x41, 0x41, 0x41, 0x3E),
    "T": (0x01, 0x01, 0x7F, 0x01, 0x01),
    "E": (0x7F, 0x49, 0x49, 0x49, 0x41),
    "W": (0x3F, 0x40, 0x38, 0x40, 0x3F),
    "D": (0x7F, 0x41, 0x41, 0x22, 0x1C),
    "H": (0x7F, 0x08, 0x08, 0x08, 0x7F),
    "R": (0x7F, 0x09, 0x19, 0x29, 0x46),
    "F": (0x7F, 0x09, 0x09, 0x09, 0x01),
    "I": (0x00, 0x41, 0x7F, 0x41, 0x00),
    "A": (0x7E, 0x11, 0x11, 0x11, 0x7E),
}

_WDAY_NAMES = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")


class OLEDClock:
    def __init__(self, font=None, sda_pin=board.GP4, scl_pin=board.GP5, address=0x3C):
        i2c = busio.I2C(scl=scl_pin, sda=sda_pin)
        self.oled = adafruit_ssd1306.SSD1306_I2C(128, 32, i2c, addr=address)
        self.oled.contrast(80)
        self.oled.fill(0)
        self.oled.show()
        self.last_half_sec = -1
        self.last_contrast = -1
        self.is_sleeping = False

    def _get_shift_offset(self, minute):
        """焼き付き防止：分に応じて1pxずつ移動するオフセット(dx, dy)"""
        px = minute % 12
        dx = (px if px <= 6 else 12 - px) - 2

        py = minute % 8
        dy = (py if py <= 4 else 8 - py) - 2
        return dx, dy

    def _draw_digit(self, num, x, y, w=13, h=22, t=3):
        mask = _DIGIT_MASKS[num]
        half_h = h // 2
        if mask & 0x01:
            self.oled.fill_rect(x + 2, y, w - 4, t, 1)
        if mask & 0x02:
            self.oled.fill_rect(x + w - t, y + 2, t, half_h - 3, 1)
        if mask & 0x04:
            self.oled.fill_rect(x + w - t, y + half_h + 1, t, half_h - 3, 1)
        if mask & 0x08:
            self.oled.fill_rect(x + 2, y + h - t, w - 4, t, 1)
        if mask & 0x10:
            self.oled.fill_rect(x, y + half_h + 1, t, half_h - 3, 1)
        if mask & 0x20:
            self.oled.fill_rect(x, y + 2, t, half_h - 3, 1)
        if mask & 0x40:
            self.oled.fill_rect(x + 2, y + half_h - 1, w - 4, t, 1)

    def _draw_colon(self, x, y):
        self.oled.fill_rect(x, y + 5, 3, 3, 1)
        self.oled.fill_rect(x, y + 14, 3, 3, 1)

    def _draw_mini_text(self, text, x, y):
        cx = x
        for ch in text:
            cols = _MINI_FONT.get(ch)
            if cols:
                for col_idx, col_bits in enumerate(cols):
                    for row_idx in range(7):
                        if col_bits & (1 << row_idx):
                            self.oled.pixel(cx + col_idx, y + row_idx, 1)
            cx += 6

    def update(self, is_night=False):
        """0.5秒ごとに更新（左：日付/曜日 ＋ 右：HH:MMコロン点滅 ＋ 下：60秒バー）"""
        if is_night:
            if not self.is_sleeping:
                self.oled.fill(0)
                self.oled.show()
                self.oled.poweroff()
                self.is_sleeping = True
            return

        if self.is_sleeping:
            self.oled.poweron()
            self.is_sleeping = False
            self.last_half_sec = -1
            self.last_contrast = -1

        half_sec = int(time.monotonic() * 2)
        if half_sec != self.last_half_sec:
            self.last_half_sec = half_sec
            colon_on = (half_sec % 2 == 0)

            now = time.localtime()

            # 夕方〜朝（19時〜翌6時）はコントラストを下げて減光
            target_contrast = 20 if (now.tm_hour >= 19 or now.tm_hour < 7) else 80
            if target_contrast != self.last_contrast:
                self.oled.contrast(target_contrast)
                self.last_contrast = target_contrast

            dx, dy = self._get_shift_offset(now.tm_min)
            base_y = 3 + dy

            self.oled.fill(0)

            # 1. 左側：日付（MM/DD）と曜日（MONなど）
            date_str = f"{now.tm_mon:02d}/{now.tm_mday:02d}"
            wday_str = _WDAY_NAMES[now.tm_wday]
            self._draw_mini_text(date_str, 6 + dx, base_y + 2)
            self._draw_mini_text(wday_str, 12 + dx, base_y + 13)

            # 2. 右側：7セグメント HH:MM
            self._draw_digit(now.tm_hour // 10, 50 + dx, base_y)
            self._draw_digit(now.tm_hour % 10, 66 + dx, base_y)

            if colon_on:
                self._draw_colon(82 + dx, base_y)

            self._draw_digit(now.tm_min // 10, 88 + dx, base_y)
            self._draw_digit(now.tm_min % 10, 104 + dx, base_y)

            # 3. 最下部：60秒の経過を示す1pxプログレスバー
            bar_w = max(1, now.tm_sec * 2)
            self.oled.fill_rect(4 + dx, 28 + dy, bar_w, 1, 1)

            self.oled.show()
