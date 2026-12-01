import page_fault.spec
import trap_abi.spec

props:

handle() -> Int:
    requires:
        TrapCause.decode(current.tf.scause) == TrapCause.CAUSE_STORE_PAGE_FAULT
    actions:
        page_fault.handle_store()
    ensures:

    requires:
        TrapCause.decode(current.tf.scause) == TrapCause.CAUSE_LOAD_PAGE_FAULT
    actions:
        page_fault.handle_load()
    ensures:
