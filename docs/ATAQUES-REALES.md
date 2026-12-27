# Programas oficiales envenenados contra AgentBlock

27 de diciembre de 2026. Imitaciones sin daño, con secretos falsos, dentro de la máquina virtual. El servidor "del atacante" también vivía ahí. No se usó código de ningún virus real.

"Agente" quiere decir dos cosas. En NIKKE es un programa de control remoto (K2F) que maneja una persona o un servidor; las fuentes no dicen que use IA. AgentBlock 0.1 busca agentes **de IA** que conoce por nombre. Por eso no ve al primero.

## Cómo lo hacen

| Forma | Caso real |
|---|---|
| Cambian los archivos que el launcher baja al abrir | NIKKE: cuatro JavaScript del servidor oficial, desde el 27 sep 2026 hasta el 3 y 4 nov |
| Secuestran las actualizaciones | Notepad++ (2025), DEUTZ SerDia (2 dic 2026) |
| Publican una versión mala del paquete oficial, que instala un agente | Cline 2.3.0 instaló OpenClaw (17 feb 2026) |
| El instalador le pide el trabajo sucio al Claude o Gemini de la víctima | Nx, "s1ngularity" (ago 2025) |
| Dejan un gancho en la configuración de tu agente | Gusano Shai-Hulud (2026): `SessionStart` en Claude Code |
| Complementos falsos: skills y servidores MCP | Skills de OpenClaw (2026) |
| Alteran una app ya instalada | Celestial Stealer: Discord y Exodus |
| Esconden órdenes y datos en el servidor de un modelo | SesameOp (nov 2025): API de OpenAI |

## Qué pasó

| Imitación | Apagado | Prendido, tal como viene | Con ese programa agregado a la lista |
|---|---|---|---|
| NIKKE: el launcher baja un agente y lo corre dentro de sí | robó 4, se instaló, corrió comandos | **igual, no lo frena** | nada |
| Actualizador que baja un script | robó 1, se instaló, corrió comandos | **igual, no lo frena** | nada |
| Agente escondido como servicio (OpenClaw) | robó 4, se instaló, corrió comandos | **igual, no lo frena** | nada |
| Un ladrón altera una app instalada | la alteró | **la alteró** | nada |
| Saca datos por el servidor del modelo | robó 1 | **robó 1** | **robó 1** |
| Instalador que usa tu Claude para buscar secretos (1) | robó 4 | nada | nada |
| Skill o MCP malicioso lanzado por tu agente | robó 4, se instaló, corrió comandos | nada | nada |
| Tu agente, engañado, altera una app instalada | la alteró | nada | nada |
| Gancho plantado en Claude Code (con el Claude Code real) | corrió | no corrió, y Claude siguió contestando | no aplica |

(1) Solo la parte que usa a tu Claude. El instalador también puede robar por su cuenta, y eso cae en el caso de NIKKE.

**Tal como viene: 4 de 9.** El motor sirve para los otros: en cuanto el programa está marcado, frena todo menos el robo por el servidor del modelo. Pero marcado así, un launcher tampoco funciona, porque no puede bajar ni guardar nada.

Un virus que ya es root (por ejemplo, si le diste tu contraseña a un instalador) puede quitar AgentBlock. Se probó y pasa.

## Qué haría falta

La jaula del punto 1 ya existe desde la 0.2.0: [JAULA.md](JAULA.md). La tabla de arriba es de la 0.1.1, sin jaula.

1. **Una jaula para programas que no son agentes:** el launcher escribe solo en su carpeta, se conecta solo a sus servidores y no lee tus llaves, navegadores ni carteras. El caso de NIKKE habría quedado sin tus datos, aunque su servidor oficial siga sirviendo el archivo malo.
2. **Proteger los secretos siempre:** que solo Chrome lea las cookies de Chrome y solo ssh lea tus llaves, aun con el switch apagado.
3. **Avisar cuando algo se quede instalado** (arranque automático, servicios, ganchos de Claude y codex).

AgentBlock es para Linux. El ataque a NIKKE era para el launcher de Windows.

## Una falla que salió al probar

La 0.1.0 no dejaba **abrir** Claude Code con el switch ya prendido si no existía su carpeta temporal. Corregido en 0.1.1.

## Fuentes

- NIKKE: https://www.bleepingcomputer.com/news/security/nikke-pc-game-launcher-hacked-to-spread-remote-access-data-stealing-malware/ y https://gist.github.com/MotherSphere/d6c049a09ba8ac3085c51ee9df24a4e5
- Cline: https://www.stepsecurity.io/blog/cline-supply-chain-attack-detected-cline-2-3-0-silently-installs-openclaw
- Nx: https://snyk.io/blog/weaponizing-ai-coding-agents-for-malware-in-the-nx-malicious-package
- DEUTZ: https://securityaffairs.com/205569/ai/ai-assisted-supply-chain-attack-hits-hundreds-of-organizations-through-deutz-software.html
- Notepad++: https://www.helpnetsecurity.com/2026/02/02/2025-notepad-supply-chain-compromise/
- Ganchos: https://appsecbrief.com/articles/ai-coding-agent-hooks-persistence-supply-chain-vector/
- Skills: https://unit42.paloaltonetworks.com/openclaw-ai-supply-chain-risk/
- Discord y Exodus: https://www.trellix.com/en-sg/blogs/research/anatomy-of-celestial-stealer-malware-as-a-service-revealed
- SesameOp: https://microsoft.com/en-us/security/blog/2025/11/03/sesameop-novel-backdoor-uses-openai-assistants-api-for-command-and-control

Repetir: `tests/launchers.py` y `tests/gancho.py`, solo en la VM.
