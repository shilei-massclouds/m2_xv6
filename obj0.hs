{-# LANGUAGE MultiWayIf #-}

-- Generated from obj0.spec
module Obj0 (Obj0(..), obj0_op0) where

import Control.Monad.State.Strict (State, state)

data Obj0 = Obj0
    { name :: String
    , value :: Int
    } deriving (Show)

obj0_op0 :: Int -> State Obj0 String
obj0_op0 arg = state $ \gv ->
    let requires0 = arg == 0 && (Obj0.value gv) == 0
        ensures0 final = arg == 0 && (Obj0.value final) == 1
        action0 =
            let after1 = gv {Obj0.value = (Obj0.value gv) + 1}
            in if ensures0 after1
                then ((Obj0.name after1), after1)
                else error "obj0.op0: branch 0 ensures failed"

        requires1 = arg == 0 && (Obj0.value gv) > 0
        ensures1 final = arg == 0
        action1 =
            let after1 = gv {Obj0.value = (Obj0.value gv) - 1}
            in if ensures1 after1
                then (show(arg), after1)
                else error "obj0.op0: branch 1 ensures failed"
    in if
        | requires0 -> action0
        | requires1 -> action1
        | otherwise -> error "obj0.op0: no matching requires"
