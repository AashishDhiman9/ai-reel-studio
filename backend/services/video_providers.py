"""Optional provider contract for a future external video service.

The default provider is intentionally disabled. The production renderer remains
local Remotion, and this module makes no network or billing calls.
"""

from dataclasses import dataclass
from typing import Protocol

from config import VIDEO_PROVIDER


class VideoProvider(Protocol):
    name: str
    enabled: bool

    def describe(self) -> dict[str, str | bool]: ...


@dataclass(frozen=True)
class DisabledVideoProvider:
    name: str = "none"
    enabled: bool = False

    def describe(self) -> dict[str, str | bool]:
        return {"name": self.name, "enabled": False, "message": "Optional video providers are disabled; Remotion renders locally."}


def get_video_provider() -> VideoProvider:
    """Return a provider implementation without enabling any cloud service."""
    if VIDEO_PROVIDER not in {"", "disabled", "none", "local"}:
        # Provider names are reserved for future adapters. They remain disabled
        # until an explicit implementation and configuration are added.
        return DisabledVideoProvider(name=VIDEO_PROVIDER)
    return DisabledVideoProvider()

