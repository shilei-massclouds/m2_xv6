import inode_table.spec

instance: dynamic
stored_in: inode_table.table

props:
    links: Int = 1
    content: StringToken = emptyToken

write(offset: TokenLength, text: StringToken) -> ():
    requires:
        offset <= self.content.len()
    actions:
        # Note: I hope that self.content.write will update itself.
        self.content.write(offset, text)
        ()
    ensures:

read(offset: TokenLength, length: TokenLength) -> StringToken:
    requires:
        offset <= self.content.len()
    actions:
        self.content.read(offset, length)
    ensures:
