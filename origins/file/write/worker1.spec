import ../../../fs/file_table.spec
import verify.spec

initial_current:

props:

run(ref: FileRef) -> ():
    requires:
    actions:
        let msg = verify.msg1
        file_table[ref].write(msg)
    ensures:
