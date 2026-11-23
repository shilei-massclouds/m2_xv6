-- Generated from main.spec
import Bp (bp_start)
import Control.Monad.State.Strict (evalStateT)
import Gv (initialGv)
import Runtime.Contention (zeroCV)

main :: IO ()
main = evalStateT bp_start (initialGv zeroCV)
