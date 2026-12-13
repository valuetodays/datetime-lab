# jdbc-lab

EXP-08 independent JDBC experiment. Java release 21; runtime baseline Temurin 25.0.2+10-LTS and Connector/J 26.10.0, no Spring, MyBatis or connection pool. Probe and ConfigProbe use designated loopback lab ports only. Input-only case files; raw typed evidence, not embedded expected results.

See [plan](../docs/experiments/EXP-08-jdbc-native-time.md), [expectations](../docs/experiments/EXP-08-jdbc-native-time-expectations.md) and [runner](../tools/jdbc-timezone-matrix/README.md). Accepted in the specified EXP-08 scope: [RPT-08](../docs/reports/RPT-08-jdbc-native-time.md). Historical replay requires the tested commit a51ac6d49e165f91fcf99bc32ee36ff69341e966. Do not run against production.
