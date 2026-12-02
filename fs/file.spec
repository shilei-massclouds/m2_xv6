import inode_table.spec
import file_table.spec

instance: dynamic
stored_in: file_table.table

props:
    inode: InodeRef
    offset: Int

write() -> ():
    requires:
    actions:
        # TODO: Define the write arguments and update the file state.
        ()
    ensures:
