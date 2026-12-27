# SPDX-License-Identifier: Apache-2.0
"""AgentBlock: un switch para que los agentes puedan platicar y no puedan actuar."""
VERSION = "0.3.0"
SOCKET = "/run/agentblock/control.sock"
STATE_FILE = "/run/agentblock/estado"      # lo escribe root, lo lee cualquiera
GW_PORT = 47611
DNS_PORT = 47612
