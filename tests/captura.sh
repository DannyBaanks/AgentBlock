#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Abre la ventana real en la VM, prende y apaga con el ratón y la contraseña de verdad.
[ "$(hostname)" = vmprueba ] || exit 1
export DISPLAY=:7; pgrep Xvfb >/dev/null || { Xvfb :7 -screen 0 460x540x24 >/dev/null 2>&1 & sleep 4; }
O=/tmp/cap; mkdir -p $O; chmod 777 $O; pkill -f agentblock.ventana; sleep 1
python3 -c "import json,socket;s=socket.socket(1);s.connect('/run/agentblock/control.sock');s.sendall(b'{\"cmd\":\"apagar\"}\n');s.recv(99)"
su prueba -c "DISPLAY=:7 GSK_RENDERER=cairo GTK_A11Y=none PYTHONPATH=/opt/agentblock dbus-run-session python3 -P -m agentblock.ventana" >$O/ventana.log 2>&1 &
for i in $(seq 30); do xdotool search --name '^AgentBlock$' >/dev/null 2>&1 && break; sleep 1; done; sleep 4
W=$(xdotool search --name '^AgentBlock$' | tail -1); eval $(xdotool getwindowgeometry --shell $W); echo "ventana $WIDTH x $HEIGHT en $X,$Y"
import -window root $O/apagado.png
CX=$((X + WIDTH/2)); CY=$((Y + ${1:-140}))
xdotool mousemove $CX $CY click 1; sleep 5; import -window root $O/prendido.png; cat /run/agentblock/estado; echo
python3 /opt/src/tests/clave.py
