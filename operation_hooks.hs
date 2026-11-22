module OperationHooks (withOperation) where

import Control.Monad.IO.Class (liftIO)
import Control.Monad.State.Strict (StateT)
import Gv (Gv)

enter :: String -> StateT Gv IO ()
enter name = liftIO $ putStrLn (name ++ " entering ..")

exit :: String -> StateT Gv IO ()
exit name = liftIO $ putStrLn (name ++ " exited!")

withOperation :: String -> StateT Gv IO a -> StateT Gv IO a
withOperation name action = do
    enter name
    result <- action
    exit name
    pure result
