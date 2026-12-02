import inode_table.spec

instance: dynamic
stored_in: inode_table.table

props:
    links: Int = 1
    content: String = ""

write(offset: Int, text: String) -> ():
    requires:
        0 <= offset
        offset <= length(self.content)
    actions:
        self.content = take offset self.content ++ text ++ drop (offset + length(text)) self.content
        ()
    ensures:

read(offset: Int) -> String:
    requires:
        0 <= offset
        offset <= length(self.content)
    actions:
        drop offset self.content
    ensures:
