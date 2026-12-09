"""Build a self-contained desktop or mobile demo from archived public quotes."""

import argparse
import json
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from screen import MAX_ROUND_TRIP_COST, timestamp

EASTERN = ZoneInfo("America/New_York")
POOL_LINK = "https://www.geckoterminal.com/solana/pools/"


def compact_record(run):
    captures = []
    for result in run.get("results", []):
        checks = result.get("size_checks") or [result]
        if "pool_error" in result:
            checks = [{"input_usdc": size, "quote_error": result["pool_error"]}
                      for size in run.get("input_sizes", [])]
        for check in checks:
            quote = check.get("quote_metrics")
            if quote is None:
                if "input_usdc" in check and "quote_error" in check:
                    captures.append({
                        "token": result["symbol"],
                        "size": format(Decimal(check["input_usdc"]).normalize(), "f"),
                        "pool": result["pool"],
                        "buyTime": timestamp(run["archived_at"]).astimezone(EASTERN).isoformat(timespec="seconds"),
                        "error": check["quote_error"],
                    })
                continue
            buy, sell = check["buy"], check["sell"]
            captures.append({
                "token": result["symbol"],
                "pool": result["pool"],
                "mint": result["mint"],
                "poolUrl": POOL_LINK + result["pool"],
                "provider": result["pool_record"].get("provider", "GeckoTerminal public API (CoinGecko)"),
                "liquidity": str(result["liquidity_usd"]),
                "size": str(Decimal(buy["data"]["inAmount"]) / 10**6),
                "tokens": quote.get("token_amount"),
                "returns": quote["returned_usdc"],
                "baseFees": quote["two_base_signatures_estimate_usdc"],
                "buyFeeBps": quote["buy_fee_bps"],
                "sellFeeBps": quote["sell_fee_bps"],
                "entryRoute": quote["buy_route"],
                "exitRoute": quote["sell_route"],
                "buyUrl": buy["url"],
                "sellUrl": sell["url"],
                "buyTime": timestamp(buy["observed_at"]).astimezone(EASTERN).isoformat(timespec="seconds"),
                "sellTime": timestamp(sell["observed_at"]).astimezone(EASTERN).isoformat(timespec="seconds"),
                "samePool": quote["discovery_pool_used_on_buy"] and quote["discovery_pool_used_on_sell"],
                "floor": str(MAX_ROUND_TRIP_COST),
                "mintVerified": bool(result.get("mint_controls")),
            })
    return captures


def render(evidence, template, output):
    groups = defaultdict(list)
    for f in sorted(evidence.glob("live-*.json")):
        snapshot = json.loads(f.read_text())
        for row in compact_record(snapshot):
            groups[row["size"]].append(row)
    if not groups:
        raise SystemExit("No quote observations in the archive.")
    for rows in groups.values():
        rows.sort(key=lambda row: row["buyTime"], reverse=True)
    data = json.dumps(groups, ensure_ascii=False).replace("<", "\\u003c")
    source = template.read_text(encoding="utf-8")
    page = source.replace("/* QUOTE_DATA */ null", data)
    if page == source:
        raise ValueError("Dashboard template is missing its quote-data placeholder")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, encoding="utf-8")
    print(f"Saved {sum(map(len, groups.values()))} quote observations to {output}")


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=here / "evidence")
    parser.add_argument("--output", type=Path, default=here / "index.html")
    args = parser.parse_args()
    render(args.evidence, here / "dashboard-template.html", args.output)


if __name__ == "__main__":
    main()
