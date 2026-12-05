from argparse import ArgumentParser, ArgumentTypeError
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from itertools import chain
from pathlib import Path
from uuid import uuid4

from . import parser, vmf
from .diag import (
    brush_position,
    find_duplicate_ids,
    find_missing_parents,
    find_nodraw_brushes,
    find_output_problems,
    find_overlays_with_missing_sides,
)
from .models import VMF
from .stats import (
    MAP_LIMITS,
    entities_by_classname,
    faces_by_material,
    vmf_object_counts,
)
from .tokenizer import TokenizerError, tokenize


def format_tree(
    entries: list[parser.KeyValue], *, max_depth: int | None = None, prefix: str = ""
) -> str:
    if max_depth is not None and max_depth <= 0:
        return ""

    lines: list[str] = []
    child_depth = None if max_depth is None else max_depth - 1

    for index, entry in enumerate(entries):
        last = index == len(entries) - 1
        branch = "└── " if last else "├── "
        if isinstance(entry.value, str):
            lines.append(f'{prefix}{branch}"{entry.key}" "{entry.value!r}"')
        else:
            lines.append(f"{prefix}{branch}{entry.key}")
            child_prefix = prefix + ("    " if last else "│   ")
            children = format_tree(entry.value, max_depth=child_depth, prefix=child_prefix)
            if children:
                lines.append(children)

    return "\n".join(lines)


def format_stats(vmf: VMF, *, top_n: int | None = None) -> str:
    object_counts = vmf_object_counts(vmf)
    entity_counts = entities_by_classname(vmf)
    material_counts = faces_by_material(vmf)

    lines = ["Лимиты"]
    lines.extend(_format_table(("Показатель", "Значение", "Лимит"), [
        (name, str(object_counts[name]), str(limit)) for name, limit in MAP_LIMITS.items()
    ]))

    entities_title = "Используемые сущности" if top_n is None else f"Топ-{top_n} используемых сущностей"
    lines.extend(["", entities_title])
    lines.extend(_format_table(("Кол-во", "Класс"), [
        (str(count), classname) for classname, count in entity_counts.most_common(top_n)
    ]))

    materials_title = "Используемые материалы" if top_n is None else f"Топ-{top_n} используемых материалов"
    lines.extend(["", materials_title])
    lines.extend(_format_table(("Кол-во", "Материал"), [
        (str(count), material) for material, count in material_counts.most_common(top_n)
    ]))

    return "\n".join(lines)


def format_diagnostics(vmf: VMF) -> str:
    nodraw_rows: list[tuple[str, ...]] = []
    for _, solid in find_nodraw_brushes(vmf):
        x, y, z = brush_position(solid)
        nodraw_rows.append((str(solid.id), f"{x:.2f}", f"{y:.2f}", f"{z:.2f}"))
    nodraw = _format_section("NODRAW", ("ID", "X", "Y", "Z"), nodraw_rows)

    outputs = _format_section("Output с невалидным target", ("ID", "Событие", "Цель", "Input"), [
        (str(entity.id), output.name, repr(output.target), output.input)
        for entity, output in find_output_problems(vmf)
    ])
    parents = _format_section("Entity с невалидным parent", ("ID", "Цель"), [
        (str(entity.id), parent) for entity, parent in find_missing_parents(vmf)
    ])
    overlays = _format_section("Overlay с невалидным side", ("ID", "ID граней"), [
        (str(entity.id), ", ".join(map(str, side_ids)))
        for entity, side_ids in find_overlays_with_missing_sides(vmf)
    ])
    duplicates = _format_section("Дубли ID", ("Тип", "ID"), [
        (kind, str(object_id))
        for kind, ids in find_duplicate_ids(vmf).items()
        for object_id in ids
    ])
    return "\n\n".join((nodraw, outputs, parents, overlays, duplicates))


def _format_section(
    title: str, headings: tuple[str, ...], rows: list[tuple[str, ...]],
) -> str:
    return "\n".join([f"{title}: {len(rows)}", *_format_table(headings, rows)])


def _format_table(
    headings: tuple[str, ...],
    rows: Sequence[tuple[str, ...]],
) -> Iterator[str]:
    if not rows:
        return

    widths = [max(map(len, column)) for column in zip(headings, *rows)]
    for row in chain((headings,), rows):
        cells = [value.ljust(width) for value, width in zip(row, widths)]
        yield "  " + "  ".join(cells).rstrip()


def _nonnegative_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise ArgumentTypeError("ожидается целое число") from exc
    if number < 0:
        raise ArgumentTypeError("ожидается неотрицательное число")
    return number


@contextmanager
def _write_output(target: Path) -> Iterator:
    temp = target.with_name(f".vmflens-{uuid4().hex}.tmp")
    stream = temp.open("x", encoding="utf-8")
    try:
        with stream:
            yield stream
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> None:
    cli = ArgumentParser(prog="vmf", description="VMFLens")
    commands = cli.add_subparsers(dest="command", required=True)

    stats = commands.add_parser("stats", help="Статистика объектов на карте")
    check = commands.add_parser("check", help="Диагностика объектов на карте")
    tree = commands.add_parser("tree", help="Дерево KeyValue карты")
    report = commands.add_parser("report", help="Полный отчёт по карте")

    for command in (stats, check, tree, report):
        command.add_argument("file", type=Path, help="путь к файлу VMF")
        command.add_argument("-o", "--output", type=Path, help="сохранить результат в файл UTF-8")
    for command in (stats, report):
        command.add_argument("--top", type=_nonnegative_int, help="Максимальное число строк в каждом топе")
    tree.add_argument("-d", "--depth", type=_nonnegative_int, help="Максимальная глубина дерева")
    args = cli.parse_args(argv)

    file: Path = args.file
    try:
        source = file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        cli.exit(1, f"{file}: {error}\n")

    try:
        entries = parser.parse(tokenize(source))
        map_vmf = vmf.parse(entries)
    except (TokenizerError, parser.ParserError) as error:
        line = source.count("\n", 0, error.position) + 1
        column = error.position - source.rfind("\n", 0, error.position)
        cli.exit(1, f"{file}:{line}:{column}: {error.message}\n")
    except (ValueError, KeyError) as error:
        cli.exit(1, f"{file}: {error}\n")

    sections = []
    if args.command in ("tree", "report"):
        depth = args.depth if args.command == "tree" else None
        sections.append(format_tree(entries, max_depth=depth))
    if args.command in ("stats", "report"):
        sections.append(format_stats(map_vmf, top_n=args.top))
    if args.command in ("check", "report"):
        sections.append(f"\n{format_diagnostics(map_vmf)}")
    result = "\n".join(sections)

    output: Path | None = args.output
    if output is None:
        print(result)
        return

    try:
        target = output.resolve()
        if target == file.resolve():
            cli.exit(1, f"{output}: нельзя записать отчёт поверх исходной карты\n")
        with _write_output(target) as stream:
            stream.write(result + "\n")
    except OSError as error:
        cli.exit(1, f"{output}: {error}\n")


if __name__ == "__main__":
    main()
