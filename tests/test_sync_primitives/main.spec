import primitives.spec

local_irq_enable:
    contention_vector: zeroCV
    entry: primitives.local_irq_enable()
    expect_result: Ok

local_irq_contention:
    contention_vector: zeroCV
    entry: primitives.local_irq_contention()
    expect_result: Err("Contention invariant violated for primitives.check_local_irq:\n    violated domains: localIrq\n    environment = (localIrq=1, localTasks=0, remoteIrq=0, remoteTasks=0)\n    visibility  = (localIrq=1, localTasks=1, remoteIrq=1, remoteTasks=1)\n    effective   = (localIrq=1, localTasks=0, remoteIrq=0, remoteTasks=0)\n    localIrq    stack = []")

local_irq_disable:
    contention_vector: zeroCV
    entry: primitives.local_irq_disable()
    expect_result: Ok

preemption_enable:
    contention_vector: zeroCV
    entry: primitives.preemption_enable()
    expect_result: Ok

preemption_disable:
    contention_vector: zeroCV
    entry: primitives.preemption_disable()
    expect_result: Ok

local_multi_tasks_enable:
    contention_vector: zeroCV
    entry: primitives.local_multi_tasks_enable()
    expect_result: Ok

remote_cpus_enable:
    contention_vector: zeroCV
    entry: primitives.remote_cpus_enable()
    expect_result: Ok
