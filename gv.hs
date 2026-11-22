-- Generated from bp.spec, obj0.spec
module Gv where

data Bp = Bp deriving (Show)

data Obj0 = Obj0
    { obj0_name :: String
    , obj0_value :: Int
    } deriving (Show)

data Gv = Gv
    { bp :: Bp
    , obj0 :: Obj0
    } deriving (Show)
