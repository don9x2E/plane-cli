# pyright: reportMissingImports=false
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import Any

import yaml
from rich.console import Console
from rich.table import Table

console = Console()


def render_table(data: Iterable[Mapping[str, Any]], columns: list[tuple[str, str]]) -> None:
    table = Table(show_header=True)
    for key, title in columns:
        table.add_column(title)

    for row in data:
        values = []
        for key, _title in columns:
            value = row.get(key)
            values.append("" if value is None else str(value))
        table.add_row(*values)

    console.print(table)


def render_json(data: Any) -> None:
    console.print_json(json.dumps(data, ensure_ascii=False, default=str))


def render_yaml(data: Any) -> None:
    payload = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, default_flow_style=False)
    console.print(payload)


def render_markdown(data: Any) -> None:
    if isinstance(data, str):
        console.print(data)
        return
    if isinstance(data, list):
        console.print("\n".join(f"- {item}" for item in data))
        return
    if isinstance(data, dict):
        lines = [f"- **{key}**: {value}" for key, value in data.items()]
        console.print("\n".join(lines))
        return
    console.print(str(data))


def render_by_format(
    output_format: str, data: Any, *, columns: list[tuple[str, str]] | None = None
) -> None:
    if output_format == "json":
        render_json(data)
        return
    if output_format == "yaml":
        render_yaml(data)
        return
    if output_format == "markdown":
        render_markdown(data)
        return
    if output_format == "table":
        if columns is None:
            raise ValueError("table 형식에는 columns 정보가 필요합니다.")
        if isinstance(data, list):
            render_table(data, columns)
            return
        raise ValueError("table 출력은 리스트 데이터만 지원합니다.")
    raise ValueError("지원하지 않는 출력 형식입니다. (table/json/yaml/markdown)")
