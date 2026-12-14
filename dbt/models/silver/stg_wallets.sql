-- SILVER: the LATEST state of each wallet (CDC sends many versions)
with ranked as (
    select
        *,
        -- TODO 1: number the rows per wallet, newest first
        --   partition by: wallet_id
        --   order by: _source_ts_ms DESC, then _kafka_offset DESC (both CAST as bigint)
        row_number() over (
            partition by wallet_id
            order by cast(_source_ts_ms as bigint) desc, cast(_kafka_offset as bigint) desc
        ) as rn
    from {{ source('bronze', 'wallets') }}
    where _op in ('r', 'c', 'u')
)
select
    cast(wallet_id as bigint)          as wallet_id,
    wallet_number,
    wallet_type,
    cast(user_id as bigint)            as user_id,
    cast(merchant_id as bigint)        as merchant_id,
    currency_code,
    cast(balance as decimal(18, 2))    as balance,
    status
from ranked
where rn = 1