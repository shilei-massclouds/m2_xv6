-- Generated from bp.spec
module Bp (Bp(..), bp_start) where

import Control.Monad.State.Strict (StateT)
import Gv (Gv, Bp(..))
import qualified Obj0
import OperationHooks (withOperation)

bp_start :: StateT Gv IO ()
bp_start = withOperation "bp.start" $ do
    _ <- Obj0.obj0_op0 (0)
    pure ()
