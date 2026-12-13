-- Only executed inside a newly created EXP-06 laboratory instance.
CREATE USER 'lab_app_a'@'localhost' IDENTIFIED BY 'lab-app-test-only';
CREATE USER 'lab_app_b'@'localhost' IDENTIFIED BY 'lab-app-test-only';
GRANT SELECT, INSERT, UPDATE, DELETE ON datetime_lab.* TO 'lab_app_a'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE ON datetime_lab.* TO 'lab_app_b'@'localhost';
CREATE TABLE datetime_lab.default_times (
  id INT NOT NULL PRIMARY KEY,
  created_datetime DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
