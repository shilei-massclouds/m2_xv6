import ../../fs/inode_table.spec
import early_release_file.spec

initial_current:

types:
    type EarlyReleaseFileRef = Int

props:
    files: [Maybe<EarlyReleaseFile>] = replicate 1 Nothing
    msg1: StringToken = StringToken()
    msg2: StringToken = StringToken()

start() -> EarlyReleaseFileRef:
    requires:
    actions:
        let inode = inode_table.create()
        self.files[0] = Just(EarlyReleaseFile(inode))
        0
    ensures:
        self.msg1 /= self.msg2

check() -> ():
    requires:
        match(self.files[0], Just(file))
        let writtenOffset = file.offset
        let msg1 = self.msg1
        let msg2 = self.msg2
    actions:
        let expectedLen = msg1.len + msg2.len
        ()
    ensures:
        writtenOffset == expectedLen
