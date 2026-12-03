import inode_table.spec
import file_table.spec

instance: dynamic
stored_in: file_table.table

props:
    inode_ref: InodeRef
    # Note: TokenLength.Zero is a const in TokenLength
    offset: TokenLength = TokenLength.Zero

write(text: StringToken) -> ():
    requires:
    actions:
        inode_table[self.inode_ref].write(self.offset, text)
        self.offset = self.offset + text.len
        ()
    ensures:

read(length: TokenLength) -> StringToken:
    requires:
    actions:
        inode_table[self.inode_ref].read(TokenLength.Zero)
    ensures:
