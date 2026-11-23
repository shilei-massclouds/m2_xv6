{-# LANGUAGE MultiWayIf #-}

-- Generated from child0.spec
module Child0 (Child0(..), child0_op0) where

import Control.Monad.State.Strict (StateT, gets, state)
import Gv (Gv, Child0(..))
import qualified Gv
import qualified Runtime.SyncPrimitives
import OperationHooks (withOperation)

child0_op0 :: Int -> StateT Gv IO String
child0_op0 arg = withOperation "child0" "op0" [Runtime.SyncPrimitives.guardSpinLock "child0"] $ do
    self <- gets Gv.child0
    let requires0 = arg == 0 && (Gv.child0_value self) == 0
        ensures0 final = arg == 0 && (Gv.child0_value final) == 1
        action0 = do
            _ <- state $ \gv ->
                let self = Gv.child0 gv
                    updated = (Gv.child0_value self) + 1
                in (updated, gv {Gv.child0 = self {Gv.child0_value = updated}})
            result <- gets $ \gv -> (Gv.child0_name (Gv.child0 gv))
            final <- gets Gv.child0
            if ensures0 final
                then pure result
                else error "child0.op0: branch 0 ensures failed"

        requires1 = arg == 0 && (Gv.child0_value self) > 0
        ensures1 = arg == 0
        action1 = do
            _ <- state $ \gv ->
                let self = Gv.child0 gv
                    updated = (Gv.child0_value self) - 1
                in (updated, gv {Gv.child0 = self {Gv.child0_value = updated}})
            result <- pure (show(arg))
            if ensures1
                then pure result
                else error "child0.op0: branch 1 ensures failed"
    if
        | requires0 -> action0
        | requires1 -> action1
        | otherwise -> error "child0.op0: no matching requires"
