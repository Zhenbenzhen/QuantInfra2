from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProviderPaths:
    """Filesystem locations used by this platform."""

    project_root: Path
    qlib_source: Path
    qlib_provider_uri: Path
    runs_dir: Path

    def as_dict(self) -> dict[str, str]:
        return {key: str(value) for key, value in asdict(self).items()}


def default_provider_paths(project_root: Path | None = None) -> ProviderPaths:
    root = (project_root or Path(__file__).resolve().parents[1]).resolve()
    workspace = root.parent
    return ProviderPaths(
        project_root=root,
        qlib_source=(workspace / "qlib-src").resolve(),
        qlib_provider_uri=(workspace / "qlib_data" / "cn_data").resolve(),
        runs_dir=(root / "runs").resolve(),
    )
