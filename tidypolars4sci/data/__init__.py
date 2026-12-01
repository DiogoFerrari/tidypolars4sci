from pathlib import Path
from .diamonds import __load_diamonds__
from .mtcars import __load_mtcars__
from .starwars import __load_starwars__
from .vote import __load_vote__

__all__ = (
    "diamonds",
    "mtcars",
    "starwars",
    "vote",
)

DATA_DIR = Path(__file__).parent

_loaders = {
    "diamonds": __load_diamonds__,
    "mtcars": __load_mtcars__,
    "starwars": __load_starwars__,
    "vote": __load_vote__,
}

# On a fresh import Python binds the loader modules here. On a retry
# after a failed import, those modules may already be cached.
for _name in _loaders:
    globals().pop(_name, None)


def __getattr__(name):
    if name not in _loaders:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    dataset = _loaders[name]()
    globals()[name] = dataset
    return dataset


def __dir__():
    return sorted(set(globals()).union(__all__))
