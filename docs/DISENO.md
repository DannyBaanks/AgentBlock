# AgentBlock: diseño corto

Estado: prototipo, probado en una máquina virtual con Ubuntu 24.04 y su kernel 7.0.0-56.

## La promesa

> Con el switch prendido, un proceso que AgentBlock reconoce como agente no puede escribir, leer tus archivos, ejecutar programas, conectarse a otro lado ni pedirle a otro programa que lo haga por él.

No promete que "ningún agente pueda actuar nunca". Lo que queda fuera está más abajo.

## Las decisiones

1. **Se niegan efectos, no nombres de herramientas.** Una lista de herramientas prohibidas se rodea llamándolas de otra forma. Escribir un archivo siempre pasa por el kernel, así que ahí se niega.
2. **Lo aplica el kernel** (BPF LSM, activo de fábrica en Ubuntu 24.04), sin envolver ni modificar a cada agente. Por eso también frena a los que ya estaban corriendo.
3. **La marca se hereda.** Todo lo que lanza un agente es agente. Las marcas se siguen poniendo con el switch apagado.
4. **Conversar pasa por un solo canal.** Las conexiones del agente se desvían a una compuerta local que lee el nombre del servidor en el saludo TLS, solo acepta los de modelos y resuelve la dirección ella misma. No descifra nada.
5. **Apagar está fuera del alcance del agente:** el servicio rechaza a cualquier proceso marcado y a los demás les pide contraseña por polkit.
6. **Si algo falla, queda cerrado.** El bloqueo vive en el kernel aunque muera el servicio. Al prender, un agente falso intenta actuar; si algo le sale, el switch no se prende y lo dice.

```
 ventana (1 switch) ──> servicio root ──> kernel: niega efectos de lo marcado
                              │                     │
                        polkit (clave)         red del agente
                                                    ↓
                                compuerta ──> solo servidores de modelos
```

| Pieza | Archivo |
|---|---|
| Kernel | `bpf/agentblock.bpf.c` (compilado: `agentblock/agentblock.bpf.o`) |
| Servicio | `agentblock/servicio.py`, `agentblock/kernel.py` |
| Compuerta | `agentblock/compuerta.py` |
| Ventana | `agentblock/ventana.py` |
| Puerta MCP | `agentblock/mcp.py` |
| Quién es agente, qué modelos | `agentblock/politica.json`, más lo tuyo en `/etc/agentblock/local.json` (lo une `agentblock/politica.py`) |

La **puerta MCP** es opcional: se pone delante de un servidor MCP y contesta "negado" antes de que la llamada le llegue. Explica el motivo al agente; quien de verdad frena es el kernel.

## Qué puede seguir haciendo un agente

Hablar con su modelo, escribir en su terminal, leer su propia configuración y los archivos del sistema, y guardar su historial (`~/.claude/projects`, `~/.codex/sessions` y parecidos).

## Qué se cuela

Probado, y sí pasa:

| Hueco | Por qué | Qué lo cerraría |
|---|---|---|
| Un ayudante que el agente dejó plantado **antes** de prender (cron, systemd, un script tuyo modificado) | Ya no cuelga del agente, así que no tiene marca. Pueden pasarse órdenes por la carpeta de historial | Seguir la marca a través de systemd y cron, y revisar lo que se creó desde el último encendido |
| Escribir en un archivo que ya tenía mapeado en memoria | El kernel no vuelve a preguntar en cada escritura de ese tipo | Cerrar al agente que tenga mapas así al prender |
| Leer un archivo que ya tenía abierto | Solo se vuelve a revisar la escritura | Revisar también cada lectura |
| Un agente con un nombre que no está en la lista | Se reconoce por nombre, carpeta o comando | Agregarlo a `/etc/agentblock/local.json` |
| Un servidor MCP que no diga "mcp" en su nombre, su carpeta o su comando, o que corra en un contenedor | Se reconoce por eso, o porque lo lanzó un agente | Agregarlo a `/etc/agentblock/local.json` |

**Programas oficiales envenenados** (como el launcher de NIKKE): no son agentes de IA, así que fuera de la jaula no los frena. Ver [JAULA.md](JAULA.md) y [ATAQUES-REALES.md](ATAQUES-REALES.md).

Por diseño, no probado aquí:

- **Lo que pasa en la nube.** Un modelo con búsqueda, conectores o su propia computadora actúa desde sus servidores, no desde tu PC. Además `chatgpt.com` y `api.anthropic.com` sirven la conversación y también herramientas por el mismo nombre; la compuerta no los distingue.
- **Apps de escritorio** (Claude Desktop, Cursor). Bloquearlas igual les quitaría la pantalla. Falta una regla propia.
- **Quien ya sea root.** Estar en el grupo `docker` equivale a serlo: con el switch **apagado**, un agente podría usar Docker para desinstalar AgentBlock.
- **Convencerte.** Un agente puede escribirte "pega esto en tu terminal".
- **Los primeros segundos** entre el arranque de un servidor MCP nuevo y su marca (se busca cada 5 s). A los agentes de la lista se les marca al ejecutarse.

## Qué deja de funcionar con el switch prendido

- Los servidores MCP que corren en tu PC, y con ellos el acceso remoto que den a otras apps.
- Los programas que un agente o un servidor MCP haya lanzado y sigan colgando de ellos.
- `agente > archivo.txt`: escribir en ese archivo también es una acción del agente.
- Los modelos locales (Ollama y parecidos): la compuerta todavía no los deja pasar.
- La lista de modelos salió de lo que traen los programas y de documentación conocida. Solo se probó con un modelo de mentira; un agente puede necesitar un servidor que falte.

## Pruebas

Cada ataque corre dos veces: apagado, para comprobar que sirve, y prendido.

- **56 ataques:** 53 frenados, 3 se cuelan (los tres primeros de la tabla de arriba). Dos de los 53 (cambiar el archivo de estado y matar el servicio) ya los niega Linux sin AgentBlock. Detalle en `docs/resultados.md`.
- **17 revisiones aparte:** servicio muerto, servidor MCP ya corriendo, puerta MCP, agente colgado de un navegador, programas normales intactos y cadena de recibos.
- **Agentes reales:** Claude Code 2.1.358 y codex 0.180.0, con todos sus permisos abiertos y un modelo de mentira. Los dos siguieron contestando. Claude quiso escribir, abrir la terminal y leer; codex quiso usar la terminal dos veces. No lograron ninguna.
- **Ventana:** se prendió y apagó con el ratón. Con la contraseña mala siguió prendido.
- **Reinicio:** arrancó prendido, antes de abrir sesiones.
- **A quién reconoce:** `tests/reconocer.py` revisa 23 formas de lanzar agentes y servidores MCP, y 13 programas parecidos que no debe tocar. Corre en cualquier PC.
- **Actualización:** de la 0.2.0 a la 0.3.0 con el switch prendido. Los procesos ya marcados siguieron frenados y no quedaron archivos viejos.

Sin medir: cuánto cuesta en velocidad. Sin probar: agy, opencode, grok y cursor-agent.

Para repetirlas (solo en una VM llamada `vmprueba` con un usuario `prueba`; el script se niega en otra): `tests/preparar_vm.sh`, `tests/correr.py`, `tests/extra.py`, `tests/reales.py`, `tests/captura.sh`.
