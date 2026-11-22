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

obj0_op :: Int -> State Gv String
obj0_op arg = state step
  where
    step gv
        | requires0 = (name gv, gv {value = currentValue + 1})
        | requires1 = (show arg, gv {value = currentValue - 1})
        | otherwise = error "Bad conditions"
      where
        currentValue = value gv
        requires0 = arg == 0 && currentValue == 0
        requires1 = arg == 0 && currentValue > 0
