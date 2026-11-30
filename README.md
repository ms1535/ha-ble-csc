# BLE Cycling Cadence (CSC) for Home Assistant

A Home Assistant custom integration for standard Bluetooth LE Cycling Speed
and Cadence (CSC) sensors. It connects to the sensor over BLE, subscribes to
CSC Measurement notifications (0x2A5B), and reports live pedaling cadence.

Built for a Magene S3+ speed/cadence sensor (in cadence mode) mounted on a
Bells of Steel Blitz air bike, but it works with any sensor that exposes the
standard CSC service (0x1816) with crank revolution data.

## Entities

- **Cadence** — live pedaling cadence in RPM (drops to 0 a few seconds after
  you stop pedaling)
- **Crank Revolutions** — cumulative crank revolutions (total-increasing)
- **Battery** — sensor battery level, if the sensor exposes the standard
  Battery Service
- **Riding** — binary sensor that is on while cadence is above 0

## Setup

Install via the Home Assistant Marketplace (HACS) as a custom repository,
restart Home Assistant, then spin the crank so the sensor wakes up and starts
advertising. Home Assistant will offer the discovered sensor automatically;
confirm to add it. Manual setup by Bluetooth MAC address is also available
under **Add Integration → BLE Cycling Cadence (CSC)**.

Note: Bluetooth LE allows only one connection at a time. While Home Assistant
is connected to the sensor, phone apps cannot use its Bluetooth connection
(ANT+ remains available).
