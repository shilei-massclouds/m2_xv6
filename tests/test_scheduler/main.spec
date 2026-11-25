import scheduler_cases.spec

empty_queue_reaches_wfi:
    contention_vector: zeroCV
    entry: scheduler_cases.empty_queue()
    expect_result: Ok

schedule_after_boot_switches_to_init:
    contention_vector: zeroCV
    entry: scheduler_cases.after_boot()
    expect_result: Ok

created_to_running:
    contention_vector: zeroCV
    entry: scheduler_cases.created_to_running()
    expect_result: Ok

rejects_second_put:
    contention_vector: zeroCV
    entry: scheduler_cases.rejects_second_put()
    expect_result: Err("run_q.put: no matching requires")
