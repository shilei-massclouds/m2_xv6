import syscalls.spec

props:

handle(tf: TrapFrame) -> Int:
    requires:
        tf.scause == CAUSE_ECALL_U
    actions:
        syscalls.handle(tf)
    ensures:

    requires:
        tf.scause == CAUSE_STORE_PAGE_FAULT || tf.scause == CAUSE_LOAD_PAGE_FAULT
    actions:
        exceptions.handle(tf)
    ensures:
