{-# LANGUAGE MultiWayIf #-}

-- Generated from obj0.spec
module Obj0 (Obj0(..), obj0_op0) where

import Control.Monad.State.Strict (State, state)
import Gv (Gv, Obj0(..))
import qualified Gv

obj0_op0 :: Int -> State Gv String
obj0_op0 arg = state $ \gv ->
    let self = Gv.obj0 gv
        requires0 = arg == 0 && (Gv.obj0_value self) == 0
        ensures0 final = arg == 0 && (Gv.obj0_value final) == 1
        action0 =
            let after1 = self {Gv.obj0_value = (Gv.obj0_value self) + 1}
            in if ensures0 after1
                then ((Gv.obj0_name after1), gv {Gv.obj0 = after1})
                else error "obj0.op0: branch 0 ensures failed"

        requires1 = arg == 0 && (Gv.obj0_value self) > 0
        ensures1 final = arg == 0
        action1 =
            let after1 = self {Gv.obj0_value = (Gv.obj0_value self) - 1}
            in if ensures1 after1
                then (show(arg), gv {Gv.obj0 = after1})
                else error "obj0.op0: branch 1 ensures failed"
    in if
        | requires0 -> action0
        | requires1 -> action1
        | otherwise -> error "obj0.op0: no matching requires"
