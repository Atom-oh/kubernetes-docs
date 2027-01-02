# Cuestionario sobre contenedores que comparten el kernel

Este cuestionario repasa qué limitan los espacios de nombres, seccomp y los cgroups, y qué siguen compartiendo los contenedores.

1. `uname -r` muestra `6.18.35-68.127.amzn2023.aarch64` tanto en un contenedor Alpine como en uno Debian. ¿Por qué?
   - A) Ambas imágenes incluyen por casualidad el mismo paquete del kernel.
   - B) Docker reescribe la salida de `uname` con el valor del anfitrión.
   - C) Una imagen de contenedor no tiene kernel, y el kernel del anfitrión ejecuta los procesos del contenedor.
   - D) Ambos contenedores comparten el espacio de nombres UTS del anfitrión.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Una imagen de contenedor no tiene kernel, y el kernel del anfitrión ejecuta los procesos del contenedor.**

**Explicación:**
Una imagen incluye archivos del espacio de usuario: una biblioteca C, un shell y paquetes. En la medición, el ID de arranque, que el kernel genera una vez en cada arranque, también coincidió en el anfitrión y en ambos contenedores. Cada contenedor tenía un espacio de nombres UTS separado, que aísla el nombre del anfitrión.

</details>

2. Comparas `/proc/self/ns` en el anfitrión y en dos contenedores iniciados con los valores predeterminados de Docker. ¿Qué espacios de nombres tenían el mismo número en los tres?
   - A) user y time
   - B) pid y net
   - C) mnt y uts
   - D) ipc y cgroup

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) user y time**

**Explicación:**
En la medición, cgroup, ipc, mnt, net, pid y uts tenían un número diferente en cada contenedor, mientras que user y time coincidían con los del anfitrión. Por eso, en el anfitrión, el primer proceso del contenedor aparecía como propiedad de `root`. Ninguno de los ocho tipos de espacios de nombres aísla la versión del kernel ni sus módulos.

</details>

3. Mientras el contenedor Alpine abre `/dev/null` 30 000 veces y mantiene abiertos los 30 000 descriptores de archivo, el primer número de `/proc/sys/fs/file-nr`, leído en el contenedor Debian, aumenta de 7538 a 37478. ¿Qué demuestra esto?
   - A) Los dos contenedores usan el mismo espacio de nombres de montaje.
   - B) Un kernel cuenta los descriptores de archivo de ambos contenedores en un único contador global del kernel.
   - C) El contenedor Debian puede leer los archivos del contenedor Alpine.
   - D) El cgroup no logró limitar la cantidad de archivos abiertos.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Un kernel cuenta los descriptores de archivo de ambos contenedores en un único contador global del kernel.**

**Explicación:**
El primer número de `file-nr` es la cantidad de descriptores de archivo asignados en todo el kernel. Los espacios de nombres de montaje son independientes, por lo que el contenedor Debian no puede ver el contenido de los archivos del contenedor Alpine. Sigue habiendo un único kernel que cuenta los descriptores de archivo, así que la actividad de un contenedor se refleja en un valor que lee otro contenedor.

</details>

4. Con el perfil seccomp predeterminado de Docker, la prueba obtiene `EPERM` de `keyctl()` y `ok` de `getpid()`. ¿Qué afirmación es correcta?
   - A) Seccomp le dio al contenedor su propio kernel, así que una vulnerabilidad del kernel no puede afectar nada fuera del contenedor.
   - B) Como algunas llamadas devuelven `EPERM`, tampoco se pueden alcanzar errores del kernel mediante las llamadas al sistema permitidas.
   - C) Seccomp reduce el uso de CPU y memoria.
   - D) Seccomp bloquea algunas llamadas al sistema, pero el mismo kernel del anfitrión gestiona las permitidas.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Seccomp bloquea algunas llamadas al sistema, pero el mismo kernel del anfitrión gestiona las permitidas.**

**Explicación:**
La documentación de Docker indica que el perfil predeterminado bloquea unas 44 de más de 300 llamadas al sistema. Con el perfil desactivado, `keyctl()` se ejecutó correctamente, así que seccomp sí redujo las vías de acceso al kernel. No puede impedir un error del kernel al que se pueda llegar mediante llamadas permitidas. La página [Security non-events](https://docs.docker.com/engine/security/non-events/) de Docker menciona Dirty COW (CVE-2016-5195) como un error que no se mitigó.

</details>

5. En un contenedor limitado con `--memory 64m`, `MemTotal` en `/proc/meminfo` muestra `129545800 kB`, el mismo valor que en el anfitrión. ¿Cómo debes interpretar esto?
   - A) No se aplicó el límite de memoria.
   - B) Un cgroup impone un límite máximo al uso. No le proporciona otro kernel al contenedor.
   - C) El contenedor puede usar toda la memoria del anfitrión.
   - D) Docker está usando cgroup v1.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Un cgroup impone un límite máximo al uso. No le proporciona otro kernel al contenedor.**

**Explicación:**
En contenedores con el mismo límite de memoria, `memory.max` tenía el valor `67108864`, y un proceso que intentó asignar 256 MiB terminó con el código 137. El límite está activo. `MemTotal` y `nproc` muestran los valores del anfitrión porque el contenedor lee tal cual la información del kernel del anfitrión. El registro de la terminación también aparecía en el registro del kernel del anfitrión.

</details>

6. Para código que no sea de confianza, como el escrito por una IA, ¿qué enfoque comparten las MicroVM de AWS Lambda y los entornos aislados Nitro de AWS?
   - A) Bloquear más llamadas al sistema en el perfil seccomp.
   - B) Establecer límites de cgroup más bajos para cada contenedor.
   - C) Crear una barrera de máquina virtual alrededor de cada carga de trabajo.
   - D) Ejecutar todos los contenedores sin un espacio de nombres de usuario.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Crear una barrera de máquina virtual alrededor de cada carga de trabajo.**

**Explicación:**
Según los anuncios, las MicroVM de Lambda proporcionan aislamiento a nivel de máquina virtual mediante la virtualización de Firecracker, y los entornos aislados Nitro ejecutan pods de EKS y tareas de ECS en máquinas virtuales ligeras gestionadas por el hipervisor Nitro. La documentación de Kubernetes sobre la tenencia múltiple también recomienda usar una máquina virtual o un kernel en espacio de usuario como entorno aislado para el código que no sea de confianza.

</details>

[Contenedores que comparten el kernel](../../kernel/04-containers-share-kernel.md)
