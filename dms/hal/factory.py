"""HAL factory — returns platform-appropriate implementations.

All hardware-specific imports are lazy (inside if-branches) to avoid
import failures on platforms that don't have the required libraries.
"""

from __future__ import annotations

from dataclasses import dataclass

from dms.hal.camera.base import CameraSource
from dms.hal.sound.base import SoundPlayer
from dms.hal.system_info.base import SystemInfo


@dataclass
class Platform:
    """Container for all HAL component implementations."""

    camera: CameraSource
    sound: SoundPlayer
    system_info: SystemInfo


def get_platform() -> Platform:
    """Create and return the correct HAL implementations for the current platform.

    Platform is determined by DMSSettings.platform, which can be overridden
    by the DMS_PLATFORM environment variable.
    """
    from dms.config import get_settings

    platform = get_settings().platform

    if platform == "desktop":
        from dms.hal.camera.desktop import DesktopCamera
        from dms.hal.sound.desktop import DesktopSoundPlayer
        from dms.hal.system_info.desktop import DesktopSystemInfo

        return Platform(
            camera=DesktopCamera(),
            sound=DesktopSoundPlayer(),
            system_info=DesktopSystemInfo(),
        )

    if platform == "file":
        from dms.hal.camera.video_file import VideoFileSource
        from dms.hal.sound.desktop import DesktopSoundPlayer
        from dms.hal.system_info.desktop import DesktopSystemInfo

        return Platform(
            camera=VideoFileSource(),
            sound=DesktopSoundPlayer(),
            system_info=DesktopSystemInfo(),
        )

    if platform == "pi4":
        from dms.hal.camera.edge_pi import PiCamera
        from dms.hal.sound.edge import EdgeSoundPlayer
        from dms.hal.system_info.edge import EdgeSystemInfo

        return Platform(
            camera=PiCamera(),
            sound=EdgeSoundPlayer(),
            system_info=EdgeSystemInfo(),
        )

    if platform == "jetson":
        from dms.hal.camera.edge_jetson import JetsonCamera
        from dms.hal.sound.edge import EdgeSoundPlayer
        from dms.hal.system_info.edge import EdgeSystemInfo

        return Platform(
            camera=JetsonCamera(),
            sound=EdgeSoundPlayer(),
            system_info=EdgeSystemInfo(),
        )

    raise ValueError(f"Unknown platform: {platform!r}")
