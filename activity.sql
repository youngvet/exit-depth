-- DuneSQL. Recent wallet participation for the Exit Depth watchlist.
-- A wallet is an address, and multi-leg DEX routing can produce several rows
-- per transaction. Count distinct transactions and do not sum leg USD volume.
WITH watchlist (symbol, mint) AS (
    VALUES
        ('CLAUDIA', '2j5SaS7xy776qCBpyPQbZjyQSAtKiFgrwjfErthnW2ZM'),
        ('Punch', 'NV2RYH954cTJ3ckFUpvfqaQXU4ARqqDH3562nFSpump'),
        ('mihao', '4CxjZyMNoF1p6eXHXHv1TWpS2X47CuUmLwtGe18spump')
), wallets AS (
    SELECT w.symbol, w.mint, t.trader_id,
        count(DISTINCT t.tx_id) AS transactions,
        bool_or(t.token_bought_mint_address = w.mint) AS bought,
        bool_or(t.token_sold_mint_address = w.mint) AS sold
    FROM dex_solana.trades AS t
    JOIN watchlist AS w
        ON w.mint = t.token_bought_mint_address OR w.mint = t.token_sold_mint_address
    WHERE t.block_month >= date_trunc('month', current_date - INTERVAL '1' DAY)
        AND t.block_time >= CAST(current_timestamp AT TIME ZONE 'UTC' AS timestamp) - INTERVAL '24' HOUR
        AND t.trader_id IS NOT NULL
    GROUP BY 1, 2, 3
), ranked AS (
    SELECT *, row_number() OVER (PARTITION BY mint ORDER BY transactions DESC, trader_id) AS activity_rank
    FROM wallets
)
SELECT w.symbol, w.mint,
    count(r.trader_id) AS active_addresses,
    count_if(r.bought) AS buy_addresses,
    count_if(r.sold) AS sell_addresses,
    count_if(r.bought AND r.sold) AS addresses_on_both_sides,
    sum(CASE WHEN r.activity_rank <= 5 THEN r.transactions ELSE 0 END)
        / nullif(CAST(sum(r.transactions) AS double), 0.0) AS top_five_address_transaction_share
FROM watchlist AS w
LEFT JOIN ranked AS r ON w.mint = r.mint
GROUP BY 1, 2
ORDER BY 1;
