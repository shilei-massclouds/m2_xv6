import flows/bp.spec
import flows/ap.spec
import extern/userapp.spec

main:
    entry: bp.start()
    recursion_limit: 2
    derivation_order: 1
    flows:
        ap.start_wait: bp.start
        bp.curr_proc.start: bp.sched_loop
        ap.curr_proc.start: ap.sched_loop
        userapp.run: bp.curr_proc.userret || ap.curr_proc.userret
        bp.curr_proc.uservec: userapp.run
        ap.curr_proc.uservec: userapp.run
