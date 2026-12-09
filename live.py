"""Archive public Solana pool data and wallet-free Jupiter quote pairs."""

import argparse
import json
import os
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from screen import MAX_QUOTE_GAP, MAX_ROUND_TRIP_COST, MIN_FOLLOW_UP, POSITION, decimal, timestamp

GECKO = "https://api.geckoterminal.com/api/v2/networks/solana/pools/"
CG_PRO = "https://pro-api.coingecko.com/api/v3/onchain/networks/solana/pools/"
CG_DEMO = "https://api.coingecko.com/api/v3/onchain/networks/solana/pools/"
JUPITER = "https://api.jup.ag/swap/v2/order"
SOLANA = "https://api.mainnet-beta.solana.com"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
SOL = "So11111111111111111111111111111111111111112"
USDC_UNIT = Decimal(10**6)
SOL_UNIT = Decimal(10**9)
BASE_FEE_TWO_SINGLE_SIGNATURE_SWAPS = Decimal(10000)


def utc_now():
    return datetime.now(timezone.utc)


def request(url, payload=None, api_headers=None):
    headers = {"User-Agent": "Read-only Solana pool research", "Accept": "application/json",
               "Cache-Control": "no-cache"}
    if api_headers:
        headers.update(api_headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    with urlopen(Request(url, data=data, headers=headers), timeout=12) as response:
        body = json.load(response)
    return {"url": url, "observed_at": utc_now().isoformat(), "data": body}


def pool_record(pool):
    if key := os.environ.get("COINGECKO_PRO_API_KEY"):
        record = request(CG_PRO + pool, api_headers={"x-cg-pro-api-key": key})
        record["provider"] = "CoinGecko API Pro"
    elif key := os.environ.get("COINGECKO_DEMO_API_KEY"):
        record = request(CG_DEMO + pool, api_headers={"x-cg-demo-api-key": key})
        record["provider"] = "CoinGecko API Demo"
    else:
        record = request(GECKO + pool)
        record["provider"] = "GeckoTerminal public API (CoinGecko)"
    return record


def rpc(method, params):
    record = request(SOLANA, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    if "error" in record["data"]:
        raise ValueError(f"Solana RPC {method}: {record['data']['error'].get('message', 'query failed')}")
    record["method"] = method
    record["params"] = params
    return record


class Quotes:
    """Use only GET /order, with no wallet, prioritization override or execute call."""

    def __init__(self):
        self.last_request = None

    def get(self, input_mint, output_mint, amount):
        if self.last_request is not None:
            time.sleep(max(0, 2.2 - (time.monotonic() - self.last_request)))
        self.last_request = time.monotonic()
        url = JUPITER + "?" + urlencode({"inputMint": input_mint, "outputMint": output_mint,
                                        "amount": amount})
        record = request(url)
        quote = record["data"]
        if quote.get("transaction") or quote.get("taker"):
            raise ValueError("Expected a wallet-free quote")
        if quote.get("errorCode") or quote.get("errorMessage"):
            raise ValueError("Jupiter quote unavailable: " + str(quote.get("errorMessage", quote.get("errorCode"))))
        if (quote.get("inputMint"), quote.get("outputMint"), quote.get("inAmount")) != (
                input_mint, output_mint, str(amount)):
            raise ValueError("Quote mint or input amount differs from the request")
        if not quote.get("routePlan") or not str(quote.get("outAmount", "")).isdigit() or int(quote["outAmount"]) <= 0:
            raise ValueError("No buy or sell route")
        return record


def quote_metrics(buy, sell, sol_usd, pool, mint, position=POSITION):
    """Use output amounts net of route fees, then estimate chain base fees separately."""
    a, b = buy["data"], sell["data"]
    if (a["inputMint"], a["outputMint"], b["inputMint"], b["outputMint"]) != (USDC, mint, mint, USDC):
        raise ValueError("Wrong quote assets")
    if decimal(a["inAmount"]) != position * USDC_UNIT or a["outAmount"] != b["inAmount"]:
        raise ValueError("Quote size or reverse amount mismatch")
    seconds = timestamp(sell["observed_at"]) - timestamp(buy["observed_at"])
    if not timedelta(0) <= seconds <= MAX_QUOTE_GAP:
        raise ValueError("Quote pair more than 60 seconds apart")
    proceeds = decimal(b["outAmount"]) / USDC_UNIT
    shortfall = position - proceeds
    base_fee = BASE_FEE_TWO_SINGLE_SIGNATURE_SWAPS / SOL_UNIT * sol_usd
    cost = (shortfall + base_fee) / position
    stats = {
        "quote_gap_seconds": seconds.total_seconds(),
        "input_usdc": str(position),
        "token_amount_atomic": a["outAmount"],
        "returned_usdc": str(proceeds),
        "route_shortfall_usdc": str(shortfall),
        "two_base_signatures_estimate_usdc": str(base_fee),
        "estimated_cost_fraction_before_wallet_specific_fees": str(cost),
        "remaining_usdc_before_two_percent_limit": str(position * MAX_ROUND_TRIP_COST - shortfall - base_fee),
        "buy_fee_bps": a.get("feeBps"), "sell_fee_bps": b.get("feeBps"),
        "buy_fee_mint": a.get("feeMint"), "sell_fee_mint": b.get("feeMint"),
        "buy_route": [step["swapInfo"]["label"] for step in a["routePlan"]],
        "sell_route": [step["swapInfo"]["label"] for step in b["routePlan"]],
        "discovery_pool_used_on_buy": any(step["swapInfo"]["ammKey"] == pool for step in a["routePlan"]),
        "discovery_pool_used_on_sell": any(step["swapInfo"]["ammKey"] == pool for step in b["routePlan"]),
        "wallet_specific_network_fees_status": "Unverified. Wallet-free quotes do not price the final priority fee or token-account setup.",
    }
    if cost > MAX_ROUND_TRIP_COST:
        stats["cost_gate"] = "Failed on indicative quote plus estimated base fees"
    else:
        stats["cost_gate"] = "Provisionally below 2%, pending wallet-specific fees"
    return stats


def audit(pool, first_observed, quotes, positions):
    result = {"symbol": pool["symbol"], "pool": pool["pool"]}
    market = pool_record(pool["pool"])
    result["pool_record"] = market
    info = market["data"]["data"]
    attrs, relationships = info["attributes"], info["relationships"]
    base = relationships["base_token"]["data"]["id"]
    if attrs["address"] != pool["pool"] or not base.startswith("solana_"):
        raise ValueError("Unexpected discovery pool or chain")
    mint = base.removeprefix("solana_")
    result.update(mint=mint, liquidity_usd=attrs["reserve_in_usd"], age_hours=round(
        (timestamp(market["observed_at"]) - timestamp(attrs["pool_created_at"])).total_seconds() / 3600, 2),
        elapsed_from_first_hours=round((timestamp(market["observed_at"]) - first_observed).total_seconds() / 3600, 2))
    if relationships["quote_token"]["data"]["id"] != "solana_" + SOL:
        raise ValueError("Expected SOL-denominated discovery pool for chain fee estimate")
    result["size_checks"] = []
    for position in positions:
        check = {"input_usdc": str(position)}
        try:
            buy = quotes.get(USDC, mint, int(position * USDC_UNIT))
            check["buy"] = buy
            sell = quotes.get(mint, USDC, buy["data"]["outAmount"])
            check["sell"] = sell
            check["quote_metrics"] = quote_metrics(
                buy, sell, decimal(attrs["quote_token_price_usd"]), pool["pool"], mint, position)
        except (OSError, ValueError, KeyError) as error:
            check["quote_error"] = str(error)
        result["size_checks"].append(check)
        if len(positions) == 1:
            result.update(check)
    return result


def token_controls(results):
    mints = list(dict.fromkeys(row["mint"] for row in results if row.get("mint")))
    if not mints:
        return {}
    record = rpc("getMultipleAccounts", [mints, {"encoding": "jsonParsed", "commitment": "confirmed"}])
    values = record["data"]["result"]["value"]
    if len(values) != len(mints):
        raise ValueError("Solana mint audit returned the wrong number of accounts")
    for mint, account in zip(mints, values):
        if account is None or account["data"]["parsed"]["type"] != "mint":
            continue
        info = account["data"]["parsed"]["info"]
        for row in (row for row in results if row.get("mint") == mint):
            row["mint_controls"] = {k: info.get(k) for k in ("decimals", "mintAuthority", "freezeAuthority",
                                                            "supply", "extensions")}
            row["mint_controls"]["program"] = account["data"]["program"]
            if row.get("quote_metrics"):
                units = Decimal(10**info["decimals"])
                row["quote_metrics"]["token_amount"] = str(decimal(row["quote_metrics"]["token_amount_atomic"]) / units)
            for check in row.get("size_checks", []):
                if metrics := check.get("quote_metrics"):
                    metrics["token_amount"] = str(decimal(metrics["token_amount_atomic"]) / 10**info["decimals"])
    return record


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=here / "2026-12-09-solana.json")
    parser.add_argument("--symbols", nargs="+", default=["CLAUDIA", "Punch", "mihao"])
    parser.add_argument("--archive", type=Path, default=here / "evidence")
    parser.add_argument("--sizes", nargs="+", type=Decimal, default=[POSITION], metavar="USDC",
                        help="One to three positive paper quote sizes in USDC.")
    args = parser.parse_args()
    if (not 1 <= len(args.sizes) <= 3
            or any(not size.is_finite() or not 1 <= size <= 1000
                   or size * USDC_UNIT != int(size * USDC_UNIT) for size in args.sizes)
            or len(set(args.sizes)) != len(args.sizes)):
        parser.error("Supply up to three distinct USDC sizes between 1 and 1000.")
    archive = args.archive
    archive.mkdir(parents=True, exist_ok=True)
    first = json.loads(args.snapshot.read_text())
    selected = [pool for pool in first["pools"] if pool["symbol"] in args.symbols]
    if {row["symbol"] for row in selected} != set(args.symbols) or len(selected) != len(set(args.symbols)):
        parser.error("Each requested symbol needs exactly one matching pool in the discovery snapshot.")
    observed = timestamp(first["observed_at"])
    quotes = Quotes()
    rows = []
    for pool in selected:
        try:
            rows.append(audit(pool, observed, quotes, args.sizes))
        except (OSError, ValueError, KeyError) as error:
            rows.append({"symbol": pool["symbol"], "pool": pool["pool"], "pool_error": str(error)})
    output = {"archived_at": utc_now().isoformat(), "input_sizes": [str(size) for size in args.sizes],
              "discovery_observed_at": observed.isoformat(),
              "earliest_second_check": (observed + MIN_FOLLOW_UP).isoformat(), "results": rows}
    try:
        output["chain_mint_evidence"] = token_controls(rows)
    except (OSError, ValueError, KeyError) as error:
        output["chain_mint_error"] = str(error)
    stamp = utc_now().strftime("%Y%m%dT%H%M%S%fZ")
    file = archive / f"live-{stamp}.json"
    temp = file.with_suffix(".tmp")
    temp.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    temp.replace(file)
    print(file)
    for row in rows:
        for check in row.get("size_checks") or [row]:
            price = check.get("quote_metrics") or {}
            print(row["symbol"], check.get("input_usdc"), price.get("returned_usdc"),
                  check.get("quote_error") or row.get("pool_error") or price.get("cost_gate"))
    if "chain_mint_error" in output:
        print("Mint controls unavailable:", output["chain_mint_error"])


if __name__ == "__main__":
    main()
