import inode_table.spec

instance: dynamic
stored_in: inode_table.table

props:
    links: Int = 1
    content: StringToken = emptyToken

write(offset: TokenLength, text: StringToken) -> ():
    requires:
        lengthAtMost(offset, tokenLength(self.content))
    actions:
        self.content = writeToken(offset, text, self.content)
        ()
    ensures:

read(offset: TokenLength) -> StringToken:
    requires:
        lengthAtMost(offset, tokenLength(self.content))
    actions:
        readToken(offset, self.content)
    ensures:
