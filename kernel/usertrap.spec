import exceptions.spec
import syscalls.spec
import trap_abi.spec

props:

handle() -> Int:
    visibility: CPUSCOPE_CV

    requires:
        let tf = current.tf
        TrapCause.decode(tf.scause) == TrapCause.CAUSE_ECALL_U
    actions:
        LocalIrq.enable()
        syscalls.handle()
    ensures:

    requires:
        let tf = current.tf
        let cause = TrapCause.decode(tf.scause)
        cause == TrapCause.CAUSE_STORE_PAGE_FAULT || cause == TrapCause.CAUSE_LOAD_PAGE_FAULT
    actions:
        exceptions.handle()
    ensures:
