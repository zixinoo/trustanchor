"""Distance frame sources.

The decision layer only depends on the ``DistanceSource`` protocol, so the
real serial link, a simulator and a replay log are interchangeable in tests.
"""

from __future__ import annotations

from typing import Iterable, Protocol, runtime_checkable

from ..models import DistanceFrame
from .frame import FrameError, decode_frame


@runtime_checkable
class DistanceSource(Protocol):
    def frames(self) -> Iterable[DistanceFrame]:
        """Yield range frames until the source is exhausted or stopped."""
        ...

    def close(self) -> None:
        ...


class SimulatedSource:
    """Scripted source for dry runs and unit tests."""

    def __init__(self, script: Iterable[DistanceFrame]) -> None:
        self._script = list(script)

    def frames(self) -> Iterable[DistanceFrame]:
        yield from self._script

    def close(self) -> None:
        return None


class SerialSource:
    """Reads newline-delimited frames from the anchor over USB serial."""

    def __init__(self, port: str, baudrate: int = 115200, timeout: float = 1.0) -> None:
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self._handle = None

    def frames(self) -> Iterable[DistanceFrame]:
        import serial  # type: ignore[import-not-found]

        self._handle = serial.Serial(
            port=self.port,
            baudrate=self.baudrate,
            timeout=self.timeout,
        )
        try:
            while True:
                line = self._handle.readline()
                if not line:
                    continue
                try:
                    yield decode_frame(line.decode("utf-8", errors="replace").strip())
                except FrameError:
                    # A corrupt line must never be treated as presence evidence.
                    continue
        finally:
            self.close()

    def close(self) -> None:
        if self._handle is not None:
            self._handle.close()
            self._handle = None
