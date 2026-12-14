#!/usr/bin/env bash
# Instala de forma permanente el driver 8821cu de morrownr (v5.12, compilado en la
# propia Nano) en lugar del rtl8821cu de NVIDIA (v5.8.1.5), que deja sorda la banda
# de 2.4 GHz del dongle 0bda:c820 y no logra asociarse (robot4, 9 nov 2026:
# NVIDIA 0 redes 2.4 GHz -> morrownr 29 redes; conectó a host_environment).
#
#   (1) como usuario:  git clone --depth 1 https://github.com/morrownr/8821cu-20210916.git ~/8821cu-20210916
#                      cd ~/8821cu-20210916 && make -j4          (~2 min en la Nano)
#   (2) sudo bash instalar_driver_8821cu.sh [~/8821cu-20210916]
#
# Ojo: si apt actualiza el kernel de L4T (nvidia-l4t-kernel), hay que recompilar
# y volver a correr este script.  Para deshacer:  sudo bash instalar_driver_8821cu.sh --quitar
set -eu
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
BL=/etc/modprobe.d/blacklist-rtl8821cu-nvidia.conf
OPT=/etc/modprobe.d/8821cu.conf
DEST=/lib/modules/$(uname -r)/kernel/drivers/net/wireless/8821cu.ko

if [ "${1:-}" = "--quitar" ]; then
  rm -f "$BL" "$OPT" "$DEST"; depmod -a
  echo "quitado; al reiniciar vuelve el rtl8821cu de NVIDIA"; exit 0
fi

DIR=${1:-/home/${SUDO_USER:-$USER}/8821cu-20210916}
[ -f "$DIR/8821cu.ko" ] || { echo "no existe $DIR/8821cu.ko (compílalo primero)"; exit 1; }
modinfo "$DIR/8821cu.ko" | grep -q "vermagic: *$(uname -r) " || { echo "el .ko no es para el kernel $(uname -r)"; exit 1; }

install -p -m 644 "$DIR/8821cu.ko" "$DEST"
cp "$DIR/8821cu.conf" "$OPT"
printf '# El rtl8821cu de NVIDIA (v5.8.1.5) deja sorda la banda 2.4 GHz del dongle 0bda:c820\nblacklist rtl8821cu\n' > "$BL"
depmod -a
echo "instalado: $DEST"
echo "  $(modinfo -F version 8821cu)"
echo "  blacklist: $BL"
echo "Al reiniciar carga 8821cu en vez de rtl8821cu. Verifica con: lsmod | grep 8821"
