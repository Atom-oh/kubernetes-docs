# Cuestionario sobre contenedores que comparten el kernel

Este cuestionario repasa qué aíslan los espacios de nombres, seccomp y cgroups, y qué siguen compartiendo los contenedores.

1. `uname -r` imprime `6.18.35-68.127.amzn2023.aarch64` tanto en un contenedor Alpine como en uno Debian. ¿Por qué?
   - A) Ambas imágenes incluyen por casualidad el mismo paquete del kernel.
   - B) Docker reescribe la salida de `uname` con el valor del host.
   - C) Una imagen de contenedor no tiene kernel, y el kernel del host ejecuta los procesos del contenedor.
   - D) Ambos contenedores comparten el espacio de nombres UTS del host.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Una imagen de contenedor no tiene kernel, y el kernel del host ejecuta los procesos del contenedor.**

**Explicación:**
Una imagen incluye archivos del espacio de usuario: una biblioteca C, un shell y paquetes. En la medición, el ID de arranque, que el kernel genera una vez al arrancar, también coincidía en el host y en ambos contenedores. Cada contenedor tenía un espacio de nombres UTS independiente, que es lo que aísla el nombre del host.

</details>

2. Comparas `/proc/self/ns` en el host y en dos contenedores iniciados con la configuración predeterminada de Docker. ¿Qué espacios de nombres tenían el mismo número en los tres casos?
   - A) user y time
   - B) pid y net
   - C) mnt y uts
   - D) ipc y cgroup

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) user y time**

**Explicación:**
En la medición, cgroup, ipc, mnt, net, pid y uts tenían un número distinto en cada contenedor, mientras que user y time coincidían con los del host. Por eso el primer proceso del contenedor aparecía en el host como propiedad de `root`. Ninguno de los ocho tipos de espacio de nombres aísla la versión del kernel ni sus módulos.

</details>

3. Mientras el contenedor Alpine mantiene abiertos 30.000 archivos, el primer número de `/proc/sys/fs/file-nr` leído en el contenedor Debian aumenta de 7538 a 37478. ¿Qué demuestra esto?
   - A) Los dos contenedores usan el mismo espacio de nombres de montajes.
   - B) Un kernel administra los archivos abiertos de ambos contenedores en la misma estructura de datos.
   - C) El contenedor Debian puede leer los archivos del contenedor Alpine.
   - D) El cgroup no logró limitar el número de archivos abiertos.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Un kernel administra los archivos abiertos de ambos contenedores en la misma estructura de datos.**

**Explicación:**
El primer número de `file-nr` es el recuento de identificadores de archivo asignados en todo el kernel. Los espacios de nombres de montajes son independientes, por lo que el contenedor Debian no puede ver el contenido de los archivos del contenedor Alpine. Sigue habiendo un solo kernel que cuenta los identificadores de archivo, así que la actividad de un contenedor se refleja en un valor que lee otro.

</details>

4. Con el perfil seccomp predeterminado de Docker, la prueba obtiene `EPERM` de `keyctl()` y `ok` de `getpid()`. ¿Qué afirmación es correcta?
   - A) Seccomp proporcionó al contenedor su propio kernel, por lo que una vulnerabilidad del kernel no puede afectar nada fuera del contenedor.
   - B) Como algunas llamadas devuelven `EPERM`, tampoco se pueden alcanzar errores del kernel mediante las llamadas al sistema permitidas.
   - C) Seccomp reduce el uso de CPU y memoria.
   - D) Seccomp bloquea algunas llamadas al sistema, pero el mismo kernel del host se encarga de las permitidas.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Seccomp bloquea algunas llamadas al sistema, pero el mismo kernel del host se encarga de las permitidas.**

**Explicación:**
La documentación de Docker indica que el perfil predeterminado bloquea alrededor de 44 de más de 300 llamadas al sistema. Con el perfil desactivado, `keyctl()` se ejecutó correctamente, por lo que seccomp sí redujo las vías de acceso al kernel. No puede impedir un error del kernel al que se pueda llegar mediante llamadas permitidas, por lo que la documentación de Docker menciona Dirty COW (CVE-2016-5195) como un error para el que no ofrecía mitigación.

</details>

5. En un contenedor limitado con `--memory 64m`, `MemTotal` en `/proc/meminfo` muestra `129545800 kB`, lo mismo que en el host. ¿Cómo debes interpretar esto?
   - A) No se aplicó el límite de memoria.
   - B) Un cgroup impone un límite máximo al uso. No proporciona otro kernel al contenedor.
   - C) El contenedor puede usar toda la memoria del host.
   - D) Docker está usando cgroup v1.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Un cgroup impone un límite máximo al uso. No proporciona otro kernel al contenedor.**

**Explicación:**
El valor de `memory.max` del mismo contenedor era `67108864`, y un proceso que intentó asignar 256 MiB terminó con el código 137. El límite está activo. `MemTotal` y `nproc` muestran los valores del host porque el contenedor lee tal cual la información del kernel del host. El registro de la terminación también aparecía en el registro del kernel del host.

</details>

6. Para código no confiable, como el escrito por una IA, ¿qué enfoque tienen en común las microVM de AWS Lambda y los entornos aislados de AWS Nitro?
   - A) Bloquear más llamadas al sistema en el perfil seccomp.
   - B) Establecer límites de cgroup más bajos en cada contenedor.
   - C) Establecer un límite de máquina virtual alrededor de cada carga de trabajo.
   - D) Ejecutar todos los contenedores sin un espacio de nombres de usuario.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Establecer un límite de máquina virtual alrededor de cada carga de trabajo.**

**Explicación:**
Según los anuncios, las microVM de Lambda proporcionan aislamiento a nivel de máquina virtual mediante la virtualización Firecracker, y los entornos aislados de Nitro ejecutan pods de EKS y tareas de ECS en máquinas virtuales ligeras administradas por el hipervisor Nitro. La documentación de Kubernetes sobre multitenencia también recomienda usar una máquina virtual o un kernel en espacio de usuario como entorno aislado para código no confiable.

</details>

[Contenedores que comparten el kernel](../../kernel/04-containers-share-kernel.md)
