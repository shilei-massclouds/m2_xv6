import inode_table.spec

instance: dynamic
stored_in: inode_table.table

props:
    links: Int = 1
    content: StringToken = emptyToken

write(offset: IntToken, text: StringToken) -> ():
    requires:
        offset <= self.content.len
    actions:
        self.content.write(offset, text)
        ()
    ensures:

read(offset: IntToken, count: IntToken) -> StringToken:
    requires:
    actions:
        self.content.read(offset, count)
    ensures:
