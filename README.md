# TrustAnchor

UWB proximity lock with k-of-n threshold authorization.

Leaves the PC locked when you step away. Uses centimetre-accurate UWB ranging
(resistant to relay spoofing) plus a 2-of-3 Shamir threshold, so no single
stolen tag can authorize presence. Automatic unlock is intentionally out of
scope for the MVP.

## Quick start (no hardware needed)

```bash
python -m trustanchor selftest
python -m trustanchor init-shares --secret 123456789 --k 2 --tags T1 T2 T3 --out config/shares.toml
python -m trustanchor run --simulate --dry-run
```

The simulated run feeds three near frames followed by three far frames and
generates in-memory demo shares when `config/shares.toml` is absent. In
dry-run mode actions print what they would do instead of executing.

`--dry-run` / `--no-dry-run` override `runtime.dry_run` in `config/default.toml`.
Because the config defaults to `dry_run = true`, you must pass `--no-dry-run`
to actually execute the privacy actions and lock the workstation.

## Real hardware

1. Flash `firmware/anchor/anchor.ino` on ESP32 + DW3000.
2. Implement `do_range()` for your driver and provision three tag ids.
3. Set `serial_port` in `config/default.toml`.
4. Generate shares with `init-shares` and copy one share to each tag.
5. Run `python -m trustanchor run --no-dry-run` to actually lock (omit the flag to stay in dry-run when `runtime.dry_run = true`).

Requires Python 3.11+. Optional: `pip install -e .[desktop]` for pyautogui and
pyserial.

## Tests

```bash
python -m pytest tests -q
```

## Layout

```
src/trustanchor/
  sensing/    frame codec, sources, presence filter
  decision/   shamir, threshold gate, state machine
  actions/    privacy actions, chain
  daemon.py   event loop
  cli.py      commands
firmware/     anchor sketch
config/       default.toml + generated shares.toml
docs/         protocol and architecture
```
