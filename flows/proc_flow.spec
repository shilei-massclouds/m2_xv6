types:
    enum FlowState = Running | WFI | Switched

props:
    pid: Int = 0
    state: FlowState = FlowState.Running

get_pid() -> Int:
    requires:
    actions:
        self.pid
    ensures:
