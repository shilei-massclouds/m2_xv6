-- Generated from bp.spec
module Bp (Bp(..), bp_start) where

import Control.Monad.State.Strict (State)
import Gv (Gv, Bp(..))
import qualified Obj0

bp_start :: State Gv ()
bp_start = do
    _ <- Obj0.obj0_op0 (0)
    pure ()
