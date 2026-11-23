module OperationHooks (withOperation) where

import Control.Monad (unless)
import Control.Monad.IO.Class (liftIO)
import Control.Monad.State.Strict (StateT, gets)
import Gv (Gv(cv))
import Runtime.Contention (isSafe)
import Runtime.SyncPrimitives (Guard, acquire)

enter :: String -> [Guard] -> StateT Gv IO [StateT Gv IO ()]
enter name guards = do
    releases <- mapM acquire guards
    current <- gets cv
    unless (isSafe current) $
        error (name ++ ": contention invariant violated, CV=" ++ show current)
    liftIO $ putStrLn (name ++ " entering .. CV=" ++ show current)
    pure releases

exit :: String -> [StateT Gv IO ()] -> StateT Gv IO ()
exit name releases = do
    sequence_ (reverse releases)
    liftIO $ putStrLn (name ++ " exited!")

withOperation :: String -> [Guard] -> StateT Gv IO a -> StateT Gv IO a
withOperation name guards action = do
    releases <- enter name guards
    result <- action
    exit name releases
    pure result
