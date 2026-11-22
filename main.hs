import Bp (bp_start)
import Control.Monad.State.Strict (evalStateT)
import Gv (Bp(..), Gv(..), Obj0(..))

main :: IO ()
main = evalStateT bp_start (Gv {bp = Bp, obj0 = Obj0 "initial" 0})
