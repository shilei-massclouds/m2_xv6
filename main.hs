import Bp (bp_start)
import Control.Monad.State.Strict (evalStateT)
import Gv (Bp(..), Child0(..), Gv(..), Obj0(..), Obj1(..), Obj2(..))
import Runtime.Contention (zeroCV)

main :: IO ()
main = evalStateT bp_start Gv
    { cv = zeroCV
    , bp = Bp
    , child0 = Child0 "initial" 0
    , obj0 = Obj0
    , obj1 = Obj1 "initial" 0
    , obj2 = Obj2 "initial" 0
    }
