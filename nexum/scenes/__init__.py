"""Auto-discovers every Scene subclass in this package."""
import importlib
import pkgutil

from ..core.scene import Scene


def load_all():
    """{name: Scene subclass}, sorted by category then label."""
    found = {}
    for info in pkgutil.iter_modules(__path__):
        mod = importlib.import_module(f"{__name__}.{info.name}")
        for obj in vars(mod).values():
            if isinstance(obj, type) and issubclass(obj, Scene) and obj is not Scene and obj.__module__ == mod.__name__:
                found[obj.name] = obj
    return dict(sorted(found.items(), key=lambda kv: (kv[1].category, kv[1].label)))
