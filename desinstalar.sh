#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Quita AgentBlock completo, con tus agregados. Los recibos en /var/log/agentblock se quedan.
set -uo pipefail
[ "$(id -u)" = 0 ] || { echo "Córrelo con: sudo ./desinstalar.sh"; exit 1; }
systemctl disable --now agentblock agentblock-compuerta
[ -d /opt/agentblock ] && PYTHONPATH=/opt/agentblock python3 -P -c 'from agentblock import kernel; kernel.remove()'
rm -f /etc/systemd/system/agentblock.service /etc/systemd/system/agentblock-compuerta.service /usr/local/bin/agentblock-jaula
rm -f /usr/share/polkit-1/actions/agentblock.policy /usr/share/polkit-1/actions/*.agentblock.policy
rm -f /usr/share/applications/agentblock.desktop /usr/share/applications/agentblock-jaula.desktop
rm -rf /opt/agentblock /etc/agentblock /var/lib/agentblock /run/agentblock
systemctl daemon-reload
echo "AgentBlock ya no está."
