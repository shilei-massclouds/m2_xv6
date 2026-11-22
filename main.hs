import Bp (bp_start)
import Control.Monad.State.Strict (runState)
import Gv (Bp(..), Gv(..), Obj0(..))

main :: IO ()
main =
    case runState bp_start (Gv {bp = Bp, obj0 = Obj0 "initial" 0}) of
        ((), _) -> pure ()
