from typing import Any

from pydantic import Field


def cli_field(
    default: Any = ...,
    *,
    description: str | None = None,
    secret: bool = False,
    **kwargs: Any,
) -> Any:
    """Обёртка над Field с метаданными для CLI-генератора."""
    return Field(
        default=default,
        description=description,
        json_schema_extra={"cli_secret": secret},
        **kwargs,
    )
