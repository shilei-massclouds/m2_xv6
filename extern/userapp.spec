import ../kernel/syscall_abi.spec
import ../kernel/trap_abi.spec

props:

run(tf: TrapFrame) -> TrapFrame:
    visibility: TASKPRIVATE_CV

    requires:
    actions:
        # Todo: check tf returned from Kernel.
        let new_tf = TrapFrame()
        let ret_tf = new_tf.update(scause=TrapCause.CAUSE_ECALL_U.code, a7=SyscallNr.SYS_OPEN.code)
        # Todo: set ret_tf to construct exceptions/syscalls by reading config file.
        ret_tf
    ensures:
