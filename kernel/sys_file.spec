import syscall_abi.spec
import trap_abi.spec

props:

open(tf: TrapFrame) -> Int:
    visibility: TASKPRIVATE_CV

    requires:
        SyscallNr.decode(tf.a7) == SyscallNr.SYS_OPEN
    actions:
        # Todo:
        0
    ensures:
