from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .market import MarketData

W, H = 1080, 1350
NAVY = "#101A2B"
PANEL = "#18263B"
WHITE = "#F5F7FB"
MUTED = "#AAB6C8"
GREEN = "#32C48D"
RED = "#FF6577"
AMBER = "#F2BB65"


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _text(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, size: int, fill: str = WHITE, bold: bool = False, anchor: str | None = None) -> None:
    draw.text(xy, text, font=_font(size, bold), fill=fill, anchor=anchor)


def draw_header(draw: ImageDraw.ImageDraw, date_text: str) -> None:
    draw.rounded_rectangle((54, 45, 1026, 168), radius=26, fill=PANEL, outline="#263954", width=2)
    draw.rounded_rectangle((76, 70, 84, 143), radius=4, fill=AMBER)
    _text(draw, (108, 68), "SHARE MARKET ANALYSIS HUB", 27, WHITE, True)
    _text(draw, (108, 111), "DAILY NEPSE MARKET UPDATE", 21, MUTED, True)
    draw.rounded_rectangle((804, 79, 997, 132), radius=18, fill="#23344D")
    _text(draw, (900, 105), date_text, 18, WHITE, True, "mm")


def draw_nepse_index(draw: ImageDraw.ImageDraw, data: MarketData) -> None:
    color = GREEN if data.index_change > 0 else RED if data.index_change < 0 else MUTED
    arrow = "▲" if data.index_change > 0 else "▼" if data.index_change < 0 else "•"
    draw.rounded_rectangle((54, 191, 1026, 515), radius=30, fill="#152238", outline="#2A3B55", width=2)
    _text(draw, (88, 224), "NEPSE INDEX", 22, MUTED, True)
    _text(draw, (86, 270), f"{data.nepse_index:,.2f}", 88, WHITE, True)
    _text(draw, (92, 391), f"{arrow} {data.index_change:+,.2f}  ({data.index_change_percent:+.2f}%)", 31, color, True)
    _text(draw, (92, 458), "MARKET CLOSED · VERIFIED LIVE-DATE DATA", 16, MUTED, True)
    draw.ellipse((902, 236, 978, 312), fill=color)
    _text(draw, (940, 274), arrow, 35, NAVY, True, "mm")


def _mover_card(draw: ImageDraw.ImageDraw, x: int, title: str, name: str, symbol: str, ltp, pct, positive: bool) -> None:
    color = GREEN if positive else RED
    draw.rounded_rectangle((x, 540, x + 468, 827), radius=28, fill=PANEL, outline="#2A3B55", width=2)
    draw.rounded_rectangle((x + 25, 564, x + 191, 602), radius=14, fill="#1E3A39" if positive else "#422B39")
    _text(draw, (x + 108, 583), title, 17, color, True, "mm")
    display_name = name if len(name) <= 28 else name[:25] + "..."
    _text(draw, (x + 26, 627), display_name, 24, WHITE, True)
    _text(draw, (x + 26, 665), symbol, 18, MUTED, True)
    _text(draw, (x + 26, 715), f"LTP  Rs. {ltp:,.2f}", 20, WHITE, True)
    arrow = "▲" if positive else "▼"
    _text(draw, (x + 26, 770), f"{arrow} {pct:+.2f}%", 29, color, True)


def draw_gainer_card(draw: ImageDraw.ImageDraw, data: MarketData) -> None:
    _mover_card(draw, 54, "TOP GAINER", data.top_gainer.name, data.top_gainer.symbol, data.top_gainer.ltp, data.top_gainer.percent_change, True)


def draw_loser_card(draw: ImageDraw.ImageDraw, data: MarketData) -> None:
    _mover_card(draw, 558, "TOP LOSER", data.top_loser.name, data.top_loser.symbol, data.top_loser.ltp, data.top_loser.percent_change, False)


def draw_market_summary(draw: ImageDraw.ImageDraw, data: MarketData) -> None:
    draw.rounded_rectangle((54, 851, 1026, 1170), radius=28, fill=PANEL, outline="#2A3B55", width=2)
    _text(draw, (84, 879), "MARKET SUMMARY", 21, MUTED, True)
    values = [
        ("TOTAL TURNOVER", f"Rs. {data.total_turnover:,.2f}"),
        ("TRADED SHARES", f"{data.total_traded_shares:,}" if data.total_traded_shares is not None else "Not reported"),
        ("TRANSACTIONS", f"{data.total_transactions:,}" if data.total_transactions is not None else "Not reported"),
        ("TRADED COMPANIES", f"{data.traded_companies:,}"),
    ]
    for index, (label, value) in enumerate(values):
        col, row = index % 2, index // 2
        x, y = 86 + col * 469, 933 + row * 105
        draw.rounded_rectangle((x, y, x + 432, y + 82), radius=18, fill="#202F46")
        _text(draw, (x + 18, y + 15), label, 14, MUTED, True)
        value_size = 24 if len(value) < 24 else 19
        _text(draw, (x + 18, y + 43), value, value_size, WHITE, True)


def draw_footer(draw: ImageDraw.ImageDraw, data: MarketData) -> None:
    _text(draw, (58, 1204), f"Source: {data.source}", 15, MUTED)
    _text(draw, (58, 1233), "Data as of market close · Exact market date shown above", 15, MUTED)
    _text(draw, (58, 1283), "SHARE MARKET ANALYSIS HUB", 19, WHITE, True)
    _text(draw, (1020, 1283), "NEPAL STOCK MARKET", 14, MUTED, True, "ra")


def generate_poster(data: MarketData, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (W, H), NAVY)
    draw = ImageDraw.Draw(image)
    for y in range(H):
        ratio = y / H
        color = (int(16 + ratio * 5), int(26 + ratio * 7), int(43 + ratio * 12))
        draw.line((0, y, W, y), fill=color)
    market_date = data.market_date.strftime("%d %B %Y")
    draw_header(draw, market_date)
    draw_nepse_index(draw, data)
    draw_gainer_card(draw, data)
    draw_loser_card(draw, data)
    draw_market_summary(draw, data)
    draw_footer(draw, data)
    image.save(output_path, format="PNG", optimize=True)
