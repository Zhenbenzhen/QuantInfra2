from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DataCheckResult:
    provider_uri: Path
    exists: bool
    has_calendars: bool
    has_instruments: bool
    has_features: bool

    @property
    def ok(self) -> bool:
        return self.exists and self.has_calendars and self.has_instruments and self.has_features

    def as_dict(self) -> dict[str, object]:
        return {
            "provider_uri": str(self.provider_uri),
            "exists": self.exists,
            "has_calendars": self.has_calendars,
            "has_instruments": self.has_instruments,
            "has_features": self.has_features,
            "ok": self.ok,
        }


def check_qlib_provider(provider_uri: str | Path) -> DataCheckResult:
    path = Path(provider_uri).resolve()
    return DataCheckResult(
        provider_uri=path,
        exists=path.exists(),
        has_calendars=(path / "calendars").is_dir(),
        has_instruments=(path / "instruments").is_dir(),
        has_features=(path / "features").is_dir(),
    )
