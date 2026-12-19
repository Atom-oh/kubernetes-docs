# Redes Linux desde cero

> **Nivel inicial**: Ubuntu Server 24.04 LTS, con una ruta alternativa para Rocky Linux 9
>
> **Última actualización**: 15 de septiembre de 2026

Este curso comienza en tu primera terminal. Crea archivos e instala programas; después, configura IP y DNS, conéctate mediante SSH, aplica reglas de firewall y observa paquetes. Termina diagnosticando un pequeño servicio web y relacionando lo aprendido con Docker, Kubernetes y las redes en la nube.

No necesitas memorizar todos los comandos. El objetivo es poder explicar **qué máquina estás modificando, qué demuestra que la operación tuvo éxito y cómo restaurar el estado anterior**.

## Mapa del curso {#course-map}

Si eres principiante, empieza por la lección 1. Los usuarios de Linux con experiencia también necesitan el entorno de laboratorio compartido y la identificación de interfaces de la lección 2. Los tiempos son estimaciones de planificación que incluyen la práctica individual; el tiempo real depende de la experiencia.

| Orden | Lección | Qué podrás hacer | Tiempo estimado |
|---|---|---|---|
| 1 | [Linux y la CLI](01-linux-cli.md) · [Cuestionario](../../quizzes/networking/beginner/01-linux-cli-quiz.md) | Identificar una distribución y trabajar con archivos, editores, paquetes y servicios | 2–3 horas |
| 2 | [Direcciones e interfaces](02-addressing-interfaces.md) · [Cuestionario](../../quizzes/networking/beginner/02-addressing-interfaces-quiz.md) | Distinguir las funciones de IP, subred, gateway y DNS, e identificar una NIC | 2–3 horas |
| 3 | [Configuración de red persistente](03-persistent-configuration.md) · [Cuestionario](../../quizzes/networking/beginner/03-persistent-configuration-quiz.md) | Configurar Netplan o NetworkManager y verificar el comportamiento tras reiniciar y durante la recuperación | 3–4 horas |
| 4 | [DNS y conectividad](04-dns-connectivity.md) · [Cuestionario](../../quizzes/networking/beginner/04-dns-connectivity-quiz.md) | Investigar nombres, rutas, puertos y HTTP por separado | 2–3 horas |
| 5 | [Acceso remoto con SSH](05-ssh-access.md) · [Cuestionario](../../quizzes/networking/beginner/05-ssh-access-quiz.md) | Verificar claves de host, iniciar sesión con una clave de usuario y comprobar la configuración efectiva | 2–3 horas |
| 6 | [Firewalls y seguridad del host](06-firewalls-host-security.md) · [Cuestionario](../../quizzes/networking/beginner/06-firewalls-host-security-quiz.md) | Permitir el tráfico necesario y explicar SELinux y Fail2ban | 3–4 horas |
| 7 | [Supervisión y rendimiento](07-monitoring-performance.md) · [Cuestionario](../../quizzes/networking/beginner/07-monitoring-performance-quiz.md) | Observar sockets, paquetes y tráfico, y explicar los límites de las mediciones | 2–3 horas |
| 8 | [Proyecto integrador y conexiones con la nube](08-container-cloud-capstone.md) · [Cuestionario](../../quizzes/networking/beginner/08-container-cloud-capstone-quiz.md) | Reproducir, aislar y recuperarse de fallos pequeños, y elegir el siguiente paso | 3–4 horas |

Cumple los criterios de finalización de cada lección y explica con tus propias palabras las respuestas del cuestionario antes de continuar. Después de aprender a gestionar paquetes en la lección 1, vuelve a [preparar las herramientas de las máquinas virtuales](#guest-tools) antes de las lecciones 2–4. El ajuste del kernel y las comparaciones entre implementaciones de CNI vienen después de los ejercicios básicos.

## Preparar las máquinas virtuales de laboratorio {#lab-environment}

### Empieza con una máquina virtual

1. Usa una aplicación de virtualización compatible con tu PC. Elige una imagen del sistema operativo que corresponda a la arquitectura de CPU virtual admitida. Por ejemplo, las máquinas Arm necesitan una imagen Arm compatible con esa herramienta de virtualización.
2. Selecciona una imagen **24.04 LTS** de las [descargas oficiales de Ubuntu Server](https://ubuntu.com/download/server). Si usas otra versión, vuelve a comprobar los valores predeterminados de los paquetes y servicios. Sigue la [guía de instalación](https://documentation.ubuntu.com/server/tutorial/basic-installation/) y crea un usuario normal con contraseña. Los ejemplos usan `student`; sustitúyelo por tu propio nombre de usuario.
3. Para empezar, asigna a cada máquina virtual 2 vCPU, 2 GiB de memoria y 20 GiB de disco. Esta es una sugerencia de planificación para el laboratorio, no una garantía de rendimiento ni un requisito mínimo para todos los hipervisores.
4. Conecta la primera NIC a la **red NAT del hipervisor con DHCP**. Proporciona conectividad para la instalación y la descarga de paquetes, y permanece sin cambios en los ejercicios posteriores.
5. Inicia sesión mediante la **ventana de consola** del hipervisor. Todavía no necesitas SSH. Apaga la máquina virtual invitada de forma normal y toma una instantánea de la instalación limpia.

La lección 1 solo necesita una máquina virtual. Un contenedor normal no sustituye al sistema systemd ni a los gestores de red de una máquina virtual completa. WSL puede servir para practicar con la shell, pero no debes dar por sentado que su entorno de red y firewall de las lecciones posteriores será idéntico.

### Preparar dos máquinas virtuales desde la lección 2

Usar Ubuntu en ambas máquinas virtuales invitadas te permite centrarte en una sola distribución. Rocky Linux 9 es una ruta alternativa. Usa las [imágenes oficiales de Rocky](https://rockylinux.org/download) y la [documentación](https://docs.rockylinux.org/); no necesitas aprender ambas distribuciones al mismo tiempo.

1. Instala la segunda máquina virtual por separado e identifica las máquinas invitadas como `net-client` y `net-server`. Un clon sencillo puede duplicar los identificadores de máquina y las claves de host SSH, así que al principio usa instalaciones independientes.
2. Apaga ambas máquinas invitadas de forma normal y añade una **segunda NIC** a cada una.
3. Conecta las dos segundas NIC a la misma **red virtual interna**, por ejemplo, `linux-net-lab`. No conectes un servidor DHCP ni un enlace ascendente externo a esa red. Las opciones «Bridged», «NAT» y «host-only» no son intercambiables: comprueba a qué se conecta realmente el modo seleccionado.
4. Anota la dirección MAC de cada NIC en la configuración del hipervisor. Inicia las máquinas invitadas y, en la lección 2, relaciona esas direcciones con la salida de `ip -br link`. Los nombres como `eth1`, `enp0s8` y `ens19` varían; no copies un nombre de interfaz sin comprobarlo.
5. Configura las direcciones IP en las lecciones 2 y 3. No añadas un gateway ni un servidor DNS arbitrarios a la segunda NIC desde el instalador.

| Elemento | Máquina virtual cliente | Máquina virtual servidor |
|---|---|---|
| Función | Envía solicitudes SSH y curl | Recibe solicitudes SSH y HTTP |
| NIC de administración | Conserva la configuración NAT/DHCP existente | Conserva la configuración NAT/DHCP existente |
| NIC de laboratorio | `192.0.2.10/24` | `192.0.2.20/24` |
| Gateway/DNS de la NIC de laboratorio | Ninguno | Ninguno |
| Acceso de recuperación | Consola e instantánea del hipervisor | Consola e instantánea del hipervisor |

```text
Client lab NIC                       Server lab NIC
192.0.2.10/24 ── internal virtual network ── 192.0.2.20/24
      |                                       |
Separate NAT/DHCP management NIC     Separate NAT/DHCP management NIC
```

`192.0.2.0/24` es un rango reservado para documentación, usado aquí solo en la red local aislada; no es un diseño de red enrutable públicamente. Las NIC de administración siguen conectando las máquinas invitadas a otra red, así que esto no convierte toda la máquina virtual en un entorno aislado de redes externas.

## Preparar las herramientas de las máquinas invitadas después de la lección 1 {#guest-tools}

Primero aprende el [flujo de trabajo de paquetes de la lección 1](01-linux-cli.md) y, luego, completa este punto de control **dentro de cada máquina invitada desechable, antes de las lecciones 2–4**. Usa la conexión NAT/DHCP de administración existente para acceder a los repositorios; no conectes la NIC interna del laboratorio a un enlace ascendente ni le asignes un gateway o un servidor DNS. Una imagen mínima puede no incluir herramientas de diagnóstico aunque la red funcione.

### Identificar los comandos que faltan y sus paquetes

**En cada máquina invitada, como usuario normal; solo inspecciona:**

```bash
hostname
cat /etc/os-release
command -v ip ss ping getent grep timeout dig tracepath traceroute python3 curl nc ncat
```

Si se muestra la ruta de un ejecutable, el comando está disponible. Si el resultado no está claro, consulta un nombre, por ejemplo, `command -v dig`. Que no aparezca una ruta o se devuelva un estado distinto de cero para una alternativa ausente es normal. Anota los comandos que faltan y necesitas para **los ejercicios que hayas elegido para esa máquina invitada**, no todos los nombres ausentes.

| Comando / uso | Paquete de Ubuntu Server 24.04 | Paquete de Rocky Linux 9 | Dónde se necesita |
|---|---|---|---|
| `ip`, `ss`: interfaces, rutas, sockets | `iproute2` | `iproute` | Ambas máquinas invitadas |
| `ping`: comprobaciones ICMP con límite | `iputils-ping` | `iputils` | Ambas máquinas invitadas |
| `dig`: consultas del protocolo DNS | `bind9-dnsutils` | `bind-utils` | Cliente en la lección 4 |
| `tracepath`: opción de rastreo predeterminada | `iputils-tracepath` | `iputils` | Cliente; elige esta opción o la de la fila siguiente |
| Linux `traceroute`: opción de rastreo alternativa | `traceroute` | `traceroute` | Cliente, solo si eliges esta alternativa |
| `python3`: servidor HTTP temporal | `python3` (instala las dependencias del intérprete) | `python3` | Servidor |
| `curl`: solicitudes HTTP | `curl` | El proveedor existente `curl-minimal` **o** `curl` | Cliente y comprobaciones locales del servidor |
| OpenBSD `nc` / Ncat `ncat`: prueba de TCP | `netcat-openbsd` → usa `nc` | `nmap-ncat` → usa `ncat` | Cliente |

Este punto de control elige **`tracepath` de forma predeterminada**; también puedes usar un `traceroute` de Linux ya instalado con los comandos correspondientes de la lección 4. No es necesario tener ambos. En Rocky, `iputils` proporciona tanto `ping` como `tracepath`. Usa la implementación de netcat indicada: que los nombres de los comandos sean similares no garantiza que tengan las mismas opciones.

`getent`, `grep`, `timeout`, sudo y el editor forman parte de los requisitos básicos de la máquina invitada y de la lección 1. Si esas comprobaciones fallan, resuelve primero esos requisitos básicos. No instales un segundo gestor de red ni un segundo sistema de resolución para satisfacer esta tabla. En una **máquina invitada Rocky que ya esté gestionada por NetworkManager**, `NetworkManager-tui` proporciona la herramienta opcional `nmtui`; inspecciónala o instálala mediante el mismo flujo de trabajo de selección de paquetes solo si eliges esa interfaz. Una máquina invitada con networkd no la necesita.

### Revisar e instalar solo las herramientas seleccionadas que falten

Antes de una primera instalación, crea una instantánea de la máquina invitada llamada `before-guest-tools` y anota el estado de los paquetes/proveedores instalados. Usa **solo la sección de tu distribución**. Cada ejemplo supone que falta `dig`. Si ya está disponible, omite esa instalación. Si falta otro comando seleccionado, sustituye `TOOL_PACKAGE` por el único paquete correspondiente de la tabla y repite las comprobaciones de candidato/transacción; no pegues la matriz completa en un comando de instalación.

**Máquina invitada Ubuntu, como usuario normal; usa sudo solo en las líneas indicadas:**

```bash
TOOL_PACKAGE=bind9-dnsutils
dpkg-query -W "$TOOL_PACKAGE"
sudo apt update
apt-cache policy "$TOOL_PACKAGE"
sudo apt-get --simulate install "$TOOL_PACKAGE"
```

Que la consulta local indique «No packages found» es lo esperado si el paquete no está instalado. Tras actualizar correctamente los índices del repositorio, revisa la versión `Candidate` y las dependencias, actualizaciones y eliminaciones que simula la operación. Si no hay un candidato o aparecen errores de repositorio, detente y comprueba los repositorios de Ubuntu configurados y la ruta de administración. Si el paquete ya está instalado, pero falta el comando, investiga sus archivos y la ruta de búsqueda de comandos en vez de instalar un proveedor incompatible.

Instala el paquete **en la máquina invitada Ubuntu** solo si **falta el comando seleccionado** y la vista previa incluye el paquete y las dependencias previstos:

```bash
sudo apt install "$TOOL_PACKAGE"
```

Revisa también la solicitud real antes de confirmar; los metadatos pueden cambiar entre la vista previa y la instalación. No confirmes automáticamente actualizaciones o eliminaciones inesperadas.

**Máquina invitada Rocky, como usuario normal:** comprueba por separado el proveedor de curl antes de seleccionar un paquete.

```bash
command -v curl
rpm -q curl curl-minimal
```

Es normal que una de las consultas de paquetes indique «not installed». Si `curl` ya funciona, **conserva el proveedor que lo proporciona** y no solicites el otro paquete. Tras confirmar que está disponible, puedes identificar al propietario con `rpm -qf "$(command -v curl)"`. Para estos ejercicios HTTP, el `curl-minimal` existente es suficiente. `curl` y `curl-minimal` entran en conflicto; no uses `--allowerasing` ni cambies de paquete para seguir este curso.

Si `curl` no está y **ninguno de los dos proveedores está instalado**, selecciona `curl-minimal` mediante el flujo de trabajo que se muestra a continuación. Si hay un proveedor instalado, pero no se encuentra el comando, inspecciona sus archivos o la variable PATH en vez de sustituirlo.

**Máquina invitada Rocky, como usuario normal; solo el ejemplo para cuando falta `dig`:**

```bash
TOOL_PACKAGE=bind-utils
rpm -q "$TOOL_PACKAGE"
dnf info "$TOOL_PACKAGE"
sudo dnf --assumeno install "$TOOL_PACKAGE"
```

Comprueba el paquete disponible, la arquitectura, el repositorio y las dependencias o eliminaciones propuestas. `--assumeno` rechaza la transacción sin instalar; que el estado devuelto sea distinto de cero porque se rechazó la transacción no significa que haya fallado una prueba de red. Si no hay un candidato, investiga los repositorios de Rocky 9 configurados. La tabla obligatoria no requiere EPEL. Después, instala el paquete **en la máquina invitada Rocky**, **solo para el comando seleccionado que falte**:

```bash
sudo dnf install "$TOOL_PACKAGE"
```

Revisa la transacción final antes de confirmarla. Conserva los proveedores de curl instalados y el gestor de red existente. Los candidatos y las versiones de los paquetes son datos observados en la máquina invitada, no valores garantizados por este documento.

### Volver a comprobar los comandos y guardar un registro de recuperación

**En ambas máquinas invitadas, como usuario normal:** `command -v ip ss ping getent grep timeout` debe encontrar las herramientas básicas. Para las selecciones predeterminadas de este punto de control, ejecuta lo siguiente en la máquina indicada:

```bash
# Client, either distribution; substitute traceroute only if you selected it:
command -v dig tracepath curl
```

```bash
# Ubuntu client only:
command -v nc
```

```bash
# Rocky client only:
command -v ncat
```

```bash
# Server, either distribution:
command -v python3 curl
python3 --version
```

Deberían aparecer las rutas de las herramientas seleccionadas y Python 3.9 o posterior. Anota qué paquetes añadiste; estas comprobaciones demuestran que las herramientas están disponibles, no que la comunicación de red funcione. Vuelve aquí si en la lección 4 falta alguna herramienta necesaria.

Conserva las herramientas para las lecciones posteriores. Eliminar paquetes específicos no revierte exactamente las dependencias, la configuración, las cachés ni los registros; nunca elimines un proveedor preexistente ni ejecutes un autoremove general como limpieza. Para revertir por completo esta preparación, restaura `before-guest-tools` una vez terminados los ejercicios que dependen de ella, teniendo en cuenta que la instantánea también descarta el trabajo posterior realizado en la máquina invitada.

Correspondencias de paquetes comprobadas en las fuentes primarias de las distribuciones el 15 de septiembre de 2026: listas de archivos de Ubuntu Noble para [iproute2](https://packages.ubuntu.com/noble/amd64/iproute2/filelist), [ping](https://packages.ubuntu.com/noble/amd64/iputils-ping/filelist), [dig](https://packages.ubuntu.com/noble/amd64/bind9-dnsutils/filelist), [tracepath](https://packages.ubuntu.com/noble/amd64/iputils-tracepath/filelist), [traceroute](https://packages.ubuntu.com/noble/amd64/traceroute/filelist), [netcat](https://packages.ubuntu.com/noble/amd64/netcat-openbsd/filelist), [curl](https://packages.ubuntu.com/noble/amd64/curl/filelist) y [dependencias del paquete de Python](https://packages.ubuntu.com/noble/python3); especificaciones de paquetes de Rocky 9 para [iproute](https://git.rockylinux.org/staging/rpms/iproute/-/blob/r9/SPECS/iproute.spec), [iputils](https://git.rockylinux.org/staging/rpms/iputils/-/blob/r9/SPECS/iputils.spec), [utilidades BIND](https://git.rockylinux.org/staging/rpms/bind/-/blob/r9/SPECS/bind.spec), [Ncat](https://git.rockylinux.org/staging/rpms/nmap/-/blob/r9/SPECS/nmap.spec) y [proveedores de curl](https://git.rockylinux.org/staging/rpms/curl/-/blob/r9/SPECS/curl.spec). Las consultas realizadas en la máquina invitada seleccionan la arquitectura y versión adecuadas; un listado de archivos de ejemplo para x86_64 no implica que sea obligatorio usar esa arquitectura.

## Cómo leer los comandos {#command-conventions}

- **Cliente**, **servidor** y **ambas** indican dónde ejecutar un comando. Comprueba primero el nombre de host.
- Los bloques de comandos omiten los indicadores `$` y `#` de la línea de comandos. `sudo` solicita privilegios de administrador para ese comando.
- Los nombres en mayúsculas, como `LAB_IF`, son variables de la shell actual. Asígnales un valor de nuevo en una terminal nueva, después de identificar la NIC real como se indica.
- Los bloques YAML e INI son contenido de archivos de configuración, no comandos para pegar en la shell.
- La «salida ilustrativa» no garantiza el resultado que obtendrás. Compara las direcciones, interfaces, contadores y horas con los de tu propio entorno.
- Registra el estado y la configuración anteriores antes de modificarlos. Cambia una sola cosa a la vez y sigue el procedimiento de recuperación de la lección si falla una comprobación.

Estos ejercicios se realizan en tus máquinas virtuales desechables. No te piden cambiar la red ni el firewall de tu dispositivo de lectura ni los de un servidor de producción remoto.

## Glosario básico {#starter-glossary}

| Término | Significado inicial |
|---|---|
| Kernel / espacio de usuario | El núcleo que gestiona el hardware y los recursos / las shells y los programas que se ejecutan sobre él |
| NIC / interfaz | Un dispositivo de comunicación / el nombre y la configuración que usa el sistema operativo para operarlo |
| MAC / IP | Una dirección para entregar tramas en un enlace / una dirección para entregar paquetes entre redes |
| Subred / prefijo | Un rango de direcciones que comparte los bits iniciales / la longitud de esos bits |
| Gateway / ruta | El siguiente router al que se reenvía el tráfico / una regla de reenvío seleccionada para un destino |
| DHCP / DNS | Asigna la configuración de red mediante concesiones / busca información asociada a un nombre |
| TCP / UDP / puerto | Dos protocolos de transporte / un número que identifica un extremo de comunicación en un host |
| HTTP / SSH | Protocolo de solicitud/respuesta web / protocolo autenticado y cifrado de acceso remoto |
| Socket / listener | El extremo de comunicación de un programa / un socket a la espera de conexiones nuevas |
| Firewall / SELinux | Reglas de tráfico / política que controla el acceso de los procesos a los recursos |
| NAT / CNI | Traducción de direcciones / un ecosistema de interfaces e implementaciones para configurar la red de contenedores |

## Criterios de finalización {#completion}

Completar el curso debe significar algo más que «el comando se ejecutó».

- Explica tu distribución y su gestor de paquetes, y edita un archivo.
- Distingue las NIC de laboratorio y de administración, y localiza quién gestiona la configuración de IP, las rutas y DNS.
- Verifica la identidad del host SSH, el inicio de sesión con claves, la configuración efectiva y la recuperación.
- Permite que el servicio de laboratorio se comunique solo con el cliente previsto y revierte las reglas que añadiste.
- Distingue los fallos de DNS, los fallos de conexión TCP y los errores HTTP mediante observaciones.
- Combina las pruebas de sockets, paquetes y aplicaciones en un [informe del proyecto integrador](08-container-cloud-capstone.md#capstone-report).

Continúa con los [detalles de los protocolos](../../basics/06-network-fundamentals-part1.md), las [rutas de los paquetes en el kernel](../../kernel/02-network-stack.md), los [diagnósticos avanzados de Linux](../07-linux-network-diagnostics.md) y el [laboratorio de Kubernetes Service](../../labs/core/03-services-networking-lab.md). Instalar un producto CNI no tiene por qué ser tu primer paso.

## Continúa con la ruta experta

La [ruta experta de redes](../expert/README.md) continúa este curso para principiantes con nueve cuadernos de trabajo sobre protocolos, enrutamiento, rutas de paquetes y pruebas antes/durante/después de cambios de políticas o fallos. Los entornos varían entre capítulos; empieza por su [comprobación inicial](../expert/README.md#entry-check).

## Uso de cursos externos {#further-study}

Los cursos externos son opcionales. El [curso de redes Linux de Bootlin](https://bootlin.com/training/networking/) puede servir de apoyo para estudiar más adelante las redes del kernel; el [catálogo de redes de Linux Foundation](https://training.linuxfoundation.org/networking/) te ayuda a encontrar una continuación especializada. Consulta el alcance, los precios y los horarios con el proveedor.

Al leer material sobre CentOS 7 o lecciones antiguas basadas en `ifconfig`, distingue los conceptos del entorno de ejecución. Este curso usa `ip`, `ss` y las distribuciones indicadas anteriormente.

**Empieza:** [Lección 1: Linux y la CLI](01-linux-cli.md)
