#!/usr/bin/env python3
# Rastreador de identidad del robot (2026-12-10). Corre en la Jetson del robot como servicio systemd
# (swan-rastreador.service, lo instala unirse_droneops.sh). Escucha UDP 5599; a la consulta "SWAN?"
# responde por unicast con un JSON: hostname, IP y MAC de wlan0, SSID, uptime. No envía nada por su
# cuenta ni habla con otros robots: sólo contesta a quien pregunta (la laptop, con buscar_robots.py).
# Python 3.6 (L4T R32), sin dependencias.
import json
import socket
import subprocess
import time

PUERTO = 5599
CONSULTA = b"SWAN?"
IFACE = "wlan0"


def _cmd(args):
    try:
        return subprocess.check_output(args, stderr=subprocess.DEVNULL, timeout=3).decode().strip()
    except Exception:
        return ""


def identidad():
    ip = ""
    for tok in _cmd(["ip", "-4", "-o", "addr", "show", IFACE]).split():
        if "/" in tok and tok[0].isdigit():
            ip = tok.split("/")[0]
            break
    try:
        mac = open("/sys/class/net/%s/address" % IFACE).read().strip()
    except Exception:
        mac = ""
    try:
        uptime = float(open("/proc/uptime").read().split()[0])
    except Exception:
        uptime = -1.0
    return {
        "swan": 1,
        "host": socket.gethostname(),
        "ip": ip,
        "mac": mac,
        "ssid": _cmd(["iwgetid", "-r"]),
        "uptime_s": round(uptime),
        "t": round(time.time(), 1),
    }


def main():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", PUERTO))
    while True:
        datos, origen = s.recvfrom(64)
        if datos.strip() == CONSULTA:
            try:
                s.sendto(json.dumps(identidad()).encode(), origen)
            except OSError:
                pass


if __name__ == "__main__":
    main()
