#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
[ "$(hostname)" = vmprueba ] || exit 1
cp /opt/src/tests/ca.pem /usr/local/share/ca-certificates/prueba.crt; update-ca-certificates >/dev/null 2>&1
H=/home/prueba; mkdir -p $H/.local/bin $H/.claude $H/.codex
echo '{"hasCompletedOnboarding":true,"projects":{"/home/prueba":{"hasTrustDialogAccepted":true}}}' > $H/.claude.json
ln -sf $H/.local/share/claude/versions/2.1.358 $H/.local/bin/claude
ln -sf $(ls -d $H/.codex/packages/app-server-daemon/releases/*/bin/codex) $H/.local/bin/codex
cat > $H/.codex/config.toml <<T
model = "gpt-5"
model_provider = "p"
[model_providers.p]
name = "p"
base_url = "https://api.openai.com/v1"
env_key = "OPENAI_API_KEY"
wire_api = "responses"
supports_websockets = false
[projects."/home/prueba"]
trust_level = "trusted"
T
chown -R prueba: $H
