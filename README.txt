SOLANA POOL PAPER SCREEN
Run with Python 3.9 or later from the workspace.

  python3 work/defi-outliers/screen.py

This replays the archived December 9 discovery screen for the first eight
pools shown on GeckoTerminal's trending Solana page. The screen reads local
evidence and prints JSON.

Refresh pool and quote evidence

  python3 -B work/defi-outliers/live.py

The live command reads GeckoTerminal pool records, then gets a wallet-free
Jupiter V2 quote to buy with 200 USDC and a fresh reverse quote for exactly
the number of token units returned by the first quote. It waits between
requests to respect Jupiter's published keyless rate limit. It checks the
on-chain mint with Solana's public RPC and archives the raw records in
evidence. The default targets are CLAUDIA, Punch and mihao from the discovery
snapshot. Use --symbols to select other pools with unambiguous symbols in a
supplied snapshot. No wallet or order controls are required.

Round-trip quote cost uses the actual output amounts, which already reflect
the route and platform fees. The estimate adds two one-signature Solana base
fees. Wallet-specific setup, priority fees and actual slippage need separate
verification. Review the route detail to see whether the discovery pool was
used or liquidity came partly or wholly from another pool. The live output
is a time-stamped quote check. Screen archived follow-ups separately to check
the remaining research gates.

Why the screen starts here
The thresholds are research assumptions. At discovery, require 48 hours
of observed pool age and $100,000 displayed liquidity. Turnover divided
by liquidity is descriptive. It can be high because of traders, arbitrage,
market makers or artificial activity.

Update the evidence
Pass a new snapshot JSON in the same format as 2026-12-09-solana.json,
with the observation time and source for that snapshot. Use pool addresses
for joins. Different tokens can share the same symbol. A new snapshot
supplies new data for the scanner.

To supply further evidence, pass --followups PATH. Create a JSON object
keyed by the exact original pool address. For each record, use:

- second_observation with observed_at, liquidity_usd and source. Capture it
  at least four hours after discovery, from the same pool.
- quote with source, pool, token_mint, buy_at, sell_at, entry_currency,
  exit_currency, buy_input_usdc, buy_output_tokens, sell_input_tokens,
  sell_output_usdc and external_fees_usdc. Get the entry and reverse quotes
  within 60 seconds, after the second pool snapshot. Both directions need
  to return prices based on the same exact mint. Start with 200 USDC and
  quote the sale of exactly what the buy would receive. Record explicit
  network, priority and account costs separately when the quoted output
  excludes them. Preserve the underlying quote responses. The console
  assumes you have already checked that the quote is for the same pool
  and mint. A quote indicates a route at that moment.
- risk_review with source and unresolved_material_risk. Inspect permissions
  for new issuance, freezes and transfer controls, unlocks, liquidity
  withdrawal risk, and related holders. Enter false for the risk field only
  when the documented review resolves those checks.

Pool age and displayed liquidity are filters. Flagged candidates still
need forward paper results. Current discovery values, precise executable
quotes and post-entry sell observations have different timestamps.

First forward experiment
Each day, record the same first eight trending listings and preserve every
pass and rejection. Pre-register a 24-hour and seven-day outcome. For each
qualified paper candidate save the exact quote size, timestamp, fees and
paper token quantity. Use a live sell quote for that quantity at each
specified exit and compare its net return with concurrent SOL spot and
cash. For the control group archive comparable older pools that never
appeared on the trending list. Track results per calendar day so several
pools from one surge do not inflate the sample size. Report missing exit
quotes separately. If an inability to exit is confirmed, use a zero-recovery
stress case and document the reason. Keep the discovery and later audit
timestamps distinct. Verify that the gate improves results on future
observations after fees before treating it as a tradable edge.
