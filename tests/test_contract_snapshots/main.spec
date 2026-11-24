import probe.spec

reads_before_and_after:
    contention_vector: zeroCV
    entry: probe.check(False, True)
    expect_result: Ok

rejects_wrong_before_value:
    contention_vector: zeroCV
    entry: probe.check(True, True)
    expect_result: Err("probe.check: no matching requires")

rejects_wrong_after_value:
    contention_vector: zeroCV
    entry: probe.check(False, False)
    expect_result: Err("probe.check: branch 0 ensures failed")
