import scheduler_cases.spec

empty_queue_reaches_wfi:
    contention_vector: zeroCV
    entry: scheduler_cases.empty_queue()
    expect_result: Ok

schedule_after_boot_reports_remote_contention:
    contention_vector: zeroCV
    entry: scheduler_cases.after_boot()
    expect_result: Err("Contention invariant violated for run_q.pick:\n    violated domains: remoteIrq, remoteTasks")
