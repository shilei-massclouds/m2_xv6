import ../../flows/bp.spec
import ../../flows/proc_flow.spec
import ../../kernel/run_q.spec

props:

empty_queue() -> ():
    requires:
    actions:
        let next = run_q.pick()
        bp.switch_to(next)
    ensures:
        next == Nothing
        run_q.queue == []
        bp.state == FlowState.WFI

after_boot() -> ():
    requires:
    actions:
        bp.start()
        bp.sched_loop()
    ensures:
        bp.state == FlowState.WFI
