import ../../../fs/file_table.spec

instance: abstract

props:

run(ref: FileRef) -> ():
    requires:
    actions:
        file_table[ref].write("hello")
    ensures:
