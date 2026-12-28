from __future__ import annotations

import argparse
from collections.abc import Iterable
from dataclasses import dataclass
from types import UnionType
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel as PBM
from pydantic.fields import FieldInfo

from sending_app.core.config import AppSettings, load_app_settings
from sending_app.main_dump_service import MainDumpService


@dataclass(frozen=True)
class ArgSpec:
    arg_name: str
    dest: str
    path: tuple[str, ...]
    field: FieldInfo


def _unwrap_optional(ann: Any) -> Any:
    """DBDataSchema | None -> DBDataSchema; T -> T."""
    origin = get_origin(ann)
    if origin in (Union, UnionType):
        args = [a for a in get_args(ann) if a is not type(None)]
        if len(args) == 1:
            return args[0]
    return ann


def iter_leaf_fields(model, prefix=()):
    model = _unwrap_optional(model)
    if not (isinstance(model, type) and issubclass(model, PBM)):
        raise TypeError(
            f"iter_leaf_fields expects pydantic model, got {model!r}"
        )
    for name, info in model.model_fields.items():
        path = prefix + (name,)
        ann = _unwrap_optional(info.annotation)
        if isinstance(ann, type) and issubclass(ann, PBM):
            yield from iter_leaf_fields(ann, path)
        else:
            yield path, info


def _path_to_flag(path: tuple[str, ...]) -> str:
    """('yadisk', 'proxy', 'host') -> '--yadisk_proxy__host'"""
    return (
        "--" + path[0] + "_" + "__".join(path[1:])
        if len(path) > 1
        else "--" + path[0]
    )


def _path_to_dest(path: tuple[str, ...]) -> str:
    return path[0] + "_" + "__".join(path[1:]) if len(path) > 1 else path[0]


def add_common_args(
    parser: argparse.ArgumentParser,
    model: type[PBM],
    *,
    exclude: set[str] = frozenset(),
    group_title: str = "общие настройки",
) -> None:
    """Добавляет опции для полей модели без флага включения.

    Имена: --<field> для верхнего уровня, --<field>__<nested> для вложенных.
    """
    group = parser.add_argument_group(title=group_title)
    for path, info in iter_leaf_fields(model):
        if path[0] in exclude:
            continue
        group.add_argument(
            _path_to_flag(path),
            dest=_path_to_dest(path),
            default=argparse.SUPPRESS,
            help=info.description or "",
            metavar="VALUE",
            type=str,
        )


def add_service_args(
    parser: argparse.ArgumentParser,
    service_name,
    model,
    *,
    group_title: str | None = None,
):
    """Создаёт subparser --<service_name> с флагами --<service>_<field>."""
    group = parser.add_argument_group(
        title=group_title or f"сервис {service_name}",
        description=f"Флаг --{service_name} включает сервис; "
        f"остальные опции переопределяют его настройки.",
    )
    group.add_argument(
        f"--{service_name}",
        dest=f"use_{service_name}",
        action="store_true",
        default=False,
        help=f"Использовать сервис '{service_name}'",
    )
    for path, info in iter_leaf_fields(model, (service_name,)):
        group.add_argument(
            _path_to_flag(path),
            dest=_path_to_dest(path),
            default=argparse.SUPPRESS,
            help=info.description or "",
            metavar="VALUE",
            type=str,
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
        section = model.model_fields.get(service)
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


def collect_common_overrides(
    args: argparse.Namespace,
    model: type[PBM],
    *,
    exclude: set[str] = frozenset(),
) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    for path, _info in iter_leaf_fields(model):
        if path[0] in exclude:
            continue
        dest = _path_to_dest(path)
        if hasattr(args, dest):
            _set_nested(overrides, path, getattr(args, dest))
    return overrides


def _set_nested(
    target: dict[str, Any], path: tuple[str, ...], value: Any
) -> None:
    cur = target
    for key in path[:-1]:
        cur = cur.setdefault(key, {})
    cur[path[-1]] = value


def _deep_merge(a: dict, b: dict) -> dict:
    result = dict(a)
    for k, v in b.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def build_settings(
    args: argparse.Namespace, selected: list[str]
) -> AppSettings:
    base = load_app_settings(env=args.env, env_file=args.env_file)

    data = base.model_dump()
    data = _deep_merge(
        data,
        collect_common_overrides(
            args, AppSettings, exclude=set(MainDumpService._services)
        ),
    )
    data = _deep_merge(data, collect_overrides(args, AppSettings, selected))

    filtered = {
        k: v for k, v in data.items() if k == "db_data" or k in selected
    }
    return AppSettings.model_validate(filtered)


def selected_services(
    args: argparse.Namespace,
    services: Iterable[str],
) -> list[str]:
    return [s for s in services if getattr(args, f"use_{s}", False)]
