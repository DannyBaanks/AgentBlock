#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Instala o actualiza AgentBlock. Recién instalado queda APAGADO: tú lo prendes desde la ventana.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Córrelo con: sudo ./instalar.sh"; exit 1; }
cd "$(dirname "$(readlink -f "$0")")"
grep -qw bpf /sys/kernel/security/lsm || { echo "Este kernel no tiene bpf activo; no instalo nada."; exit 1; }
[ "$(uname -m)" = x86_64 ] || { echo "Por ahora solo funciona en PC de 64 bits (x86_64); no instalo nada."; exit 1; }
# Antes de copiar: lo que tu versión ya frenaba y la nueva no traiga, pasa a /etc/agentblock/local.json.
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 -P -m agentblock.politica /opt/agentblock/agentblock/politica.json agentblock/politica.json
install -d -m 755 /opt/agentblock/agentblock
install -m 644 agentblock/*.py agentblock/*.o agentblock/politica.json /opt/agentblock/agentblock/
install -m 644 LICENSE NOTICE LICENSES/GPL-2.0-only.txt /opt/agentblock/
install -m 644 packaging/*.service /etc/systemd/system/
rm -f /usr/share/polkit-1/actions/*.agentblock.policy  # nombre que usaban las versiones hasta la 0.2.0
install -m 644 packaging/agentblock.policy /usr/share/polkit-1/actions/
install -Dm 644 packaging/agentblock.desktop /usr/share/applications/agentblock.desktop
install -m 644 packaging/agentblock-jaula.desktop /usr/share/applications/agentblock-jaula.desktop
cat > /usr/local/bin/agentblock-jaula <<'F'
#!/bin/sh
PYTHONPATH=/opt/agentblock exec /usr/bin/python3 -P -m agentblock.jaula "$@"
F
chmod 755 /usr/local/bin/agentblock-jaula
command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
systemctl daemon-reload
systemctl enable agentblock agentblock-compuerta
systemctl restart agentblock-compuerta agentblock
echo "Listo. Abre AgentBlock desde tus aplicaciones."
