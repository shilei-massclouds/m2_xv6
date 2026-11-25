import ../../flows/bp.spec
import ../../kernel/proc_flow.spec
import ../../kernel/run_q.spec

props:

empty_queue() -> ():
    requires:
    actions:
        next = run_q.pick()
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
