# AgentBlock

Un switch para Linux. **Prendido:** tus agentes de IA pueden platicar, pero no pueden tocar nada en tu PC. **Apagado:** todo como siempre.

![La ventana de AgentBlock](docs/capturas/ventana.png)

> **Prototipo.** Se probó en una máquina virtual con Ubuntu 24.04 y su kernel 7.0. No es un antivirus y tiene huecos conocidos: están en [docs/DISENO.md](docs/DISENO.md#qué-se-cuela).

## Instalar

Necesitas Ubuntu 24.04 en una PC de 64 bits (x86_64). No baja ni compila nada.

```
sudo ./instalar.sh
```

Queda apagado. Ábrelo desde tus aplicaciones. Para actualizar, corre lo mismo con la versión nueva. Para quitarlo: `sudo ./desinstalar.sh`.

## Qué hace

- **Prender es un clic. Apagar pide tu contraseña**, y un agente no puede hacerlo.
- **Frena a los agentes de terminal que reconoce:** Claude Code, Codex, Gemini CLI, opencode, Copilot CLI, Aider, Goose y otros, con todo lo que lancen. Hasta ahora solo se probaron de verdad los dos primeros.
- **Frena a los servidores MCP que reconoce en tu PC.** Si los usas para entrar a tu PC desde fuera, ese acceso se corta hasta que lo apagues.
- **Mete a los launchers en una jaula:** Steam, Lutris, Heroic, Minecraft y otros solo ven su propia carpeta. De ellos solo se probó Lutris. Para cualquier otro programa: clic derecho, "Abrir con", **Abrir en jaula**. Ver [docs/JAULA.md](docs/JAULA.md).
- **Aguanta caídas y reinicios:** sigue como lo dejaste.
- **Anota lo que frenó** en `/var/log/agentblock/recibos.jsonl`.

## Qué no hace

- No cubre lo que un agente hace en la nube, ni apps de escritorio como Claude Desktop o Cursor.
- No reconoce a un agente o servidor que no esté en su lista, ni a los servidores MCP dentro de contenedores. Puedes agregarlos.
- No frena a un launcher que abras fuera de la jaula.

## Agregar un agente, un servidor o una carpeta

Va en `/etc/agentblock/local.json`, que solo edita root y que las actualizaciones no tocan. Lo que pongas se suma a [`agentblock/politica.json`](agentblock/politica.json), con los mismos nombres:

```json
{
  "nombres": ["mi-agente"],
  "ejecutores": [{"nombre": "mi servidor", "programa": "/mi-servidor/"}],
  "jaulas": {"Steam": {"carpetas": ["Juegos/Steam"]}}
}
```

Después: `sudo systemctl restart agentblock agentblock-compuerta`. Si el archivo tiene un error, no se usa y la ventana te avisa.

## Licencia

[Apache 2.0](LICENSE), con una excepción: el programa que corre dentro del kernel, `bpf/agentblock.bpf.c`, y su versión compilada, `agentblock/agentblock.bpf.o`, son [GPL-2.0-only](LICENSES/GPL-2.0-only.txt). El kernel exige una licencia compatible con GPL para ese tipo de programa. Son piezas separadas: el servicio lo carga, no se mezcla con él. Ver [NOTICE](NOTICE).

Los nombres de otros productos son de sus dueños. AgentBlock no tiene relación con ellos.
