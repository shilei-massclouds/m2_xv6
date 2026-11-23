module Runtime.Contention
    ( ContentionVector(..)
    , Protection(..)
    , zeroCV
    , protect
    , unprotect
    , expose
    , contentionViolations
    ) where

data Protection = Global | Target String deriving (Eq, Show)

data ContentionDomain = ContentionDomain
    { level :: !Int
    , protections :: ![Protection]
    }

data ContentionVector = ContentionVector
    { localIrq :: !ContentionDomain
    , localTasks :: !ContentionDomain
    , remoteIrq :: !ContentionDomain
    , remoteTasks :: !ContentionDomain
    }

instance Show ContentionVector where
    show cv = show
        ( level (localIrq cv)
        , level (localTasks cv)
        , level (remoteIrq cv)
        , level (remoteTasks cv)
        )

zeroCV :: ContentionVector
zeroCV = ContentionVector initial initial initial initial
  where
    initial = ContentionDomain 0 [Global]

protect :: Protection -> ContentionDomain -> ContentionDomain
protect entry (ContentionDomain count stack) =
    ContentionDomain (count - 1) (entry : stack)

unprotect :: Protection -> ContentionDomain -> ContentionDomain
unprotect expected (ContentionDomain count (entry : rest))
    | expected == entry = ContentionDomain (count + 1) rest
unprotect expected domain =
    error ("cannot release " ++ show expected ++ " from " ++ show (protections domain))

expose :: ContentionDomain -> ContentionDomain
expose (ContentionDomain count []) = ContentionDomain (count + 1) []
expose (ContentionDomain count (Global : rest)) = ContentionDomain (count + 1) rest
expose (ContentionDomain _ (Target target : _)) =
    error ("cannot enable competitors under protection for " ++ show target)

contentionViolations :: String -> ContentionVector -> [String]
contentionViolations object cv =
    [ name ++ " (level=" ++ show (level domain) ++ ", held=" ++ show (protections domain) ++ ")"
    | (name, domain) <- domains
    , level domain > 0 || not (any covers (protections domain))
    ]
  where
    domains =
        [ ("localIrq", localIrq cv)
        , ("localTasks", localTasks cv)
        , ("remoteIrq", remoteIrq cv)
        , ("remoteTasks", remoteTasks cv)
        ]
    covers Global = True
    covers (Target target) = target == object
