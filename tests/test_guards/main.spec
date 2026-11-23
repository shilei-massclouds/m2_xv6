import spin_lock.spec

nested_spin_locks:
    contention_vector: zeroCV
    entry: spin_lock.start()
    expect_result: Ok

spin_lock_wrong_target:
    contention_vector: zeroCV
    entry: spin_lock.start_wrong_target()
    expect_result: Err("Contention invariant violated for worker.check:\n    violated domains: remoteIrq, remoteTasks\n    CV = (localIrq=0, localTasks=0, remoteIrq=0, remoteTasks=0)\n    required protection = Global or Target \"worker\"\n    remoteIrq   stack = [Target \"spin_lock\"]\n    remoteTasks stack = [Target \"spin_lock\"]")

remote_enable_while_locked:
    contention_vector: zeroCV
    entry: spin_lock.enable_remote_while_held()
    expect_result: Err("cannot enable competitors under protection for \"spin_lock\"")
