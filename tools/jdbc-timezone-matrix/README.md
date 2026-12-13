# EXP-08 JDBC matrix (development core)

**Incomplete implementation: not a formal execution handoff.** The original core has 5,433 keys (1,085 writes, 4,348 reads); expanded model adds G05 explicit bindings, string/long/NULL, legacy Date/Time Calendar, G06 precision (504 writes plus independently seeded reads), fractional-seconds disabled, TIME/Duration and BIGINT. G06 DST/ranges/remaining properties, G08 full negative/fault coverage and configuration specialties remain pending. Exact expanded counts are generated from the model, not asserted as executed.

The development-only runner uses the existing EXP-06 environment/transport helpers, an isolated new m01 container, loopback TCP for JDBC, and a lab-only SELECT/INSERT account. It stores raw Maven, JDBC and CLI evidence, validates both UTC and +08:00 observations, and replays core evidence. Core results are labeled CORE_PASS, never EXP-08 PASS. A successful core run cleans only owned resources; failure retains evidence and resources. A default invocation is deliberately disabled.

No real build/DB run has been verified in the AI sandbox; do not execute yet as formal EXP-08. Development commands (not requested from the user at this stage): `selftest`, `core`, `verify-core ARCHIVE` via run.py. Exact baseline must pass before execution. Additional implementation and review required before formal handoff.
