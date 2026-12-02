import inode_table.spec
import file_table.spec

instance: dynamic
stored_in: file_table.table

props:
    inode: InodeRef
    offset: Int

write(text: String) -> ():
    requires:
        let offset = self.offset
    actions:
        inode_table[self.inode].write(offset, text)
        self.offset = offset + length(text)
        ()
    ensures:

read() -> String:
    requires:
    actions:
        inode_table[self.inode].read(0)
    ensures:
