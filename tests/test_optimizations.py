"""Regression tests for the P0 optimization fixes."""

import argparse
from pathlib import Path

import pytest

from trustanchor import cli
from trustanchor.actions.base import ActionContext
from trustanchor.actions.windows import MuteAudio
from trustanchor.config import AppConfig, load_config
from trustanchor.models import DistanceFrame, TagState
from trustanchor.sensing.filter import PresenceJudge


def test_cli_dry_run_overrides_config():
    assert cli.apply_dry_run_override(
        AppConfig(dry_run=True), argparse.Namespace(dry_run=False)
    ).dry_run is False
    assert cli.apply_dry_run_override(
        AppConfig(dry_run=False), argparse.Namespace(dry_run=True)
    ).dry_run is True
    assert cli.apply_dry_run_override(
        AppConfig(dry_run=False), argparse.Namespace(dry_run=None)
    ).dry_run is False
    assert cli.apply_dry_run_override(
        AppConfig(dry_run=True), argparse.Namespace(dry_run=None)
    ).dry_run is True


def test_build_chain_has_no_duplicate_actions():
    root = Path(__file__).resolve().parents[1]
    chain = cli.build_chain(load_config(root / "config" / "default.toml"))
    seen: set[str] = set()
    for group in chain.names():
        for action in chain._groups[group]:
            assert action.name not in seen, f"action executed twice: {action.name}"
            seen.add(action.name)
    assert {"clear_clipboard", "stop_remote_desktop", "mute_audio", "lock_workstation"} == seen


def test_remote_desktop_hotkey_is_configurable():
    root = Path(__file__).resolve().parents[1]
    config = load_config(root / "config" / "default.toml")
    assert config.remote_desktop_hotkey == ("ctrl", "shift", "alt", "d")
    chain = cli.build_chain(config)
    stop = next(a for a in chain._groups["prepare_privacy"] if a.name == "stop_remote_desktop")
    custom = AppConfig(remote_desktop_hotkey=("win", "r"))
    assert cli.build_chain(custom)._groups["prepare_privacy"][1].keys == ("win", "r")
    assert stop.keys == config.remote_desktop_hotkey


def test_missing_shares_file_gives_actionable_error(tmp_path):
    config = AppConfig()
    config.decision.shares_file = "config/missing.toml"
    with pytest.raises(FileNotFoundError, match="init-shares"):
        cli.build_gate(config, tmp_path)


def test_simulate_works_without_shares_file(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[1]
    monkeypatch.setattr(cli, "shares_path", lambda config, r: tmp_path / "missing.toml")
    args = argparse.Namespace(
        root=str(root), config="config/default.toml", simulate=True, dry_run=True
    )
    assert cli.cmd_run(args) == 0


def test_replayed_or_out_of_order_seq_is_dropped():
    judge = PresenceJudge(tags=("T1",), near_cm=100, far_cm=200, confirm=1, clock=lambda: 0)
    assert judge.update(DistanceFrame("T1", 50, 1, 1)) is TagState.NEAR
    assert judge.update(DistanceFrame("T1", 400, 2, 1)) is TagState.NEAR
    assert judge.update(DistanceFrame("T1", 400, 3, 0)) is TagState.NEAR
    assert judge.update(DistanceFrame("T1", 400, 4, 2)) is TagState.FAR


def test_mute_audio_uses_explicit_mute_when_com_available(monkeypatch):
    monkeypatch.setattr("trustanchor.actions.windows._set_windows_mute", lambda: True)
    result = MuteAudio().run(ActionContext(dry_run=False))
    assert result.ok is True
    assert result.detail == "muted default output device"
