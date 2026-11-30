import ../flows/proc.spec
import syscall_abi.spec

props:

open(tf: TrapFrame) -> Int:
    requires:
        SyscallNr.decode(tf.a7) == SyscallNr.SYS_OPEN
    actions:
        # Todo:
        0
    ensures:
