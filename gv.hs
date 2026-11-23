-- Generated from bp.spec, obj0.spec, obj1.spec, obj2.spec
module Gv where

import Runtime.Contention (ContentionVector)

data Bp = Bp deriving (Show)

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
    , obj0 :: Obj0
    , obj1 :: Obj1
    , obj2 :: Obj2
    } deriving (Show)

initialGv :: ContentionVector -> Gv
initialGv initialCV = Gv
    { cv = initialCV
    , bp = Bp
    , obj0 = Obj0
    , obj1 = Obj1 {obj1_name = "initial", obj1_value = 0}
    , obj2 = Obj2 {obj2_name = "initial", obj2_value = 0}
    }
