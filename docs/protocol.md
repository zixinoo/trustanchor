# Serial protocol (v1)

One JSON object per line over USB serial at 115200 baud.

```json
{"v":1,"tag":"T1","d":123.4,"t":1699999999000,"seq":42}
```

| Field | Type | Meaning |
|---|---|---|
| `v` | int | Protocol version, must be `1` |
| `tag` | string | Tag id provisioned with a Shamir share |
| `d` | float | DS-TWR distance in centimetres, never RSSI |
| `t` | int | Monotonic anchor timestamp in milliseconds |
| `seq` | int | Per-tag increasing counter, used to spot replays |

## Rules

- A missed range is not a frame. Silence means "unknown", never "near".
- Malformed lines are dropped by `SerialSource` and never reach the judge.
- Frames whose tag has no share are ignored by `ThresholdGate`.
- The host re-checks freshness with `stale_after_ms`; old frames fade to FAR.

## Anti-relay property

Distance comes from a two-way ranging handshake, not signal strength. A relay
attacker must forward and re-emit packets, which adds propagation and
processing delay; the resulting time-of-flight is strictly larger, so the
computed distance cannot be made smaller than the true distance. This is the
reason the whole design uses UWB rather than BLE RSSI.
