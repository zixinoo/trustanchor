"""Configuration loading from TOML (stdlib tomllib, Python 3.11+)."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .models import Share


@dataclass(slots=True)
class SensingConfig:
    tags: tuple[str, ...] = ("T1", "T2", "T3")
    near_cm: float = 150.0
    far_cm: float = 250.0
    confirm: int = 3
    stale_after_ms: int = 5000
    serial_port: str = "COM3"
    baudrate: int = 115200


@dataclass(slots=True)
class DecisionConfig:
    k: int = 2
    arm_ms: int = 3000
    lock_ms: int = 2000
    shares_file: str = "config/shares.toml"


@dataclass(slots=True)
class AppConfig:
    sensing: SensingConfig = field(default_factory=SensingConfig)
    decision: DecisionConfig = field(default_factory=DecisionConfig)
    dry_run: bool = True
    log_level: str = "INFO"
    remote_desktop_hotkey: tuple[str, ...] = ("ctrl", "shift", "alt", "d")


def load_config(path: str | Path) -> AppConfig:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    sensing = data.get("sensing", {})
    decision = data.get("decision", {})
    runtime = data.get("runtime", {})
    return AppConfig(
        sensing=SensingConfig(
            tags=tuple(sensing.get("tags", ("T1", "T2", "T3"))),
            near_cm=float(sensing.get("near_cm", 150.0)),
            far_cm=float(sensing.get("far_cm", 250.0)),
            confirm=int(sensing.get("confirm", 3)),
            stale_after_ms=int(sensing.get("stale_after_ms", 5000)),
            serial_port=str(sensing.get("serial_port", "COM3")),
            baudrate=int(sensing.get("baudrate", 115200)),
        ),
        decision=DecisionConfig(
            k=int(decision.get("k", 2)),
            arm_ms=int(decision.get("arm_ms", 3000)),
            lock_ms=int(decision.get("lock_ms", 2000)),
            shares_file=str(decision.get("shares_file", "config/shares.toml")),
        ),
        dry_run=bool(runtime.get("dry_run", True)),
        log_level=str(runtime.get("log_level", "INFO")),
        remote_desktop_hotkey=tuple(
            str(k) for k in runtime.get("remote_desktop_hotkey", ("ctrl", "shift", "alt", "d"))
        ),
    )


def load_shares(path: str | Path) -> dict[str, Share]:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    shares: dict[str, Share] = {}
    for tag, raw in data.get("shares", {}).items():
        shares[tag] = Share(tag=tag, x=int(raw["x"]), y=int(raw["y"]))
    return shares
