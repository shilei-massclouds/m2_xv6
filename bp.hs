-- Generated from bp.spec
module Bp (Bp(..), bp_start) where

import Control.Monad.State.Strict (StateT)
import Gv (Gv, Bp(..))
import qualified Obj0
import qualified Obj1
import qualified Runtime.SyncPrimitives
import OperationHooks (withOperation)

bp_start :: StateT Gv IO ()
bp_start = withOperation "bp" "start" [] $ do
    _ <- Runtime.SyncPrimitives.localIrqEnable
    _ <- Runtime.SyncPrimitives.localMultiTasksEnable
    _ <- Runtime.SyncPrimitives.remoteCpusEnable
    _ <- Obj0.obj0_op0 (0)
    _ <- Obj1.obj1_op0 (0)
    pure ()
