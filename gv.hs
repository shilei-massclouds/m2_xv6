-- Generated from bp.spec, obj0.spec
module Gv where

import Runtime.Contention (ContentionVector)

data Bp = Bp deriving (Show)

data Obj0 = Obj0
    { obj0_name :: String
    , obj0_value :: Int
    } deriving (Show)

data Gv = Gv
    { cv :: ContentionVector
    , bp :: Bp
    , obj0 :: Obj0
    } deriving (Show)
