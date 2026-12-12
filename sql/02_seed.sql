SET search_path = wallet, public;

-- start from empty tables, so this file can be run again
TRUNCATE wallet.transactions, wallet.merchant_fee_rates, wallet.wallets,
         wallet.merchants, wallet.users, wallet.currencies RESTART IDENTITY CASCADE;

-- =========================
-- A. Done for you
-- =========================

-- currencies
INSERT INTO currencies (currency_code, name, decimals) VALUES
  ('USD', 'US Dollar', 2),
  ('KHR', 'Cambodian Riel', 0);

-- DGWall system wallets (no owner)
INSERT INTO wallets (wallet_number, wallet_type, wallet_name, currency_code) VALUES
  ('SYS-FEE-USD',  'system_fee',  'DGWall fee revenue USD', 'USD'),
  ('SYS-FEE-KHR',  'system_fee',  'DGWall fee revenue KHR', 'KHR'),
  ('SYS-BANK-USD', 'system_bank', 'Bank clearing USD',      'USD'),
  ('SYS-BANK-KHR', 'system_bank', 'Bank clearing KHR',      'KHR');

-- 1 user, as an example
INSERT INTO users (user_code, full_name, phone, status, password_hash) VALUES
  ('U001', 'Sok Dara', '+85512000001', 'active', 'demo');

-- that user's USD wallet (look up user_id by code, don't type the number)
INSERT INTO wallets (wallet_number, wallet_type, user_id, wallet_name, currency_code, balance)
SELECT 'U001-USD', 'personal', user_id, 'Main wallet', 'USD', 0   -- TODO 6a: starts at 0
FROM users WHERE user_code = 'U001';

-- =========================
-- B. Your turn
-- =========================

-- TODO 1: add 2 more users: U002, U003
INSERT INTO users (user_code, full_name, phone, status, password_hash) VALUES
  ('U002', 'Chan Lina', '+85512000002', 'active', 'demo'),
  ('U003', 'Keo Vibol', '+85512000003', 'active', 'demo');

-- TODO 2: add their USD wallets: U002-USD, U003-USD (TODO 6a: balance 0, money comes from top-ups)
INSERT INTO wallets (wallet_number, wallet_type, user_id, wallet_name, currency_code, balance)
SELECT user_code || '-USD', 'personal', user_id, 'Main wallet', 'USD', 0
FROM users WHERE user_code IN ('U002', 'U003');

-- TODO 3: add 2 merchants: M001, M002
INSERT INTO merchants (merchant_code, merchant_name, phone, status, password_hash) VALUES
  ('M001', 'Golden Coffee', '+85523000001', 'active', 'demo'),
  ('M002', 'Lucky Mart',    '+85523000002', 'active', 'demo');

-- TODO 4: add their USD wallets: M001-USD, M002-USD, wallet_type 'merchant', balance 0
INSERT INTO wallets (wallet_number, wallet_type, merchant_id, wallet_name, currency_code, balance)
SELECT merchant_code || '-USD', 'merchant', merchant_id, 'Main wallet', 'USD', 0
FROM merchants WHERE merchant_code IN ('M001', 'M002');

-- TODO 5: add fee rates for M001 and M002: currency USD, percent_rate 1.50, paid_by 'merchant'
INSERT INTO merchant_fee_rates (merchant_id, currency_code, percent_rate, paid_by)
SELECT merchant_id, 'USD', 1.50, 'merchant'
FROM merchants WHERE merchant_code IN ('M001', 'M002');

-- =========================
-- TODO 6: starting balances the real way
-- =========================
-- The transactions and the balance updates run together:
-- if one fails, none of them is saved.
BEGIN;

-- b) one $100 top-up per user, from SYS-BANK-USD
INSERT INTO transactions (reference_no, idempotency_key, txn_type, channel, status,
                          from_wallet_id, to_wallet_id, currency_code, amount, completed_at)
SELECT 'TOP-0001', 'seed-topup-U001', 'top_up', 'bank', 'completed',
       b.wallet_id, u.wallet_id, 'USD', 100, now()
FROM wallets b, wallets u
WHERE b.wallet_number = 'SYS-BANK-USD'
  AND u.wallet_number = 'U001-USD';

INSERT INTO transactions (reference_no, idempotency_key, txn_type, channel, status,
                          from_wallet_id, to_wallet_id, currency_code, amount, completed_at)
SELECT 'TOP-0002', 'seed-topup-U002', 'top_up', 'bank', 'completed',
       b.wallet_id, u.wallet_id, 'USD', 100, now()
FROM wallets b, wallets u
WHERE b.wallet_number = 'SYS-BANK-USD'
  AND u.wallet_number = 'U002-USD';

INSERT INTO transactions (reference_no, idempotency_key, txn_type, channel, status,
                          from_wallet_id, to_wallet_id, currency_code, amount, completed_at)
SELECT 'TOP-0003', 'seed-topup-U003', 'top_up', 'bank', 'completed',
       b.wallet_id, u.wallet_id, 'USD', 100, now()
FROM wallets b, wallets u
WHERE b.wallet_number = 'SYS-BANK-USD'
  AND u.wallet_number = 'U003-USD';

-- c) update the balances to match the 3 top-ups
UPDATE wallets SET balance = balance - 300 WHERE wallet_number = 'SYS-BANK-USD';
UPDATE wallets SET balance = balance + 100 WHERE wallet_number IN ('U001-USD','U002-USD','U003-USD');

COMMIT;

-- d) check: every currency should total 0.00
SELECT currency_code, SUM(balance) FROM wallet.wallets GROUP BY currency_code;