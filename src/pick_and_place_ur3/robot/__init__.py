from typing import TYPE_CHECKING

from .workplane import Workplane

if TYPE_CHECKING:
    from .robot import Robot, RobotConfig

__all__ = ["Robot", "RobotConfig", "Workplane"]


def __getattr__(name: str):
    if name in {"Robot", "RobotConfig"}:
        from .robot import Robot, RobotConfig

        return {"Robot": Robot, "RobotConfig": RobotConfig}[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")