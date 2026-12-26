# Conceptos básicos de Linux

> **Versiones compatibles**: ejemplos revisados: Ubuntu 24.04 LTS, Debian 13 y Amazon Linux 2023; los nombres de paquetes y servicios varían según la distribución. **Última actualización**: 15 de septiembre de 2026

Comprender los fundamentos de Linux es esencial para entender Kubernetes y la tecnología de contenedores. Este documento abarca los conceptos fundamentales de Linux que son especialmente importantes en los entornos de Kubernetes.

Si la terminal y las redes son algo nuevo para ti, empieza por la lección 1 de [Redes en Linux desde cero](../networking/beginner/README.md). Este documento también sirve después como referencia más detallada sobre los contenedores y el kernel.

## Configuración del entorno de laboratorio

Para seguir los ejemplos de este documento, necesitarás el siguiente entorno:

### Entorno necesario

* Un sistema operativo Linux (se recomienda Ubuntu 24.04 LTS, Debian 13 o Amazon Linux 2023)
* Acceso a una terminal
* Privilegios de sudo

### Configuración del entorno en la nube (opcional)

Usa una VM de entrenamiento aislada. Para AWS, selecciona AL2023 con la arquitectura y la Región correctas; la AMI antigua codificada de forma fija no es portable. AWS indica que el soporte estándar de AL2 finalizó el 30 de junio de 2026. Lo siguiente solo busca una AMI; organiza por separado la creación de la instancia y el acceso con alcance limitado, y luego conéctate a la instancia existente.

```bash
# Read-only AMI discovery; select a kernel-specific parameter when reproducibility is required.
aws ssm get-parameter --region us-east-1 \
  --name /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 \
  --query Parameter.Value --output text

# SSH connection
ssh -i your-key.pem ec2-user@your-instance-public-ip
```

### Configuración del entorno local (opcional)

Para practicar localmente, puedes usar una de las siguientes opciones:

* **VirtualBox + Vagrant**: configura un entorno de máquina virtual
* **WSL2**: usa un entorno Linux en Windows
* **Docker**: adecuado para ejercicios básicos de shell; los contenedores habituales no proporcionan un host completo con systemd ni permisos para realizar ejercicios de redes del host o del kernel.

## Tabla de contenido

* [Kernel de Linux y espacio de usuario](01-linux-basics.md#linux-kernel-and-user-space)
* [Administración de procesos](01-linux-basics.md#process-management)
* [Espacios de nombres](01-linux-basics.md#namespaces)
* [cgroups (grupos de control)](01-linux-basics.md#cgroups-control-groups)
* [Sistema de archivos](01-linux-basics.md#file-system)
* [Fundamentos de redes](01-linux-basics.md#networking-basics)
* [Contexto de seguridad](01-linux-basics.md#security-context)
* [systemd y administración de servicios](01-linux-basics.md#systemd-and-service-management)
* [Parámetros y módulos del kernel](01-linux-basics.md#kernel-parameters-and-modules)
* [Límites de recursos del sistema](01-linux-basics.md#system-resource-limits)
* [Administración de registros](01-linux-basics.md#log-management)
* [DNS y configuración de red](01-linux-basics.md#dns-and-network-configuration)
* [Sincronización de hora](01-linux-basics.md#time-synchronization)
* [Administración de paquetes](01-linux-basics.md#package-management)
* [Comandos esenciales de Linux](01-linux-basics.md#essential-linux-commands)
* [Funciones de Linux relacionadas con los contenedores](01-linux-basics.md#container-related-linux-features)

## Kernel de Linux y espacio de usuario

### Función del kernel

> **Concepto clave**: el kernel de Linux es el núcleo del sistema operativo y actúa como intermediario entre el hardware y el software.

El kernel de Linux es el núcleo del sistema operativo y actúa como intermediario entre el hardware y el software. Sus principales funciones incluyen:

* **Administración de procesos**: creación, planificación y finalización de procesos
* **Administración de memoria**: asignación de memoria virtual y física
* **Administración de dispositivos**: comunicación con los dispositivos de hardware
* **Interfaz de llamadas al sistema**: proporciona a los programas del espacio de usuario una forma de acceder a los servicios del kernel

### Espacio de usuario

El espacio de usuario es la región de memoria donde se ejecutan las aplicaciones habituales. Los programas del espacio de usuario acceden a los servicios del kernel mediante llamadas al sistema.

![Capas del espacio de usuario, el espacio del kernel y el hardware de Linux: las aplicaciones y el shell acceden a los subsistemas del kernel a través de las bibliotecas del sistema y la interfaz de llamadas al sistema, y los controladores de dispositivos acceden a la CPU, la memoria, el almacenamiento y la tarjeta de red.](../.gitbook/assets/en-basics-01-linux-basics-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-01-linux-basics-0.html)

### Ejemplos de llamadas al sistema

| Llamada al sistema | Descripción           | Comandos relacionados |
| ------------------ | --------------------- | --------------------- |
| `fork()`           | Crear un proceso nuevo | `ps`, `top`            |
| `exec()`           | Ejecutar un programa   | `bash`, `sh`           |
| `open()`           | Abrir un archivo       | `cat`, `less`          |
| `read()`           | Leer datos de un archivo | `cat`, `grep`        |
| `write()`          | Escribir datos en un archivo | `echo`, `tee`    |
| `socket()`         | Crear un socket de red | `netstat`, `ss`        |
| `clone()`          | Crear un espacio de nombres | `unshare`, `docker` |

### Arquitectura del kernel de Linux

![Arquitectura del kernel de Linux por capas: las aplicaciones y el shell acceden al kernel a través de las bibliotecas del sistema y la interfaz de llamadas al sistema, y los subsistemas del kernel controlan el hardware mediante los controladores de dispositivos.](../.gitbook/assets/en-basics-01-linux-basics-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-01-linux-basics-1.html)

## Administración de procesos

### Procesos e hilos

* **Proceso**: instancia de un programa en ejecución con su propio espacio de memoria independiente
* **Hilo**: unidad de trabajo que se ejecuta dentro de un proceso; los hilos de un mismo proceso comparten el espacio de memoria

### Estados de los procesos

* **En ejecución**: se está ejecutando en la CPU
* **En espera**: espera a que termine una operación de E/S o a que ocurra un evento
* **Listo**: está listo para ejecutarse, pero espera a que se le asigne la CPU
* **Zombi**: ha terminado, pero el proceso padre aún no ha consultado su estado
* **Detenido**: estado suspendido

### Comandos clave para administrar procesos

```bash
# View process list
ps aux

# Real-time process monitoring
top

# Enhanced real-time process monitoring
htop

# Terminate process
kill <PID>
killall <process-name>

# Background execution
command &

# Job management
jobs
fg %<job-number>
bg %<job-number>
```

## Espacios de nombres

Los espacios de nombres son una función del kernel de Linux que aísla grupos de procesos para que cada grupo pueda ver los recursos del sistema de forma independiente. Son un elemento fundamental de la tecnología de contenedores.

### Principales tipos de espacios de nombres

* **Espacio de nombres PID**: aísla los identificadores de proceso y permite que los contenedores tengan su propio PID 1 (`init`)
* **Espacio de nombres de red**: aísla la pila de red (interfaces, direcciones IP, tablas de enrutamiento, cortafuegos, etc.); es la base de las redes de contenedores
* **Espacio de nombres de montaje**: aísla las tablas de montajes; el aislamiento del contenido del sistema de archivos y de la raíz del contenedor requiere montajes y una configuración de raíz adecuados
* **Espacio de nombres UTS**: aísla el nombre del host y el nombre de dominio NIS (no los dominios DNS) y proporciona a cada contenedor un identificador de host único
* **Espacio de nombres IPC**: aísla los recursos de comunicación entre procesos (memoria compartida, semáforos, colas de mensajes, etc.); es importante para aislar servicios en arquitecturas de microservicios
* **Espacio de nombres de usuario**: aísla los identificadores de usuario y grupo y permite ejecutar contenedores sin privilegios de root para mejorar la seguridad
* **Espacio de nombres cgroup**: aísla el directorio raíz de cgroup y hace visibles los límites de recursos dentro de los contenedores
* **Espacio de nombres de tiempo**: virtualiza los desplazamientos de `CLOCK_MONOTONIC`/`CLOCK_BOOTTIME` (Linux 5.6 o posterior), no el reloj de tiempo real

### Comandos relacionados con los espacios de nombres

```bash
# Check process namespaces
ls -la /proc/<PID>/ns/

# Execute command in new namespace
sudo unshare --mount --net --pid --fork --mount-proc bash

# Enter existing process's namespace
sudo nsenter --target <PID> --net --pid bash

# Create and manage network namespaces
ip netns add <name>
ip netns exec <name> <command>

# Using user namespace for rootless container execution
unshare --user --map-root-user --mount --net bash

# Using time namespace (Linux 5.6+)
sudo unshare --time --fork bash
```

## cgroups (grupos de control)

cgroups es una función del kernel de Linux que limita y aísla el uso de recursos de los grupos de procesos. Se utiliza para implementar límites de recursos de contenedores. Es una tecnología fundamental para administrar recursos en entornos nativos de la nube y en Kubernetes.

### Funciones principales de cgroups

* **Límite de tiempo de CPU**: limita el tiempo de CPU disponible para los grupos de procesos y asigna núcleos de CPU
* **Límite de memoria**: limita la memoria disponible para los grupos de procesos y controla el comportamiento ante OOM (falta de memoria)
* **Límite de E/S de bloques**: limita el ancho de banda de E/S del disco y establece prioridades
* **Control del tráfico de red**: combina `tc`/eBPF con la clasificación de cgroup; cgroup v2 no tiene un control independiente del ancho de banda de red
* **Control del acceso a dispositivos**: controla el acceso y administra los permisos de dispositivos específicos
* **Control de PIDs**: limita la cantidad de procesos que se pueden crear para evitar bombas de bifurcación
* **Freezer**: pausa y reanuda grupos de procesos (se utiliza para pausar contenedores)
* **cpuset**: vincula procesos a núcleos de CPU y nodos NUMA específicos

### cgroups v1 y v2

* **cgroups v1**: jerarquía separada para cada tipo de recurso; todavía se utiliza en sistemas heredados
* **cgroups v2**: jerarquía única y unificada para una administración más coherente; es la predeterminada en las distribuciones modernas
* **Modo híbrido**: usa v1 y v2 conjuntamente para mantener la compatibilidad y aprovechar las nuevas funciones

### Comandos relacionados con cgroups

```bash
# Check cgroups
ls -la /sys/fs/cgroup/                     # cgroups v2
ls -la /sys/fs/cgroup/cpu /sys/fs/cgroup/memory  # cgroups v1

# cgroups management through systemd (modern approach)
sudo systemctl set-property --runtime <service-name> CPUQuota=20%
sudo systemctl set-property --runtime <service-name> MemoryMax=1G
sudo systemctl set-property --runtime <service-name> IOWeight=500

# Check process cgroup
cat /proc/<PID>/cgroup

# Run only the example command inside a transient cgroup managed by systemd.
sudo systemd-run --scope -p CPUQuota=20% -p MemoryHigh=768M -p MemoryMax=1G sleep 60
# memory.max/high take one byte count or "max"; cpu.max takes quota and period.
# Do not move your shell into systemd-owned user.slice or edit its control files.

# Container runtime and cgroups
podman stats  # Monitor container resource usage
docker run --cpus=0.5 --memory=512m nginx  # Set resource limits
```

## Sistema de archivos

### Jerarquía del sistema de archivos

Linux tiene una estructura jerárquica de sistema de archivos que parte de un único directorio raíz (`/`).

Directorios principales:

* `/bin`: comandos básicos
* `/sbin`: comandos de administración del sistema
* `/etc`: archivos de configuración del sistema
* `/home`: directorios personales de los usuarios
* `/var`: datos variables (registros, caché, etc.)
* `/tmp`: archivos temporales
* `/usr`: programas y datos de usuario
* `/proc`: información sobre los procesos y el kernel (sistema de archivos virtual)
* `/sys`: información del sistema y el hardware (sistema de archivos virtual)

### Tipos de sistemas de archivos

* **ext4**: sistema de archivos común en Linux; los valores predeterminados varían según la distribución
* **XFS**: adecuado para sistemas de archivos grandes
* **Btrfs**: ofrece funciones avanzadas como instantáneas y compresión
* **OverlayFS**: representa varios directorios como uno solo (se utiliza habitualmente en contenedores)
* **tmpfs**: sistema de archivos temporal respaldado por memoria; sus páginas pueden trasladarse al espacio de intercambio, salvo que este esté deshabilitado para el sistema de archivos

### Montajes y volúmenes

```bash
# Mount file system
mount -t <filesystem-type> <source> <mount-point>

# Check mounted file systems
mount
df -h

# Unmount file system
umount <mount-point>
```

## Fundamentos de redes

### Interfaces de red

* **lo**: interfaz de bucle invertido (127.0.0.1)
* **eth0, ens3, etc.**: interfaces de red físicas
* **docker0, cni0, etc.**: interfaces de puente virtuales (redes de contenedores)

### Comandos de configuración de red

```bash
# Check network interfaces
ip addr show
ifconfig

# Check routing table
ip route
route -n

# Check network connections
netstat -tuln
ss -tuln

# Network packet analysis
tcpdump -i <interface>
```

### Espacios de nombres de red e interfaces virtuales

```bash
# Create network namespace
ip netns add <namespace-name>

# Create virtual ethernet pair
ip link add <veth1> type veth peer name <veth2>

# Connect virtual interface to namespace
ip link set <veth2> netns <namespace-name>
```

## Contexto de seguridad

### Usuarios y grupos

* **UID (identificador de usuario)**: identificador del usuario
* **GID (identificador de grupo)**: identificador del grupo
* **root (UID 0)**: usuario especial con privilegios administrativos

### Permisos de archivos

Los permisos de archivos de Linux constan de permisos de lectura (r), escritura (w) y ejecución (x) para el propietario, el grupo y los demás usuarios.

![Cómo se divide la cadena de permisos de 10 caracteres de ls -l en un carácter de tipo de archivo y grupos de tres caracteres r w x para el propietario, el grupo y los demás usuarios; se muestra cómo interpretar drwxr-xr-- como un directorio con acceso completo para el propietario, lectura y ejecución para el grupo y solo lectura para los demás.](../.gitbook/assets/en-basics-01-linux-basics-2.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-01-linux-basics-2.html)

### Comandos relacionados con los permisos

```bash
# Change file permissions
chmod 755 <filename>  # rwxr-xr-x
chmod u+x <filename>  # Add execute permission for owner

# Change file owner
chown <user>:<group> <filename>

# Special permissions
chmod 4755 <filename>  # Set setuid
chmod 2755 <filename>  # Set setgid
chmod 1755 <filename>  # Set sticky bit
```

### SELinux y AppArmor

* **SELinux (Security-Enhanced Linux)**: sistema de control de acceso obligatorio desarrollado por la NSA
* **AppArmor**: sistema de control de acceso que utiliza perfiles de seguridad para cada programa

```bash
# Check SELinux status
getenforce

# Only in a reviewed isolated lab: permissive disables enforcement system-wide.
# sudo setenforce 0
# Restore the original mode after investigation; do not use permissive as a generic fix.

# Check AppArmor status
aa-status

# AppArmor profile management
aa-enforce /etc/apparmor.d/<profile>
aa-complain /etc/apparmor.d/<profile>
```

## systemd y administración de servicios

systemd es el sistema de inicio y el administrador de servicios de los sistemas Linux modernos. Se utiliza para administrar servicios fundamentales, como kubelet y containerd, en los nodos de Kubernetes.

### Funciones principales de systemd

* **Administración de servicios**: iniciar, detener, reiniciar y habilitar o deshabilitar servicios del sistema
* **Administración de dependencias**: administración automática de las dependencias entre servicios e inicio en paralelo
* **Registro**: administración integrada de registros mediante journald
* **Temporizadores**: unidades temporizadoras que pueden sustituir a cron
* **Administración de recursos**: límites de recursos por servicio mediante cgroups

### Tipos de unidades de systemd

* **service**: servicios del sistema (p. ej., kubelet.service, containerd.service)
* **socket**: activación basada en sockets
* **target**: grupos de unidades (similares a los niveles de ejecución)
* **timer**: tareas programadas
* **mount**: montajes de sistemas de archivos
* **device**: unidades de dispositivos

### Comandos de systemd

```bash
# Check service status
systemctl status kubelet
systemctl status containerd

# Service control
systemctl start <service>
systemctl stop <service>
systemctl restart <service>
systemctl reload <service>  # Reload configuration

# Set auto-start at boot
systemctl enable <service>
systemctl disable <service>

# Check service logs
journalctl -u kubelet -f  # Real-time logs
journalctl -u kubelet --since "1 hour ago"
journalctl -u kubelet --no-pager

# List all services
systemctl list-units --type=service
systemctl list-unit-files --type=service

# Check failed services
systemctl --failed

# Reload systemd configuration
systemctl daemon-reload
```

### Escritura de archivos de unidad de systemd

Un pequeño servicio de entrenamiento ilustra la estructura de una unidad. Inspecciona kubelet con systemctl cat kubelet; conserva la unidad y los archivos complementarios administrados por la distribución o kubeadm en lugar de sustituirlos.

```ini
# /etc/systemd/system/linux-basics-demo.service
[Unit]
Description=Linux basics training service
Documentation=man:systemd.service(5)
Wants=network-online.target
After=network-online.target

[Service]
ExecStart=/usr/bin/sleep infinity
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

[Principios del inicio automático de systemd y el origen de los archivos](./07-systemd-autostart-file-origin.md) explica qué unidades se ejecutan al arrancar y por qué, y cómo rastrear qué paquete instaló una unidad y su ejecutable.

### Límites de recursos de systemd

Los comandos siguientes presuponen que la unidad de entrenamiento anterior se guardó y que se ejecutó daemon-reload en la VM de laboratorio. No apliques estos límites didácticos a kubelet/containerd en producción.

```bash
# CPU limit (20%)
sudo systemctl set-property --runtime linux-basics-demo.service CPUQuota=20%

# Memory limit (1GB)
sudo systemctl set-property --runtime linux-basics-demo.service MemoryMax=1G

# I/O weight setting (1-10000, default 100)
sudo systemctl set-property --runtime linux-basics-demo.service IOWeight=500

# Check settings
systemctl show linux-basics-demo.service | grep -E 'CPUQuota|MemoryMax|IOWeight'
```

## Parámetros y módulos del kernel

### Configuración de parámetros del kernel mediante sysctl

sysctl es una herramienta para consultar y modificar los parámetros del kernel en ejecución. Es esencial para ajustar los parámetros de red y del sistema al configurar clústeres de Kubernetes.

#### Ejemplos de configuración y ajuste de sysctl específicos de CNI

Estos no son valores predeterminados obligatorios para todos los nodos de Kubernetes. Comprueba los requisitos de la familia IP, el CNI y el proxy de Service elegidos. La configuración de bridge-netfilter solo se aplica a las configuraciones que usan br_netfilter. No apliques valores de rendimiento, ARP o conntrack en producción sin mediciones; registra los valores existentes y utiliza una VM de entrenamiento aislada.

```bash
# Enable IP forwarding (required for container networking)
sudo sysctl -w net.ipv4.ip_forward=1
sudo sysctl -w net.ipv6.conf.all.forwarding=1

# Enable bridge traffic to pass through iptables (only for CNI configurations requiring bridge netfilter)
sudo sysctl -w net.bridge.bridge-nf-call-iptables=1
sudo sysctl -w net.bridge.bridge-nf-call-ip6tables=1

# Increase maximum file descriptor count
sudo sysctl -w fs.file-max=2097152

# Network performance tuning
sudo sysctl -w net.core.somaxconn=32768
sudo sysctl -w net.ipv4.tcp_max_syn_backlog=8192
sudo sysctl -w net.core.netdev_max_backlog=16384

# ARP cache settings (for large clusters)
sudo sysctl -w net.ipv4.neigh.default.gc_thresh1=80000
sudo sysctl -w net.ipv4.neigh.default.gc_thresh2=90000
sudo sysctl -w net.ipv4.neigh.default.gc_thresh3=100000

# Check current settings
sysctl net.ipv4.ip_forward
sysctl -a | grep bridge-nf-call

# Persistent settings (/etc/sysctl.conf or /etc/sysctl.d/*.conf)
cat <<EOF | sudo tee /etc/sysctl.d/99-kubernetes.conf
net.ipv4.ip_forward = 1
net.bridge.bridge-nf-call-iptables = 1
net.bridge.bridge-nf-call-ip6tables = 1
EOF

# Apply settings
sudo sysctl --system
```

### Administración de módulos del kernel

Los módulos dependen de la elección del entorno de ejecución, el CNI y el almacenamiento. El modo IPVS está obsoleto desde Kubernetes 1.35; los comandos IPVS siguientes son solo para clústeres IPVS existentes. No precargues todos los módulos enumerados en clústeres nuevos.

```bash
# Load modules
sudo modprobe overlay  # OverlayFS (container storage)
sudo modprobe br_netfilter  # Bridge networking
sudo modprobe ip_vs  # IPVS load balancing (kube-proxy IPVS mode)
sudo modprobe ip_vs_rr  # Round Robin algorithm
sudo modprobe ip_vs_wrr  # Weighted Round Robin
sudo modprobe ip_vs_sh  # Source Hashing

# Check loaded modules
lsmod | grep overlay
lsmod | grep br_netfilter

# Check module information
modinfo overlay

# Set auto-load at boot
cat <<EOF | sudo tee /etc/modules-load.d/kubernetes.conf
overlay
# Add br_netfilter only if required by the chosen CNI.
EOF

# Unload module
sudo modprobe -r <module-name>
```

### Comprobación de la versión y las funciones del kernel

```bash
# Check kernel version
uname -r

# Check kernel compile options
cat /boot/config-$(uname -r) | grep OVERLAY
cat /boot/config-$(uname -r) | grep NETFILTER

# Check available kernel features
cat /proc/filesystems  # Supported file systems
cat /proc/sys/net/ipv4/ip_forward  # IP forwarding status
```

## Límites de recursos del sistema

### ulimit: límites de recursos por usuario

ulimit limita los recursos del sistema que pueden usar los procesos. Puede ser necesario ajustar estos límites en los nodos de Kubernetes para garantizar que haya suficientes recursos.

```bash
# Check current limits
ulimit -a

# Key limit items
ulimit -n      # Number of open file descriptors
ulimit -u      # Maximum number of processes
ulimit -m      # RSS limit; not enforced on modern Linux
ulimit -v      # Virtual memory size

# Change limits (current session)
ulimit -n 65536  # Increase file descriptors to 65536

# Persistent settings (/etc/security/limits.conf)
sudo tee -a /etc/security/limits.conf <<EOF
*               soft    nofile          65536
*               hard    nofile          65536
*               soft    nproc           32768
*               hard    nproc           32768
EOF

# Settings for specific users/groups
sudo tee -a /etc/security/limits.conf <<EOF
root            soft    nofile          65536
root            hard    nofile          65536
@docker         soft    nofile          65536
@docker         hard    nofile          65536
EOF
```

### Configuración de límites de PAM

limits.conf se aplica a las nuevas sesiones de inicio de sesión que usan pam_limits. Los servicios ordinarios del sistema de systemd no lo heredan automáticamente; utiliza archivos complementarios del servicio, como LimitNOFILE/TasksMax. Las sesiones y los procesos existentes no se modifican. Inspecciona la cadena PAM de la distribución en lugar de añadir a ciegas entradas duplicadas de common-session.

```bash
# Inspect the active configuration; PAM file names differ by distribution.
grep -R pam_limits.so /etc/pam.d
systemctl show kubelet -p LimitNOFILE -p TasksMax
```

### Comprobación de recursos por proceso

```bash
# Check current resource limits for a process
cat /proc/<PID>/limits

# Check file descriptors for a specific process
find /proc/<PID>/fd -mindepth 1 -maxdepth 1 -printf '%f\n' | wc -l
```

## Administración de registros

### journald: registro integrado de systemd

journald es el sistema de registro de systemd, que administra los registros de los servicios del sistema en los nodos de Kubernetes.

```bash
# Full system logs
journalctl

# Specific service logs
journalctl -u kubelet
journalctl -u containerd
journalctl -u docker

# Real-time logs (similar to tail -f)
journalctl -u kubelet -f

# Time range specification
journalctl --since "2025-11-24 10:00:00"
journalctl --since "1 hour ago"
journalctl --since yesterday
journalctl --until "2025-11-24 12:00:00"

# Filter by priority
journalctl -p err        # Error and higher severity (0-3)
journalctl -p warning    # Warnings and above
journalctl -p debug      # All including debug

# Change output format
journalctl -u kubelet -o json        # JSON format
journalctl -u kubelet -o json-pretty # Pretty JSON
journalctl -u kubelet -o cat         # Messages only

# Boot logs
journalctl -b           # Current boot logs
journalctl -b -1        # Previous boot logs
journalctl --list-boots # Boot list

# Check disk usage
journalctl --disk-usage

# Clean logs
journalctl --vacuum-time=7d   # Remove archived journal files older than 7 days
journalctl --vacuum-size=1G   # Remove oldest archived journals toward 1GiB total
```

### Configuración de journald

```bash
# journald configuration file
sudo vi /etc/systemd/journald.conf

# Key configuration options
# Storage=persistent        # Persistent storage to disk
# SystemMaxUse=1G          # Maximum disk usage
# SystemKeepFree=500M      # Minimum free space
# MaxRetentionSec=1month   # Maximum retention period

# Apply configuration
sudo systemctl restart systemd-journald
```

### syslog tradicional

Algunos sistemas todavía usan syslog.

```bash
# syslog file locations
# /var/log/syslog         # Debian/Ubuntu
# /var/log/messages       # RHEL/CentOS

# Real-time log viewing
tail -f /var/log/syslog

# Log search
grep "kubelet" /var/log/syslog
grep -i "error" /var/log/syslog
```

### Rotación de registros

Usa logrotate para los archivos de aplicaciones habituales. copytruncate tiene una condición de carrera entre la copia y el truncamiento que puede hacer que se pierdan registros; si la aplicación lo permite, es preferible volver a abrir los registros. Kubelet administra por sí mismo la rotación de los registros de contenedores CRI.

```bash
# logrotate configuration
sudo vi /etc/logrotate.d/linux-basics-demo

# File content (only application text logs not managed by kubelet):
```

```text
/var/log/linux-basics-demo/*.log {
    daily
    rotate 7
    missingok
    notifempty
    compress
    delaycompress
    copytruncate
}
```

```bash
# Run rotation manually
sudo logrotate -f /etc/logrotate.d/linux-basics-demo
```

## DNS y configuración de red

### Configuración de DNS

NetworkManager/systemd-resolved puede administrar el archivo resolv.conf del host, así que inspecciónalo primero. Los resolutores públicos como 8.8.8.8 no pueden resolver los Services de cluster.local. Los Pods con la política ClusterFirst usan el DNS del clúster configurado por kubelet; añadir sufijos de búsqueda del clúster a un resolutor del host no proporciona conectividad con el DNS del clúster.

```bash
# On the Linux host
cat /etc/resolv.conf
cat /etc/hosts
# If a cluster is available, inspect its actual DNS Service address.
kubectl -n kube-system get service kube-dns
# Run inside an existing Pod with DNS utilities and ClusterFirst policy:
# nslookup kubernetes.default.svc.cluster.local
```

Lo siguiente muestra el **formato del archivo de resolución de un Pod**. Sustituye la IP, el espacio de nombres y el dominio del clúster por los valores reales; no copies el contenido en la configuración del host.

```text
nameserver <cluster-dns-service-ip>
search <namespace>.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

### systemd-resolved

Las distribuciones modernas de Linux usan systemd-resolved.

```bash
# Check systemd-resolved status
systemctl status systemd-resolved

# Check DNS servers
resolvectl status

# DNS cache statistics
resolvectl statistics

# Clear DNS cache
resolvectl flush-caches
```

### Archivos de configuración de red

Determina si la distribución usa NetworkManager o netplan. El YAML de netplan es contenido de archivo en /etc/netplan, no son comandos de shell. Prepara una forma de recuperación antes de cambiar el direccionamiento o el enrutamiento remoto, y valida los cambios con netplan try.

```bash
nmcli connection show
nmcli device status
# On a netplan-based installation:
ls /etc/netplan
```

```yaml
# Example netplan file: replace eth0 with the actual interface name.
network:
  version: 2
  ethernets:
    eth0:
      dhcp4: true
```

```bash
sudo netplan generate
sudo netplan try
```

## Sincronización de hora

La sincronización de hora es muy importante en los sistemas distribuidos. Todos los nodos de un clúster de Kubernetes deben mantener la hora exacta.

### chronyd (recomendado)

chronyd es un cliente/servidor NTP adecuado para distintas condiciones de red. El rendimiento de la sincronización depende del reloj, las fuentes y la configuración.

```bash
# Install chronyd (RHEL/CentOS)
sudo yum install chrony

# Install chronyd (Ubuntu/Debian)
sudo apt install chrony

# Check the installed unit: chronyd on RHEL/Amazon Linux, chrony on Debian/Ubuntu.
systemctl status chronyd

# Check time synchronization status
chronyc tracking

# NTP server list
chronyc sources

# Detailed information
chronyc sourcestats

# Manual time synchronization
# Only during a reviewed maintenance window; stepping can disrupt time-sensitive workloads.
# sudo chronyc makestep
```

### Configuración de chronyd

Los sistemas de la familia RHEL suelen usar /etc/chrony.conf; Debian/Ubuntu usan /etc/chrony/chrony.conf. Inspecciona la configuración de la distribución o el proveedor (incluido Amazon Time Sync Service en EC2) antes de sustituirla por servidores públicos. Lo siguiente es contenido de un archivo de configuración.

```text
# Choose an approved reachable time source.
server <approved-ntp-server> iburst
# Permit stepping only during the first three clock updates.
makestep 1.0 3
```

```bash
# Choose the unit actually installed on your distribution:
systemctl status chronyd.service  # RHEL/Amazon Linux
systemctl status chrony.service   # Debian/Ubuntu
chronyc tracking
chronyc sources
```

### timesyncd (opción específica de la distribución)

Ubuntu cambió su servicio de hora predeterminado a chrony en la versión 25.10; las versiones e imágenes anteriores pueden usar systemd-timesyncd. Usa un solo servicio de hora activo. show-timesync es específico de timesyncd; inspecciona chrony con chronyc.

```bash
timedatectl status
# Only for installations using systemd-timesyncd:
timedatectl show-timesync --all
systemctl status systemd-timesyncd
```

```ini
# /etc/systemd/timesyncd.conf: use approved servers for this environment.
[Time]
NTP=<approved-ntp-server>
```

```bash
# After editing a timesyncd installation:
sudo systemctl restart systemd-timesyncd
```

### Configuración de la zona horaria

```bash
# Check current time and timezone
timedatectl

# List timezones
timedatectl list-timezones

# Change timezone
sudo timedatectl set-timezone Asia/Seoul

# Manually set time (when NTP is disabled)
: "${LAB_TIME:?Set an intentional time for an isolated VM with NTP disabled}"
# sudo timedatectl set-time "$LAB_TIME"

# Enable/disable NTP
sudo timedatectl set-ntp true
```

## Administración de paquetes

Uso de administradores de paquetes para instalar y administrar Kubernetes y las herramientas relacionadas.

### apt (Debian/Ubuntu)

```bash
# Update package list
sudo apt update

# Upgrade packages
sudo apt upgrade

# Install package
sudo apt install <package-name>

# Remove package
sudo apt remove <package-name>
sudo apt purge <package-name>  # Remove configuration files as well

# Search packages
apt search <keyword>

# Package information
apt show <package-name>

# List installed packages
apt list --installed

# Add repository (Kubernetes example)
set -o pipefail
: "${KUBERNETES_MINOR:?Choose a supported cluster-compatible minor, for example v1.37}"
sudo apt install -y ca-certificates curl gnupg
sudo mkdir -p -m 755 /etc/apt/keyrings
curl -fsSL "https://pkgs.k8s.io/core:/stable:/${KUBERNETES_MINOR}/deb/Release.key" | \
  sudo gpg --dearmor -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg
echo "deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/${KUBERNETES_MINOR}/deb/ /" | \
  sudo tee /etc/apt/sources.list.d/kubernetes.list

# Clean unnecessary packages
sudo apt autoremove
sudo apt autoclean
```

### yum/dnf (RHEL/CentOS/Fedora)

```bash
# Install package
sudo yum install <package-name>
sudo dnf install <package-name>  # Fedora/RHEL 8+

# Update packages
sudo yum update
sudo dnf update

# Remove package
sudo yum remove <package-name>
sudo dnf remove <package-name>

# Search packages
yum search <keyword>
dnf search <keyword>

# Package information
yum info <package-name>
dnf info <package-name>

# List installed packages
yum list installed
dnf list installed

# Add repository (Kubernetes example)
: "${KUBERNETES_MINOR:?Choose a supported cluster-compatible minor, for example v1.37}"
cat <<EOF | sudo tee /etc/yum.repos.d/kubernetes.repo
[kubernetes]
name=Kubernetes
baseurl=https://pkgs.k8s.io/core:/stable:/${KUBERNETES_MINOR}/rpm/
enabled=1
gpgcheck=1
gpgkey=https://pkgs.k8s.io/core:/stable:/${KUBERNETES_MINOR}/rpm/repodata/repomd.xml.key
exclude=kubelet kubeadm kubectl cri-tools kubernetes-cni
EOF

# Clean cache
sudo yum clean all
sudo dnf clean all
```

### Bloqueo de versiones de paquetes

Los componentes de Kubernetes tienen requisitos de compatibilidad de versiones, por lo que se deben impedir las actualizaciones automáticas.

```bash
# apt (Ubuntu/Debian)
sudo apt-mark hold kubelet kubeadm kubectl

# Remove apt hold
sudo apt-mark unhold kubelet kubeadm kubectl

# DNF: install the distribution-supported versionlock plugin first.
# Alternatively, use the Kubernetes repository exclusions shown above.
sudo dnf versionlock add kubelet kubeadm kubectl

# Remove the versionlock entry
sudo dnf versionlock delete kubelet kubeadm kubectl
```

## Comandos esenciales de Linux

### Administración de archivos y directorios

```bash
ls -la           # List files (including hidden)
cd <directory>   # Change directory
pwd              # Print current directory
mkdir -p <path>  # Create directory (create parent directories if needed)
rm -rf <path>    # Remove files/directories
cp -r <source> <destination> # Copy files/directories
mv <source> <destination>    # Move or rename files/directories
find <path> -name "<pattern>" # Search files
```

### Procesamiento de texto

```bash
cat <file>        # Output file contents
less <file>       # View file contents page by page
grep "<pattern>" <file> # Search pattern in file
sed 's/<pattern>/<replacement>/' <file> # Text substitution
awk '{print $1}' <file> # Text processing
```

### Información del sistema

```bash
uname -a         # Kernel information
lsb_release -a   # Distribution information
free -h          # Memory usage
df -h            # Disk usage
du -sh <path>    # Directory size
```

### Administración de procesos y servicios

```bash
systemctl status <service> # Check service status
systemctl restart <service> # Or use start/stop as separate subcommands
journalctl -u <service> # View service logs
```

## Funciones de Linux relacionadas con los contenedores

### OverlayFS

OverlayFS es un sistema de archivos de montaje unificado que representa varios directorios como uno solo. Lo utilizan entornos de ejecución de contenedores como Docker para implementar capas de imágenes.

### Puente de red y NAT

La red de puente predeterminada de Docker usa puentes y NAT para el tráfico externo. Las implementaciones de CNI de Kubernetes pueden usar enrutamiento, superposiciones o redes nativas de VPC; el tráfico de Pod a Pod no siempre se traduce mediante NAT.

![Red de puente de Docker en un único host: dos contenedores se conectan al puente docker0 mediante pares veth, y el tráfico atraviesa las reglas NAT de iptables y la interfaz eth0 del host para llegar a Internet externo.](../.gitbook/assets/en-basics-01-linux-basics-10.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-01-linux-basics-10.html)

### Filtrado de llamadas al sistema (seccomp)

seccomp (Secure Computing Mode) es una función del kernel de Linux que restringe las llamadas al sistema disponibles para los procesos. Se utiliza para mejorar la seguridad de los contenedores.

### Restricción de capacidades

Las capacidades de Linux dividen los privilegios tradicionales de root en unidades de permiso más pequeñas. Los contenedores reciben únicamente las capacidades necesarias para mejorar la seguridad.

Capacidades principales:

* `CAP_NET_ADMIN`: cambios en la configuración de red
* `CAP_SYS_ADMIN`: tareas de administración del sistema
* `CAP_CHOWN`: cambiar la propiedad de archivos
* `CAP_DAC_OVERRIDE`: omitir los permisos de archivos

## Conclusión

Los fundamentos y las funciones de Linux son esenciales para entender Kubernetes y la tecnología de contenedores. A continuación, se resumen los temas principales tratados en este documento:

### Tecnologías fundamentales

* **Namespaces y cgroups**: base del aislamiento de contenedores y la administración de recursos
* **OverlayFS**: núcleo de la superposición de capas de imágenes de contenedores
* **systemd**: administración de servicios en los nodos de Kubernetes

### Conocimientos esenciales para las operaciones

* **Ajuste de parámetros del kernel**: optimización de la red y el sistema mediante sysctl
* **Administración de módulos**: compatibilidad con complementos CNI y controladores de almacenamiento
* **Administración de registros**: análisis de registros del sistema y los servicios mediante journald
* **Sincronización de hora**: mantenimiento de la coherencia en sistemas distribuidos

### Resolución de problemas

* **Límites de recursos**: administración de recursos mediante ulimit y cgroups
* **Redes**: configuración de DNS, puentes e iptables
* **Administración de paquetes**: administración de versiones de los componentes de Kubernetes

Con estos fundamentos de Linux, podrás resolver eficazmente problemas en entornos de Kubernetes, optimizar clústeres y operarlos de forma fiable.

## Cuestionario

Para comprobar lo que has aprendido en este capítulo, realiza el [Cuestionario sobre los conceptos básicos de Linux](../quizzes/basics/01-linux-basics-quiz.md).

## Referencias

* [The Linux Documentation Project](https://tldp.org/)
* [Documentación del kernel de Linux](https://www.kernel.org/doc/)
* [Espacios de nombres de Linux](https://man7.org/linux/man-pages/man7/namespaces.7.html)
* [Grupos de control v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html)

## Referencias de verificación

- https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html
- https://kubernetes.io/docs/concepts/architecture/cgroups/
- https://man7.org/linux/man-pages/man7/time_namespaces.7.html
- https://man7.org/linux/man-pages/man2/getrlimit.2.html
- https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html
- https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html
- https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html
- https://www.freedesktop.org/software/systemd/man/latest/journalctl.html
- https://kubernetes.io/docs/concepts/cluster-administration/logging/
- https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/install-kubeadm/
- https://ubuntu.com/about/release-cycle
- https://www.debian.org/releases/
- https://www.centos.org/centos-linux-eol/
- https://documentation.ubuntu.com/server/how-to/networking/timedatectl-and-timesyncd/
- https://aws.amazon.com/amazon-linux-2/faqs/
- https://docs.aws.amazon.com/linux/al2023/ug/ec2.html
- https://github.com/logrotate/logrotate/blob/main/logrotate.8.in
- https://github.com/linux-pam/linux-pam/blob/master/modules/pam_limits/limits.conf.5.xml
