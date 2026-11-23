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
import Runtime.Contention (ContentionVector(..), Protection(..), expose, protect, unprotect)

-- Each acquisition returns a release action with its saved state.
newtype Guard = Guard {acquire :: StateT Gv IO (StateT Gv IO ())}

-- Evaluate the vector here so invalid stack updates fail at the primitive call.
updateCV :: (ContentionVector -> ContentionVector) -> StateT Gv IO ()
updateCV update = modify' $ \gv ->
    let updated = update (cv gv)
    in updated `seq` gv {cv = updated}

localIrqEnable :: StateT Gv IO ()
localIrqEnable = updateCV $ \current -> current {localIrq = expose (localIrq current)}

localIrqDisable :: StateT Gv IO ()
localIrqDisable = updateCV $ \current -> current {localIrq = protect Global (localIrq current)}

preemptionEnable :: StateT Gv IO ()
preemptionEnable = updateCV $ \current -> current {localTasks = expose (localTasks current)}

preemptionDisable :: StateT Gv IO ()
preemptionDisable = updateCV $ \current -> current {localTasks = protect Global (localTasks current)}

localMultiTasksEnable :: StateT Gv IO ()
localMultiTasksEnable = preemptionEnable

remoteCpusEnable :: StateT Gv IO ()
remoteCpusEnable = updateCV $ \current -> current
    { remoteIrq = expose (remoteIrq current)
    , remoteTasks = expose (remoteTasks current)
    }

guardSpinLock :: String -> Guard
guardSpinLock target = Guard $ do
    savedIrq <- gets (localIrq . cv)
    let protection = Target target
    updateCV $ \current -> current
        { localIrq = protect Global (localIrq current)
        , localTasks = protect Global (localTasks current)
        , remoteIrq = protect protection (remoteIrq current)
        , remoteTasks = protect protection (remoteTasks current)
        }
    pure $ updateCV $ \current -> current
        { localIrq = savedIrq
        , localTasks = expose (localTasks current)
        , remoteIrq = unprotect protection (remoteIrq current)
        , remoteTasks = unprotect protection (remoteTasks current)
        }
