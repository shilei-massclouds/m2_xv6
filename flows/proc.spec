import ../sync/spinlock.spec
import ../kernel/first_proc_flag.spec
import ../kernel/trap_abi.spec
import ../kernel/usertrap.spec
import ../fs/file_table.spec

instance: dynamic

initial_cv:
    (0, 0, 0, 0)
    (Global, Global, self, self)

initial_current:
    tf: TrapFrame = TrapFrame()
    ofile: [Maybe<FileRef>] = replicate 16 Nothing

types:
    enum FlowState = Creating | Runnable | Running | BusyCheck | WFI | Switched
    enum Privilege = Kernel | User

props:
    pid: Int = 0
    state: FlowState = FlowState.Creating
    priv: Privilege = Privilege.Kernel
    prev_priv: Privilege = Privilege.Kernel

start() -> ():
    requires:
        self.state == FlowState.Running
        self.priv == Privilege.Kernel
    actions:
        SpinLock.release(self)
        let first = first_proc_flag.check_and_off()
        self.init_first(first)
        # Todo: prepare for entering userland app.
        self.prev_priv = Privilege.User
        ()
    ensures:
    nexthop: self.userret()

init_first(first: Bool) -> ():
    visibility: TASKPRIVATE_CV

    requires:
        first == True
    actions:
        # Todo: init first proc
        self.kexec()
    ensures:

    requires:
        first == False
    actions:
    ensures:

kexec() -> ():
    visibility: TASKPRIVATE_CV

    requires:
    actions:
        # Todo: load the initial user program.
        ()
    ensures:

userret() -> ():
    visibility: CPUSCOPE_CV

    requires:
        self.state == FlowState.Running
    actions:
        ()
    ensures:
        self.state == FlowState.Running
        self.priv == Privilege.Kernel
        self.prev_priv == Privilege.User

uservec() -> ():
    visibility: CPUSCOPE_CV

    requires:
        self.state == FlowState.Running
        self.priv == Privilege.Kernel
        self.prev_priv == Privilege.User
    actions:
        self.priv = Privilege.Kernel
        let a0 = usertrap.handle()
        # Todo: in prepare_return, disable local irq.
        # Note: LocalIrq.enable()/disable() should be set/unset, Not inc/dec, which is restore/save.
        LocalIrq.disable()
        current.tf = current.tf.update(a0=a0)
        ()
    ensures:
        self.state == FlowState.Running
    nexthop: self.userret()
