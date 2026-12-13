# EXP-08 JDBC matrix (development core)

**Incomplete implementation: not a formal execution handoff.** The model currently has 5,433 independent keys (1,085 writes, 4,348 reads); includes G01/02 ordinary configurations, G03/04 mapping census, G05 Calendar, G07 cross-JVM core. G05 other APIs, G06 precision/DST/range/special properties, G08 full negative/fault coverage and configuration specialties remain pending.

The development-only runner uses the existing EXP-06 environment/transport helpers, an isolated new m01 container, loopback TCP for JDBC, and a lab-only SELECT/INSERT account. It stores raw Maven, JDBC and CLI evidence, validates both UTC and +08:00 observations, and replays core evidence. Core results are labeled CORE_PASS, never EXP-08 PASS. A successful core run cleans only owned resources; failure retains evidence and resources. A default invocation is deliberately disabled.

No real build/DB run has been verified in the AI sandbox; do not execute yet as formal EXP-08. Development commands (not requested from the user at this stage): `selftest`, `core`, `verify-core ARCHIVE` via run.py. Exact baseline must pass before execution. Additional implementation and review required before formal handoff.
