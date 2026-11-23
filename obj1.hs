{-# LANGUAGE MultiWayIf #-}

-- Generated from obj1.spec
module Obj1 (Obj1(..), obj1_op0) where

import Control.Monad.State.Strict (StateT, gets, state)
import Gv (Gv, Obj1(..))
import qualified Gv
import qualified Runtime.SyncPrimitives
import OperationHooks (withOperation)

obj1_op0 :: Int -> StateT Gv IO String
obj1_op0 arg = withOperation "obj1" "op0" [Runtime.SyncPrimitives.guardSpinLock "obj1"] $ do
    self <- gets Gv.obj1
    let requires0 = arg == 0 && (Gv.obj1_value self) == 0
        ensures0 final = arg == 0 && (Gv.obj1_value final) == 1
        action0 = do
            _ <- state $ \gv ->
                let self = Gv.obj1 gv
                    updated = (Gv.obj1_value self) + 1
                in (updated, gv {Gv.obj1 = self {Gv.obj1_value = updated}})
            result <- gets $ \gv -> (Gv.obj1_name (Gv.obj1 gv))
            final <- gets Gv.obj1
            if ensures0 final
                then pure result
                else error "obj1.op0: branch 0 ensures failed"

        requires1 = arg == 0 && (Gv.obj1_value self) > 0
        ensures1 = arg == 0
        action1 = do
            _ <- state $ \gv ->
                let self = Gv.obj1 gv
                    updated = (Gv.obj1_value self) - 1
                in (updated, gv {Gv.obj1 = self {Gv.obj1_value = updated}})
            result <- pure (show(arg))
            if ensures1
                then pure result
                else error "obj1.op0: branch 1 ensures failed"
    if
        | requires0 -> action0
        | requires1 -> action1
        | otherwise -> error "obj1.op0: no matching requires"
