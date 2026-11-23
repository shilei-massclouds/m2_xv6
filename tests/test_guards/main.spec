import spin_lock.spec

nested_spin_locks:
    contention_vector: zeroCV
    entry: spin_lock.start()
    expect_result: Ok

spin_lock_wrong_target:
    contention_vector: zeroCV
    entry: spin_lock.start_wrong_target()
    expect_result: Err("worker.check: contention invariant violated, CV=(0,0,0,0), target=\"worker\", remoteIrq (level=0, held=[Target \"spin_lock\"]), remoteTasks (level=0, held=[Target \"spin_lock\"])")

remote_enable_while_locked:
    contention_vector: zeroCV
    entry: spin_lock.enable_remote_while_held()
    expect_result: Err("cannot enable competitors under protection for \"spin_lock\"")
