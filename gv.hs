-- Generated from bp.spec, child0.spec, obj0.spec, obj1.spec, obj2.spec
module Gv where

import Runtime.Contention (ContentionVector)

data Bp = Bp deriving (Show)

data Child0 = Child0
    { child0_name :: String
    , child0_value :: Int
    } deriving (Show)

data Obj0 = Obj0 deriving (Show)

data Obj1 = Obj1
    { obj1_name :: String
    , obj1_value :: Int
    } deriving (Show)

data Obj2 = Obj2
    { obj2_name :: String
    , obj2_value :: Int
    } deriving (Show)

data Gv = Gv
    { cv :: ContentionVector
    , bp :: Bp
    , child0 :: Child0
    , obj0 :: Obj0
    , obj1 :: Obj1
    , obj2 :: Obj2
    } deriving (Show)
