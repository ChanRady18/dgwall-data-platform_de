-- =====================================================================
--  Digital Wallet – tables, indexes 
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS wallet;
SET search_path = wallet, public;

-- ---------------------------------------------------------------------
-- 1. currencies
-- ---------------------------------------------------------------------
CREATE TABLE currencies (
  currency_code  CHAR(3)     NOT NULL,                  -- USD, KHR
  name           VARCHAR(50) NOT NULL,
  decimals       SMALLINT    NOT NULL,                  -- USD 2, KHR 0
  CONSTRAINT pk_currencies PRIMARY KEY (currency_code),
  CONSTRAINT chk_currency_code_format CHECK (currency_code ~ '^[A-Z]{3}$'),
  CONSTRAINT chk_currency_decimals    CHECK (decimals BETWEEN 0 AND 4)
);

-- ---------------------------------------------------------------------
-- 2. users
-- ---------------------------------------------------------------------
CREATE TABLE users (
  user_id              BIGINT GENERATED ALWAYS AS IDENTITY,
  user_code            VARCHAR(20)  NOT NULL,             -- useroprid
  full_name            VARCHAR(150) NOT NULL,
  phone                VARCHAR(20)  NOT NULL,
  email                VARCHAR(150),
  date_of_birth        DATE,
  address              VARCHAR(300),
  profile_image_url    VARCHAR(500),
  id_type              VARCHAR(20),
  id_number            VARCHAR(50),
  status               VARCHAR(20)  NOT NULL DEFAULT 'pending',
  password_hash        TEXT         NOT NULL,
  last_password_change TIMESTAMPTZ,
  last_login_at        TIMESTAMPTZ,
  last_device          VARCHAR(200),
  last_ip              INET,
  created_at           TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at           TIMESTAMPTZ  NOT NULL DEFAULT now(),
  CONSTRAINT pk_users           PRIMARY KEY (user_id),
  CONSTRAINT uq_users_user_code UNIQUE (user_code),
  CONSTRAINT uq_users_phone     UNIQUE (phone),
  CONSTRAINT uq_users_email     UNIQUE (email),
  CONSTRAINT chk_user_id_type   CHECK (id_type IN ('national_id', 'passport')),
  CONSTRAINT chk_user_status    CHECK (status IN ('pending', 'active', 'suspended', 'closed'))
);

-- ---------------------------------------------------------------------
-- 3. merchants
-- ---------------------------------------------------------------------
CREATE TABLE merchants (
  merchant_id          BIGINT GENERATED ALWAYS AS IDENTITY,
  merchant_code        VARCHAR(20)  NOT NULL,             -- marchat opr
  merchant_name        VARCHAR(150) NOT NULL,
  merchant_size        VARCHAR(10)  NOT NULL DEFAULT 'small',
  phone                VARCHAR(20)  NOT NULL,
  email                VARCHAR(150),
  address              VARCHAR(300),
  profile_image_url    VARCHAR(500),
  qr_code              VARCHAR(100),
  status               VARCHAR(20)  NOT NULL DEFAULT 'pending',
  password_hash        TEXT         NOT NULL,
  last_password_change TIMESTAMPTZ,
  last_login_at        TIMESTAMPTZ,
  last_device          VARCHAR(200),
  last_ip              INET,
  registered_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
  created_at           TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at           TIMESTAMPTZ  NOT NULL DEFAULT now(),
  CONSTRAINT pk_merchants               PRIMARY KEY (merchant_id),
  CONSTRAINT uq_merchants_merchant_code UNIQUE (merchant_code),
  CONSTRAINT uq_merchants_qr_code       UNIQUE (qr_code),
  CONSTRAINT chk_merchant_size          CHECK (merchant_size IN ('small', 'medium', 'large')),
  CONSTRAINT chk_merchant_status        CHECK (status IN ('pending', 'active', 'suspended', 'closed'))
);

-- ---------------------------------------------------------------------
-- 4. merchant_fee_rates  (one rate per merchant per currency)
-- ---------------------------------------------------------------------
CREATE TABLE merchant_fee_rates (
  merchant_id    BIGINT        NOT NULL,
  currency_code  CHAR(3)       NOT NULL,
  percent_rate   NUMERIC(5,2)  NOT NULL DEFAULT 0,      -- 1.50 = 1.5 %
  fixed_fee      NUMERIC(18,2) NOT NULL DEFAULT 0,
  min_fee        NUMERIC(18,2) NOT NULL DEFAULT 0,
  max_fee        NUMERIC(18,2),                         -- NULL = no cap
  paid_by        VARCHAR(10)   NOT NULL DEFAULT 'merchant',
  created_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),
  updated_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),
  CONSTRAINT pk_merchant_fee_rates      PRIMARY KEY (merchant_id, currency_code),
  CONSTRAINT fk_fee_rates_merchant      FOREIGN KEY (merchant_id)   REFERENCES merchants(merchant_id),
  CONSTRAINT fk_fee_rates_currency      FOREIGN KEY (currency_code) REFERENCES currencies(currency_code),
  CONSTRAINT chk_fee_percent_range      CHECK (percent_rate BETWEEN 0 AND 100),
  CONSTRAINT chk_fee_fixed_not_negative CHECK (fixed_fee >= 0),
  CONSTRAINT chk_fee_min_not_negative   CHECK (min_fee >= 0),
  CONSTRAINT chk_fee_max_at_least_min   CHECK (max_fee IS NULL OR max_fee >= min_fee),
  CONSTRAINT chk_fee_paid_by            CHECK (paid_by IN ('merchant', 'payer'))
);

-- ---------------------------------------------------------------------
-- 5. wallets
--    personal → user,  merchant → merchant,  system_* → no owner (DGWall)
-- ---------------------------------------------------------------------
CREATE TABLE wallets (
  wallet_id      BIGINT GENERATED ALWAYS AS IDENTITY,
  wallet_number  VARCHAR(20)   NOT NULL,                -- account number for transfers
  wallet_type    VARCHAR(20)   NOT NULL DEFAULT 'personal',
  user_id        BIGINT,
  merchant_id    BIGINT,
  wallet_name    VARCHAR(100)  NOT NULL,
  currency_code  CHAR(3)       NOT NULL,
  balance        NUMERIC(18,2) NOT NULL DEFAULT 0,
  status         VARCHAR(20)   NOT NULL DEFAULT 'active',
  created_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),
  updated_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),
  CONSTRAINT pk_wallets                  PRIMARY KEY (wallet_id),
  CONSTRAINT uq_wallets_wallet_number    UNIQUE (wallet_number),
  CONSTRAINT uq_wallet_user_currency     UNIQUE (user_id, currency_code),      -- one USD wallet per user
  CONSTRAINT uq_wallet_merchant_currency UNIQUE (merchant_id, currency_code),  -- one USD wallet per merchant
  CONSTRAINT uq_wallet_id_currency       UNIQUE (wallet_id, currency_code),    -- target of the currency FKs below
  CONSTRAINT fk_wallets_user             FOREIGN KEY (user_id)       REFERENCES users(user_id),
  CONSTRAINT fk_wallets_merchant         FOREIGN KEY (merchant_id)   REFERENCES merchants(merchant_id),
  CONSTRAINT fk_wallets_currency         FOREIGN KEY (currency_code) REFERENCES currencies(currency_code),
  CONSTRAINT chk_wallet_type             CHECK (wallet_type IN ('personal', 'merchant', 'system_fee', 'system_bank')),
  CONSTRAINT chk_wallet_status           CHECK (status IN ('active', 'frozen', 'closed')),
  CONSTRAINT chk_wallet_owner CHECK (
    (wallet_type = 'personal'   AND user_id IS NOT NULL AND merchant_id IS NULL) OR
    (wallet_type = 'merchant'   AND merchant_id IS NOT NULL AND user_id IS NULL) OR
    (wallet_type LIKE 'system%' AND user_id IS NULL AND merchant_id IS NULL)
  ),
  CONSTRAINT chk_balance_not_negative    CHECK (wallet_type = 'system_bank' OR balance >= 0)
);

-- one system_fee and one system_bank wallet per currency
CREATE UNIQUE INDEX ux_wallets_system_per_currency ON wallets(wallet_type, currency_code)
  WHERE wallet_type LIKE 'system%';

-- ---------------------------------------------------------------------
-- 6. transactions  (from wallet → to wallet, always both)
-- ---------------------------------------------------------------------
CREATE TABLE transactions (
  transaction_id          BIGINT GENERATED ALWAYS AS IDENTITY,
  reference_no            VARCHAR(30)   NOT NULL,
  idempotency_key         VARCHAR(64)   NOT NULL,       -- sent by the app; a retry with the same key is rejected
  txn_type                VARCHAR(20)   NOT NULL,
  channel                 VARCHAR(20)   NOT NULL,
  status                  VARCHAR(20)   NOT NULL DEFAULT 'pending',
  from_wallet_id          BIGINT        NOT NULL,       -- top-up:   from the system_bank wallet
  to_wallet_id            BIGINT        NOT NULL,       -- withdraw: to the system_bank wallet
  currency_code           CHAR(3)       NOT NULL,
  amount                  NUMERIC(18,2) NOT NULL,
  fee_percent             NUMERIC(5,2)  NOT NULL DEFAULT 0,
  fee_amount              NUMERIC(18,2) NOT NULL DEFAULT 0,
  fee_paid_by             VARCHAR(10),
  original_transaction_id BIGINT,                       -- the payment a refund belongs to
  note                    VARCHAR(255),
  completed_at            TIMESTAMPTZ,                  -- when status became completed
  failure_reason          VARCHAR(255),                 -- why it was declined / failed
  created_at              TIMESTAMPTZ   NOT NULL DEFAULT now(),
  updated_at              TIMESTAMPTZ   NOT NULL DEFAULT now(),
  CONSTRAINT pk_transactions                PRIMARY KEY (transaction_id),
  CONSTRAINT uq_txn_reference_no            UNIQUE (reference_no),
  CONSTRAINT uq_txn_idempotency_key         UNIQUE (idempotency_key),
  CONSTRAINT fk_txn_currency                FOREIGN KEY (currency_code) REFERENCES currencies(currency_code),
  CONSTRAINT fk_txn_from_wallet_currency    FOREIGN KEY (from_wallet_id, currency_code)
                                            REFERENCES wallets(wallet_id, currency_code),   -- currency must match
  CONSTRAINT fk_txn_to_wallet_currency      FOREIGN KEY (to_wallet_id, currency_code)
                                            REFERENCES wallets(wallet_id, currency_code),   -- currency must match
  CONSTRAINT fk_txn_original_transaction    FOREIGN KEY (original_transaction_id)
                                            REFERENCES transactions(transaction_id),
  CONSTRAINT chk_txn_type                   CHECK (txn_type IN ('transfer', 'payment', 'top_up', 'withdraw', 'refund')),
  CONSTRAINT chk_txn_channel                CHECK (channel IN ('qr_scan', 'account_number', 'phone_number', 'bank')),
  CONSTRAINT chk_txn_status                 CHECK (status IN ('pending', 'completed', 'declined', 'failed', 'reversed')),
  CONSTRAINT chk_txn_amount_positive        CHECK (amount > 0),
  CONSTRAINT chk_txn_fee_not_negative       CHECK (fee_amount >= 0),
  CONSTRAINT chk_txn_fee_not_above_amount   CHECK (fee_amount <= amount),
  CONSTRAINT chk_txn_fee_paid_by            CHECK (fee_paid_by IN ('merchant', 'payer')),
  CONSTRAINT chk_txn_fee_needs_payer        CHECK (fee_amount = 0 OR fee_paid_by IS NOT NULL),
  CONSTRAINT chk_txn_different_wallets      CHECK (from_wallet_id <> to_wallet_id),
  CONSTRAINT chk_txn_refund_has_original    CHECK (txn_type <> 'refund' OR original_transaction_id IS NOT NULL)
);

-- ---------------------------------------------------------------------
-- Indexes
-- ---------------------------------------------------------------------
CREATE INDEX ix_users_status            ON users(status);
CREATE INDEX ix_merchants_status        ON merchants(status);
CREATE INDEX ix_wallets_merchant        ON wallets(merchant_id);
CREATE INDEX ix_txn_from_wallet_created ON transactions(from_wallet_id, created_at DESC);
CREATE INDEX ix_txn_to_wallet_created   ON transactions(to_wallet_id, created_at DESC);
CREATE INDEX ix_txn_status_created      ON transactions(status, created_at);
CREATE INDEX ix_txn_created             ON transactions(created_at);
CREATE INDEX ix_txn_original            ON transactions(original_transaction_id);

-- updated_at indexes for CDC / incremental loads (WHERE updated_at > last_watermark)
CREATE INDEX ix_users_updated           ON users(updated_at);
CREATE INDEX ix_merchants_updated       ON merchants(updated_at);
CREATE INDEX ix_fee_rates_updated       ON merchant_fee_rates(updated_at);
CREATE INDEX ix_wallets_updated         ON wallets(updated_at);
CREATE INDEX ix_txn_updated             ON transactions(updated_at);

-- ---------------------------------------------------------------------
-- updated_at trigger: set on every UPDATE, whatever the app sends
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER trg_users_updated        BEFORE UPDATE ON users
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_merchants_updated    BEFORE UPDATE ON merchants
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_fee_rates_updated    BEFORE UPDATE ON merchant_fee_rates
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_wallets_updated      BEFORE UPDATE ON wallets
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_transactions_updated BEFORE UPDATE ON transactions
FOR EACH ROW EXECUTE FUNCTION set_updated_at();