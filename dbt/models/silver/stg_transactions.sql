-- SILVER: one clean row per transaction, with real data types
with ranked as (
    select
        *,
        row_number() over (
            partition by transaction_id
            order by cast(_source_ts_ms as bigint) desc, cast(_kafka_offset as bigint) desc
        ) as rn
    from {{ source('bronze', 'transactions') }}
    where _op in ('r', 'c', 'u')
)
select
    cast(transaction_id as bigint)            as transaction_id,
    reference_no,
    txn_type,
    channel,
    status,
    cast(from_wallet_id as bigint)            as from_wallet_id,
    cast(to_wallet_id as bigint)              as to_wallet_id,
    currency_code,
    cast(amount as decimal(18, 2))            as amount,
    cast(fee_percent as decimal(5, 2))        as fee_percent,
    cast(fee_amount as decimal(18, 2))        as fee_amount,
    fee_paid_by,
    cast(original_transaction_id as bigint)   as original_transaction_id,
    failure_reason,
    cast(created_at as timestamptz)           as created_at,
    cast(completed_at as timestamptz)         as completed_at
from ranked
where rn = 1