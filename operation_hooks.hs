module OperationHooks (withOperation) where

import Control.Monad (unless)
import Control.Monad.IO.Class (liftIO)
import Control.Monad.State.Strict (StateT, gets)
import Data.List (intercalate)
import Gv (Gv(cv))
import Runtime.Contention (contentionViolations)
import Runtime.SyncPrimitives (Guard, acquire)

enter :: String -> String -> [Guard] -> StateT Gv IO [StateT Gv IO ()]
enter object name guards = do
    releases <- mapM acquire guards
    current <- gets cv
    let violations = contentionViolations object current
    unless (null violations) $
        error (name ++ ": contention invariant violated, CV=" ++ show current
            ++ ", target=" ++ show object ++ ", " ++ intercalate ", " violations)
    liftIO $ putStrLn (name ++ " entering .. CV=" ++ show current)
    pure releases

exit :: String -> [StateT Gv IO ()] -> StateT Gv IO ()
exit name releases = do
    sequence_ (reverse releases)
    liftIO $ putStrLn (name ++ " exited!")

withOperation :: String -> String -> [Guard] -> StateT Gv IO a -> StateT Gv IO a
withOperation object operation guards action = do
    let name = object ++ "." ++ operation
    releases <- enter object name guards
    result <- action
    exit name releases
    pure result
