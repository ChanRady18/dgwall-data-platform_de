-- GOLD: double-entry ledger. Every completed transaction -> lines that sum to 0
with txn as (
    select * from {{ ref('stg_transactions') }}
    where status = 'completed'                  -- failed payments move no money
),
fee_wallets as (
    select wallet_id as fee_wallet_id, currency_code
    from {{ ref('stg_wallets') }}
    where wallet_type = 'system_fee'
)

-- 1) the payer pays (debit)
select transaction_id, from_wallet_id as wallet_id, 'debit' as entry_type,
       -(amount + case when fee_paid_by = 'payer' then fee_amount else 0 end) as signed_amount,
       currency_code, created_at
from txn

union all
-- 2) the receiver gets the money (credit), minus the fee if the merchant pays it
select transaction_id, to_wallet_id, 'credit',
       amount - case when fee_paid_by = 'merchant' then fee_amount else 0 end,
       currency_code, created_at
from txn

union all
-- 3) DGWall earns the fee (credit)
select t.transaction_id, f.fee_wallet_id, 'credit',
       t.fee_amount,
       t.currency_code, t.created_at
from txn t
join fee_wallets f on f.currency_code = t.currency_code
where t.fee_amount > 0