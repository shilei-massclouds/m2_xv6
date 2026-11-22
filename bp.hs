{-# LANGUAGE MultiWayIf #-}

-- Generated from bp.spec
module Bp (Bp(..), bp_start) where

import Control.Monad.State.Strict (State, runState, state)
import Gv (Gv, Bp(..))
import qualified Gv
import qualified Obj0

bp_start :: State Gv String
bp_start = state $ \gv ->
    let requires0 = True
        ensures0 _ = True
        action0 =
            case runState (Obj0.obj0_op0 (0)) gv of
                (callResult, afterCall) ->
                    if ensures0 (Gv.bp afterCall)
                        then (callResult, afterCall)
                        else error "bp.start: branch 0 ensures failed"
    in if
        | requires0 -> action0
        | otherwise -> error "bp.start: no matching requires"
