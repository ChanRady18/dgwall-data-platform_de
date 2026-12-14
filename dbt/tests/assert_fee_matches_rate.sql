-- the fee on each payment must equal amount x rate
-- exact DECIMAL math (* 0.01, not / 100); Python rounds half to even
select transaction_id, amount, fee_percent, fee_amount,
       round_even(amount * fee_percent * 0.01, 2) as expected_fee
from {{ ref('stg_transactions') }}
where txn_type = 'payment'
  and fee_amount <> round_even(amount * fee_percent * 0.01, 2)