import inode_table.spec
import file_table.spec

instance: dynamic
stored_in: file_table.table

props:
    inode: InodeRef
    offset: Int
    content: String = ""

write(text: String) -> ():
    requires:
    actions:
        self.content = self.content ++ text
        self.offset = self.offset + length(text)
        ()
    ensures:

read() -> String:
    requires:
    actions:
        self.content
    ensures:
