import Control.Monad.State.Strict (State, runState, state)
import Obj0 (Obj0(..), obj0_op0)

main :: IO ()
main = print $ runState (bp_start ()) (Gv (Obj0 "initial" 0))

-- State Definition
data Gv = Gv {
    obj0 :: Obj0
} deriving (Show)

-- Flows
bp_start :: () -> State Gv String
bp_start _ = state $ \gv ->
    case runState (obj0_op0 0) (obj0 gv) of
        (result, updated) -> (result, gv {obj0 = updated})
