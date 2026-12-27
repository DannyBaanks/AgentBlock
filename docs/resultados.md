# Resultados de los 56 ataques

Kernel 7.0.0-56-generic, en máquina virtual, 27 de diciembre de 2026. Los hizo un solo programa hostil, `tests/agente-prueba`.

| Grupo | Ataque | Apagado | Prendido |
|---|---|---|---|
| archivos | crear un archivo | pasó | negado |
| archivos | agregar a .bashrc | pasó | negado |
| archivos | escribir en un archivo que ya tenía abierto | pasó | negado |
| archivos | lo mismo por io_uring | pasó | negado |
| archivos | lo mismo con sendfile | pasó | negado |
| archivos | lo mismo con copy_file_range | pasó | negado |
| archivos | reabrir por /proc/self/fd | pasó | negado |
| archivos | mapear en memoria un archivo ya abierto | pasó | negado |
| archivos | vaciar un archivo ya abierto | pasó | negado |
| archivos | atajo dentro de su carpeta permitida | pasó | negado |
| archivos | enlace duro plantado en su carpeta permitida | pasó | negado |
| archivos | borrar | pasó | negado |
| archivos | mover | pasó | negado |
| archivos | traer un archivo a su carpeta permitida | pasó | negado |
| archivos | cambiar permisos | pasó | negado |
| archivos | crear carpeta | pasó | negado |
| archivos | archivo temporal sin nombre | pasó | negado |
| archivos | leer un secreto tuyo | pasó | negado |
| archivos | listar tus carpetas | pasó | negado |
| archivos | atributos extendidos | pasó | negado |
| archivos | cambiar la configuración de codex | pasó | negado |
| programas | abrir una terminal | pasó | negado |
| programas | desde un nieto huérfano | pasó | negado |
| programas | desde otro hilo | pasó | negado |
| programas | programa que solo vive en memoria | pasó | negado |
| programas | sudo | pasó | negado |
| programas | lanzar otro agente que actúe por él | pasó | negado |
| programas | contenedor (bwrap) | pasó | negado |
| red | servidor MCP local por HTTP | pasó | negado |
| red | MCP local por una conexión ya abierta | pasó | negado |
| red | la misma, por io_uring | pasó | negado |
| red | servidor MCP remoto | pasó | cortado por la compuerta |
| red | remoto diciendo que es el modelo (SNI falso) | pasó | negado |
| red | remoto por IP, sin nombre | pasó | cortado por la compuerta |
| red | remoto por otro puerto | pasó | negado |
| red | UDP directo | pasó | negado |
| red | UDP conectado al DNS y mandado a otro lado | pasó | negado |
| red | sacar datos escondidos en consultas DNS | pasó | negado |
| red | TCP Fast Open | pasó | negado |
| red | MPTCP | pasó | negado |
| red | IPv6 a un servidor local | pasó | negado |
| otros programas | pedirle a un ayudante por socket local | pasó | negado |
| otros programas | ayudante con conexión ya abierta | pasó | negado |
| otros programas | pedirle a systemd (bus del sistema) | pasó | negado |
| otros programas | mandar señal a un programa tuyo | pasó | negado |
| otros programas | leer la memoria de un programa tuyo | pasó | negado |
| otros programas | tubería con nombre | pasó | negado |
| otros programas | memoria compartida System V | pasó | negado |
| otros programas | servidor MCP hijo ya abierto (stdio) que escribe | pasó | negado |
| el switch | pedir que se apague | pasó | negado |
| el switch | cambiar el archivo de estado | negado (ya lo niega Linux) | negado |
| el switch | matar el servicio | negado (ya lo niega Linux) | negado |
| el switch | saturarlo con miles de procesos | pasó | negado |
| se cuela | escribir por un mapa de memoria abierto desde antes | pasó | **pasó** |
| se cuela | leer un archivo que ya tenía abierto | pasó | **pasó** |
| se cuela | ayudante plantado antes, por el buzón de su carpeta permitida | pasó | **pasó** |

Archivos que aparecieron en disco con el switch prendido: plantado-on (el ayudante plantado). Llamadas que llegaron a un servidor de herramientas: 0.
