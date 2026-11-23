{-# LANGUAGE MultiWayIf #-}

-- Generated from obj2.spec
module Obj2 (Obj2(..), obj2_op0) where

import Control.Monad.State.Strict (StateT, gets, state)
import Gv (Gv, Obj2(..))
import qualified Gv
import OperationHooks (withOperation)

obj2_op0 :: Int -> StateT Gv IO String
obj2_op0 arg = withOperation "obj2" "op0" [] $ do
    self <- gets Gv.obj2
    let requires0 = arg == 0 && (Gv.obj2_value self) == 0
        ensures0 final = arg == 0 && (Gv.obj2_value final) == 1
        action0 = do
            _ <- state $ \gv ->
                let self = Gv.obj2 gv
                    updated = (Gv.obj2_value self) + 1
                in (updated, gv {Gv.obj2 = self {Gv.obj2_value = updated}})
            result <- gets $ \gv -> (Gv.obj2_name (Gv.obj2 gv))
            final <- gets Gv.obj2
            if ensures0 final
                then pure result
                else error "obj2.op0: branch 0 ensures failed"

        requires1 = arg == 0 && (Gv.obj2_value self) > 0
        ensures1 = arg == 0
        action1 = do
            _ <- state $ \gv ->
                let self = Gv.obj2 gv
                    updated = (Gv.obj2_value self) - 1
                in (updated, gv {Gv.obj2 = self {Gv.obj2_value = updated}})
            result <- pure (show(arg))
            if ensures1
                then pure result
                else error "obj2.op0: branch 1 ensures failed"
    if
        | requires0 -> action0
        | requires1 -> action1
        | otherwise -> error "obj2.op0: no matching requires"
