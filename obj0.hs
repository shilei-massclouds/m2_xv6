-- Generated from obj0.spec

data Obj0 = Obj0 {
    name :: String,
    value :: Int
} deriving (Show)

obj0_op0 :: Int -> State Gv String
obj0_op0 arg = state $ \gv ->
    let currentValue = value gv
        requires0 = arg == 0 && currentValue == 0
        requires1 = arg == 0 && currentValue > 0

        action0 = (name gv, gv {value = currentValue + 1})
        action1 = (show arg, gv {value = currentValue - 1})
    in if
        | requires0 -> action0
        | requires1 -> action1
        | otherwise -> error "Bad conditions"
