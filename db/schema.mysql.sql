CREATE TABLE IF NOT EXISTS bill_file (
  file_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  original_filename VARCHAR(512) NOT NULL,
  storage_path VARCHAR(1024) NOT NULL,
  file_hash CHAR(64) NOT NULL,
  file_size BIGINT UNSIGNED NOT NULL,
  content_type VARCHAR(255) NULL,
  row_count INT UNSIGNED NOT NULL DEFAULT 0,
  column_count INT UNSIGNED NOT NULL DEFAULT 0,
  status VARCHAR(64) NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (file_id),
  UNIQUE KEY uq_bill_file_hash (file_hash),
  KEY idx_bill_file_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS bill_dataset (
  dataset_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  file_id BIGINT UNSIGNED NOT NULL,
  row_count INT UNSIGNED NOT NULL,
  column_count INT UNSIGNED NOT NULL,
  columns_json JSON NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (dataset_id),
  KEY idx_bill_dataset_file_id (file_id),
  CONSTRAINT fk_bill_dataset_file FOREIGN KEY (file_id) REFERENCES bill_file(file_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS analysis_run (
  run_id VARCHAR(64) NOT NULL,
  file_id BIGINT UNSIGNED NOT NULL,
  dataset_id BIGINT UNSIGNED NOT NULL,
  status VARCHAR(64) NOT NULL,
  amount_field VARCHAR(255) NULL,
  total_amount DECIMAL(24, 8) NULL,
  report_context_json JSON NULL,
  error_message TEXT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (run_id),
  KEY idx_analysis_run_file_id (file_id),
  KEY idx_analysis_run_dataset_id (dataset_id),
  KEY idx_analysis_run_status (status),
  CONSTRAINT fk_analysis_run_file FOREIGN KEY (file_id) REFERENCES bill_file(file_id),
  CONSTRAINT fk_analysis_run_dataset FOREIGN KEY (dataset_id) REFERENCES bill_dataset(dataset_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS bill_record (
  bill_record_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  dataset_id BIGINT UNSIGNED NOT NULL,
  file_id BIGINT UNSIGNED NOT NULL,
  billing_period VARCHAR(32) NULL,
  bill_date VARCHAR(32) NULL,
  business_group VARCHAR(255) NULL,
  resource_type VARCHAR(255) NULL,
  resource_name VARCHAR(512) NULL,
  resource_id VARCHAR(512) NULL,
  vendor VARCHAR(128) NULL,
  region VARCHAR(255) NULL,
  tags TEXT NULL,
  owner VARCHAR(255) NULL,
  original_amount DECIMAL(24, 8) NOT NULL DEFAULT 0,
  discount_amount DECIMAL(24, 8) NOT NULL DEFAULT 0,
  payable_amount DECIMAL(24, 8) NOT NULL DEFAULT 0,
  actual_amount DECIMAL(24, 8) NOT NULL DEFAULT 0,
  raw_record_id INT UNSIGNED NOT NULL,
  source_file_id VARCHAR(512) NOT NULL,
  raw_json JSON NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (bill_record_id),
  KEY idx_bill_record_dataset_period (dataset_id, billing_period),
  KEY idx_bill_record_group_period (business_group, billing_period),
  KEY idx_bill_record_resource (resource_id),
  KEY idx_bill_record_file_id (file_id),
  CONSTRAINT fk_bill_record_dataset FOREIGN KEY (dataset_id) REFERENCES bill_dataset(dataset_id),
  CONSTRAINT fk_bill_record_file FOREIGN KEY (file_id) REFERENCES bill_file(file_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS anomaly_item (
  anomaly_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  run_id VARCHAR(64) NOT NULL,
  anomaly_type VARCHAR(128) NOT NULL,
  severity VARCHAR(64) NOT NULL,
  business_group VARCHAR(255) NULL,
  resource_type VARCHAR(255) NULL,
  resource_id VARCHAR(512) NULL,
  amount DECIMAL(24, 8) NOT NULL DEFAULT 0,
  rule_id VARCHAR(128) NOT NULL,
  evidence_json JSON NOT NULL,
  suggested_action TEXT NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (anomaly_id),
  KEY idx_anomaly_item_run_id (run_id),
  KEY idx_anomaly_item_severity (severity),
  KEY idx_anomaly_item_type (anomaly_type),
  CONSTRAINT fk_anomaly_item_run FOREIGN KEY (run_id) REFERENCES analysis_run(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS agent_trace (
  trace_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  run_id VARCHAR(64) NOT NULL,
  node_name VARCHAR(128) NOT NULL,
  status VARCHAR(64) NOT NULL,
  input_summary_json JSON NULL,
  output_summary_json JSON NULL,
  error_code VARCHAR(128) NULL,
  error_message TEXT NULL,
  elapsed_ms INT UNSIGNED NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (trace_id),
  KEY idx_agent_trace_run_id (run_id),
  KEY idx_agent_trace_created_at (created_at),
  CONSTRAINT fk_agent_trace_run FOREIGN KEY (run_id) REFERENCES analysis_run(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
