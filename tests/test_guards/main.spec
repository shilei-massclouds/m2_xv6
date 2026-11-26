import spin_lock.spec

nested_spin_locks:
    contention_vector: zeroCV
    entry: spin_lock.start()
    expect_result: Ok

spin_lock_wrong_target:
    contention_vector: zeroCV
    entry: spin_lock.start_wrong_target()
    expect_result: Err("Contention invariant violated for worker.check:\n    violated domains: remoteIrq, remoteTasks\n    environment = (localIrq=0, localTasks=0, remoteIrq=0, remoteTasks=0)\n    visibility  = (localIrq=1, localTasks=1, remoteIrq=1, remoteTasks=1)\n    effective   = (localIrq=0, localTasks=0, remoteIrq=0, remoteTasks=0)\n    required protection = Global or Target \"worker\"\n    remoteIrq   stack = [Target \"spin_lock\"]\n    remoteTasks stack = [Target \"spin_lock\"]")

remote_enable_while_locked:
    contention_vector: zeroCV
    entry: spin_lock.enable_remote_while_held()
    expect_result: Err("cannot enable competitors under protection for \"spin_lock\"")

spin_lock_double_release:
    entry: spin_lock.release_twice()
    expect_result: Err("cannot release Target \"spin_lock\" from [Global]")

spin_lock_release_wrong_target:
    entry: spin_lock.try_release_from_worker()
    expect_result: Err("cannot release Target \"worker\" from [Target \"spin_lock\",Global]")

smp_atomic_object_guards:
    contention_vector: zeroCV
    entry: spin_lock.check_smp_atomic()
    expect_result: Ok

smp_atomic_wrong_target:
    contention_vector: zeroCV
    entry: spin_lock.call_other_under_smp_atomic()
    expect_result: Err("Contention invariant violated for worker.check:\n    violated domains: localIrq, localTasks, remoteIrq, remoteTasks\n    environment = (localIrq=0, localTasks=0, remoteIrq=0, remoteTasks=0)")
