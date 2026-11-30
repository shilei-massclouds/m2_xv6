import ../../kernel/syscall_abi.spec

types:
    enum Mode = First | Second
    enum Status = Pending = 4 | Failed = -2

props:
    invalid_mode: Int = 2

check() -> ():
    requires:
        SyscallNr.decode(15) == SyscallNr.SYS_OPEN
        SyscallNr.decode(21) == SyscallNr.SYS_CLOSE
        15 == SyscallNr.SYS_OPEN.code
        21 == SyscallNr.SYS_CLOSE.code
    actions:
        let mode = Mode.decode(1)
        let status = Status.decode(-2)
        ()
    ensures:
        mode == Mode.Second
        Mode.decode(0) == Mode.First
        status == Status.Failed
        Status.decode(4) == Status.Pending
        -2 == Status.Failed.code

invalid_syscall() -> ():
    requires:
        SyscallNr.decode(14) == SyscallNr.SYS_OPEN
    actions:
        ()
    ensures:

invalid_action() -> ():
    requires:
    actions:
        let unused = Mode.decode(self.invalid_mode)
        ()
    ensures:
