from pathlib import Path

import pytest

from vmflens import parser, vmf
from vmflens.diag import (
    find_duplicate_ids,
    find_missing_parents,
    find_nodraw_brushes,
    find_output_problems,
    find_overlays_with_missing_sides,
)
from vmflens.models import VMF
from vmflens.stats import faces_by_material, vmf_object_counts
from vmflens.tokenizer import TokenizerError, tokenize


SAMPLE = Path(__file__).with_name("sample.vmf")
LOCAL = Path(__file__).resolve().parents[1] / "local"


@pytest.fixture
def map_vmf() -> VMF:
    return vmf.parse(parser.parse(tokenize(SAMPLE.read_text(encoding="utf-8"))))


def test_keyvalues_preserves_repeated_keys() -> None:
    entries = parser.parse(tokenize('"key" "first" // a comment\n"key" "second"'))
    assert entries == [parser.KeyValue("key", "first"), parser.KeyValue("key", "second")]


def test_tokenizer_reports_unclosed_quote_position() -> None:
    with pytest.raises(TokenizerError, match="Не закрыта кавычка") as error:
        list(tokenize('world {\n  "id'))
    assert error.value.position == 10


def test_parser_reports_unclosed_block_position() -> None:
    with pytest.raises(parser.ParserError, match="Не закрыт блок") as error:
        parser.parse(tokenize('world { "id" "1"'))
    assert error.value.position == 6


def test_vmf_parses_geometry_and_repeated_outputs(map_vmf: VMF) -> None:
    side, = map_vmf.world.solids[0].sides
    assert side.plane.points == ((0, 0, 0), (0, 1, 0), (1, 0, 0))
    assert [output.target for output in map_vmf.entities[0].connections.outputs] == [
        "overlay", "missing",
    ]


@pytest.mark.skip(reason="Remove this decorator to check local VMF files")
@pytest.mark.parametrize(
    "filename",
    sorted(path.relative_to(LOCAL).as_posix() for path in LOCAL.rglob("*.vmf") if path.is_file()),
)
def test_local_vmf_parses(filename: str) -> None:
    source = (LOCAL / filename).read_text(encoding="utf-8-sig")
    vmf.parse(parser.parse(tokenize(source)))


def test_statistics_counts_objects_and_materials(map_vmf: VMF) -> None:
    counts = vmf_object_counts(map_vmf)
    assert (counts["nummapbrushes"], counts["nummapbrushsides"], counts["num_entities"]) == (1, 1, 2)
    assert faces_by_material(map_vmf) == {"tools/toolsnodraw": 1}


def test_diagnostics_finds_missing_output_target(map_vmf: VMF) -> None:
    assert [output.target for _, output in find_output_problems(map_vmf)] == ["missing"]


def test_diagnostics_finds_missing_overlay_side_once(map_vmf: VMF) -> None:
    assert [sides for _, sides in find_overlays_with_missing_sides(map_vmf)] == [[99]]


def test_diagnostics_finds_duplicate_entity_id(map_vmf: VMF) -> None:
    assert find_duplicate_ids(map_vmf) == {"entities": [2], "brushes": [], "sides": []}


def test_diagnostics_finds_nodraw_brush(map_vmf: VMF) -> None:
    assert [(owner.id, solid.id) for owner, solid in find_nodraw_brushes(map_vmf)] == [(1, 10)]


def test_diagnostics_finds_missing_parent_with_attachment(map_vmf: VMF) -> None:
    assert [(entity.classname, parent) for entity, parent in find_missing_parents(map_vmf)] == [
        ("logic_relay", "missing_parent"),
    ]
