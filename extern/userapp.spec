
import ../kernel/trap_abi.spec

props:

run(tf: TrapFrame) -> TrapFrame:
    visibility: TASKPRIVATE_CV

    requires:
    actions:
        # Todo: check tf returned from Kernel.
        let ret_tf = TrapFrame()
        # Todo: set ret_tf to construct exceptions/syscalls by reading config file.
        ret_tf
    ensures:
