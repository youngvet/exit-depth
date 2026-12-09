"""Screen archived Solana pool observations for a read-only paper study."""

import argparse
import json
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse

D = Decimal
MIN_AGE_HOURS = 48
MIN_LIQUIDITY = D("100000")
POSITION = D("200")
MAX_ROUND_TRIP_COST = D("0.02")
MAX_QUOTE_GAP = timedelta(seconds=60)
MIN_FOLLOW_UP = timedelta(hours=4)
POOL_URL = "https://www.geckoterminal.com/solana/pools/"


def decimal(value):
    result = D(str(value))
    if not result.is_finite() or result < 0:
        raise ValueError("Expected a finite nonnegative amount")
    return result


def timestamp(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.utcoffset() is None:
        raise ValueError("Timestamp requires a UTC offset")
    return result


def https(value):
    url = urlparse(value)
    return url.scheme == "https" and bool(url.hostname)


def round_trip(quote):
    """Evaluate a hypothetical 200 USDC entry and immediate exit."""
    if not https(quote["source"]) or not quote["token_mint"]:
        raise ValueError("Quote needs a public evidence URL and exact token mint")
    if quote["entry_currency"] != "USDC" or quote["exit_currency"] != "USDC":
        raise ValueError("The quote must start and end in USDC")
    gap = timestamp(quote["sell_at"]) - timestamp(quote["buy_at"])
    if not timedelta(0) <= gap <= MAX_QUOTE_GAP:
        raise ValueError("The sell quote must follow the buy within 60 seconds")
    if decimal(quote["buy_input_usdc"]) != POSITION:
        raise ValueError("Quote the same 200 USDC position for each pool")
    bought = decimal(quote["buy_output_tokens"])
    if bought == 0 or bought != decimal(quote["sell_input_tokens"]):
        raise ValueError("Quote the exact bought token amount on the sell side")
    fees = decimal(quote["external_fees_usdc"])
    proceeds = decimal(quote["sell_output_usdc"])
    return (POSITION + fees - proceeds) / POSITION


def evaluate(pool, observed_at, followups):
    liquidity = decimal(pool["liquidity_usd"])
    volume = decimal(pool["volume_24h_usd"])
    failures = []
    if pool["age_floor_hours"] < MIN_AGE_HOURS:
        failures.append("Pool age below 48 hours")
    if liquidity < MIN_LIQUIDITY:
        failures.append("Displayed liquidity below $100,000")
    coverage = followups.get(pool["pool"], {})
    round_trip_cost = None
    status = "Rejected at discovery" if failures else "Evidence pending"
    if not failures:
        if not coverage.get("quote"):
            failures.append("Missing same-size entry and exit quote")
        else:
            try:
                quote = coverage["quote"]
                if quote["pool"] != pool["pool"]:
                    raise ValueError("Quote evidence refers to a different pool")
                if timestamp(quote["buy_at"]) < observed_at:
                    raise ValueError("Quote must follow the discovery snapshot")
                round_trip_cost = round_trip(quote)
                if round_trip_cost > MAX_ROUND_TRIP_COST:
                    failures.append("Round-trip cost above 2%")
            except (KeyError, TypeError, ValueError, InvalidOperation) as error:
                failures.append(f"Unusable quote evidence. {error}")
        second = coverage.get("second_observation")
        if not second:
            failures.append("Missing second pool observation")
        else:
            try:
                elapsed = timestamp(second["observed_at"]) - observed_at
                if elapsed < MIN_FOLLOW_UP or decimal(second["liquidity_usd"]) < MIN_LIQUIDITY or not https(second["source"]):
                    failures.append("Second observation lacks time, depth or source")
                if coverage.get("quote") and timestamp(coverage["quote"]["buy_at"]) < timestamp(second["observed_at"]):
                    failures.append("Refresh route quotes after the second observation")
            except (KeyError, TypeError, ValueError, InvalidOperation):
                failures.append("Unusable second observation")
        review = coverage.get("risk_review", {})
        if not review.get("source") or not https(review["source"]):
            failures.append("Missing token control and holder concentration review")
        elif review.get("unresolved_material_risk") is not False:
            failures.append("Token control or holder concentration requires review")
        if not failures:
            status = "Ready for forward paper test"
    return {
        "symbol": pool["symbol"],
        "source": POOL_URL + pool["pool"],
        "liquidity_usd": str(liquidity),
        "volume_to_liquidity": str((volume / liquidity).quantize(D(".1"))) if liquidity else None,
        "status": status,
        "reasons": failures,
        "round_trip_cost": str(round_trip_cost) if round_trip_cost is not None else None,
    }


def screen(snapshot, followups):
    observed_at = timestamp(snapshot["observed_at"])
    if not https(snapshot["source"]):
        raise ValueError("Snapshot needs a public source URL")
    addresses = [row["pool"] for row in snapshot["pools"]]
    if len(addresses) != len(set(addresses)):
        raise ValueError("Pool addresses must be unique")
    return [evaluate(pool, observed_at, followups) for pool in snapshot["pools"]]


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, nargs="?", default=here / "2026-12-09-solana.json")
    parser.add_argument("--followups", type=Path, help="Optional JSON keyed by pool address")
    args = parser.parse_args()
    snapshot = json.loads(args.snapshot.read_text())
    evidence = json.loads(args.followups.read_text()) if args.followups else {}
    print(json.dumps(screen(snapshot, evidence), indent=2))


if __name__ == "__main__":
    main()
