import displayio
from adafruit_display_text import label

def _make_rect(x, y, w, h, color=0x000000):
    bmp = displayio.Bitmap(w, h, 1)
    pal = displayio.Palette(1)
    pal[0] = color
    return displayio.TileGrid(bmp, pixel_shader=pal, x=x, y=y)

def _truncate_width(text, max_units=31):
    """東雲12ドットフォント用：全角=2, 半角=1換算で幅内に収める"""
    units = 0
    out = []
    for ch in text:
        w = 2 if ord(ch) > 0x7F else 1
        if units + w > max_units:
            out.append("…")
            break
        out.append(ch)
        units += w
    return "".join(out)

def build_calendar_group(font, cal_info, events):
    group = displayio.Group(x=0, y=0)

    # 画面中央の縦区切り線（X=208, 高さ240）
    group.append(_make_rect(208, 4, 1, 232, 0x000000))

    # --- 1. 上半分：月間カレンダー（Y: 0〜124） ---
    year = cal_info["year"]
    month = cal_info["month"]
    today = cal_info["day"]

    # 年月タイトル
    title_txt = f"{year}年{month:02d}月"
    font.load_glyphs(title_txt.encode("utf-8"))
    group.append(label.Label(font, text=title_txt, color=0x000000, x=8, y=12))

    # 曜日ヘッダー（日曜始まり：1列28px × 7列 = 196px）
    weekdays = ["日", "月", "火", "水", "木", "金", "土"]
    font.load_glyphs("日月火水木金土0123456789".encode("utf-8"))
    for col, wd in enumerate(weekdays):
        wx = 10 + col * 28
        group.append(label.Label(font, text=wd, color=0x000000, x=wx, y=28))

    # 日付グリッドの描画
    # Pythonのtm_wdayは 0=月..6=日 なので、日曜始まり(0=日..6=土)に変換
    start_col = (cal_info["first_wday"] + 1) % 7
    total_days = cal_info["total_days"]

    # 6週になる月でも収まるよう行間を自動調整
    rows_needed = (start_col + total_days + 6) // 7
    row_step = 13 if rows_needed >= 6 else 15

    col = start_col
    row = 0
    for d in range(1, total_days + 1):
        dx = 8 + col * 28
        dy = 43 + row * row_step
        d_str = f"{d:2d}"

        if d == today:
            # 今日の日付は黒四角＋白抜き文字で強調
            group.append(_make_rect(dx - 2, dy - 6, 18, 13, 0x000000))
            group.append(label.Label(font, text=d_str, color=0xFFFFFF, x=dx, y=dy))
        else:
            group.append(label.Label(font, text=d_str, color=0x000000, x=dx, y=dy))

        col += 1
        if col >= 7:
            col = 0
            row += 1

    # --- 2. カレンダーと予定の横区切り線 ---
    group.append(_make_rect(4, 125, 200, 1, 0x000000))

    # --- 3. 下半分：今日の予定（Y: 130〜238） ---
    sec_title = "【今日の予定】"
    font.load_glyphs(sec_title.encode("utf-8"))
    group.append(label.Label(font, text=sec_title, color=0x000000, x=6, y=138))

    # 最大5件まで表示（行間18px）
    for idx, ev in enumerate(events[:5]):
        ey = 156 + idx * 18
        disp_ev = _truncate_width(ev, max_units=31)
        font.load_glyphs(disp_ev.encode("utf-8"))
        group.append(label.Label(font, text=disp_ev, color=0x000000, x=8, y=ey))

    return group
