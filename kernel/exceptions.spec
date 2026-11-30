import page_fault.spec
import trap_abi.spec

props:

handle(tf: TrapFrame) -> Int:
    requires:
        TrapCause.decode(tf.scause) == TrapCause.CAUSE_STORE_PAGE_FAULT
    actions:
        page_fault.handle_store(tf)
    ensures:

    requires:
        TrapCause.decode(tf.scause) == TrapCause.CAUSE_LOAD_PAGE_FAULT
    actions:
        page_fault.handle_load(tf)
    ensures:
