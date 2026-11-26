import visibility_runner.spec

object_scope_allows_remote_contention:
    contention_vector: zeroCV
    entry: visibility_runner.object_scope()
    expect_result: Ok

method_scope_allows_remote_contention:
    contention_vector: zeroCV
    entry: visibility_runner.method_scope()
    expect_result: Ok

task_private_scope_allows_contention_in_all_domains:
    entry: visibility_runner.task_private_scope()
    expect_result: Ok

unmarked_sibling_checks_remote_contention:
    contention_vector: zeroCV
    entry: visibility_runner.unmarked_sibling()
    expect_result: Err("Contention invariant violated for method_scoped.default_scope:\n    violated domains: remoteIrq, remoteTasks")

full_scope_overrides_object_scope:
    contention_vector: zeroCV
    entry: visibility_runner.full_scope_override()
    expect_result: Err("Contention invariant violated for cpu_scoped.force_full_scope:\n    violated domains: remoteIrq, remoteTasks")

callee_checks_its_own_scope:
    contention_vector: zeroCV
    entry: visibility_runner.call_default()
    expect_result: Err("Contention invariant violated for method_scoped.default_scope:\n    violated domains: remoteIrq, remoteTasks")

cpu_scope_checks_local_irq:
    contention_vector: zeroCV
    entry: visibility_runner.local_irq_contention()
    expect_result: Err("Contention invariant violated for cpu_scoped.check:\n    violated domains: localIrq\n    environment = (localIrq=1, localTasks=0, remoteIrq=1, remoteTasks=1)\n    visibility  = (localIrq=1, localTasks=1, remoteIrq=0, remoteTasks=0)\n    effective   = (localIrq=1, localTasks=0, remoteIrq=0, remoteTasks=0)\n    localIrq    stack = []")

cpu_scope_ignores_remote_protection:
    contention_vector: zeroCV
    entry: visibility_runner.remote_protection(False)
    expect_result: Ok

full_scope_checks_remote_protection:
    contention_vector: zeroCV
    entry: visibility_runner.remote_protection(True)
    expect_result: Err("Contention invariant violated for method_scoped.default_scope:\n    violated domains: remoteIrq, remoteTasks\n    environment = (localIrq=-1, localTasks=-1, remoteIrq=0, remoteTasks=0)\n    visibility  = (localIrq= 1, localTasks= 1, remoteIrq=1, remoteTasks=1)\n    effective   = (localIrq=-1, localTasks=-1, remoteIrq=0, remoteTasks=0)\n    required protection = Global or Target \"method_scoped\"\n    remoteIrq   stack = [Target \"visibility_runner\"]\n    remoteTasks stack = [Target \"visibility_runner\"]")

cpu_scope_checks_local_protection:
    contention_vector: zeroCV
    entry: visibility_runner.local_protection()
    expect_result: Err("Contention invariant violated for cpu_scoped.check:\n    violated domains: localIrq, localTasks\n    environment = (localIrq=0, localTasks=0, remoteIrq=-1, remoteTasks=-1)\n    visibility  = (localIrq=1, localTasks=1, remoteIrq= 0, remoteTasks= 0)\n    effective   = (localIrq=0, localTasks=0, remoteIrq=-1, remoteTasks=-1)\n    required protection = Global or Target \"cpu_scoped\"\n    localIrq    stack = [Target \"visibility_runner\"]\n    localTasks  stack = [Target \"visibility_runner\"]")
