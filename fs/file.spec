import inode_table.spec
import file_table.spec

instance: dynamic
stored_in: file_table.table

props:
    inode_ref: InodeRef
    offset: IntToken = IntToken.Zero

write(text: StringToken) -> ():
    requires:
        let offset = self.offset
    actions:
        inode_table[self.inode_ref].write(offset, text)
        self.offset = offset + text.len
        ()
    ensures:

seek(offset: IntToken) -> ():
    requires:
    actions:
        self.offset = offset
        ()
    ensures:

read(count: IntToken) -> StringToken:
    requires:
        let offset = self.offset
    actions:
        let content = inode_table[self.inode_ref].read(offset, count)
        self.offset = offset + content.len
        content
    ensures:
