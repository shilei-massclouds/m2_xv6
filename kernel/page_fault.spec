import trap_abi.spec

props:

handle_store(tf: TrapFrame) -> Int:
    requires:
        TrapCause.decode(tf.scause) == TrapCause.CAUSE_STORE_PAGE_FAULT
    actions:
        0
    ensures:

handle_load(tf: TrapFrame) -> Int:
    requires:
        TrapCause.decode(tf.scause) == TrapCause.CAUSE_LOAD_PAGE_FAULT
    actions:
        0
    ensures:
