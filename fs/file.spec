import inode_table.spec
import file_table.spec

instance: dynamic
stored_in: file_table.table

props:
    inode: InodeRef
    offset: TokenLength

write(text: StringToken) -> ():
    requires:
        let offset = self.offset
    actions:
        inode_table[self.inode].write(offset, text)
        self.offset = addLength(offset, text.len)
        ()
    ensures:

read() -> StringToken:
    requires:
    actions:
        inode_table[self.inode].read(zeroLength)
    ensures:
