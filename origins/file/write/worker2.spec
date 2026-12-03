import ../../../fs/file_table.spec
import verify.spec

initial_current:

initial_cv:
    (1, 1, 1, 1)
    (Nothing, Nothing, Nothing, Nothing)

visibility: TASKPRIVATE_CV

props:

run(ref: FileRef) -> ():
    requires:
        let msg = verify.msg2
    actions:
        file_table[ref].write(msg)
    ensures:
