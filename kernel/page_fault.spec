import trap_abi.spec

props:

handle_store() -> Int:
    requires:
        TrapCause.decode(current.tf.scause) == TrapCause.CAUSE_STORE_PAGE_FAULT
    actions:
        0
    ensures:

handle_load() -> Int:
    requires:
        TrapCause.decode(current.tf.scause) == TrapCause.CAUSE_LOAD_PAGE_FAULT
    actions:
        0
    ensures:
