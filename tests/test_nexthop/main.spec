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

cycle_hits_default_recursion_limit:
    contention_vector: zeroCV
    entry: probe.cycle_first()
    expect_result: Err("recursion limit reached before probe.cycle_first (limit: 1)")

cycle_finishes_with_raised_limit:
    contention_vector: zeroCV
    entry: probe.cycle_first()
    recursion_limit: 2
    expect_result: Ok


nested_breakhop_returns_resumed_value:
    entry: probe.call_with_breakhop()
    expect_result: Ok

follows_breakhop_at_flow_boundary:
    entry: probe.retry(0)
    recursion_limit: 2
    expect_result: Ok
