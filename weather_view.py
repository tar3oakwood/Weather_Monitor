import displayio
from adafruit_display_text import label

def build_weather_group(font, data, x_offset=230, updated_str="--:--"):
    group = displayio.Group(x=x_offset, y=0)
    panel_width = 416 - x_offset  # 右側エリアの幅（186px）

    if "error" in data:
        font.load_glyphs(data["error"].encode("utf-8"))
        err_lbl = label.Label(font, text=data["error"], color=0x000000, x=0, y=20)
        group.append(err_lbl)
        return group

    # 1. ヘッダー（地域名 + 今日の降水確率）
    header_txt = f"{data['area']}地方 今日の降水確率:{data['pop_now']}"
    font.load_glyphs(header_txt.encode("utf-8"))
    group.append(label.Label(font, text=header_txt, color=0x000000, x=0, y=12))

    # 2. 今日・明日の32x32アイコン ＋ その下に数値2行
    col_x = [14, 104]  # 左列（今日）と右列（明日）の開始X座標

    # --- 左列：今日アイコン ＋ 現在の気温 ＋ 現在の湿度 ---
    font.load_glyphs("今日".encode("utf-8"))
    group.append(label.Label(font, text="今日", color=0x000000, x=col_x[0] + 4, y=28))

    bmp_today = displayio.OnDiskBitmap(f"/icons/{data['today_icon']}_32.bmp")
    group.append(displayio.TileGrid(bmp_today, pixel_shader=bmp_today.pixel_shader, x=col_x[0], y=36))

    cur_t_txt = f"気温 {data['cur_temp']}℃"
    cur_h_txt = f"湿度 {data['cur_hum']}％"
    font.load_glyphs((cur_t_txt + cur_h_txt).encode("utf-8"))
    group.append(label.Label(font, text=cur_t_txt, color=0x000000, x=col_x[0] - 6, y=80))
    group.append(label.Label(font, text=cur_h_txt, color=0x000000, x=col_x[0] - 6, y=96))

    # --- 右列：明日アイコン ＋ 最高気温 ＋ 最低気温 ---
    font.load_glyphs("明日".encode("utf-8"))
    group.append(label.Label(font, text="明日", color=0x000000, x=col_x[1] + 4, y=28))

    bmp_tom = displayio.OnDiskBitmap(f"/icons/{data['tomorrow_icon']}_32.bmp")
    group.append(displayio.TileGrid(bmp_tom, pixel_shader=bmp_tom.pixel_shader, x=col_x[1], y=36))

    max_txt = f"最高 {data['tom_max']}℃"
    min_txt = f"最低 {data['tom_min']}℃"
    font.load_glyphs((max_txt + min_txt).encode("utf-8"))
    group.append(label.Label(font, text=max_txt, color=0x000000, x=col_x[1] - 10, y=80))
    group.append(label.Label(font, text=min_txt, color=0x000000, x=col_x[1] - 10, y=96))

    # 3. 週間予報（12月07日  天気アイコン  降水確率  最高/最低気温）
    for row, item in enumerate(data["weekly"]):
        ry = 120 + row * 26

        m, d = item["date"].split("-")
        date_txt = f"{m}月{d}日"
        font.load_glyphs(date_txt.encode("utf-8"))
        group.append(label.Label(font, text=date_txt, color=0x000000, x=0, y=ry))

        bmp = displayio.OnDiskBitmap(f"/icons/{item['icon']}_16.bmp")
        group.append(displayio.TileGrid(bmp, pixel_shader=bmp.pixel_shader, x=62, y=ry - 8))

        info_txt = f"{item['pop']:>3} {item['tmax']}/{item['tmin']}℃"
        font.load_glyphs(info_txt.encode("utf-8"))
        group.append(label.Label(font, text=info_txt, color=0x000000, x=82, y=ry))

    # 4. 最下部に「HH:MM 更新」を右寄せ配置
    upd_txt = f"{updated_str} 更新"
    font.load_glyphs(upd_txt.encode("utf-8"))
    upd_lbl = label.Label(
        font,
        text=upd_txt,
        color=0x000000,
        anchor_point=(1.0, 1.0),
        anchored_position=(panel_width - 4, 237),
    )
    group.append(upd_lbl)

    return group
