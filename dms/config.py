"""Configuration loader for DMS.

Reads config.yaml and validates it through Pydantic Settings.
Environment variables with DMS_ prefix override YAML values.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent


class CameraConfig(BaseModel):
    device_index: int = 0
    width: int = 640
    height: int = 480
    fps: int = 30


class SoundConfig(BaseModel):
    enabled: bool = True
    volume: float = 0.8


class ThresholdConfig(BaseModel):
    ear_open: float = 0.25
    ear_closed: float = 0.20
    drowsy_duration_s: float = 1.5
    microsleep_duration_s: float = 3.0
    fatigue_blink_rate: int = 25
    distraction_duration_s: float = 2.0
    head_yaw_limit_deg: float = 30.0
    head_pitch_limit_deg: float = 25.0


class PerceptionConfig(BaseModel):
    max_faces: int = 2
    min_detection_confidence: float = 0.5
    min_tracking_confidence: float = 0.5
    enable_passenger_tracking: bool = True


class RecognitionConfig(BaseModel):
    confidence_match: float = 0.90
    confidence_pending: float = 0.70
    debounce_duration_s: float = 5.0
    confidence_weakening_timeout_s: float = 10.0


class AnalyticsConfig(BaseModel):
    rules_enabled: bool = True
    break_suggestion_after_minutes: int = 120
    retention_days: int = 30

    # Per-rule toggles
    rule_break_suggestion: bool = True
    rule_attention_declining: bool = True
    rule_multiple_drowsy: bool = True
    rule_frequent_distraction: bool = True
    rule_high_fatigue: bool = True
    rule_microsleep_alert: bool = True

    # Rule thresholds
    attention_declining_threshold: float = 0.55
    attention_declining_resolve: float = 0.65
    drowsy_lookback_minutes: int = 10
    drowsy_count_threshold: int = 3
    distraction_lookback_minutes: int = 5
    distraction_count_threshold: int = 4
    perclos_fatigue_threshold: float = 0.25
    perclos_fatigue_resolve: float = 0.15
    microsleep_clear_minutes: int = 2
    ema_alpha: float = 0.3


class NotificationConfig(BaseModel):
    enabled: bool = False
    firebase_credentials_path: str = "firebase-service-account.json"
    retry_max_attempts: int = 5
    ttl_seconds: int = 3600


class NetworkConfig(BaseModel):
    api_port: int = 8000
    ws_downsample_hz: int = 10


class AttentionConfig(BaseModel):
    ear_weight: float = 0.35
    gaze_weight: float = 0.35
    head_pose_weight: float = 0.30


class OcclusionConfig(BaseModel):
    window_size: int = 15
    occluded_threshold: float = 0.80
    clear_threshold: float = 0.80


class LoggingConfig(BaseModel):
    level: str = "INFO"


class DMSSettings(BaseSettings):
    """Root configuration for the DMS application."""

    model_config = ConfigDict(frozen=True, env_prefix="DMS_")

    platform: Literal["desktop", "pi4", "jetson", "file"] = "desktop"
    camera: CameraConfig = CameraConfig()
    perception: PerceptionConfig = PerceptionConfig()
    sound: SoundConfig = SoundConfig()
    thresholds: ThresholdConfig = ThresholdConfig()
    recognition: RecognitionConfig = RecognitionConfig()
    attention: AttentionConfig = AttentionConfig()
    occlusion: OcclusionConfig = OcclusionConfig()
    analytics: AnalyticsConfig = AnalyticsConfig()
    notification: NotificationConfig = NotificationConfig()
    network: NetworkConfig = NetworkConfig()
    logging: LoggingConfig = LoggingConfig()


def load_config(path: Path | None = None) -> DMSSettings:
    """Load configuration from YAML file and environment variables.

    Args:
        path: Path to config.yaml. If None, looks for config.yaml in project root,
              or falls back to the path in DMS_CONFIG_PATH env var.

    Returns:
        Validated DMSSettings instance.
    """
    import os

    if path is None:
        env_path = os.environ.get("DMS_CONFIG_PATH")
        path = Path(env_path) if env_path else _PROJECT_ROOT / "config.yaml"

    yaml_data: dict = {}
    if path.is_file():
        with open(path) as f:
            yaml_data = yaml.safe_load(f) or {}
        logger.debug("Loaded config from %s", path)
    else:
        logger.warning("Config file not found at %s, using defaults", path)

    return DMSSettings(**yaml_data)


_settings: DMSSettings | None = None


def get_settings() -> DMSSettings:
    """Return the singleton DMSSettings instance, loading on first call."""
    global _settings  # noqa: PLW0603
    if _settings is None:
        _settings = load_config()
    return _settings


def reset_settings() -> None:
    """Reset the singleton (for testing)."""
    global _settings  # noqa: PLW0603
    _settings = None
