import sys_file.spec
import syscall_abi.spec
import ../flows/proc.spec

props:

handle(tf: TrapFrame) -> Int:
    requires:
        SyscallNr.decode(tf.a7) == SyscallNr.SYS_OPEN
    actions:
        sys_file.open(tf)
    ensures:
