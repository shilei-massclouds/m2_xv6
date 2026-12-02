import ../../../fs/file_table.spec
import verify.spec

instance: abstract

props:

run() -> ():
    requires:
        match(verify.shared_file, Just(ref))
    actions:
        file_table[ref].write()
    ensures:
