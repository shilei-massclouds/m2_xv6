instance: dynamic

types:
    enum FlowState = Creating | Runnable | Running | BusyCheck | WFI | Switched

props:
    pid: Int = 0
    state: FlowState = FlowState.Creating
