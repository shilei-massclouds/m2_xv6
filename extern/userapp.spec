import ../kernel/syscall_abi.spec
import ../kernel/trap_abi.spec

props:

run() -> ():
    visibility: TASKPRIVATE_CV

    requires:
    actions:
        # Todo: check tf returned from Kernel.
        let new_tf = TrapFrame()
        # Todo: construct exceptions/syscalls by reading config file.
        current.tf = new_tf.update(scause=TrapCause.CAUSE_ECALL_U.code, a7=SyscallNr.SYS_OPEN.code, a1=OpenFlag.O_CREATE.code)
        ()
    ensures:
