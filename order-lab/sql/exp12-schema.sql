CREATE TABLE exp12_order_ts (
  order_id VARCHAR(128) PRIMARY KEY,
  created_at TIMESTAMP(6) NOT NULL,
  expired_at TIMESTAMP(6) NOT NULL,
  paid_at TIMESTAMP(6) NULL DEFAULT NULL,
  paid_at_original VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL DEFAULT NULL,
  settlement_date DATE NULL DEFAULT NULL,
  business_time_zone VARCHAR(64) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE exp12_order_dt (
  order_id VARCHAR(128) PRIMARY KEY,
  created_at DATETIME(6) NOT NULL,
  expired_at DATETIME(6) NOT NULL,
  paid_at DATETIME(6) NULL DEFAULT NULL,
  paid_at_original VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL DEFAULT NULL,
  settlement_date DATE NULL DEFAULT NULL,
  business_time_zone VARCHAR(64) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE exp12_order_us (
  order_id VARCHAR(128) PRIMARY KEY,
  created_at BIGINT NOT NULL,
  expired_at BIGINT NOT NULL,
  paid_at BIGINT NULL DEFAULT NULL,
  paid_at_original VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL DEFAULT NULL,
  settlement_date DATE NULL DEFAULT NULL,
  business_time_zone VARCHAR(64) NOT NULL
) ENGINE=InnoDB;
