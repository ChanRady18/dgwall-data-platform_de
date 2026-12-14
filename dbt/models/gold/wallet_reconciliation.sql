-- GOLD: does each wallet balance match the sum of its ledger lines?
with ledger as (
    -- TODO 1: from fct_ledger_entries, SUM(signed_amount) per wallet_id
    --   name the sum: ledger_balance
    select wallet_id, sum(signed_amount) as ledger_balance
    from {{ ref('fct_ledger_entries') }}
    group by wallet_id
)
select
    w.wallet_id,
    w.wallet_number,
    w.wallet_type,
    w.balance                                   as wallet_balance,
    coalesce(l.ledger_balance, 0)               as ledger_balance,
    w.balance - coalesce(l.ledger_balance, 0)   as difference,
    -- TODO 2: 'OK' when wallet balance = ledger balance, otherwise 'BREAK'
    case
        when w.balance = coalesce(l.ledger_balance, 0) then 'OK'
        else 'BREAK'
    end as recon_status
from {{ ref('stg_wallets') }} w
left join ledger l using (wallet_id)