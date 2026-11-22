import Control.Monad.State

main :: IO ()
main = do
    print $ runState (bp_start ()) (Gv "initial" 0)

-- State Definition
data Gv = Gv {
    name :: String,
    value :: Int
} deriving (Show)

-- Flows
bp_start :: () -> State Gv ()
bp_start _ = do
    error "Reach end!"

obj0_op :: () -> State Gv String
obj0_op _ gv
    | requires0 gv  = action0
    | requires1 gv  = action1
    | otherwise     = error "Bad conditions"
  where
    requires0 = (value gv) == 0
    action0 = ((name gv), gv {value = (value gv) + 1})
    requires1 = (value gv) > 0
    action1 = ((value gv), gv {value = (value gv) - 1})
