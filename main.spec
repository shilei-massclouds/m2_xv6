import flows/bp.spec

main:
    contention_vector: zeroCV
    entry: bp.start()
    flows:
        bp.sched_loop: bp.start
