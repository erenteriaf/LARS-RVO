# Validation, 17 Nov 2026

- 17 unit tests: PASS (serial-based selection with swapped ttys, ambiguous devices, MCU identity, namespace/geometry,
  LIDAR-only Docker access, specific udev rule, config read without shell evaluation, integrity, rollback, retry/cancel/health
  error). Repeated with the arm64 image's Python 3.6: 17/17 PASS.
- Driver SHA256-identical to the one tested on robot3: PASS.
- Image swan/slam:2.6.10 under QEMU without network or devices: Python 3.6 and rclpy import the driver. Without /dev/rplidar the
  package fails cleanly (exit 1, ok=false). systemd unit and Bash scripts: syntax PASS.
- Not yet run on robot2/robot4; the wrapper needs its own physical acceptance.
- Earlier on robot3 (not a test of this package): 776 scans/120 s, 6.58 Hz, largest gap 0.167 s, automatic process recovery; a
  2.7 s gap over WiFi was absent locally. Physical cause not established; 20 power cycles pending.
