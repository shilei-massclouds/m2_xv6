{-# LANGUAGE MultiWayIf #-}

-- Generated from obj0.spec
module Obj0 (Obj0(..), obj0_op0) where

import Control.Monad.State.Strict (StateT)
import Gv (Gv, Obj0(..))
import qualified Obj2
import qualified Runtime.SyncPrimitives
import OperationHooks (withOperation)

obj0_op0 :: Int -> StateT Gv IO String
obj0_op0 arg = withOperation "obj0" "op0" [Runtime.SyncPrimitives.guardSpinLock "obj0"] $ do
    let requires0 = arg == 0
        ensures0 = arg == 0
        action0 = do
            result <- Obj2.obj2_op0 (arg)
            if ensures0
                then pure result
                else error "obj0.op0: branch 0 ensures failed"
    if
        | requires0 -> action0
        | otherwise -> error "obj0.op0: no matching requires"
