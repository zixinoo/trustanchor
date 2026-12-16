# Architecture

Three layers, one-way data flow. Each layer has a narrow interface and can be
replaced without touching the others.

```
sensing            decision                    actions
DistanceSource -> PresenceJudge -> ThresholdGate -> StateMachine -> ActionChain
   frames           per-tag NEAR/FAR     k-of-n vote    state + dwell    side effects
```

## Why these boundaries

- **sensing** knows about radio, noise and timing. It never knows who the user is.
- **decision** knows about shares and policy. It never talks to the OS.
- **actions** know about Windows APIs. They never decide when to run.
- **daemon** is the only place that wires them together and owns emission handling.

## Extension points

| Want to change | Touch only |
|---|---|
| Different ranging hardware | `sensing/source.py` (implement `DistanceSource`) |
| Distance thresholds / debounce | `config/default.toml` |
| Different voting policy (e.g. 3-of-5) | `config` + regenerate shares |
| Add an unlock method | `daemon._flush_emissions` on `authorize` |
| Add a privacy action | `actions/` + `cli.build_chain()` |

## MVP scope decision

Automatic unlock is deliberately excluded. Windows cannot unlock a session
from a normal user process; it needs a Credential Provider or the Companion
Device Framework. That is a separate, high-risk component. In MVP, reaching
`AUTHORIZED` only means "the user is present and the shares check out" -- the
user still types their PIN / uses Hello. The privacy-leak problem the project
was created for is fully solved by the lock half alone.
