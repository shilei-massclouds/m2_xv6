import ../kernel/first_proc_flag.spec

instance: dynamic

initial_cv:
    (0, 0, 0, 0)
    (Global, Global, self, self)

types:
    enum FlowState = Creating | Runnable | Running | BusyCheck | WFI | Switched
    enum Privilege = Kernel | User
    struct TrapFrame:
        a0: Int = 0
        a1: Int = 0
        a2: Int = 0
        a3: Int = 0
        a4: Int = 0
        a5: Int = 0
        a6: Int = 0
        a7: Int = 0

props:
    pid: Int = 0
    state: FlowState = FlowState.Creating
    priv: Privilege = Privilege.Kernel

start() -> ():
    requires:
        self.state == FlowState.Running
        self.priv == Privilege.Kernel
    actions:
        SpinLock.release(self)
        let first = first_proc_flag.check_and_off()
        self.init_first(first)
        # Todo: prepare for entering userland app.
        let tf = TrapFrame()
        ()
    ensures:
    nexthop: self.userret(tf)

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

userret(tf: TrapFrame) -> TrapFrame:
    visibility: TASKPRIVATE_CV

    requires:
        self.state == FlowState.Running
        self.priv == Privilege.Kernel
    actions:
        # Todo: may set tf.a0 as result
        self.priv = Privilege.User
        tf
    ensures:
        self.state == FlowState.Running
        self.priv == Privilege.User

uservec(tf: TrapFrame) -> ():
    visibility: TASKPRIVATE_CV

    requires:
        self.state == FlowState.Running
        self.priv == Privilege.User
    actions:
        self.priv = Privilege.Kernel
        # Todo: handle usertrap
        ()
    ensures:
        self.state == FlowState.Running
        self.priv == Privilege.Kernel
    nexthop: self.userret(tf)
