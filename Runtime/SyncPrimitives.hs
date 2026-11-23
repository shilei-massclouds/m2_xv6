module Runtime.SyncPrimitives
    ( Guard(acquire)
    , guardSpinLock
    , localIrqEnable
    , localIrqDisable
    , preemptionEnable
    , preemptionDisable
    , localMultiTasksEnable
    , remoteCpusEnable
    ) where

import Control.Monad.State.Strict (StateT, gets, modify')
import Gv (Gv(cv))
import Runtime.Contention (ContentionVector(..))

-- Each acquisition returns a release action with its saved state.
newtype Guard = Guard {acquire :: StateT Gv IO (StateT Gv IO ())}

updateCV :: (ContentionVector -> ContentionVector) -> StateT Gv IO ()
updateCV update = modify' $ \gv -> gv {cv = update (cv gv)}

localIrqEnable :: StateT Gv IO ()
localIrqEnable = updateCV $ \current -> current {localIrq = localIrq current + 1}

localIrqDisable :: StateT Gv IO ()
localIrqDisable = updateCV $ \current -> current {localIrq = localIrq current - 1}

preemptionEnable :: StateT Gv IO ()
preemptionEnable = updateCV $ \current -> current {localTasks = localTasks current + 1}

preemptionDisable :: StateT Gv IO ()
preemptionDisable = updateCV $ \current -> current {localTasks = localTasks current - 1}

localMultiTasksEnable :: StateT Gv IO ()
localMultiTasksEnable = preemptionEnable

remoteCpusEnable :: StateT Gv IO ()
remoteCpusEnable = updateCV $ \current -> current
    { remoteIrq = remoteIrq current + 1
    , remoteTasks = remoteTasks current + 1
    }

guardSpinLock :: Guard
guardSpinLock = Guard $ do
    savedIrq <- gets (localIrq . cv)
    updateCV $ \current -> current
        { localIrq = localIrq current - 1
        , localTasks = localTasks current - 1
        , remoteIrq = remoteIrq current - 1
        , remoteTasks = remoteTasks current - 1
        }
    pure $ updateCV $ \current -> current
        { localIrq = savedIrq
        , localTasks = localTasks current + 1
        , remoteIrq = remoteIrq current + 1
        , remoteTasks = remoteTasks current + 1
        }
