from __future__ import annotations

import argparse
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel as PBM
from pydantic.fields import FieldInfo

from sending_app.core.config import AppSettings, load_app_settings


@dataclass(frozen=True)
class ArgSpec:
    arg_name: str
    dest: str
    path: tuple[str, ...]
    field: FieldInfo


def iter_leaf_fields(
    model: type[PBM], prefix: tuple[str, ...] = ()
) -> Iterable[tuple[tuple[str, ...], FieldInfo]]:
    """Рекурсивно обходит модель, возвращая (путь, FieldInfo) для листовых полей."""
    for name, info in model.model_fields.items():
        path = prefix + (name,)
        # вложенная pydantic-модель?
        ann = info.annotation
        if isinstance(ann, type) and issubclass(ann, PBM):
            yield from iter_leaf_fields(ann, path)
        else:
            yield path, info


def _is_secret(field: FieldInfo) -> bool:
    extra = field.json_schema_extra or {}
    return bool(extra.get("cli_secret")) or str(field.annotation).startswith(
        "pydantic.types.SecretStr"
    )


def _arg_type(field: FieldInfo) -> type:
    ann = field.annotation
    # SecretStr, Path, str — все парсим как строку; pydantic потом приведёт
    return str


def _path_to_flag(path: tuple[str, ...]) -> str:
    """('yadisk', 'proxy', 'host') -> '--yadisk_proxy__host'"""
    return (
        "--" + path[0] + "_" + "__".join(path[1:])
        if len(path) > 1
        else "--" + path[0]
    )


def _path_to_dest(path: tuple[str, ...]) -> str:
    return path[0] + "_" + "__".join(path[1:]) if len(path) > 1 else path[0]


def add_service_subparser(subparsers, service_name, model):
    parser = subparsers.add_parser(service_name, help=...)
    for path, info in iter_leaf_fields(model):
        flag = _path_to_flag(path)
        dest = _path_to_dest(path)
        parser.add_argument(
            flag,
            dest=dest,
            default=argparse.SUPPRESS,
            help=info.description or "",
            metavar="VALUE",
            type=_arg_type(info),
        )


def collect_overrides(
    args: argparse.Namespace,
    model: type[PBM],
    selected_services: list[str],
) -> dict[str, Any]:
    """Собирает вложенный словарь переопределений из Namespace.

    Учитывает только секции выбранных сервисов.
    """
    overrides: dict[str, Any] = {}
    for service in selected_services:
        section = getattr(model.model_fields, service, None)
        if section is None:
            continue
        service_overrides: dict[str, Any] = {}
        for path, _info in iter_leaf_fields(section.annotation, (service,)):
            dest = _path_to_dest(path)
            if hasattr(args, dest):
                # путь ("yadisk", "y_client_token") -> {"y_client_token": value}
                value = getattr(args, dest)
                _set_nested(service_overrides, path[1:], value)
        if service_overrides:
            overrides[service] = service_overrides
    return overrides


def _set_nested(
    target: dict[str, Any], path: tuple[str, ...], value: Any
) -> None:
    cur = target
    for key in path[:-1]:
        cur = cur.setdefault(key, {})
    cur[path[-1]] = value


def build_settings(args: argparse.Namespace) -> AppSettings:
    base = load_app_settings(env=args.env, env_file=args.env_file)
    selected = (
        list(args.services)
        if isinstance(args.services, list)
        else [args.services]
    )
    overrides = collect_overrides(args, AppSettings, selected)

    data = base.model_dump()
    for service, section in overrides.items():
        data.setdefault(service, {})
        data[service] = {**data[service], **section}

    filtered = {
        k: v for k, v in data.items() if k in selected or k == "db_data"
    }
    return AppSettings.model_validate(filtered)
