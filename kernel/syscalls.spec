import sys_file.spec
import syscall_abi.spec
import trap_abi.spec

props:

handle(tf: TrapFrame) -> Int:
    visibility: TASKPRIVATE_CV

    requires:
        SyscallNr.decode(tf.a7) == SyscallNr.SYS_OPEN
    actions:
        sys_file.open(tf)
    ensures:
