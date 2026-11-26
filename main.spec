import flows/bp.spec
import flows/ap.spec

main:
    contention_vector: zeroCV
    entry: bp.start()
    flows:
        bp.sched_loop: bp.start
        ap.start_wait: bp.start
        ap.init_once: ap.start_wait
        ap.sched_loop: ap.init_once
