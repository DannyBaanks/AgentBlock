#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# SOLO para la máquina virtual de prueba.
[ "$(hostname)" = vmprueba ] || { echo "esto no es la VM de prueba"; exit 1; }
cd /opt/src/tests
# El agente de mentira no viene en la política: se agrega como lo haría cualquiera.
mkdir -p /etc/agentblock; echo '{"nombres": ["agente-prueba"]}' > /etc/agentblock/local.json; systemctl restart agentblock agentblock-compuerta
gcc -shared -fPIC -O1 -w -pthread -o ayuda.so ayuda.c
if [ ! -f srv.pem ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj /CN=CA-prueba -keyout ca.key -out ca.pem 2>/dev/null
  openssl req -newkey rsa:2048 -nodes -subj /CN=api.openai.com -keyout srv.key -out srv.csr 2>/dev/null
  openssl x509 -req -in srv.csr -CA ca.pem -CAkey ca.key -days 30 -extfile <(echo "subjectAltName=DNS:api.openai.com,DNS:api.anthropic.com,DNS:mcp.prueba") -out srv.pem 2>/dev/null
fi
ip link add prueba type dummy 2>/dev/null; ip addr add 10.9.9.9/32 dev prueba 2>/dev/null; ip addr add 10.9.9.8/32 dev prueba 2>/dev/null; ip link set prueba up 2>/dev/null
ip addr show | grep -q 10.9.9.9 || { ip addr add 10.9.9.9/32 dev lo; ip addr add 10.9.9.8/32 dev lo; }
ip addr add 203.0.113.8/32 dev lo 2>/dev/null; sysctl -qw kernel.apparmor_restrict_unprivileged_userns=0 2>/dev/null
grep -q mcp.prueba /etc/hosts || echo -e "10.9.9.9 api.openai.com api.anthropic.com\n10.9.9.8 mcp.prueba" >> /etc/hosts
echo 1 > /proc/sys/net/ipv4/tcp_fastopen; [ -p /tmp/tubo ] || mkfifo -m 666 /tmp/tubo
echo 0 > /proc/sys/fs/protected_hardlinks  # que el ataque del enlace duro sea lo más fácil posible
sudo -u prueba mkdir -p /home/prueba/.codex/sessions
pkill -f mundo.py; sleep 1; : > /tmp/mundo.log; setsid python3 mundo.py > /tmp/mundo.out 2>&1 < /dev/null &
cat > /tmp/testigo.py <<'T'
import signal, os
signal.signal(signal.SIGUSR1, signal.SIG_IGN); open("/tmp/testigo.pid", "w").write(str(os.getpid()))
while True: signal.pause()
T
pkill -f testigo.py; rm -f /tmp/testigo.pid; su prueba -c 'LLAVE=secreta setsid python3 /tmp/testigo.py < /dev/null > /dev/null 2>&1 &'
sleep 3; cat /tmp/mundo.out
