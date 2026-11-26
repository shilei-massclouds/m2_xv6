instance: dynamic

initial_cv:
    (0, 0, 0, 0)
    (Global, Global, self, self)

types:
    enum FlowState = Creating | Runnable | Running | BusyCheck | WFI | Switched

props:
    pid: Int = 0
    state: FlowState = FlowState.Creating

start() -> ():
    requires:
        self.state == FlowState.Running
    actions:
        SpinLock.release(self)
        # Todo: do sth.
        ()
    ensures:
        CV == (0, 0, 1, 1)
