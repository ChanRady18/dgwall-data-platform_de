-- every wallet balance must equal the sum of its ledger lines
-- TODO: return the wallets from wallet_reconciliation whose recon_status is 'BREAK'
select *
from {{ ref('wallet_reconciliation') }}
where recon_status = 'BREAK'