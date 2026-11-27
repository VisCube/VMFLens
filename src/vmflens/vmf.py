import re
from collections.abc import Callable, Iterator, Sequence
from typing import TypeVar, cast, overload

from . import models
from .parser import KeyValue


_T = TypeVar("_T")
_Scalar = TypeVar("_Scalar", str, bool, int, float)
_PLANE = re.compile(r"\(([^()\[\]]*)\)\s*" * 3)
_UV_AXIS = re.compile(r"\[([^\[\]]*)]\s*(\S+)")


def parse(entries: list[KeyValue]) -> models.VMF:
    result = _group_entries(entries)

    if "world" not in result:
        raise ValueError("Отсутствует блок 'world'")
    if "cordon" in result and "cordons" in result:
        raise ValueError("Блоки 'cordon' и 'cordons' взаимоисключающие")

    return models.VMF(
        version_info=_parse_optional(parse_version_info, result.get("versioninfo")),
        visgroups=parse_visgroups(_merge_blocks("visgroups", result.get("visgroups", []))),
        view_settings=_parse_optional(parse_view_settings, result.get("viewsettings")),
        world=parse_world(_merge_blocks("world", result["world"])),
        entities=parse_all(parse_entity, result.get("entity", [])),
        hidden=parse_all(parse_hidden_entity, result.get("hidden", [])),
        cameras=_parse_optional(parse_cameras, result.get("cameras")),
        cordon=(
            parse_cordons(result["cordons"][-1])
            if "cordons" in result else _parse_optional(parse_cordon, result.get("cordon"))
        ),
    )


def parse_version_info(entry: KeyValue) -> models.VersionInfo:
    result = _group_entries(_check_block(entry))
    return models.VersionInfo(
        editor_version=_optional_value(result.get("editorversion"), int),
        editor_build=_optional_value(result.get("editorbuild"), int),
        map_version=_optional_value(result.get("mapversion"), int),
        format_version=_optional_value(result.get("formatversion"), int),
        prefab=_optional_value(result.get("prefab"), bool),
    )


def parse_visgroups(entry: KeyValue) -> models.VisGroups:
    result = _group_entries(_check_block(entry))
    return models.VisGroups(
        visgroups=parse_all(parse_visgroup, result.get("visgroup", []))
    )


def parse_visgroup(entry: KeyValue) -> models.VisGroup:
    result = _group_entries(_check_block(entry))
    color = _parse_color(result["color"])
    return models.VisGroup(
        name=check_value(result["name"]),
        visgroup_id=check_value(result["visgroupid"], int),
        color=color,
        visgroups=parse_all(parse_visgroup, result.get("visgroup", [])),
    )


def parse_view_settings(entry: KeyValue) -> models.ViewSettings:
    result = _group_entries(_check_block(entry))
    return models.ViewSettings(
        snap_to_grid=_optional_value(result.get("bsnaptogrid"), bool),
        show_grid=_optional_value(result.get("bshowgrid"), bool),
        show_logical_grid=_optional_value(result.get("bshowlogicalgrid"), bool),
        grid_spacing=_optional_value(result.get("ngridspacing"), int),
        show_3d_grid=_optional_value(result.get("bshow3dgrid"), bool),
    )


def parse_world(entry: KeyValue) -> models.World:
    result = _group_entries(_check_block(entry))
    return models.World(
        id=check_value(result.pop("id"), int),
        map_version=_optional_value(result.pop("mapversion", None), str),
        classname=check_allowed(result.pop("classname"), ["worldspawn"]),
        sky_name=check_value(result.pop("skyname")),
        solids=parse_all(parse_solid, _pop_blocks(result, "solid")),
        hidden=parse_all(parse_hidden_solid, _pop_blocks(result, "hidden")),
        groups=parse_all(parse_group, _pop_blocks(result, "group")),
        properties={key: check_value(items) for key, items in result.items()},
    )


def parse_solid(entry: KeyValue) -> models.Solid:
    result = _group_entries(_check_block(entry))
    return models.Solid(
        id=check_value(result["id"], int),
        sides=parse_all(parse_side, result.get("side", [])),
        editor=_parse_optional(parse_editor, result.get("editor")),
    )


def parse_side(entry: KeyValue) -> models.Side:
    result = _group_entries(_check_block(entry))
    return models.Side(
        id=check_value(result["id"], int),
        plane=parse_plane(result["plane"][-1]),
        material=check_value(result["material"]),
        uaxis=parse_uv_axis(result["uaxis"][-1]),
        vaxis=parse_uv_axis(result["vaxis"][-1]),
        rotation=_optional_value(result.get("rotation"), float),
        lightmap_scale=check_value(result["lightmapscale"], int),
        smoothing_groups=check_value(result["smoothing_groups"], int),
        contents=_optional_value(result.get("contents"), int),
        flags=_optional_value(result.get("flags"), int),
        dispinfo=_parse_optional(parse_disp_info, result.get("dispinfo")),
    )


def parse_plane(entry: KeyValue) -> models.Plane:
    value = check_value([entry]).strip()
    match = _PLANE.fullmatch(value)

    if match is None:
        raise ValueError(f"{entry.key!r}: ожидались три точки")

    first, second, third = map(_parse_vertex, match.groups())
    return models.Plane(points=(first, second, third))


def parse_uv_axis(entry: KeyValue) -> models.UVAxis:
    value = check_value([entry]).strip()
    match = _UV_AXIS.fullmatch(value)

    if match is None:
        raise ValueError(f"{entry.key!r}: ожидалась ось")

    axis, scale = match.groups()
    x, y, z, translation = map(float, axis.split())

    return models.UVAxis(direction=(x, y, z), translation=translation, scale=float(scale))


def parse_disp_info(entry: KeyValue) -> models.DispInfo:
    result = _group_entries(_check_block(entry))
    power = check_value(result["power"], int) if "power" in result else 4
    if power not in (2, 3, 4):
        raise ValueError(f"{entry.key!r}: power должен быть равен 2, 3 или 4")

    dispinfo = models.DispInfo(
        power=power,
        start_position=_parse_vertex(check_value(result["startposition"])),
        elevation=check_value(result["elevation"], float),
        subdiv=check_value(result["subdiv"], bool),
        flags=_optional_value(result.get("flags"), int),
        uaxis=_parse_vertex(check_value(result["uaxis"])) if "uaxis" in result else None,
        vaxis=_parse_vertex(check_value(result["vaxis"])) if "vaxis" in result else None,
        mintess=_optional_value(result.get("mintess"), int),
        smooth=_optional_value(result.get("smooth"), float),
        normals=parse_normals(result["normals"][-1]),
        distances=parse_distances(result["distances"][-1]),
        offsets=_parse_optional(parse_offsets, result.get("offsets")),
        offset_normals=_parse_optional(parse_offset_normals, result.get("offset_normals")),
        alphas=parse_alphas(result["alphas"][-1]),
        triangle_tags=parse_triangle_tags(result["triangle_tags"][-1]),
        allowed_verts=parse_allowed_verts(result["allowed_verts"][-1]),
    )
    _check_disp_rows(dispinfo)
    return dispinfo


def parse_normals(entry: KeyValue) -> models.Normals:
    return models.Normals(rows=_parse_vector_rows(entry))


def parse_distances(entry: KeyValue) -> models.Distances:
    return models.Distances(rows=_parse_float_rows(entry))


def parse_offsets(entry: KeyValue) -> models.Offsets:
    return models.Offsets(rows=_parse_vector_rows(entry))


def parse_offset_normals(entry: KeyValue) -> models.OffsetNormals:
    return models.OffsetNormals(rows=_parse_vector_rows(entry))


def parse_alphas(entry: KeyValue) -> models.Alphas:
    return models.Alphas(rows=_parse_float_rows(entry))


def parse_triangle_tags(entry: KeyValue) -> models.TriangleTags:
    rows = []
    for key, components in _parse_rows(entry):
        if len(components) % 2:
            raise ValueError(f"{key!r}: ожидались пары тегов треугольников")
        values = [_parse_int(key, component) for component in components]
        rows.append(list(zip(values[::2], values[1::2])))
    return models.TriangleTags(rows=rows)


def parse_allowed_verts(entry: KeyValue) -> models.AllowedVerts:
    result = _group_entries(_check_block(entry))

    items = result.get("10")
    if items is None:
        raise ValueError(f"{entry.key!r}: ожидалось поле '10'")
    components = check_value(items).split()
    if len(components) != 10:
        raise ValueError(f"{entry.key!r}: ожидались десять масок вершин")

    masks = tuple(_parse_int("10", component) for component in components)
    return models.AllowedVerts(
        masks=cast(tuple[int, int, int, int, int, int, int, int, int, int], masks)
    )


def parse_editor(entry: KeyValue) -> models.Editor:
    result = _group_entries(_check_block(entry))

    logical_pos = None
    if "logicalpos" in result:
        value = check_value(result["logicalpos"]).strip()
        if value.startswith("[") and value.endswith("]"):
            value = value[1:-1]
        x, y = map(float, value.split())
        logical_pos = (x, y)

    return models.Editor(
        color=_parse_color(result["color"]) if "color" in result else None,
        visgroup_ids=[check_value([item], int) for item in result.get("visgroupid", [])],
        group_id=_optional_value(result.get("groupid"), int),
        visgroup_shown=_optional_value(result.get("visgroupshown"), bool),
        visgroup_auto_shown=_optional_value(result.get("visgroupautoshown"), bool),
        comments=_optional_value(result.get("comments"), str),
        logical_pos=logical_pos,
    )


def parse_group(entry: KeyValue) -> models.Group:
    result = _group_entries(_check_block(entry))
    return models.Group(
        id=check_value(result["id"], int),
        editor=parse_editor(result["editor"][-1]),
    )


def parse_hidden_solid(entry: KeyValue) -> models.HiddenSolid:
    result = _group_entries(_check_block(entry))
    return models.HiddenSolid(items=parse_all(parse_solid, result.get("solid", [])))


def parse_hidden_entity(entry: KeyValue) -> models.HiddenEntity:
    result = _group_entries(_check_block(entry))
    return models.HiddenEntity(items=parse_all(parse_entity, result.get("entity", [])))


def parse_entity(entry: KeyValue) -> models.Entity:
    result = _group_entries(_check_block(entry))
    connections = _pop_blocks(result, "connections")
    solids = _pop_blocks(result, "solid")
    hidden = _pop_blocks(result, "hidden")
    spawn_flags = result.pop("spawnflags", [])
    origin = result.pop("origin", [])
    editor = _pop_blocks(result, "editor")
    overlay_transition = _pop_blocks(result, "overlaytransition")
    return models.Entity(
        id=check_value(result.pop("id"), int),
        classname=check_value(result.pop("classname")),
        spawn_flags=check_value(spawn_flags, int) if spawn_flags else 0,
        connections=(
            parse_connections(connections[-1]) if connections else models.Connections(outputs=[])
        ),
        solids=parse_all(parse_solid, solids),
        hidden=parse_all(parse_hidden_solid, hidden),
        origin=_parse_vertex(check_value(origin)) if origin else None,
        editor=_parse_optional(parse_editor, editor),
        overlay_transition=(
            parse_overlay_transition(overlay_transition[-1])
            if overlay_transition else models.OverlayTransition(overlays=[])
        ),
        properties={key: check_value(items) for key, items in result.items()},
    )


def parse_connections(entry: KeyValue) -> models.Connections:
    return models.Connections(outputs=parse_all(parse_output, _check_block(entry)))


def parse_output(entry: KeyValue) -> models.Output:
    value = check_value([entry])
    separator = "\x1b" if "\x1b" in value else ","
    fields = value.split(separator)
    if len(fields) == 4:
        fields.append("")
    if len(fields) < 5:
        raise ValueError(f"{entry.key!r}: неверный формат выхода сущности")

    target, input_name, *parameter, delay, times_to_fire = fields
    return models.Output(
        name=entry.key,
        target=target,
        input=input_name,
        parameter=separator.join(parameter),
        delay=float(delay),
        times_to_fire=_parse_int(entry.key, times_to_fire) if times_to_fire else 1,
    )


def parse_overlay_transition(entry: KeyValue) -> models.OverlayTransition:
    result = _group_entries(_check_block(entry))
    return models.OverlayTransition(
        overlays=parse_all(parse_overlay_data, result.get("overlaydata", []))
    )


def parse_overlay_data(entry: KeyValue) -> models.OverlayData:
    result = _group_entries(_check_block(entry))
    return models.OverlayData(
        material=check_value(result["material"]),
        start_u=check_value(result["startu"], float),
        end_u=check_value(result["endu"], float),
        start_v=check_value(result["startv"], float),
        end_v=check_value(result["endv"], float),
        basis_origin=_parse_vertex(check_value(result["basisorigin"])),
        basis_u=_parse_vertex(check_value(result["basisu"])),
        basis_v=_parse_vertex(check_value(result["basisv"])),
        basis_normal=_parse_vertex(check_value(result["basisnormal"])),
        uv0=_parse_vertex(check_value(result["uv0"])),
        uv1=_parse_vertex(check_value(result["uv1"])),
        uv2=_parse_vertex(check_value(result["uv2"])),
        uv3=_parse_vertex(check_value(result["uv3"])),
        sides=[_parse_int("sides", side) for side in check_value(result["sides"]).split()],
    )


def parse_cameras(entry: KeyValue) -> models.Cameras:
    result = _group_entries(_check_block(entry))
    return models.Cameras(
        active_camera=check_value(result["activecamera"], int),
        cameras=parse_all(parse_camera, result.get("camera", [])),
    )


def parse_camera(entry: KeyValue) -> models.Camera:
    result = _group_entries(_check_block(entry))
    return models.Camera(
        position=_parse_vertex(check_value(result["position"])),
        look=_parse_vertex(check_value(result["look"])),
    )


def parse_cordon(entry: KeyValue) -> models.Cordon:
    result = _group_entries(_check_block(entry))
    return models.Cordon(
        mins=_parse_vertex(check_value(result["mins"])),
        maxs=_parse_vertex(check_value(result["maxs"])),
        active=check_value(result["active"], bool),
    )


def parse_cordons(entry: KeyValue) -> models.Cordons:
    result = _group_entries(_check_block(entry))
    return models.Cordons(
        active=check_value(result["active"], bool),
        cordons=parse_all(parse_named_cordon, result.get("cordon", [])),
    )


def parse_named_cordon(entry: KeyValue) -> models.NamedCordon:
    result = _group_entries(_check_block(entry))
    return models.NamedCordon(
        name=check_value(result["name"]),
        active=check_value(result["active"], bool),
        boxes=parse_all(parse_box, result.get("box", [])),
    )


def parse_box(entry: KeyValue) -> models.Box:
    result = _group_entries(_check_block(entry))
    return models.Box(
        mins=_parse_vertex(check_value(result["mins"])),
        maxs=_parse_vertex(check_value(result["maxs"])),
    )


def parse_all(parser: Callable[[KeyValue], _T], entries: list[KeyValue]) -> list[_T]:
    return [parser(entry) for entry in entries]


def _group_entries(entries: list[KeyValue]) -> dict[str, list[KeyValue]]:
    result: dict[str, list[KeyValue]] = {}
    for entry in entries:
        key = entry.key.casefold()
        result.setdefault(key, []).append(entry)
    return result


@overload
def check_value(items: list[KeyValue]) -> str:
    ...


@overload
def check_value(items: list[KeyValue], value_type: type[_Scalar]) -> _Scalar:
    ...


def check_value(
    items: list[KeyValue], value_type: type[object] = str
) -> str | bool | int | float:
    item = items[-1]
    key, value = item.key, item.value

    if not isinstance(value, str):
        raise ValueError(f"{key!r}: ожидалась строка, получено {value!r}")

    if value_type is bool:
        if value not in ("0", "1"):
            raise ValueError(f"{key!r}: ожидалось '0' или '1', получено {value!r}")
        return value == "1"

    if value_type is int:
        return _parse_int(key, value)

    if value_type is float:
        return float(value)

    return value


def _parse_int(key: str, value: str) -> int:
    text = value.strip()
    digits = text[1:] if text.startswith(("+", "-")) else text
    if not digits.isdecimal():
        raise ValueError(f"{key!r}: ожидалось целое число, получено {value!r}")
    return int(text)


def _check_block(entry: KeyValue) -> list[KeyValue]:
    if isinstance(entry.value, str):
        raise ValueError(f"Поле {entry.key!r} должно быть блоком")
    return entry.value


def _parse_vertex(value: str) -> models.Vertex:
    value = value.strip()
    if (value[:1], value[-1:]) in (("[", "]"), ("(", ")")):
        value = value[1:-1]
    x, y, z = map(float, value.split())
    return x, y, z


def check_allowed(items: list[KeyValue], allowed: list[str]) -> str:
    value = check_value(items)
    if value.casefold() not in [option.casefold() for option in allowed]:
        raise ValueError(f"{items[-1].key!r}: ожидалось {allowed}, получено {value!r}")
    return value


def _parse_rows(entry: KeyValue) -> Iterator[tuple[str, list[str]]]:
    result = _group_entries(_check_block(entry))
    for row_index in range(len(result)):
        key = f"row{row_index}"
        items = result.get(key)
        if items is None:
            raise ValueError(f"{entry.key!r}: ожидалась строка {key!r}")

        components = check_value(items).split()
        if not components:
            raise ValueError(f"{items[-1].key!r}: ожидались значения")
        yield items[-1].key, components


def _parse_vector_rows(entry: KeyValue) -> list[list[models.Vertex]]:
    rows: list[list[models.Vertex]] = []
    for key, components in _parse_rows(entry):
        if len(components) % 3:
            raise ValueError(f"{key!r}: ожидались тройки координат")
        values = list(map(float, components))
        rows.append(list(zip(values[::3], values[1::3], values[2::3])))
    return rows


def _parse_color(items: list[KeyValue]) -> models.Color:
    red, green, blue = map(int, check_value(items).split())
    if not all(0 <= channel <= 255 for channel in (red, green, blue)):
        raise ValueError(f"{items[-1].key!r}: неверный формат RGB")
    return red, green, blue


def _parse_float_rows(entry: KeyValue) -> list[list[float]]:
    return [list(map(float, components)) for _, components in _parse_rows(entry)]


def _parse_optional(
    parser: Callable[[KeyValue], _T], entries: list[KeyValue] | None
) -> _T | None:
    return parser(entries[-1]) if entries else None


def _optional_value(items: list[KeyValue] | None, value_type: type[_Scalar]) -> _Scalar | None:
    return check_value(items, value_type) if items else None


def _merge_blocks(key: str, entries: list[KeyValue]) -> KeyValue:
    if len(entries) == 1:
        return entries[0]
    return KeyValue(key, [item for entry in entries for item in _check_block(entry)])


def _check_disp_rows(dispinfo: models.DispInfo) -> None:
    cells = 1 << dispinfo.power
    vertex_grids = (
        ("normals", dispinfo.normals),
        ("distances", dispinfo.distances),
        ("offsets", dispinfo.offsets),
        ("offset_normals", dispinfo.offset_normals),
        ("alphas", dispinfo.alphas),
    )
    for key, grid in vertex_grids:
        if grid is not None:
            _check_grid_size(key, grid.rows, cells + 1)
    _check_grid_size("triangle_tags", dispinfo.triangle_tags.rows, cells)


def _check_grid_size(key: str, rows: Sequence[Sequence[object]], size: int) -> None:
    if rows and (len(rows) != size or any(len(row) != size for row in rows)):
        raise ValueError(f"{key!r}: ожидалась сетка {size}×{size}")


def _pop_blocks(entries: dict[str, list[KeyValue]], key: str) -> list[KeyValue]:
    items = entries.pop(key, [])
    properties = [item for item in items if isinstance(item.value, str)]
    if properties:
        entries[key] = properties
    return [item for item in items if isinstance(item.value, list)]
