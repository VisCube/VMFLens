from collections import Counter
from collections.abc import Iterator
from itertools import chain
from math import hypot, isfinite
from typing import Final

from .models import VMF, Entity, Plane, Solid, World


VBSP_LIMITS: Final[dict[str, int]] = {
    "nummapplanes": 65536,
    "nummapbrushes": 8192,
    "nummapbrushsides": 65536,
    "num_map_overlays": 512,
    "nummodels": 1024,
    "num_entities": 16384,
}
ADDITIONAL_LIMITS: Final[dict[str, int]] = {
    "env_cubemap": 1024,
    "visgroups": 128,
}
MAP_LIMITS: Final[dict[str, int]] = VBSP_LIMITS | ADDITIONAL_LIMITS

WORLD_BRUSHES = frozenset({
    "func_areaportal",
    "func_areaportalwindow",
    "func_detail",
    "func_ladder",
    "func_occluder",
})


def vmf_object_counts(vmf: VMF) -> dict[str, int]:
    entities = entities_by_classname(vmf)
    counts = {
        "nummapplanes": 2 * count_vmf_planes(vmf),
        "nummapbrushes": count_brushes(vmf),
        "nummapbrushsides": count_brush_sides(vmf),
        "num_map_overlays": entities["info_overlay"],
        "nummodels": count_brush_models(vmf),
        "num_entities": entities.total(),
        "env_cubemap": entities["env_cubemap"],
        "visgroups": count_visgroups(vmf),
    }
    return {name: counts[name] for name in MAP_LIMITS}


def entities_by_classname(vmf: VMF) -> Counter[str]:
    return Counter(entity.classname for entity in _iter_entities(vmf))


def faces_by_material(vmf: VMF) -> Counter[str]:
    return Counter(
        side.material
        for solid in _iter_map_solids(vmf)
        for side in solid.sides
    )


def count_brushes(vmf: VMF) -> int:
    return sum(1 for _ in _iter_map_solids(vmf))


def count_brush_sides(vmf: VMF) -> int:
    return sum(len(solid.sides) for solid in _iter_map_solids(vmf))


def count_brush_models(vmf: VMF) -> int:
    return 1 + sum(
        1
        for entity in _iter_entities(vmf)
        if entity.classname.casefold() not in WORLD_BRUSHES
        and any(_iter_solids(entity))
    )


def count_vmf_planes(vmf: VMF) -> int:
    planes: set[tuple[float, float, float, float]] = set()
    for solid in _iter_map_solids(vmf):
        for side in solid.sides:
            key = _plane_key(side.plane)
            if key is not None:
                planes.add(key)
    return len(planes)


def count_displacements(vmf: VMF) -> dict[str, int]:
    sides = (
        side
        for solid in _iter_map_solids(vmf)
        for side in solid.sides
    )
    count = vertices = triangles = 0
    for side in sides:
        if side.dispinfo is None:
            continue
        cells_per_axis = 2 ** side.dispinfo.power
        count += 1
        vertices += (cells_per_axis + 1) ** 2
        triangles += 2 * cells_per_axis ** 2
    return {"dispinfos": count, "disp_verts": vertices, "disp_tris": triangles}


def count_visgroups(vmf: VMF) -> int:
    pending = vmf.visgroups.visgroups.copy()
    count = 0
    while pending:
        group = pending.pop()
        pending.extend(group.visgroups)
        count += 1
    return count


def _iter_entities(vmf: VMF) -> Iterator[Entity]:
    yield from vmf.entities
    for group in vmf.hidden:
        yield from group.items


def _iter_map_solids(vmf: VMF) -> Iterator[Solid]:
    world_solids = _iter_solids(vmf.world)
    entity_solids = (
        solid
        for entity in _iter_entities(vmf)
        for solid in _iter_solids(entity)
    )
    return chain(world_solids, entity_solids)


def _iter_solids(owner: World | Entity) -> Iterator[Solid]:
    yield from owner.solids
    for group in owner.hidden:
        yield from group.items


def _plane_key(plane: Plane) -> tuple[float, float, float, float] | None:
    a, b, c = plane.points
    ux, uy, uz = (end - start for start, end in zip(a, b))
    vx, vy, vz = (end - start for start, end in zip(a, c))
    x = uy * vz - uz * vy
    y = uz * vx - ux * vz
    z = ux * vy - uy * vx

    length = hypot(x, y, z)
    if not length or not isfinite(length):
        return None

    nx, ny, nz = x / length, y / length, z / length
    distance = nx * a[0] + ny * a[1] + nz * a[2]
    if not isfinite(distance):
        return None

    nx, ny, nz = round(nx, 5), round(ny, 5), round(nz, 5)
    distance = round(distance, 2)
    return min((nx, ny, nz, distance), (-nx, -ny, -nz, -distance))
