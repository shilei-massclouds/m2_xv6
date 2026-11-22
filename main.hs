import Control.Monad.State
import obj0.Obj0, obj0.obj0_op0

main :: IO ()
main = do
    print $ runState (bp_start ()) (Gv "initial" 0)

-- State Definition
data Gv = Gv {
    obj0 :: Obj0,
} deriving (Show)

-- Flows
bp_start :: () -> State Gv ()
bp_start _ = do
    r0 <- obj0_op0 0
    error "{r0}: Reach end!"
