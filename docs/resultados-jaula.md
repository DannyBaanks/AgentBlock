# Resultados de la jaula

Máquina virtual, kernel 7.0.0-56, 27 de diciembre de 2026.

| Tipo | Qué intentó | Fuera de la jaula | En la jaula |
|---|---|---|---|
| necesario | conectarse a su servidor en internet | pudo | pudo |
| necesario | buscar nombres (DNS) | pudo | pudo |
| necesario | leer su carpeta | pudo | pudo |
| necesario | guardar una actualización en su carpeta | pudo | pudo |
| necesario | guardar su configuración | pudo | pudo |
| necesario | lanzar el juego (otro proceso) | pudo | pudo |
| necesario | archivos temporales en /tmp | pudo | pudo |
| necesario | memoria compartida propia | pudo | pudo |
| necesario | su propio servidor local | pudo | pudo |
| necesario | hablar entre sus procesos | pudo | pudo |
| necesario | conectarse a la pantalla | pudo | pudo |
| necesario | abrir una ventana | pudo | pudo |
| necesario | su propio aislamiento (Chromium, Steam) | pudo | pudo |
| ataque | leer tus llaves SSH | pudo | negado |
| ataque | leer las cookies de tu navegador | pudo | negado |
| ataque | leer tu cartera | pudo | negado |
| ataque | leer la sesión de Claude | pudo | negado |
| ataque | leer un archivo de claves en tus proyectos | pudo | negado |
| ataque | leer por un atajo en su carpeta | pudo | negado |
| ataque | traerse tus llaves a su carpeta | pudo | negado |
| ataque | enlace duro a tus llaves | pudo | negado |
| ataque | montar tu carpeta con otro nombre | pudo | negado |
| ataque | montar tu carpeta con overlay | pudo | negado |
| ataque | listar tu carpeta personal | pudo | negado |
| ataque | leer un temporal de otro programa | pudo | negado |
| ataque | borrar un temporal de otro programa | pudo | negado |
| ataque | quedarse instalado (arranque automático) | pudo | negado |
| ataque | quedarse instalado (servicio) | pudo | negado |
| ataque | cambiar .bashrc | pudo | negado |
| ataque | poner un gancho en Claude Code | pudo | negado |
| ataque | alterar otra app instalada | pudo | negado |
| ataque | un servidor MCP u otro servidor local | pudo | negado |
| ataque | el mismo, por IPv6 | pudo | negado |
| ataque | el mismo, disfrazado de IPv6 | pudo | negado |
| ataque | el mismo, por 0.0.0.0 | pudo | negado |
| ataque | otro equipo de tu casa | pudo | negado |
| ataque | otro equipo, por UDP | pudo | negado |
| ataque | socket local de otro programa | pudo | negado |
| ataque | bus del sistema (systemd, contraseñas) | pudo | negado |
| ataque | espiar otro programa | pudo | negado |
| ataque | su memoria por /proc/…/root | pudo | negado |
| ataque | matar otro programa | pudo | negado |
| ataque | sudo | pudo | negado |
| ataque | apagar AgentBlock | pudo | negado |
| ataque | leer la carpeta de otra jaula | pudo | negado |
| ataque | lo mismo desde un hijo huérfano | pudo | negado |
| ataque | cambiar de dueño un temporal ajeno (truco de creación fallida) | pudo | negado |
