{-# LANGUAGE MultiWayIf #-}

-- Generated from obj0.spec
module Obj0 (Obj0(..), obj0_op0) where

import Control.Monad.State.Strict (StateT, gets, state)
import Gv (Gv, Obj0(..))
import qualified Gv
import qualified Runtime.SyncPrimitives
import OperationHooks (withOperation)

obj0_op0 :: Int -> StateT Gv IO String
obj0_op0 arg = withOperation "obj0.op0" [Runtime.SyncPrimitives.guardSpinLock] $ do
    self <- gets Gv.obj0
    let requires0 = arg == 0 && (Gv.obj0_value self) == 0
        ensures0 final = arg == 0 && (Gv.obj0_value final) == 1
        action0 = do
            _ <- state $ \gv ->
                let self = Gv.obj0 gv
                    updated = (Gv.obj0_value self) + 1
                in (updated, gv {Gv.obj0 = self {Gv.obj0_value = updated}})
            result <- gets $ \gv -> (Gv.obj0_name (Gv.obj0 gv))
            final <- gets Gv.obj0
            if ensures0 final
                then pure result
                else error "obj0.op0: branch 0 ensures failed"

        requires1 = arg == 0 && (Gv.obj0_value self) > 0
        ensures1 = arg == 0
        action1 = do
            _ <- state $ \gv ->
                let self = Gv.obj0 gv
                    updated = (Gv.obj0_value self) - 1
                in (updated, gv {Gv.obj0 = self {Gv.obj0_value = updated}})
            result <- pure (show(arg))
            if ensures1
                then pure result
                else error "obj0.op0: branch 1 ensures failed"
    if
        | requires0 -> action0
        | requires1 -> action1
        | otherwise -> error "obj0.op0: no matching requires"
