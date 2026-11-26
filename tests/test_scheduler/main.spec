import scheduler_cases.spec
import ../../flows/ap.spec
import ../../flows/bp.spec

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

ap_startup:
    contention_vector: zeroCV
    entry: bp.start()
    flows:
        scheduler_cases.ap_scheduled_init: ap.sched_loop
        ap.start_wait: bp.start
    expect_result: Ok

ap_rechecks_start:
    contention_vector: zeroCV
    entry: scheduler_cases.ap_rechecks_start()
    expect_result: Ok

ap_wait_hits_recursion_limit:
    contention_vector: zeroCV
    entry: ap.start_wait()
    expect_result: Err("recursion limit reached before ap.start_wait (limit: 1)")

ap_handoff_with_empty_queue:
    contention_vector: zeroCV
    entry: scheduler_cases.after_boot()
    flows:
        ap.start_wait: scheduler_cases.after_boot
        ap.curr_proc.start: ap.sched_loop
    expect_result: Ok

bp_proc_start_exposes_remote_competition:
    entry: bp.start()
    flows:
        bp.curr_proc.start: bp.sched_loop
    expect_result: Err("Contention invariant violated for first_proc_flag.check_and_off:\n    violated domains: remoteIrq, remoteTasks")
