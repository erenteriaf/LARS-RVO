#!/usr/bin/env python3
"""robonet: quién está conectado al hotspot de pruebas y cómo está su enlace.

Corre en la laptop (habla con la Jetson host por SSH, normalmente por el USB
192.168.55.1) o directamente en la Jetson host (--local). Solo usa la
biblioteca estándar (compatible con Python 3.6+).

  ./robonet.py                 foto del estado
  ./robonet.py vigilar -n 3    se refresca cada 3 s (Ctrl+C para salir)
  ./robonet.py --ros           además mide la frecuencia de /scan en cada robot
  ./robonet.py --json          todo en JSON
  ./robonet.py vigilar --csv enlace.csv   guarda una fila por robot por ciclo

Qué mide:
  En el host (radio del AP): señal que recibe de cada robot, tasas tx/rx,
  reintentos, tiempo inactivo, tiempo conectado, y ping host->robot
  (latencia prom/máx, jitter, pérdida).
  En cada robot (SSH, solo lectura): si el LIDAR está enchufado (por su
  CP2102 en /dev/serial/by-id; NO abre el puerto), si la Hackerboard está,
  contenedores docker (rosdev, slam), temperatura, carga, memoria y la señal
  WiFi vista desde el robot.  Con --ros: Hz de /scan dentro del contenedor.
"""
import argparse
import csv
import json
import os
import re
import shlex
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

AQUI = os.path.dirname(os.path.abspath(__file__))
CONF_DEF = os.path.join(AQUI, "robonet.json")

# ----------------------------------------------------------------- scripts remotos
# Se mandan por stdin a `bash -s`: no hay que instalar nada en host ni robots.

SCRIPT_HOST = r'''
N=__N__; INT=__INT__
IF=$(iw dev 2>/dev/null | awk '$1=="Interface"{i=$2} $1=="type" && $2=="AP"{print i; exit}')
echo "@@IFACE $IF"
echo "@@HOST"
echo "hostname=$(hostname)"
echo "uptime_s=$(cut -d' ' -f1 /proc/uptime)"
echo "load=$(cut -d' ' -f1-3 /proc/loadavg)"
echo "temp_mc=$(cat /sys/class/thermal/thermal_zone*/temp 2>/dev/null | sort -n | tail -1)"
[ -n "$IF" ] || { echo "@@FIN"; exit 0; }
echo "@@INFO"; iw dev "$IF" info 2>&1
L=/var/lib/NetworkManager/dnsmasq-$IF.leases
DUMP=$(iw dev "$IF" station dump 2>&1)
echo "@@STATIONS"; echo "$DUMP"
echo "@@LEASES"; cat "$L" 2>/dev/null
echo "@@NEIGH"; ip -4 neigh show dev "$IF" 2>/dev/null
T=$(mktemp -d)
for m in $(echo "$DUMP" | awk '$1=="Station"{print tolower($2)}'); do
  ip=$(awk -v m="$m" 'tolower($2)==m{print $3}' "$L" 2>/dev/null | tail -1)
  [ -n "$ip" ] || ip=$(ip -4 neigh show dev "$IF" | awk -v m="$m" '{for(i=1;i<NF;i++) if($i=="lladdr" && tolower($(i+1))==m) print $1}' | head -1)
  [ -n "$ip" ] || continue
  ( echo "$ip"; ping -n -q -c "$N" -i "$INT" -W 1 "$ip" 2>&1 ) > "$T/$m" &
done
wait
for f in "$T"/*; do [ -e "$f" ] || continue; echo "@@PING $(basename "$f")"; cat "$f"; done
rm -rf "$T"
echo "@@FIN"
'''

# Bash compatible con Ubuntu 18.04 (robot2). Nada aquí abre el puerto del LIDAR.
SCRIPT_ROBOT = r'''
ROS=__ROS__
echo "hostname=$(hostname)"
echo "uptime_s=$(cut -d' ' -f1 /proc/uptime)"
echo "load=$(cut -d' ' -f1-3 /proc/loadavg)"
echo "temp_mc=$(cat /sys/class/thermal/thermal_zone*/temp 2>/dev/null | sort -n | tail -1)"
awk '/MemTotal/{t=$2} /MemAvailable/{a=$2} END{if(t) printf "mem_libre_pct=%.0f\n", 100*a/t}' /proc/meminfo
awk 'NR>2{gsub(":","",$1); sub("\\.$","",$4); print "wifi_if="$1; print "wifi_dbm="$4}' /proc/net/wireless 2>/dev/null | head -2
echo "wifi_ssid=$(iwgetid -r 2>/dev/null)"
LID=""
if [ -e /dev/diff_robot_lidar ]; then LID=/dev/diff_robot_lidar
else for f in /dev/serial/by-id/*CP2102_USB*; do [ -e "$f" ] && LID=$f; done; fi
echo "lidar=$LID"
[ -n "$LID" ] && echo "lidar_tty=$(readlink -f "$LID")"
MCU=""
if [ -e /dev/diff_robot_mcu ]; then MCU=/dev/diff_robot_mcu
else for f in /dev/serial/by-id/*CP2102N_USB*; do [ -e "$f" ] && MCU=$f; done; fi
echo "mcu=$MCU"
if command -v docker >/dev/null; then
  if OUT=$(docker ps --format '{{.Names}}|{{.Status}}' 2>&1); then
    echo "$OUT" | while IFS= read -r l; do [ -n "$l" ] && echo "contenedor=$l"; done
  else echo "docker_err=$(echo "$OUT" | head -1)"; fi
fi
if [ "$ROS" = 1 ]; then
  C=""
  for c in slam rosdev; do
    docker ps --format '{{.Names}}' 2>/dev/null | grep -qx "$c" && { C=$c; break; }
  done
  if [ -z "$C" ]; then echo "scan_err=sin contenedor slam/rosdev"
  else
    R=$(docker exec "$C" bash -c '
      for f in /opt/ros/*/setup.bash /ws/install/setup.bash /root/*_ws/install/setup.bash; do
        [ -f "$f" ] && . "$f"; done
      T=$(timeout 6 ros2 topic list --no-daemon 2>/dev/null | grep -m1 -E "/scan$")
      [ -n "$T" ] || { echo "ERR sin topic /scan"; exit 0; }
      echo "TOPIC $T"
      timeout 7 ros2 topic hz -w 20 "$T" 2>/dev/null | grep "average rate" | tail -1' 2>&1)
    echo "scan_contenedor=$C"
    echo "$R" | awk '/^TOPIC/{print "scan_topic="$2} /^ERR/{sub("^ERR ",""); print "scan_err="$0}
                     /average rate/{print "scan_hz="$3}'
  fi
fi
'''

# ----------------------------------------------------------------- utilidades


def correr(cmd, entrada, timeout):
    """Corre cmd mandando `entrada` por stdin. Devuelve (rc, salida, error)."""
    try:
        p = subprocess.run(cmd, input=entrada.encode(), stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=timeout)
        return p.returncode, p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace")
    except subprocess.TimeoutExpired:
        return 124, "", "tiempo agotado ({} s)".format(timeout)
    except OSError as e:
        return 127, "", str(e)


def num(txt, defecto=None):
    m = re.search(r"-?\d+(?:\.\d+)?", txt or "")
    return float(m.group()) if m else defecto


class Ssh:
    """Arma comandos ssh no interactivos con known_hosts propio y conexiones reutilizadas."""

    def __init__(self, conf, local):
        self.local = local
        h = conf.get("host", {})
        self.host = "{}@{}".format(h.get("usuario", ""), h.get("ip", "192.168.55.1"))
        llave = os.path.expanduser(conf.get("llave", "~/.ssh/diff_robot_jetson"))
        kh = os.path.expanduser(conf.get("known_hosts", "~/.ssh/robonet_known_hosts"))
        self.base = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
                     "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=2",
                     "-o", "StrictHostKeyChecking=accept-new",
                     "-o", 'UserKnownHostsFile="{}"'.format(kh),
                     "-o", "ControlMaster=auto", "-o", "ControlPersist=120",
                     "-o", "ControlPath=~/.ssh/robonet-%C"]
        if os.path.exists(llave):
            self.base += ["-o", "IdentitiesOnly=yes", "-i", llave]

    def cmd_host(self):
        if self.local:
            return ["bash", "-s"]
        return ["ssh"] + self.base + ["-o", "HostKeyAlias=robonet-host", self.host, "bash", "-s"]

    def cmd_robot(self, usuario, ip, alias):
        cmd = ["ssh"] + self.base + ["-o", "HostKeyAlias=" + alias]
        if not self.local:  # saltar por la Jetson host: la laptop no necesita estar en la red
            # ProxyCommand expande tokens %: el %C de ControlPath debe ir como %%C
            salto = ["ssh"] + [x.replace("%C", "%%C") for x in self.base] + \
                    ["-o", "HostKeyAlias=robonet-host", "-W", "%h:%p", self.host]
            cmd += ["-o", "ProxyCommand=" + " ".join(shlex.quote(x) for x in salto)]
        return cmd + ["{}@{}".format(usuario, ip), "bash", "-s"]


def hay_ap_local():
    rc, out, _ = correr(["iw", "dev"], "", 5)
    return rc == 0 and re.search(r"type AP\b", out) is not None

# ----------------------------------------------------------------- parseo


def secciones(texto):
    """Divide la salida del host en {nombre: [(argumento, texto)]}."""
    res, nombre, arg, buf = {}, None, "", []
    for linea in texto.splitlines():
        if linea.startswith("@@"):
            if nombre:
                res.setdefault(nombre, []).append((arg, "\n".join(buf)))
            partes = linea[2:].split(" ", 1)
            nombre, arg, buf = partes[0], (partes[1] if len(partes) > 1 else "").strip(), []
        else:
            buf.append(linea)
    if nombre:
        res.setdefault(nombre, []).append((arg, "\n".join(buf)))
    return res


def kv(texto):
    d = {}
    for linea in texto.splitlines():
        if "=" in linea:
            k, v = linea.split("=", 1)
            k = k.strip()
            if k == "contenedor":
                d.setdefault("contenedores", []).append(v.strip())
            else:
                d[k] = v.strip()
    return d


def parse_stations(texto):
    """`iw dev X station dump` -> {mac: {...}}"""
    est, mac = {}, None
    for linea in texto.splitlines():
        m = re.match(r"Station ([0-9a-fA-F:]{17})", linea)
        if m:
            mac = m.group(1).lower()
            est[mac] = {}
            continue
        if mac and ":" in linea:
            k, v = linea.split(":", 1)
            est[mac][k.strip()] = v.strip()
    res = {}
    for mac, d in est.items():
        txp, retr = num(d.get("tx packets"), 0), num(d.get("tx retries"), 0)
        res[mac] = {
            "senal_dbm": num(d.get("signal")),
            "senal_prom_dbm": num(d.get("signal avg")),
            "tx_mbps": num(d.get("tx bitrate")),
            "rx_mbps": num(d.get("rx bitrate")),
            "reintentos_pct": round(100.0 * retr / txp, 1) if txp else None,
            "tx_fallidos": num(d.get("tx failed")),
            "inactivo_ms": num(d.get("inactive time")),
            "conectado_s": num(d.get("connected time")),
            "rx_bytes": num(d.get("rx bytes")),
            "tx_bytes": num(d.get("tx bytes")),
        }
    return res


def parse_ping(texto):
    r = {"ping_prom_ms": None, "ping_min_ms": None, "ping_max_ms": None,
         "ping_jitter_ms": None, "perdida_pct": None}
    m = re.search(r"(\d+(?:\.\d+)?)% packet loss", texto)
    if m:
        r["perdida_pct"] = float(m.group(1))
    m = re.search(r"= ([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+) ms", texto)
    if m:
        r["ping_min_ms"], r["ping_prom_ms"], r["ping_max_ms"], r["ping_jitter_ms"] = \
            [float(x) for x in m.groups()]
    return r


def parse_host(texto):
    s = secciones(texto)
    host = {"iface": (s.get("IFACE") or [("", "")])[0][0]}
    host.update(kv((s.get("HOST") or [("", "")])[0][1]))
    info = (s.get("INFO") or [("", "")])[0][1]
    for clave, rx in (("ssid", r"ssid (.+)"), ("canal", r"channel (\d+ \(\d+ MHz\))"),
                      ("txpower", r"txpower ([\d.]+ dBm)"), ("mac_ap", r"addr ([0-9a-f:]{17})")):
        m = re.search(rx, info)
        host[clave] = m.group(1).strip() if m else ""
    stations_txt = (s.get("STATIONS") or [("", "")])[0][1]
    host["stations_err"] = "" if (not stations_txt.strip() or "Station" in stations_txt) \
        else stations_txt.strip().splitlines()[0]
    disp = parse_stations(stations_txt)
    # IP y hostname: primero leases DHCP, luego tabla ARP
    for linea in (s.get("LEASES") or [("", "")])[0][1].splitlines():
        p = linea.split()
        if len(p) >= 4 and p[1].lower() in disp:
            disp[p[1].lower()].update(ip=p[2], hostname=("" if p[3] == "*" else p[3]))
    for linea in (s.get("NEIGH") or [("", "")])[0][1].splitlines():
        p = linea.split()
        if "lladdr" in p:
            mac = p[p.index("lladdr") + 1].lower()
            if mac in disp and not disp[mac].get("ip"):
                disp[mac]["ip"] = p[0]
    for mac, txt in s.get("PING", []):
        if mac in disp:
            disp[mac].update(parse_ping(txt))
    for mac, d in disp.items():
        d["mac"] = mac
        d.setdefault("ip", "")
        d.setdefault("hostname", "")
    return host, disp

# ----------------------------------------------------------------- recolección


def recolectar(conf, ssh, args):
    ping = conf.get("ping", {})
    script = SCRIPT_HOST.replace("__N__", str(int(ping.get("cuenta", 10)))) \
                        .replace("__INT__", str(float(ping.get("intervalo", 0.2))))
    t0 = time.time()
    rc, out, err = correr(ssh.cmd_host(), script, 40)
    if "@@FIN" not in out:
        return {"error": "no pude leer el host ({}): {}".format(
            "local" if ssh.local else ssh.host, (err or out).strip()[-400:] or "rc={}".format(rc))}
    host, disp = parse_host(out)
    host["consulta_s"] = round(time.time() - t0, 2)
    robots_conf = conf.get("robots", {})

    # empatar con robots conocidos (por hostname DHCP o por MAC en la config)
    por_mac = {v.get("mac", "").lower(): k for k, v in robots_conf.items() if v.get("mac")}
    for d in disp.values():
        clave = d["hostname"] if d["hostname"] in robots_conf else por_mac.get(d["mac"])
        d["clave"] = clave
        d["nombre"] = robots_conf[clave].get("nombre", clave) if clave else (d["hostname"] or "?")

    def sondear(d):
        rc_ = robots_conf.get(d["clave"]) or {}
        if args.sin_ssh or not d["ip"] or not (d["clave"] or args.sondear_todos):
            return
        usuario = rc_.get("usuario", d["clave"] or d["hostname"])
        if not usuario:
            return
        t = time.time()
        r, o, e = correr(ssh.cmd_robot(usuario, d["ip"], d["clave"] or d["ip"]),
                         SCRIPT_ROBOT.replace("__ROS__", "1" if args.ros else "0"),
                         30 if args.ros else 15)
        if r == 0 and "hostname=" in o:
            d["robot"] = kv(o)
            d["ssh_ms"] = round(1000 * (time.time() - t))
        else:
            d["robot_err"] = (e or o).strip().splitlines()[-1][:120] if (e or o).strip() else "rc={}".format(r)

    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(sondear, disp.values()))

    presentes = {d["clave"] for d in disp.values() if d["clave"]}
    ausentes = [{"clave": k, "nombre": v.get("nombre", k)}
                for k, v in robots_conf.items() if k not in presentes]
    return {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "host": host,
            "dispositivos": sorted(disp.values(), key=lambda d: (d["clave"] is None, d["nombre"])),
            "ausentes": ausentes}

# ----------------------------------------------------------------- presentación

COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
VERDE, AMARILLO, ROJO, GRIS, NEGRITA = "32", "33", "31", "90", "1"


def c(txt, color):
    return "\033[{}m{}\033[0m".format(color, txt) if (COLOR and color) else txt


def semaforo(v, bueno, malo, mayor_es_mejor=True):
    if v is None:
        return GRIS
    if mayor_es_mejor:
        return VERDE if v >= bueno else (ROJO if v < malo else AMARILLO)
    return VERDE if v <= bueno else (ROJO if v > malo else AMARILLO)


def f(v, fmt="{:.0f}", nada="-"):
    return nada if v is None else fmt.format(v)


def dur(s):
    if s is None:
        return "-"
    s = int(s)
    return "{}h{:02d}m".format(s // 3600, s % 3600 // 60) if s >= 3600 else "{}m{:02d}s".format(s // 60, s % 60)


def tabla(filas, encabezado):
    """filas: lista de listas de (texto, color)."""
    anchos = [len(h) for h in encabezado]
    for fila in filas:
        for i, (t, _) in enumerate(fila):
            anchos[i] = max(anchos[i], len(t))
    lineas = ["  ".join(c(h.ljust(anchos[i]), NEGRITA) for i, h in enumerate(encabezado))]
    for fila in filas:
        lineas.append("  ".join(c(t.ljust(anchos[i]), col) for i, (t, col) in enumerate(fila)))
    return "\n".join(lineas)


def imprimir(e):
    if "error" in e:
        print(c("ERROR: " + e["error"], ROJO))
        print("Revisa: usuario/IP del host en robonet.json y que tu llave esté autorizada en la Jetson host\n"
              "  (ssh-copy-id -i ~/.ssh/diff_robot_jetson USUARIO@192.168.55.1).")
        return
    h = e["host"]
    temp = num(h.get("temp_mc"))
    print(c("Red de pruebas", NEGRITA), e["ts"])
    if not h.get("iface"):
        print(c("  El host {} NO tiene ninguna interfaz en modo AP: el hotspot está apagado.".format(
            h.get("hostname", "?")), ROJO))
        print("  Levántalo en la Jetson host:  sudo nmcli con up robonet-ap")
        return
    print("  Host {} | {} SSID '{}' | canal {} | {} | temp {} °C | carga {} | consulta {} s".format(
        h.get("hostname"), h["iface"], h.get("ssid"), h.get("canal"), h.get("txpower"),
        f(temp / 1000 if temp else None, "{:.0f}"), h.get("load", "-").split()[0] if h.get("load") else "-",
        h.get("consulta_s")))
    if h.get("stations_err"):
        print(c("  iw station dump falló: " + h["stations_err"] + " (prueba con sudo en el host)", AMARILLO))
    ds = e["dispositivos"]
    print("  {} dispositivo(s) conectado(s)\n".format(len(ds)))

    if ds:
        filas = []
        for d in ds:
            s = d.get("senal_prom_dbm") if d.get("senal_prom_dbm") is not None else d.get("senal_dbm")
            filas.append([
                (d["nombre"], NEGRITA if d["clave"] else ""),
                (d["ip"] or "sin IP", "" if d["ip"] else ROJO),
                (d["mac"], GRIS),
                (f(s), semaforo(s, -60, -72)),
                ("{}/{}".format(f(d.get("tx_mbps")), f(d.get("rx_mbps"))), ""),
                (f(d.get("reintentos_pct"), "{:.1f}"), semaforo(d.get("reintentos_pct"), 10, 30, False)),
                (f(d.get("inactivo_ms")), semaforo(d.get("inactivo_ms"), 1000, 5000, False)),
                (dur(d.get("conectado_s")), ""),
                (f(d.get("ping_prom_ms"), "{:.1f}"), semaforo(d.get("ping_prom_ms"), 10, 50, False)),
                (f(d.get("ping_max_ms"), "{:.1f}"), semaforo(d.get("ping_max_ms"), 30, 150, False)),
                (f(d.get("ping_jitter_ms"), "{:.1f}"), semaforo(d.get("ping_jitter_ms"), 5, 20, False)),
                (f(d.get("perdida_pct")), semaforo(d.get("perdida_pct"), 0, 10, False)),
            ])
        print(tabla(filas, ["EQUIPO", "IP", "MAC", "dBm", "tx/rx Mb/s", "reint%", "inact ms",
                            "conectado", "ping ms", "máx", "jitter", "pérd%"]))
        print()

        filas = []
        for d in ds:
            if not d["clave"] and "robot" not in d:
                continue
            r = d.get("robot")
            if not r:
                filas.append([(d["nombre"], NEGRITA), ("SSH falló: " + d.get("robot_err", "omitido"),
                              ROJO if d.get("robot_err") else GRIS)] + [("", "")] * 6)
                continue
            lid = r.get("lidar")
            conts = r.get("contenedores", [])
            nombres = [x.split("|")[0] for x in conts]
            if "scan_hz" in r:
                scan = (r["scan_hz"] + " Hz", semaforo(num(r["scan_hz"]), 5, 2))
            elif "scan_err" in r:
                scan = (r["scan_err"], ROJO)
            else:
                scan = ("-", GRIS)
            t = num(r.get("temp_mc"))
            t = t / 1000 if t else None
            filas.append([
                (d["nombre"], NEGRITA),
                ("{} ms".format(d.get("ssh_ms")), semaforo(d.get("ssh_ms"), 500, 2000, False)),
                ("SÍ " + os.path.basename(r.get("lidar_tty", "")) if lid else "NO", VERDE if lid else ROJO),
                ("SÍ" if r.get("mcu") else "NO", VERDE if r.get("mcu") else ROJO),
                (",".join(nombres) if nombres else (r.get("docker_err", "ninguno")[:30]),
                 VERDE if nombres else AMARILLO),
                scan,
                (f(num(r.get("wifi_dbm"))), semaforo(num(r.get("wifi_dbm")), -60, -72)),
                ("{} °C | carga {} | mem {}% | up {}".format(
                    f(t), (r.get("load") or "-").split()[0], r.get("mem_libre_pct", "-"),
                    dur(num(r.get("uptime_s")))), semaforo(t, 70, 85, False)),
            ])
        if filas:
            print(tabla(filas, ["ROBOT", "SSH", "LIDAR", "Hackerboard", "contenedores", "/scan",
                                "dBm robot", "sistema"]))
            print()
    for a in e["ausentes"]:
        print(c("  {} ({}): NO conectado".format(a["nombre"], a["clave"]), ROJO))


CAMPOS_CSV = ["ts", "nombre", "hostname", "ip", "mac", "senal_dbm", "senal_prom_dbm", "tx_mbps",
              "rx_mbps", "reintentos_pct", "inactivo_ms", "conectado_s", "ping_prom_ms", "ping_max_ms",
              "ping_jitter_ms", "perdida_pct", "ssh_ms", "lidar", "scan_hz", "wifi_dbm_robot", "temp_c"]


def guardar_csv(ruta, e):
    if "error" in e or not e["host"].get("iface"):
        return
    nuevo = not os.path.exists(ruta)
    with open(ruta, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CAMPOS_CSV, extrasaction="ignore")
        if nuevo:
            w.writeheader()
        for d in e["dispositivos"]:
            r = d.get("robot", {})
            t = num(r.get("temp_mc"))
            fila = dict(d, ts=e["ts"], lidar=(1 if r.get("lidar") else 0) if r else "",
                        scan_hz=r.get("scan_hz", ""), wifi_dbm_robot=r.get("wifi_dbm", ""),
                        temp_c=(t / 1000 if t else ""))
            w.writerow(fila)
        for a in e["ausentes"]:
            w.writerow({"ts": e["ts"], "nombre": a["nombre"], "hostname": a["clave"]})

# ----------------------------------------------------------------- main


def main():
    ap = argparse.ArgumentParser(description="Estado de la red WiFi de pruebas (hotspot en la Jetson host).")
    ap.add_argument("modo", nargs="?", default="estado", choices=["estado", "vigilar"])
    ap.add_argument("-n", "--intervalo", type=float, default=3.0, help="segundos entre refrescos (vigilar)")
    ap.add_argument("-c", "--config", default=CONF_DEF)
    ap.add_argument("--local", action="store_true", help="correr en la propia Jetson host")
    ap.add_argument("--ros", action="store_true", help="medir Hz de /scan dentro del contenedor del robot (+~8 s)")
    ap.add_argument("--sin-ssh", action="store_true", help="solo datos de radio y ping; no entrar a los robots")
    ap.add_argument("--sondear-todos", action="store_true",
                    help="entrar por SSH también a equipos que no estén en robots (usuario = hostname)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--csv", metavar="ARCHIVO", help="agregar una fila por equipo por ciclo")
    args = ap.parse_args()

    with open(args.config) as fh:
        conf = json.load(fh)
    local = args.local or hay_ap_local()
    if not local and conf.get("host", {}).get("usuario", "CAMBIAR") in ("", "CAMBIAR"):
        sys.exit("Pon el usuario de la Jetson host en {} (campo host.usuario).".format(args.config))
    ssh = Ssh(conf, local)

    try:
        while True:
            e = recolectar(conf, ssh, args)
            if args.csv:
                guardar_csv(args.csv, e)
            if args.json:
                print(json.dumps(e, ensure_ascii=False, indent=1))
            else:
                if args.modo == "vigilar":
                    sys.stdout.write("\033[H\033[2J")
                imprimir(e)
                if args.modo == "vigilar":
                    print(c("\n(refresca cada {:g} s, Ctrl+C para salir)".format(args.intervalo), GRIS))
            sys.stdout.flush()
            if args.modo != "vigilar":
                return 1 if "error" in e else 0
            time.sleep(args.intervalo)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
