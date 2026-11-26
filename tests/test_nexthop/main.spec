import probe.spec

follows_first_branch:
    contention_vector: zeroCV
    entry: probe.choose(1)
    expect_result: Err("probe.reached_first: no matching requires")

follows_second_branch:
    contention_vector: zeroCV
    entry: probe.choose(2)
    expect_result: Err("probe.reached_second: no matching requires")

ends_without_nexthop:
    contention_vector: zeroCV
    entry: probe.choose(0)
    expect_result: Ok

rejects_failed_ensures_before_nexthop:
    contention_vector: zeroCV
    entry: probe.choose(3)
    expect_result: Err("probe.choose: branch 3 ensures failed")

ordinary_call_returns_result:
    contention_vector: zeroCV
    entry: probe.call_once()
    expect_result: Ok
