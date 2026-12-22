import sys
from pathlib import Path


class PathsConfig:
    base_dir: Path

    def __init__(self):
        self.base_dir = self.resolve(
            Path(sys.executable).parent if self._is_frozen() else Path.cwd()
        )

    @staticmethod
    def _is_frozen() -> bool:
        return getattr(sys, "frozen", False)

    @classmethod
    def resolve(cls, path: Path) -> Path:
        return Path(path).expanduser().resolve()

    @classmethod
    def validate_file(cls, v: Path | str, exists_ok: bool = False) -> Path:
        if not isinstance(v, Path | str):
            raise ValueError(f"Не верный тип path: {type(v)}")
        if isinstance(v, str):
            v = Path(v.strip())
        v = v.expanduser().resolve()
        if not v.is_file() and not exists_ok:
            raise ValueError(f"Path не является существующим файлом: {v}")
        return v
