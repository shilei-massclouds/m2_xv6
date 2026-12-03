import ../../fs/file_table.spec
import ../../origins/file/write/verify.spec
import write_offset_outside_lock.spec

initial_current:

initial_cv:
    (1, 1, 1, 1)
    (Nothing, Nothing, Nothing, Nothing)

visibility: TASKPRIVATE_CV

props:

run(ref: FileRef) -> ():
    requires:
        let msg = verify.msg1
    actions:
        write_offset_outside_lock.write(ref, msg)
    ensures:
