# Contenedores que comparten el kernel

> **Serie re:Invent 2026 · Parte 1**\
> **Entorno de prueba**: Amazon Linux 2023 (kernel 6.18.35, aarch64), Docker Engine 25.0.16, cgroup v2\
> **Última actualización**: 27 de diciembre de 2026

Cuando un agente de IA escribe código y tienes que ejecutarlo, una respuesta común es «se ejecuta en un contenedor, así que no hay problema». ¿Es así? Esta página inicia dos contenedores de distribuciones diferentes en un mismo host y mide **qué tiene cada uno para sí y qué comparten**.

La respuesta breve: los dos contenedores tienen sistemas de archivos, listas de procesos y redes separados, pero **usan juntos un solo kernel**. Seccomp y los cgroups restringen las vías de acceso a ese kernel y limitan cuánto puede usar de él un contenedor. No le dan a un contenedor su propio kernel.

[Funciones del kernel que hacen posibles los contenedores](./01-container-primitives.md) explica qué son los namespaces, los cgroups y seccomp. [Qué hace el kernel cuando cat lee un archivo](./00-cat-system-calls.md) sigue una llamada al sistema a través de la frontera entre el modo de usuario y el modo kernel. Esta página no repite ninguno de esos temas. Plantea una pregunta: después de aplicar todas esas funciones, ¿qué siguen compartiendo los contenedores?

## Entorno de prueba

| Elemento | Valor |
|---|---|
| Host | Amazon Linux 2023.12.20260622, kernel `6.18.35-68.127.amzn2023.aarch64` |
| Entorno de ejecución | Docker Engine 25.0.16, runc, cgroup v2, perfil seccomp integrado |
| Contenedores | `python:3.12-alpine` (Alpine Linux v3.25), `python:3.12-slim-bookworm` (Debian 12) |
| Medición realizada el | 20 de diciembre de 2026 (UTC) |

Docker estaba disponible en el host, así que las mediciones usan Docker en lugar de `unshare` y `nsenter`. Todos los comandos se ejecutaron únicamente en este host y no se creó ningún recurso de AWS. El resultado que aparece a continuación se copió de la ejecución sin modificaciones. El script de medición y la salida sin procesar están en el [directorio de ejemplos](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/shared-kernel/README.md). Los ID y los PID de los contenedores, así como los números de los namespaces que cada contenedor tiene para sí, cambian en cada ejecución. El ID de arranque permanece igual al volver a ejecutar el script y cambia cuando se reinicia el host.

Inicia dos contenedores de distribuciones diferentes.

```bash
docker run -d --name ep01-alpine python:3.12-alpine sleep 3600
docker run -d --name ep01-debian python:3.12-slim-bookworm sleep 3600
```

## Medición 1: tres distribuciones, un kernel

Ejecuta los mismos tres comandos en el host y en ambos contenedores. Muestran el nombre de la distribución, la versión del kernel y el ID de arranque.

```text
$ grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id
PRETTY_NAME="Amazon Linux 2023.12.20260622"
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570

$ docker exec ep01-alpine sh -c 'grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
PRETTY_NAME="Alpine Linux v3.25"
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570

$ docker exec ep01-debian sh -c 'grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570
```

Solo cambia la primera línea. La versión del kernel y el ID de arranque coinciden carácter por carácter. El ID de arranque es un valor aleatorio que el kernel genera una vez, la primera vez que se lee después del arranque, y conserva hasta el siguiente arranque ([random(4)](https://man7.org/linux/man-pages/man4/random.4.html), [documentación del kernel](https://docs.kernel.org/admin-guide/sysctl/kernel.html)). Si tres lugares muestran el mismo valor, están viendo el mismo arranque, lo que significa que se trata del mismo kernel en ejecución.

`/proc/version` también coincide. Si se lee desde dentro de un contenedor Alpine y uno Debian, indica que se trata de un kernel compilado para Amazon Linux.

```text
$ cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026

$ docker exec ep01-alpine cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026

$ docker exec ep01-debian cat /proc/version
Linux version 6.18.35-68.127.amzn2023.aarch64 (mockbuild@ip-10-0-62-53) (gcc (GCC) 11.5.0 20240719 (Red Hat 11.5.0-5), GNU ld version 2.41-50.amzn2023.0.5) #2 SMP Tue Jun 16 17:21:46 UTC 2026
```

Una imagen de contenedor no contiene un kernel. Las imágenes de Alpine y Debian aportan archivos del espacio de usuario: una biblioteca C, un shell y paquetes. [Tecnología de contenedores](../basics/03-container-technology.md) trata las imágenes y los entornos de ejecución, y [Principios de los kernels instalados y en ejecución](./06-installed-vs-running-kernel.md) explica cuándo cambia el kernel de un nodo.

## Medición 2: qué ocultan los namespaces y qué no pueden ocultar

### Qué namespaces están separados

Los enlaces de `/proc/self/ns` muestran el número de cada namespace al que pertenece un proceso. Si los números son iguales, se trata del mismo namespace. Las columnas corresponden al host, al contenedor Alpine y al contenedor Debian.

```text
$ paste <(for n in /proc/self/ns/*; do readlink $n; done) <(docker exec ep01-alpine sh -c 'for n in /proc/self/ns/*; do readlink $n; done') <(docker exec ep01-debian sh -c 'for n in /proc/self/ns/*; do readlink $n; done')
cgroup:[4026531835]	cgroup:[4026533575]	cgroup:[4026533651]
ipc:[4026531839]	ipc:[4026533567]	ipc:[4026533649]
mnt:[4026531832]	mnt:[4026533196]	mnt:[4026533647]
net:[4026531833]	net:[4026533576]	net:[4026533652]
pid:[4026531836]	pid:[4026533568]	pid:[4026533650]
pid:[4026531836]	pid:[4026533568]	pid:[4026533650]
time:[4026531834]	time:[4026531834]	time:[4026531834]
time:[4026531834]	time:[4026531834]	time:[4026531834]
user:[4026531837]	user:[4026531837]	user:[4026531837]
uts:[4026531838]	uts:[4026533566]	uts:[4026533648]
```

`pid` y `time` aparecen dos veces porque el directorio también contiene las entradas `pid_for_children` y `time_for_children`.

- `cgroup`, `ipc`, `mnt`, `net`, `pid` y `uts` difieren en las tres columnas. Cada contenedor tiene el suyo.
- `time` y `user` son iguales en las tres columnas. Con los valores predeterminados de Docker, un contenedor usa los namespaces de usuario y de tiempo del host. [Funciones del kernel que hacen posibles los contenedores](./01-container-primitives.md#user-namespaces-why-they-were-not-the-default-for-so-long) explica por qué los namespaces de usuario no eran el valor predeterminado.

[namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) define estos ocho tipos de namespace. Ninguno separa la versión del kernel ni sus módulos.

### Ocultos: procesos e interfaces de red

Muestra el nombre del PID 1 y, después, cuenta los procesos visibles y las interfaces de red.

```text
$ sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=systemd processes=539 interfaces=12

$ docker exec ep01-alpine sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=sleep processes=5 interfaces=2

$ docker exec ep01-debian sh -c 'echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
pid1=sleep processes=5 interfaces=2
```

El host ve 539 procesos y 12 interfaces. Cada contenedor ve 5 procesos y 2 interfaces, y esos 5 procesos incluyen `sh`, `ls` y `grep`, que realizan el recuento. Ese es el resultado de los namespaces de PID y de red. La Medición 1 ya mostró el namespace de montaje: la misma ruta, `/etc/os-release`, era un archivo distinto en cada contenedor.

### No ocultos: módulos del kernel

Cuenta los módulos cargados en el kernel y calcula el hash de la lista de sus nombres con MD5.

```text
$ wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum
44
4dbe330ae0d7e82c7c8ac8a8fdbca014  -

$ docker exec ep01-alpine sh -c 'wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum'
44
4dbe330ae0d7e82c7c8ac8a8fdbca014  -

$ docker exec ep01-debian sh -c 'wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum'
44
4dbe330ae0d7e82c7c8ac8a8fdbca014  -

$ docker exec ep01-alpine sh -c 'head -3 /proc/modules | cut -d" " -f1-3'
af_packet_diag 12288 0
udp_diag 12288 0
veth 36864 0
```

Los tres informan que hay 44 módulos y muestran el mismo hash de nombres. El contenedor Alpine no cargó el módulo `veth` que aparece en su lista. Está leyendo los módulos cargados en el kernel del host.

### Cómo ve el host un contenedor

Busca desde el host el primer proceso del contenedor Alpine.

```text
$ pid=$(docker inspect -f '{{.State.Pid}}' ep01-alpine); ps -o pid,user,comm -p $pid; grep NSpid /proc/$pid/status
    PID USER     COMMAND
 620177 root     sleep
NSpid:	620177	1
```

El proceso `sleep`, que es el PID 1 dentro del contenedor, tiene el PID 620177 en el host. Los dos números después de `NSpid` son los ID que tiene el mismo proceso en el namespace de PID del host y en el del contenedor ([proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)). El kernel del host lo planifica como cualquier otro proceso. Su propietario es `root` en el host, porque el namespace de usuario es el del host.

### La actividad de un contenedor aparece en otro

El primer número de `/proc/sys/fs/file-nr` es el recuento de descriptores de archivo asignados en todo el kernel ([proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html)). Primero, léelo en el contenedor Debian. Después, abre `/dev/null` 30 000 veces en el contenedor Alpine y conserva abiertos esos 30 000 descriptores de archivo durante cinco segundos. Cada llamada a `open()` crea un descriptor de archivo nuevo, incluso si se trata del mismo archivo ([open(2)](https://man7.org/linux/man-pages/man2/open.2.html)). Lee el valor en el contenedor Debian una vez mientras los descriptores están abiertos y otra vez después de que se cierren.

```text
$ docker exec ep01-debian cat /proc/sys/fs/file-nr
7538	0	9223372036854775807

$ docker exec -d ep01-alpine python3 -c 'import os, time; fds = [os.open("/dev/null", os.O_RDONLY) for _ in range(30000)]; time.sleep(5)'

$ sleep 2; docker exec ep01-debian cat /proc/sys/fs/file-nr
37478	0	9223372036854775807

$ sleep 6; docker exec ep01-debian cat /proc/sys/fs/file-nr
7360	0	9223372036854775807
```

Mientras el contenedor Alpine mantenía abiertos sus descriptores de archivo, el valor leído en el contenedor Debian subió de 7538 a 37478. Después de que se cerraran, bajó a 7360. Otros procesos del host también abren y cierran archivos, por lo que la diferencia no es exactamente 30 000. Cada proceso tiene su propia tabla de descriptores de archivo. Sin embargo, el número de descriptores asignados se mantiene en un único contador global del kernel, y en él se suman los descriptores de ambos contenedores.

## Medición 3: seccomp restringe las vías de acceso al kernel

Seccomp filtra las llamadas al sistema que puede realizar un proceso. Primero, comprueba si hay un filtro asociado. `Seccomp: 2` indica el modo de filtro y `0`, que está desactivado.

```text
$ grep Seccomp /proc/self/status
Seccomp:	0
Seccomp_filters:	0

$ docker exec ep01-alpine grep Seccomp /proc/self/status
Seccomp:	2
Seccomp_filters:	1
```

A continuación, [syscall_probe.py](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/shared-kernel/syscall_probe.py) realiza cinco llamadas al sistema. La prueba solicita identificadores, recibe descriptores de archivo y los cierra; por último, llama a `unshare(CLONE_NEWUSER)`. Si esa llamada tiene éxito, el proceso de prueba pasa a un nuevo namespace de usuario, muestra el resultado y termina. No carga ningún módulo, no monta nada ni accede a ninguna vulnerabilidad. Ejecútala una vez con el perfil seccomp predeterminado de Docker y otra con el perfil desactivado.

```text
$ docker run --rm -v "$PWD/syscall_probe.py:/probe.py:ro" python:3.12-alpine python3 /probe.py
arch=aarch64 kernel=6.18.35-68.127.amzn2023.aarch64 Seccomp=2
getpid()                           -> ok (1)
keyctl(KEYCTL_GET_KEYRING_ID)      -> EPERM (Operation not permitted)
io_uring_setup(1)                  -> EPERM (Operation not permitted)
userfaultfd(UFFD_USER_MODE_ONLY)   -> EPERM (Operation not permitted)
unshare(CLONE_NEWUSER)             -> EPERM (Operation not permitted)

$ docker run --rm --security-opt seccomp=unconfined -v "$PWD/syscall_probe.py:/probe.py:ro" python:3.12-alpine python3 /probe.py
arch=aarch64 kernel=6.18.35-68.127.amzn2023.aarch64 Seccomp=0
getpid()                           -> ok (1)
keyctl(KEYCTL_GET_KEYRING_ID)      -> ok (440238886)
io_uring_setup(1)                  -> ok (3)
userfaultfd(UFFD_USER_MODE_ONLY)   -> ok (3)
unshare(CLONE_NEWUSER)             -> ok (0)
```

**Qué reduce.** Con el perfil predeterminado, se rechazan cuatro llamadas con `EPERM`. Al desactivar el perfil, las cuatro tienen éxito sin que cambie nada más. Las solicitudes llegan al código del kernel que gestiona el anillo de claves, io_uring, userfaultfd y la creación de namespaces de usuario. La [documentación de Docker](https://docs.docker.com/engine/security/seccomp/) describe el perfil predeterminado como una lista de permitidos que bloquea alrededor de 44 de las más de 300 llamadas al sistema. El efecto también está documentado. La página de Docker sobre [incidentes de seguridad evitados](https://docs.docker.com/engine/security/non-events/) menciona CVE-2016-0728, una escalada de privilegios mediante llamadas a `keyctl()`, como un fallo que bloqueó el perfil seccomp predeterminado. Se trata de la misma llamada al sistema que devolvió `EPERM` en la prueba.

**Qué no reduce.** El mismo kernel del host sigue gestionando todas las llamadas al sistema permitidas. El valor `kernel=` de ambas salidas corresponde al host. Además, el rango de llamadas permitidas es amplio. Cuenta los números de llamada al sistema definidos en las cabeceras del kernel de este host. Para ello, se necesitan `gcc` y las cabeceras del kernel.

```text
$ printf '#include <sys/syscall.h>\n' | gcc -E -dM - | grep -c '^#define __NR_'
325
```

Este kernel (aarch64) define 325 números de llamada al sistema. Según la cifra de Docker, el perfil bloquea una fracción de ellos y el código del contenedor puede llamar al resto. La página de Docker sobre [incidentes de seguridad evitados](https://docs.docker.com/engine/security/non-events/) incluye Dirty COW (CVE-2016-5195) en «Fallos no mitigados». Añade que, en algunos sistemas operativos, el filtrado seccomp de `ptrace`, junto con un `/proc/self/mem` de solo lectura, lo mitiga parcialmente. Seccomp no puede detener un fallo del kernel al que se puede acceder mediante llamadas al sistema permitidas.

Kubernetes añade un aspecto que conviene comprobar. Según el [tutorial de seccomp de Kubernetes](https://kubernetes.io/docs/tutorials/security/seccomp/), si kubelet de un nodo no tiene habilitada la opción `--seccomp-default`, un Pod que no establezca ningún perfil se ejecuta como `Unconfined`. Ese es el estado de la segunda salida de arriba. [Estándares de seguridad de los Pods](../security/03-pod-security-standards.md) muestra cómo establecer un perfil.

## Medición 4: los cgroups limitan el uso de recursos

Crea un contenedor con límites de 64 MiB de memoria, 16 procesos y la mitad de una CPU, y lee sus archivos de cgroup.

```text
$ docker run --rm --memory 64m --memory-swap 64m --pids-limit 16 --cpus 0.5 python:3.12-alpine sh -c 'cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/pids.max /sys/fs/cgroup/cpu.max'
67108864
16
50000 100000
```

**Qué reduce.** El kernel hace cumplir los límites. Un proceso que intenta asignar 256 MiB nunca muestra `allocated 256 MiB` y termina con el código 137 (128 + SIGKILL 9). Un shell que intenta iniciar 30 procesos no puede ejecutar `fork`.

```text
$ docker run --rm --memory 64m --memory-swap 64m python:3.12-alpine python3 -c 'data = bytearray(256 * 1024 * 1024); print("allocated 256 MiB")'; echo "exit code: $?"
exit code: 137

$ sudo dmesg | grep -o 'Memory cgroup out of memory: Killed process [0-9]* ([^)]*)' | tail -1
Memory cgroup out of memory: Killed process 622431 (python3)

$ docker run --rm --pids-limit 16 python:3.12-alpine sh -c 'for i in $(seq 1 30); do sleep 2 & done; wait; echo done'
sh: line 0: can't fork: Resource temporarily unavailable
```

El registro de la terminación está en el registro del kernel del host. El mismo kernel compartido también hace cumplir el límite.

**Qué no reduce.** En un contenedor con los mismos límites, lee la memoria total, el número de CPU, la versión del kernel y el ID de arranque; después, compáralos con los del host.

```text
$ docker run --rm --memory 64m --memory-swap 64m --pids-limit 16 --cpus 0.5 python:3.12-alpine sh -c 'grep MemTotal /proc/meminfo; nproc; uname -r; cat /proc/sys/kernel/random/boot_id'
MemTotal:       129545800 kB
16
6.18.35-68.127.amzn2023.aarch64
927874f8-607d-4f6f-876d-b603ce329570

$ grep MemTotal /proc/meminfo; nproc
MemTotal:       129545800 kB
16
```

El contenedor está limitado a 64 MiB, pero `MemTotal` muestra los aproximadamente 123,5 GiB del host y `nproc` muestra sus 16 CPU. La versión del kernel y el ID de arranque son los mismos que en la Medición 1. Un cgroup contabiliza el uso de recursos y hace cumplir un límite máximo. No le da al contenedor otro kernel ni reduce las llamadas al sistema que puede realizar. [Funciones del kernel que hacen posibles los contenedores](./01-container-primitives.md#cgroups-how-much-can-it-use) trata el diagnóstico de OOM y la limitación de CPU en cgroup v2.

Cuando termines, elimina los contenedores.

```bash
docker rm -f ep01-alpine ep01-debian
```

## Hasta dónde llega una vulnerabilidad del kernel compartido

En esta sección no se ejecuta nada. Solo se citan registros públicos de CVE y documentación oficial.

Las mediciones se resumen en una frase. Un kernel 6.18.35 gestiona las llamadas al sistema de todos los contenedores de este host. Si el código de ese kernel tiene un fallo de escalada de privilegios, un ataque que se inicie en cualquier contenedor llega al mismo kernel.

La [documentación de Kubernetes sobre multitenencia](https://kubernetes.io/docs/concepts/security/multi-tenancy/) describe la misma estructura. Los contenedores son procesos que se ejecutan en un kernel compartido, y un atacante que escape de un contenedor puede acceder al host y a todos sus procesos y archivos. Para el código que no es de confianza, recomienda usar un entorno aislado: ejecutar cada Pod en un entorno de ejecución separado, como una máquina virtual o un kernel en espacio de usuario.

La tabla enumera CVE públicas del kernel Linux. Las descripciones resumen los registros de NVD.

| CVE | Descripción de NVD, resumida | Relación con las mediciones de esta página |
|---|---|---|
| [CVE-2022-0847](https://nvd.nist.gov/vuln/detail/CVE-2022-0847) (Dirty Pipe) | Banderas sin inicializar en el búfer de una tubería. Un usuario local sin privilegios puede escribir en páginas de la caché de páginas respaldadas por archivos de solo lectura y escalar privilegios | Las tuberías son una función de uso cotidiano en los contenedores. La lista de permitidos del [perfil seccomp predeterminado de Docker](https://github.com/moby/profiles/blob/main/seccomp/default.json), disponible públicamente, incluye `pipe2` y `splice` |
| [CVE-2022-0492](https://nvd.nist.gov/vuln/detail/CVE-2022-0492) | Fallo en la gestión de `release_agent` de cgroup v1. En determinadas circunstancias, permite escalar privilegios y eludir el aislamiento de namespaces | Los cgroups, que son un mecanismo de aislamiento, también son código del kernel. Un fallo en ese código rompió el aislamiento |
| [CVE-2022-0185](https://nvd.nist.gov/vuln/detail/CVE-2022-0185) | Desbordamiento del búfer del heap en Filesystem Context. Escalada de privilegios cuando están habilitados los namespaces de usuario sin privilegios o cuando se tiene `CAP_SYS_ADMIN` en un namespace | `unshare(CLONE_NEWUSER)`, que el perfil predeterminado bloqueó en la Medición 3, es el tipo de llamada que requiere esta condición previa. Tuvo éxito en el contenedor sin seccomp |
| [CVE-2024-1086](https://nvd.nist.gov/vuln/detail/CVE-2024-1086) | Uso después de liberar en nf_tables de netfilter. Escalada local de privilegios | Netfilter es una función del kernel del host ([Funciones del kernel que hacen posibles los contenedores](./01-container-primitives.md#netfilter-and-conntrack-the-reality-of-kubernetes-networking)) |

Según los registros de NVD, las cuatro CVE están en el [catálogo de vulnerabilidades explotadas conocidas de CISA](https://www.cisa.gov/known-exploited-vulnerabilities-catalog), lo que significa que se utilizaron en ataques reales.

Son casos anteriores que ya se han corregido. Comprueba el estado de los parches del kernel que ejecutas en los avisos de seguridad de tu distribución, como el [Centro de seguridad de Amazon Linux](https://alas.aws.amazon.com/alas2023.html). Un parche elimina un fallo cada vez. La estructura no cambia. Cuando se descubre un nuevo fallo que puede activarse desde dentro de un contenedor y permite controlar el kernel del host, su alcance vuelve a ser el host y todos los contenedores que comparten ese kernel. Los contenedores desde los que puede iniciarse un ataque dependen de las condiciones previas del fallo. La CVE-2022-0185 de la tabla requiere namespaces de usuario sin privilegios o `CAP_SYS_ADMIN` en un namespace.

## Resumen

| Mecanismo | Qué redujo (medido) | Qué permaneció (medido) |
|---|---|---|
| Namespaces | Procesos visibles: 539 → 5; interfaces: 12 → 2; un sistema de archivos por contenedor | Versión del kernel, ID de arranque, 44 módulos del kernel, namespaces de usuario y de tiempo, contador global del kernel de descriptores de archivo |
| seccomp | Cuatro llamadas de prueba devolvieron `EPERM` | El mismo kernel del host gestiona todas las llamadas permitidas |
| cgroups | Se terminó el proceso que superó los 64 MiB; procesos limitados a 16 | Son visibles la memoria total y el número de CPU del host; el kernel y las llamadas al sistema no cambian |

El código escrito por una IA es código cuyo comportamiento no puedes conocer de antemano. Si solo se confina con un contenedor, ese código llama directamente a las llamadas al sistema del kernel del host. Sigue siendo necesario añadir capas de seccomp, capabilities y un LSM. Sin embargo, todas esas defensas se encuentran dentro del kernel compartido. [Seguridad en tiempo de ejecución](../security/08-runtime-security.md) trata la detección y las políticas, y [Agent Sandbox en EKS](../ai-ml/09-agent-sandbox.md) explica cómo reforzar la frontera en Kubernetes cambiando el entorno de ejecución.

## Comprueba lo que has aprendido

Un contenedor se ejecuta con `--memory 64m` y el perfil seccomp predeterminado. ¿`uname -r` muestra dentro del contenedor un valor distinto al del host?

<details>
<summary>Mostrar respuesta</summary>

No. En la Medición 4, el contenedor limitado a 64 MiB mostró el mismo valor que el host: `6.18.35-68.127.amzn2023.aarch64`. Un cgroup reduce el uso de recursos y seccomp reduce las llamadas al sistema que se pueden realizar. Ninguno cambia el kernel que usa el contenedor.

</details>

[Repasa en el cuestionario qué se oculta y qué no](../quizzes/kernel/04-containers-share-kernel-quiz.md)

## A continuación: por qué AWS usa una frontera de máquina virtual

La [documentación de Kubernetes sobre multitenencia](https://kubernetes.io/docs/concepts/security/multi-tenancy/) menciona dos maneras de evitar que las cargas de trabajo compartan directamente el kernel del host: las máquinas virtuales y los kernels en espacio de usuario. Una máquina virtual proporciona a cada carga de trabajo su propio kernel. Un kernel en espacio de usuario, como [gVisor](https://gvisor.dev/docs/), gestiona primero en el espacio de usuario las llamadas al sistema de una aplicación, en vez de pasarlas directamente al kernel del host. Las dos próximas partes de esta serie tratan la frontera de las máquinas virtuales. La descripción de la sesión SVS337 de re:Invent 2026, [AWS Lambda MicroVMs: aislamiento sólido para agentes y más](https://youtu.be/KVQbayaDUkQ), resume las opciones actuales: las máquinas virtuales ofrecen un buen aislamiento, pero se inician lentamente; «los contenedores son rápidos, pero comparten un kernel» y las funciones se reducen a cero, pero limitan el estado.

Dos servicios que AWS anunció en 2026 acercan la frontera a la máquina virtual. La tabla repite únicamente lo que indican los anuncios.

| | [AWS Lambda MicroVMs](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/) (junio de 2026) | [AWS Nitro Sandboxes](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/) (noviembre de 2026) |
|---|---|---|
| Frontera de aislamiento | Aislamiento a nivel de máquina virtual con la virtualización Firecracker | Máquinas virtuales ligeras gestionadas por Nitro Hypervisor, con aislamiento por hardware |
| Objetivo | Código proporcionado por usuarios o por IA. Una MicroVM por usuario o trabajo | Pods de Amazon EKS, tareas de Amazon ECS, máquinas virtuales ligeras y los agentes de IA que se ejecutan en ellas |
| Funciones indicadas en el anuncio | Inicio y reanudación casi instantáneos, suspensión y reanudación durante un máximo de 8 horas, imágenes de MicroVM creadas a partir de un Dockerfile, URL HTTPS dedicada para cada MicroVM | Varias cargas de trabajo comparten una instancia EC2 mientras cada Pod o tarea obtiene su propia máquina virtual; se habilita con un cambio de una línea en EKS y ECS; siguen funcionando Pod Identity, VPC CNI, EBS/EFS/S3 y CloudWatch; atestación criptográfica |
| Disponibilidad | Este de EE. UU. (Norte de Virginia), este de EE. UU. (Ohio), oeste de EE. UU. (Oregón), Asia-Pacífico (Tokio), Europa (Irlanda) | La mayoría de las instancias EC2 basadas en Nitro, todas las regiones comerciales, sin costo adicional |

La descripción de la sesión CMP303, [Análisis en profundidad de AWS Nitro System: seguridad, aislamiento e innovación](https://youtu.be/MybIXIXfhQU), afirma que la sexta generación de Nitro System presenta AWS Nitro Isolation Engine, incorpora la verificación formal al aislamiento en la nube y extiende el aislamiento a nivel de Nitro a los contenedores.

Lo que esta página no verificó queda para las próximas partes.

- **No verificado**: si `uname -r` y el ID de arranque dentro de una MicroVM o Nitro Sandbox son distintos de los del host y de las cargas de trabajo vecinas. Las próximas partes lo medirán con los mismos comandos.
- **No verificado**: a qué campo corresponde el «cambio de una línea» para Nitro Sandboxes y qué tipos de instancia son compatibles.
- **No verificado**: las cifras de tiempo de inicio y sobrecarga. Ninguno de los anuncios proporciona cifras.

La parte 2 trata las Lambda MicroVMs (Firecracker). La parte 3 trata Nitro Sandboxes, que aíslan los Pods de EKS mediante hardware.

## Referencias

- [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) · [seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) · [random(4)](https://man7.org/linux/man-pages/man4/random.4.html) · [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) · [proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html)
- [Control Group v2 · Documentación del kernel Linux](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [Perfiles de seguridad seccomp para Docker](https://docs.docker.com/engine/security/seccomp/) · [Incidentes de seguridad evitados de Docker](https://docs.docker.com/engine/security/non-events/)
- [Multitenencia · Kubernetes](https://kubernetes.io/docs/concepts/security/multi-tenancy/) · [Restringir las llamadas al sistema de un contenedor con seccomp · Kubernetes](https://kubernetes.io/docs/tutorials/security/seccomp/)
- NVD: [CVE-2022-0847](https://nvd.nist.gov/vuln/detail/CVE-2022-0847) · [CVE-2022-0492](https://nvd.nist.gov/vuln/detail/CVE-2022-0492) · [CVE-2022-0185](https://nvd.nist.gov/vuln/detail/CVE-2022-0185) · [CVE-2024-1086](https://nvd.nist.gov/vuln/detail/CVE-2024-1086) · [CVE-2016-5195](https://nvd.nist.gov/vuln/detail/CVE-2016-5195)
- [AWS presenta Lambda MicroVMs para la ejecución aislada de código proporcionado por usuarios y generado por IA](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/)
- [Presentamos AWS Nitro Sandboxes en Amazon EKS, ECS y EC2 para aislar por hardware Pods, tareas y máquinas virtuales](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)
- [AWS Lambda MicroVMs: aislamiento sólido para agentes y más (SVS337)](https://youtu.be/KVQbayaDUkQ) · [Análisis en profundidad de AWS Nitro System: seguridad, aislamiento e innovación (CMP303)](https://youtu.be/MybIXIXfhQU)
