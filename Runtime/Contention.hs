module Runtime.Contention (ContentionVector(..), zeroCV, isSafe) where

data ContentionVector = ContentionVector
    { localIrq :: !Int
    , localTasks :: !Int
    , remoteIrq :: !Int
    , remoteTasks :: !Int
    }

instance Show ContentionVector where
    show (ContentionVector irq tasks remoteInterrupts remoteThreads) =
        show (irq, tasks, remoteInterrupts, remoteThreads)

zeroCV :: ContentionVector
zeroCV = ContentionVector 0 0 0 0

isSafe :: ContentionVector -> Bool
isSafe (ContentionVector irq tasks remoteInterrupts remoteThreads) =
    all (<= 0) [irq, tasks, remoteInterrupts, remoteThreads]
