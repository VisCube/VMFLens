from collections import Counter
from statistics import fmean

from .models import VMF, Entity, Output, Solid, Vertex, World
from .stats import _iter_entities, _iter_map_solids, _iter_solids


_NODRAW = {"tools/toolsnodraw", "tools/toolsnodraw_portal"}


def find_nodraw_brushes(vmf: VMF) -> list[tuple[World | Entity, Solid]]:
    owners: list[World | Entity] = [vmf.world, *_iter_entities(vmf)]
    return [
        (owner, solid)
        for owner in owners
        for solid in _iter_solids(owner)
        if solid.sides and all(_is_nodraw(side.material) for side in solid.sides)
    ]


def find_output_problems(vmf: VMF) -> list[tuple[Entity, Output]]:
    return [
        (entity, output)
        for entity in _iter_entities(vmf)
        for output in entity.connections.outputs
        if "!" not in output.target and not entity_exists(output.target, vmf)
    ]


def find_missing_parents(vmf: VMF) -> list[tuple[Entity, str]]:
    missing = []
    for entity in _iter_entities(vmf):
        parent = entity.properties.get("parentname", "").split(",", 1)[0].strip()
        if parent and "!" not in parent and not entity_exists(parent, vmf):
            missing.append((entity, parent))
    return missing


def find_overlays_with_missing_sides(vmf: VMF) -> list[tuple[Entity, list[int]]]:
    side_ids = {side.id for solid in _iter_map_solids(vmf) for side in solid.sides}
    overlays = []
    for entity in _iter_entities(vmf):
        if entity.classname.casefold() != "info_overlay":
            continue

        missing: set[int] = set()
        for value in entity.properties.get("sides", "").split():
            try:
                side_id = int(value)
            except ValueError:
                continue
            if side_id not in side_ids:
                missing.add(side_id)
        if missing:
            overlays.append((entity, sorted(missing)))
    return overlays


def find_duplicate_ids(vmf: VMF) -> dict[str, list[int]]:
    solids = list(_iter_map_solids(vmf))
    counts = {
        "entities": Counter(entity.id for entity in _iter_entities(vmf)),
        "brushes": Counter(solid.id for solid in solids),
        "sides": Counter(side.id for solid in solids for side in solid.sides),
    }
    return {
        kind: sorted(object_id for object_id, count in ids.items() if count > 1)
        for kind, ids in counts.items()
    }


def brush_position(solid: Solid) -> Vertex:
    points = [point for side in solid.sides for point in side.plane.points]
    x, y, z = map(fmean, zip(*points))
    return x, y, z


def entity_exists(target: str, vmf: VMF) -> bool:
    target = target.casefold()
    prefix, wildcard, _ = target.partition("*")

    for entity in _iter_entities(vmf):
        name = entity.properties.get("targetname")
        if not name:
            continue

        name = name.casefold()
        if name == target or (wildcard and name.startswith(prefix)):
            return True

    return False


def _is_nodraw(material: str) -> bool:
    path = material.replace("\\", "/").casefold()
    return path.removeprefix("materials/").removesuffix(".vmt") in _NODRAW
