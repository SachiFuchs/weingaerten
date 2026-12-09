"""Finds the corner neighbours and T-joints of the walls of a storey."""
import logging
from typing import List, Optional

from ..constants import TOLERANCE
from ..geometry.vector2d import Point, Vector2D
from ..model.issue_log import IssueLog
from .wall_data import WallData

logger = logging.getLogger(__name__)

# walls whose directions differ by less than this cross product are parallel and never form a corner
PARALLEL_LIMIT = 1e-6


class WallJoints:
    """Connects every wall end to a corner neighbour or to a wall it meets (T-joint)."""

    def __init__(self, issues: IssueLog) -> None:
        """Args:
            issues: receives the `offenes Wandende` warnings.
        """
        self._issues = issues

    def connect(self, walls: List[WallData]) -> None:
        """Set `neighbours` and `tees` of every wall; an end without either is an open end
        (warning unless listed in the wall's `free_ends`)."""
        # corners first: the T-joint test needs the corner neighbours (corner block)
        for wall in walls:
            for at_end in (False, True):
                wall.neighbours[at_end] = self._corner_neighbour(wall, walls, wall.end if at_end else wall.start)
        for wall in walls:
            for at_end in (False, True):
                if wall.neighbours[at_end] is not None:
                    continue
                point = wall.end if at_end else wall.start
                tee = self._tee_wall(wall, walls, point)
                if tee is not None:
                    wall.tees[at_end] = tee
        self._resolve_mutual_tees(walls)
        for wall in walls:
            for at_end in (False, True):
                if wall.neighbours[at_end] is not None or wall.tees[at_end] is not None:
                    continue
                point = wall.end if at_end else wall.start
                if (not self._has_collinear_neighbour(wall, walls, point)
                        and not self._has_attached_tee(wall, walls, at_end)
                        and ("end" if at_end else "start") not in (wall.source.get("free_ends") or [])):
                    self._issues.warning(wall.where, "offenes Wandende bei [%g, %g]" % (point[0], point[1]))

    @staticmethod
    def _crosses(wall: WallData, other: WallData) -> bool:
        return abs(Vector2D.cross(wall.direction, other.direction)) > PARALLEL_LIMIT

    def _corner_neighbour(self, wall: WallData, walls: List[WallData], point: Point) -> Optional[WallData]:
        for other in walls:
            if other is not wall and other.is_free_end_of(point) is not None and self._crosses(wall, other):
                return other
        return None

    @classmethod
    def _has_collinear_neighbour(cls, wall: WallData, walls: List[WallData], point: Point) -> bool:
        return any(
            other is not wall
            and other.is_free_end_of(point) is not None
            and not cls._crosses(wall, other)
            for other in walls
        )

    def _tee_wall(self, wall: WallData, walls: List[WallData], point: Point) -> Optional[WallData]:
        # check the centre of the wall's end face along `other` so a wall whose outer face merely grazes
        # another wall's end (without overlapping its band) is not falsely trimmed as a mutual T-joint
        mid = Vector2D.add(point, Vector2D.scale(wall.normal, wall.thickness / 2.0 - wall.shift))
        for other in walls:
            if other is wall or not self._crosses(wall, other):
                continue
            if not self._inside_depth(other, point):
                continue
            along = Vector2D.dot(Vector2D.sub(mid, other.start), other.direction)
            if -TOLERANCE <= along <= other.length + TOLERANCE:
                return other
            neighbour = other.neighbours[along > other.length]
            if neighbour is not None and self._inside_depth(neighbour, mid):
                return other
        return None

    @staticmethod
    def _resolve_mutual_tees(walls: List[WallData]) -> None:
        # if two walls mutually T-join each other, both would trim back and leave a hole at the corner;
        # let the higher-priority wall (exterior over interior, else thicker, else earlier) run through
        for idx, wall in enumerate(walls):
            for at_end in (False, True):
                other = wall.tees[at_end]
                if other is None:
                    continue
                other_end = next((e for e in (False, True) if other.tees[e] is wall), None)
                if other_end is None:
                    continue
                wall_prio = (wall.is_exterior, wall.thickness, -idx)
                other_prio = (other.is_exterior, other.thickness, -walls.index(other))
                if wall_prio >= other_prio:
                    wall.tees[at_end] = None
                else:
                    other.tees[other_end] = None

    @staticmethod
    def _has_attached_tee(wall: WallData, walls: List[WallData], at_end: bool) -> bool:
        end_u = wall.length if at_end else 0.0
        for other in walls:
            for other_end in (False, True):
                if other.tees[other_end] is wall:
                    pt = other.end if other_end else other.start
                    u = Vector2D.dot(Vector2D.sub(pt, wall.start), wall.direction)
                    if abs(u - end_u) <= wall.thickness + TOLERANCE:
                        return True
        return False

    @staticmethod
    def _inside_depth(wall: WallData, point: Point) -> bool:
        across = Vector2D.dot(Vector2D.sub(point, wall.start), wall.normal) + wall.shift
        return -TOLERANCE <= across <= wall.thickness + TOLERANCE
