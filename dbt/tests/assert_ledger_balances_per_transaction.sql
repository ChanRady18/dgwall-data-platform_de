-- every transaction's ledger lines must add up to 0 (debits = credits)
select transaction_id, sum(signed_amount) as total
from {{ ref('fct_ledger_entries') }}
group by transaction_id
having sum(signed_amount) <> 0