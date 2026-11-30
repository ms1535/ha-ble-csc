"""Bluetooth GATT Cycling Speed & Cadence (0x2A5B) parser."""
from __future__ import annotations

import struct
from dataclasses import dataclass


@dataclass
class CrankSample:
    """Raw crank revolution sample from CSC Measurement (0x2A5B)."""

    cumulative_revs: int
    last_event_time: int  # 1/1024 s ticks (uint16)


def parse_csc_crank(data: bytes | bytearray) -> CrankSample | None:
    """Extract crank revolution data from a CSC Measurement payload."""
    if not data:
        return None
    flags = data[0]
    offset = 1
    if flags & 0x01:  # Wheel Revolution Data Present (uint32 + uint16)
        offset += 6
    if not (flags & 0x02):  # Crank Revolution Data Present
        return None
    if len(data) < offset + 4:
        return None
    revs, event_time = struct.unpack_from("<HH", data, offset)
    return CrankSample(cumulative_revs=revs, last_event_time=event_time)


def calculate_cadence_rpm(prev: CrankSample, curr: CrankSample) -> float | None:
    """Calculate RPM from two consecutive CrankSamples handling uint16 wrap."""
    delta_revs = (curr.cumulative_revs - prev.cumulative_revs) & 0xFFFF
    delta_ticks = (curr.last_event_time - prev.last_event_time) & 0xFFFF
    if delta_revs == 0 or delta_ticks == 0:
        return 0.0
    seconds = delta_ticks / 1024.0
    rpm = (delta_revs / seconds) * 60.0
    if rpm > 250.0:  # Filter out impossible startup spikes
        return None
    return round(rpm, 1)
