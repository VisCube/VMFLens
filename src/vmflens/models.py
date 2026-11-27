from __future__ import annotations

from dataclasses import dataclass


Vertex = tuple[float, float, float]
Color = tuple[int, int, int]
TriangleTag = int


@dataclass
class VMF:
    version_info: VersionInfo | None
    visgroups: VisGroups
    view_settings: ViewSettings | None
    world: World
    entities: list[Entity]
    hidden: list[HiddenEntity]
    cameras: Cameras | None
    cordon: Cordon | Cordons | None


@dataclass
class VersionInfo:
    editor_version: int | None
    editor_build: int | None
    map_version: int | None
    format_version: int | None
    prefab: bool | None


@dataclass
class VisGroups:
    visgroups: list[VisGroup]


@dataclass
class VisGroup:
    name: str
    visgroup_id: int
    color: Color
    visgroups: list[VisGroup]


@dataclass
class ViewSettings:
    snap_to_grid: bool | None
    show_grid: bool | None
    show_logical_grid: bool | None
    grid_spacing: int | None
    show_3d_grid: bool | None


@dataclass
class World:
    id: int
    map_version: str | None
    classname: str
    sky_name: str
    properties: dict[str, str]
    solids: list[Solid]
    hidden: list[HiddenSolid]
    groups: list[Group]


@dataclass
class Solid:
    id: int
    sides: list[Side]
    editor: Editor | None


@dataclass
class Side:
    id: int
    plane: Plane
    material: str
    uaxis: UVAxis
    vaxis: UVAxis
    rotation: float | None
    lightmap_scale: int
    smoothing_groups: int
    contents: int | None
    flags: int | None
    dispinfo: DispInfo | None


@dataclass
class Plane:
    points: tuple[Vertex, Vertex, Vertex]


@dataclass
class UVAxis:
    direction: Vertex
    translation: float
    scale: float


@dataclass
class DispInfo:
    power: int
    start_position: Vertex
    subdiv: bool
    uaxis: Vertex | None
    vaxis: Vertex | None
    normals: Normals
    distances: Distances
    offsets: Offsets | None
    offset_normals: OffsetNormals | None
    alphas: Alphas
    triangle_tags: TriangleTags
    allowed_verts: AllowedVerts
    elevation: float
    flags: int | None
    mintess: int | None
    smooth: float | None


@dataclass
class Normals:
    rows: list[list[Vertex]]


@dataclass
class Distances:
    rows: list[list[float]]


@dataclass
class Offsets:
    rows: list[list[Vertex]]


@dataclass
class OffsetNormals:
    rows: list[list[Vertex]]


@dataclass
class Alphas:
    rows: list[list[float]]


@dataclass
class TriangleTags:
    rows: list[list[tuple[TriangleTag, TriangleTag]]]


@dataclass
class AllowedVerts:
    masks: tuple[int, int, int, int, int, int, int, int, int, int]


@dataclass
class Editor:
    color: Color | None
    visgroup_ids: list[int]
    group_id: int | None
    visgroup_shown: bool | None
    visgroup_auto_shown: bool | None
    comments: str | None
    logical_pos: tuple[float, float] | None


@dataclass
class Group:
    id: int
    editor: Editor


@dataclass
class HiddenSolid:
    items: list[Solid]


@dataclass
class HiddenEntity:
    items: list[Entity]


@dataclass
class Entity:
    id: int
    classname: str
    spawn_flags: int
    properties: dict[str, str]
    connections: Connections
    solids: list[Solid]
    hidden: list[HiddenSolid]
    origin: Vertex | None
    editor: Editor | None
    overlay_transition: OverlayTransition


@dataclass
class Connections:
    outputs: list[Output]


@dataclass
class Output:
    name: str
    target: str
    input: str
    parameter: str
    delay: float
    times_to_fire: int


@dataclass
class OverlayTransition:
    overlays: list[OverlayData]


@dataclass
class OverlayData:
    material: str
    start_u: float
    end_u: float
    start_v: float
    end_v: float
    basis_origin: Vertex
    basis_u: Vertex
    basis_v: Vertex
    basis_normal: Vertex
    uv0: Vertex
    uv1: Vertex
    uv2: Vertex
    uv3: Vertex
    sides: list[int]


@dataclass
class Cameras:
    active_camera: int
    cameras: list[Camera]


@dataclass
class Camera:
    position: Vertex
    look: Vertex


@dataclass
class Cordon:
    mins: Vertex
    maxs: Vertex
    active: bool


@dataclass
class Cordons:
    active: bool
    cordons: list[NamedCordon]


@dataclass
class NamedCordon:
    name: str
    active: bool
    boxes: list[Box]


@dataclass
class Box:
    mins: Vertex
    maxs: Vertex
