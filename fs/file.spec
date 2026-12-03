import inode_table.spec
import file_table.spec

instance: dynamic
stored_in: file_table.table

props:
    inode_ref: InodeRef
    offset: TokenLength = TokenLength.Zero

write(text: StringToken) -> ():
    requires:
        let offset = self.offset
    actions:
        inode_table[self.inode_ref].write(offset, text)
        self.offset = addLength(offset, text.len)
        ()
    ensures:

seek(offset: TokenLength) -> ():
    requires:
    actions:
        self.offset = offset
        ()
    ensures:

read(count: TokenLength) -> StringToken:
    requires:
        let offset = self.offset
    actions:
        let content = inode_table[self.inode_ref].read(offset, count)
        self.offset = addLength(offset, content.len)
        content
    ensures:
