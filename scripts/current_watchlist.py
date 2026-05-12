from __future__ import annotations

import sqlite3
from pathlib import Path


def main() -> None:
    summary_path = Path("reports/a_share_prefiltered_summary.md")
    output_path = Path("reports/current_watchlist_no_star_920_st.md")
    summary = summary_path.read_text(encoding="utf-8")
    with sqlite3.connect("data/a_share.sqlite") as conn:
        names = {str(symbol): str(name or "") for symbol, name in conn.execute("select symbol, name from symbols")}
        max_date = conn.execute("select max(timestamp) from ohlcv_bars").fetchone()[0]

    rows = []
    in_tomorrow = False
    for line in summary.splitlines():
        if line.startswith("## Tomorrow Watchlist"):
            in_tomorrow = True
            continue
        if in_tomorrow and line.startswith("## "):
            break
        if not in_tomorrow:
            continue
        if not line.startswith("|") or line.startswith("|---") or line.startswith("| Rank"):
            continue
        cols = [item.strip() for item in line.strip("|").split("|")]
        if len(cols) < 10:
            continue
        rank, symbol, action, score, close, pivot, gap, rs, vol_ratio, wyckoff = cols[:10]
        name = names.get(symbol, "")
        if symbol.startswith(("688", "689", "920")):
            continue
        if "ST" in name.upper():
            continue
        rows.append(
            {
                "rank": int(rank),
                "symbol": symbol,
                "name": name,
                "action": action,
                "score": float(score),
                "close": float(close),
                "pivot": float(pivot),
                "gap": float(gap),
                "rs": float(rs),
                "vol_ratio": float(vol_ratio),
                "wyckoff": wyckoff,
            }
        )

    lines = [
        "# Current Watchlist Excluding STAR/920/ST",
        "",
        f"- Data date: `{max_date}`",
        "- Source: `reports/a_share_prefiltered_summary.md`",
        "- Excluded: STAR Market `688/689`, BSE `920`, and ST names",
        "",
        "| Rank | Symbol | Name | Action | Score | 当前价 | Pivot | Gap% | RS | VolRatio | Wyckoff |",
        "|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for index, row in enumerate(rows[:50], start=1):
        lines.append(
            f"| {index} | {row['symbol']} | {row['name']} | {row['action']} | "
            f"{row['score']:.2f} | {row['close']:.4f} | {row['pivot']:.4f} | "
            f"{row['gap']:.2f} | {row['rs']:.4f} | {row['vol_ratio']:.4f} | {row['wyckoff']} |"
        )
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"date={max_date}")
    print(f"rows={len(rows)}")
    print(output_path)
    for row in rows[:20]:
        print(
            row["symbol"],
            row["name"],
            row["action"],
            f"score={row['score']:.2f}",
            f"gap={row['gap']:.2f}%",
            f"rs={row['rs']:.4f}",
            f"vol={row['vol_ratio']:.4f}",
        )


if __name__ == "__main__":
    main()
