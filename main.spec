import flows/bp.spec
import flows/ap.spec

main:
    entry: bp.start()
    flows:
        ap.start_wait: bp.start
        bp.curr_proc.start: bp.sched_loop
        ap.curr_proc.start: ap.sched_loop
