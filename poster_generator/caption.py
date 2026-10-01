from __future__ import annotations

from .market import MarketData


def _money(value) -> str:
    return f"{value:,.2f}"


def make_caption(data: MarketData) -> str:
    sign = "+" if data.index_change > 0 else "" if data.index_change == 0 else ""
    direction = "▲" if data.index_change > 0 else "▼" if data.index_change < 0 else "•"
    g = data.top_gainer
    l = data.top_loser
    lines = [
        "📊 NEPSE DAILY MARKET UPDATE", "",
        f"📅 {data.market_date.strftime('%d %B %Y')}", "",
        f"NEPSE Index: {data.nepse_index:,.2f}",
        f"{direction} {sign}{data.index_change:,.2f} ({data.index_change_percent:+.2f}%)", "",
        "🚀 Top Gainer:", f"{g.name} ({g.symbol})", f"LTP: Rs. {_money(g.ltp)}", f"Gain: +{g.percent_change:.2f}%", "",
        "📉 Top Loser:", f"{l.name} ({l.symbol})", f"LTP: Rs. {_money(l.ltp)}", f"Loss: {l.percent_change:.2f}%", "",
        f"💰 Total Turnover: Rs. {_money(data.total_turnover)}", "📌 Market Summary:",
    ]
    if data.total_traded_shares is not None:
        lines.append(f"Traded shares: {data.total_traded_shares:,}")
    if data.total_transactions is not None:
        lines.append(f"Transactions: {data.total_transactions:,}")
    lines.append(f"Traded companies: {data.traded_companies:,}")
    lines.extend(["", f"Source: {data.source}", "Data as of market close.", "", "Follow Share Market Analysis Hub for daily NEPSE market updates, market news and analysis.", "", "#NEPSE #NepalStockMarket #ShareMarket #NEPSEUpdate #StockMarketNepal #ShareMarketAnalysisHub"])
    return "\n".join(lines) + "\n"
