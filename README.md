# Exit Depth

Exit Depth measures what it would cost to buy a Solana token and immediately sell exactly the amount the first quote would deliver. Compare archived live quote pairs for 50 and 200 USDC, inspect both routes, and stress-test how wallet and execution costs would change the result.

[56-second demonstration](https://youtu.be/nQtZ25ZFTrc)

## Quick start

1. Open `index.html` in a browser to explore the included December 9, 2026 captures. No connection is needed for the interface. Evidence links open the original pool and live quote endpoints.
2. Install Python 3.9 or newer and run the following from this folder to collect fresh data and rebuild the demo. The collector uses only the Python standard library. It typically takes around 30 seconds for three tokens at two sizes.

   ```sh
   python3 -B live.py --sizes 50 200
   python3 -B dashboard.py
   ```

3. Reload `index.html`. The page updates when the collector and build commands run. Each collection writes a separate timestamped evidence file. `--snapshot` selects a different structured discovery file and `--symbols` selects unambiguous matches from that file. Discovery and follow-up methods are in [the paper-screen notes](README.txt).

## How CoinGecko API is used

The pool-by-address response is the starting point for each audit. It supplies the pool address, the token mint used to request both swap directions, pool age and liquidity, and the SOL/USD input for the base-fee estimate. Those fields drive the methodology and appear in the demo. See [CoinGecko’s on-chain pool endpoint](https://docs.coingecko.com/reference/pool-address).

The bundled captures used CoinGecko’s public GeckoTerminal pool endpoint. For direct CoinGecko API capture, export `COINGECKO_PRO_API_KEY` for an Analyst or Pro key, or `COINGECKO_DEMO_API_KEY` for a Demo key, in your local environment. Then rerun both commands above. Use [.env.example](.env.example) as a names-only reference. The collector authenticates in the request header and the dashboard receives pool data without the header. Direct authenticated capture awaits a key.

For the submission, run `python3 -B refresh-analyst.py` in a terminal or open `Connect CoinGecko.command` on a Mac. Enter the Analyst key when the private prompt appears. The command validates three direct CoinGecko API records and both quote sizes for each pool before updating `index.html` and `docs/index.html`. It keeps the key out of the capture, output files, and shell history.

The `docs` folder is the GitHub Pages source. In the repository’s Pages settings choose **Deploy from a branch**, then **main** and **/docs**.

## How Solana is used

All pool and token identities are Solana addresses. A wallet-free quote through Jupiter supplies the proposed buy and a second quote prices the reverse swap for the exact received quantity. Solana RPC attaches the mint’s public state, including decimals, authority fields, and available extensions. The interface discloses when a route can include another pool. [Jupiter quote API](https://developers.jup.ag/docs/swap) · [Solana RPC](https://solana.com/docs/rpc/http/getmultipleaccounts) · [Solana fees](https://solana.com/docs/core/fees).

## How to read the numbers

- Estimated round-trip cost equals starting USDC minus reverse-quote output plus the estimated cost of two base signatures. Quoted route and platform charges are reflected in the output. Wallet-specific priority fees and account costs, and execution slippage, are unverified. The stress slider lets readers add a hypothetical cost to the estimate.
- The 2% line is a paper-screen assumption. Current quotes say what the route offered at capture time. A sell quote taken after 24 hours or seven days is a separate test. The full workflow keeps missed and failed exits in the log and compares to contemporaneous SOL and cash.
- The dashboard replays archived observations and flags incomplete pairs with the provider error. The current cohort has six valid size/token combinations in its latest capture. Full holder and related-wallet review remains open.

## Check who is trading

[activity.sql](activity.sql) is a query for [Dune’s Solana DEX data](https://docs.dune.com/data-catalog/curated/dex-trades/solana/solana-dex-trades). It measures distinct buy and sell addresses, activity concentration, and addresses on both sides for the three exact token mints. Its columns have been checked against Dune’s schema. Running it requires access to Dune’s query editor. Addresses and activity clusters are evidence to investigate. Several addresses can represent one entity, and shared activity can come from routing or ordinary market making.

## Built during the event

The quote collector, two-size comparison, historical archive, cost stress test, and dashboard were built on December 9, 2026. The two-size view shows how displayed pool liquidity can diverge from what an exact-size quote actually returns.

## Screenshots

![Exit Depth comparing the three 200 USDC quote pairs](demo/200-usdc.png)

![Exit Depth comparing the three 50 USDC quote pairs](demo/50-usdc.png)

On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com) or [CoinGecko API](https://www.coingecko.com/en/api/), as indicated per capture.
