#!/usr/bin/env python3
"""Encuentra los robots en la red local de la laptop (p. ej. DroneOps 192.168.50.0/24, sin la Orin). 2026-12-10.

Dos vías, ambas iniciadas desde la laptop (pasan el firewall ufw porque las respuestas son tráfico de vuelta):
  1. Rastreador: manda "SWAN?" por UDP 5599 a cada IP de la subred; cada robot con swan-rastreador.service
     contesta con su hostname, IP, MAC y SSID.
  2. MAC: lee la tabla ARP (ip neigh) tras el barrido y busca las MAC de wlan0 de robots_conocidos.json
     (sirve para robots que aún no tienen el rastreador).
Cada robot que contesta queda registrado (o actualizado) en robots_conocidos.json; el resultado del escaneo
va a ultimo_escaneo.json.

  python3 buscar_robots.py                 # subred de la interfaz con ruta por defecto
  python3 buscar_robots.py --red 192.168.50.0/24 --espera 2
Luego:  ssh -o HostName=<ip> swarm02   (alias de ~/.ssh/config o robots/robot2/ssh_config)
"""
import argparse
import ipaddress
import json
import os
import socket
import subprocess
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
REGISTRO = os.path.join(AQUI, "robots_conocidos.json")
SALIDA = os.path.join(AQUI, "ultimo_escaneo.json")
PUERTO = 5599


def red_por_defecto():
    ruta = subprocess.check_output(["ip", "-4", "route", "show", "default"]).decode().split()
    iface = ruta[ruta.index("dev") + 1]
    for linea in subprocess.check_output(["ip", "-4", "-o", "addr", "show", iface]).decode().splitlines():
        cidr = linea.split()[3]
        return iface, ipaddress.ip_interface(cidr)
    raise SystemExit("sin IPv4 en " + iface)


def cargar_registro():
    try:
        with open(REGISTRO) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--red", help="subred CIDR (por defecto la de la interfaz con ruta por defecto)")
    ap.add_argument("--espera", type=float, default=3.0, help="segundos esperando respuestas")
    a = ap.parse_args()

    if a.red:
        red, propia = ipaddress.ip_network(a.red, strict=False), None
        iface = "?"
    else:
        iface, interfaz = red_por_defecto()
        red, propia = interfaz.network, str(interfaz.ip)
    print("barriendo %s (%s) ..." % (red, iface))

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(0.05)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4 << 20)   # 253 IP sin ARP retienen paquetes: búfer grande
    destinos = [str(ip) for ip in red.hosts() if str(ip) != propia]
    conocidas = set()                     # primero las IP que ya tienen ARP (y las del registro): contestan aunque el resto se atore
    for linea in subprocess.check_output(["ip", "neigh"]).decode().splitlines():
        if "lladdr" in linea.split():
            conocidas.add(linea.split()[0])
    conocidas |= {r.get("ultima_ip") for r in cargar_registro().values()}
    destinos.sort(key=lambda ip: ip not in conocidas)
    respuestas = {}
    # 2026-12-10: DroneOps con 0.1-1.3 s de latencia perdía respuestas con una sola ronda: 3 rondas repartidas en --espera
    rondas = [time.time() + k * a.espera / 3.0 for k in range(3)]
    fin = time.time() + a.espera + 1.0
    while time.time() < fin:
        if rondas and time.time() >= rondas[0]:
            rondas.pop(0)
            vistas = {i.get("ip_vista") for i in respuestas.values()}
            s.settimeout(1.0)               # con muchas IP sin ARP el envío se bloquea: con 0.05 s se perdían consultas en silencio
            for ip in destinos:
                if ip not in vistas:
                    try:
                        s.sendto(b"SWAN?", (ip, PUERTO))
                    except OSError:
                        pass
                    time.sleep(0.002)
            s.settimeout(0.05)
        try:
            datos, origen = s.recvfrom(2048)
        except socket.timeout:
            continue
        try:
            info = json.loads(datos.decode())
        except ValueError:
            continue
        if info.get("swan") == 1:
            info["ip_vista"] = origen[0]
            respuestas[info.get("host", origen[0])] = info

    registro = cargar_registro()
    for host, info in respuestas.items():
        r = registro.setdefault(host, {})
        if info.get("mac"):
            r["mac_wlan0"] = info["mac"].lower()
        r["ultima_ip"], r["ultimo_ssid"], r["visto"] = info["ip_vista"], info.get("ssid", ""), time.strftime("%Y-%m-%d %H:%M:%S")

    # vía MAC (ARP ya poblado por el barrido)
    vecinos = {}
    for linea in subprocess.check_output(["ip", "neigh"]).decode().splitlines():
        p = linea.split()
        if "lladdr" in p:
            try:
                if ipaddress.ip_address(p[0]) in red:
                    vecinos[p[p.index("lladdr") + 1].lower()] = p[0]
            except ValueError:
                pass
    por_mac = {}
    for host, r in registro.items():
        mac = r.get("mac_wlan0", "").lower()
        if mac in vecinos and host not in respuestas:
            por_mac[host] = vecinos[mac]
            r["ultima_ip"], r["visto"] = vecinos[mac], time.strftime("%Y-%m-%d %H:%M:%S")

    with open(REGISTRO, "w") as f:
        json.dump(registro, f, indent=2, sort_keys=True)
    with open(SALIDA, "w") as f:
        json.dump({"red": str(red), "t": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "rastreador": respuestas, "por_mac": por_mac}, f, indent=2, sort_keys=True)

    if not respuestas and not por_mac:
        print("ningún robot encontrado")
    for host in sorted(respuestas):
        i = respuestas[host]
        print("  %-9s %-15s %s  ssid=%s  uptime=%ss  [rastreador]" % (host, i["ip_vista"], i.get("mac", ""), i.get("ssid", ""), i.get("uptime_s", "?")))
    for host in sorted(por_mac):
        print("  %-9s %-15s %s  [sólo MAC, sin rastreador]" % (host, por_mac[host], registro[host]["mac_wlan0"]))
    faltan = sorted(set(registro) - set(respuestas) - set(por_mac))
    if faltan:
        print("  no vistos: " + ", ".join(faltan))


if __name__ == "__main__":
    main()
