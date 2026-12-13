# jdbc-lab

EXP-08 independent JDBC probe, implementation phase 1. **Not ready for the formal experiment.** See [plan](../docs/experiments/EXP-08-jdbc-native-time.md) and [expectations](../docs/experiments/EXP-08-jdbc-native-time-expectations.md).

Java 21 target / planned Temurin 25.0.2+10-LTS / Connector/J 26.10.0. No Spring, MyBatis, pool or application time correction. Probe receives input-only TSV and properties, emits raw base64 TSV evidence (ENV/CASE/END). Python model is separate and does not consume probe results. Dedicated m01 loopback port only. No production database. New TCP account is to be provisioned only in an owned lab container by the orchestrator.

Phase 1 includes the probe, core manifest/model tests, development-only container orchestration, independent CLI observation and offline core replay. See [tool README](../tools/jdbc-timezone-matrix/README.md). Expanded API, NULL, nanosecond precision, TIME/Duration and BIGINT specialties are included; DST, ranges, additional property cases and development fault-injection code are now included. Connection configuration specialties, zero dates, full business negative controls and formal manifest/acceptance remain pending. No actual compilation or MySQL execution has been verified. Do not run the formal experiment yet.
