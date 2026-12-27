# La jaula para launchers

Un launcher en jaula puede abrir, usar internet, la pantalla, el sonido y los controles, y guardar en su propia carpeta. No puede ver tus archivos, claves, navegador ni carteras, quedarse instalado, ni hablar con servidores MCP, con otros programas o con otros equipos de tu casa.

## Cómo se usa

- **Los de la lista** (Steam, Lutris, Heroic, Minecraft, Prism, Itch, Bottles y Minigalaxy) entran solos cuando el switch está prendido.
- **Cualquier otro:** clic derecho en el archivo, "Abrir con", **Abrir en jaula**. Esta jaula vale aunque el switch esté apagado. Desde la terminal: `agentblock-jaula programa`.

Un launcher que no está en la lista y que abres normal **no** queda protegido, ni con el switch prendido.

"Abrir en jaula" le da al programa una carpeta personal nueva y vacía (`~/.local/share/agentblock/jaulas/`), así que la primera vez pide iniciar sesión. También ve la carpeta donde está, si es solo suya (por ejemplo `~/Juegos/nikke/`). Si está suelto en Descargas o Escritorio, solo ve su propio archivo.

## Cómo funciona

El mismo motor del kernel, con otra marca. Al revés que un antivirus, no busca lo malo: niega todo y permite lo que la jaula necesita. La marca se hereda, así que lo que baje o lance el launcher queda en la misma jaula. En `/tmp` cada jaula solo toca lo que creó ella.

## Pruebas (máquina virtual, kernel 7.0.0-56)

- **34 ataques desde adentro, 34 negados.** Cada uno se probó antes fuera de la jaula, donde sí funcionó. Incluyen atajos, enlaces duros, montar tu carpeta con otro nombre, overlay, hijos huérfanos y servidores locales por IPv4, IPv6 y 0.0.0.0. Detalle en `docs/resultados-jaula.md`.
- **13 cosas sanas, 13 funcionan:** internet, DNS, actualizarse, guardar, lanzar el juego, temporales, abrir ventana y el aislamiento que usan Chromium y Steam.
- **Imitación de NIKKE:** libre, robó 4 secretos, se quedó instalada y corrió comandos. En jaula bajó el mismo código malo, pero no sacó ninguno ni dejó nada instalado.
- **Launcher real:** Lutris 0.5.14 abrió su ventana, tanto con "Abrir en jaula" como abierto normal con el switch prendido.
- Las pruebas anteriores (56 ataques, 17 revisiones, Claude Code y codex reales) siguieron dando lo mismo.

## Lo que la jaula no evita

- **Lo que le das al propio launcher.** Si está envenenado, puede robar la cuenta y la contraseña que escribas en él. En NIKKE, eso incluye la cuenta del juego.
- **La pantalla, si tu sesión es X11.** Se probó: ahí puede tomar foto de toda la pantalla, y X11 también permite leer el teclado. En Wayland no ve las ventanas que son nativas de Wayland, pero eso no se probó.
- **El micrófono:** el permiso de sonido lo incluye.
- **Usar tu internet y tu procesador**, por ejemplo para minar.
- **Un instalador al que le das tu contraseña** fuera de la jaula. Dentro, sudo está negado.
- **Fallas del propio kernel.**

## Lo que puede fallarle a un launcher sano

- Juegos guardados en otra carpeta o disco: no los ve. Hay que agregar la carpeta en `/etc/agentblock/local.json`.
- Notificaciones, icono de la barra, abrir enlaces en tu navegador y jugar por red local.
- **Sin probar:** Steam, Heroic, Minecraft, Prism, Itch, Bottles, programas de Windows con Wine, versiones Flatpak y juegos con tarjeta de video.

Repetir: `tests/jaula.py`, `tests/jaula_auto.py` y `tests/reales_jaula.py`, solo en la VM.
