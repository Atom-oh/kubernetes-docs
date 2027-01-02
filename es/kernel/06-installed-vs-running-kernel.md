# Principios de los núcleos instalados y en ejecución

> **Versiones compatibles**: Kubernetes v1.37; ejemplos de Amazon Linux 2023 (núcleo 6.1)\
> **Última actualización**: 25 de diciembre de 2026

Instalaste un núcleo nuevo en un servidor. La lista de paquetes lo muestra, pero `uname -r` sigue indicando la versión anterior. **¿Falló la instalación?**

No. Los dos comandos consultan **lugares diferentes**. La lista de paquetes te indica qué archivos hay en el disco. `uname -r` te indica qué núcleo se está ejecutando ahora mismo en memoria. El núcleo pasa del disco a la memoria durante el arranque, y cambiar después el archivo del disco no cambia el núcleo que está en memoria. Este documento sigue ese proceso y muestra cómo distinguir ambos en un servidor y en un nodo de Kubernetes.

## Qué debes saber primero

| Concepto | Lo necesario para este tema | Más información |
|---|---|---|
| Núcleo | El programa base que gestiona las solicitudes de todos los demás programas. Un ordenador o una VM ejecuta uno | [Qué hace el núcleo cuando cat lee un archivo](./00-cat-system-calls.md) |
| Contenedor | Procesos aislados que usan el núcleo del host en vez de tener uno propio | [Contenedores que comparten el núcleo](./04-containers-share-kernel.md) |
| inode | El archivo en sí, separado de su nombre | [Principios de las actualizaciones de volúmenes ConfigMap y las referencias a archivos](./05-configmap-volume-file-reference.md#_1-a-path-is-directions-an-inode-is-the-file) |

## 1. El núcleo se carga en memoria durante el arranque

El núcleo también es un archivo en el disco. Amazon Linux 2023 mantiene un conjunto por versión en `/boot`.

| Archivo | Para qué sirve |
|---|---|
| `/boot/vmlinuz-<version>` | El núcleo en sí |
| `/boot/initramfs-<version>.img` | Un sistema de archivos temporal que se usa hasta que se monta el disco real. Contiene lo necesario en ese momento, como los controladores de disco |
| `/lib/modules/<version>/` | Módulos (controladores y otros) que se añaden al núcleo cuando hacen falta |

El encendido sigue estos pasos ([bootup(7)](https://man7.org/linux/man-pages/man7/bootup.7.html), [boot(7)](https://man7.org/linux/man-pages/man7/boot.7.html)).

1. El firmware ejecuta el **cargador de arranque**. Amazon Linux 2023 usa GRUB.
2. El cargador de arranque elige un núcleo, **carga ese núcleo y su initramfs en memoria** e inicia el núcleo.
3. El núcleo descomprime el initramfs y ejecuta el `init` que contiene. Ese `init` encuentra y monta el disco raíz real.
4. El control pasa a `systemd` en el disco raíz, que inicia los servicios.

Una vez completado el paso 2, el núcleo se ejecuta desde la memoria. Añadir un `/boot/vmlinuz-…` nuevo o eliminar uno más tarde **no afecta al núcleo que ya está en memoria.**

`uname -r` no busca en `/boot`. Llama a [uname(2)](https://man7.org/linux/man-pages/man2/uname.2.html), una llamada al sistema que pregunta al núcleo en ejecución cuál es su nombre, y el núcleo responde con la versión con la que se compiló.

## 2. Qué cambia y qué no cambia al actualizar un paquete

La actualización del paquete del núcleo hace lo siguiente en el disco.

| | Qué hace la actualización |
|---|---|
| Cambia | **Añade** un nuevo `vmlinuz`, un `initramfs` y un directorio de módulos, además de una entrada en el menú de arranque. También puede cambiar el valor predeterminado para el siguiente arranque ([sección 3](#_3-the-default-decides-the-next-kernel)) |
| Conserva | Los archivos del núcleo antiguo que se está ejecutando ahora. Permiten volver atrás si el núcleo nuevo no arranca, y el núcleo en ejecución los necesita si más adelante carga un módulo |
| No toca | El núcleo que se ejecuta en memoria |

Este es el resultado inmediatamente después de una actualización en la VM del [laboratorio](../labs/kernel/06-installed-vs-running-kernel-lab.md) (Amazon Linux 2023, núcleo 6.1, arm64).

```text
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.422.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   98da5df1-0b4c-4bcf-b47f-d6460119a8c4
```

Las cuatro líneas responden a cuatro preguntas diferentes: qué hay en el disco, qué arrancará la próxima vez, qué se está ejecutando ahora y de qué arranque se trata. Solo las dos primeras muestran el núcleo nuevo.

## 3. El valor predeterminado determina el siguiente núcleo

Cuando hay varios núcleos en el disco, ¿cuál elige el cargador de arranque? No «el más reciente», sino **la entrada registrada como predeterminada**.

Cada núcleo que puede arrancar tiene un pequeño archivo de configuración en `/boot/loader/entries/`. Indica qué núcleo e initramfs se deben cargar ([Especificación del cargador de arranque](https://uapi-group.org/specifications/specs/boot_loader_specification/)). Una de esas entradas es la predeterminada. En Amazon Linux 2023, `grubby` la muestra.

```bash
sudo grubby --default-kernel
```

En la VM del laboratorio, la actualización del paquete también cambió el valor predeterminado al núcleo nuevo. No siempre ocurre así. El script que se ejecuta al instalar un núcleo (`20-grub.install` en `grub2-common` 2.06-61) cambia el valor predeterminado **solo cuando el núcleo nuevo pertenece a la misma serie que el valor predeterminado actual**. Si `GRUB_UPDATE_DEFAULT_KERNEL` en `/etc/default/grub` no es `true`, no cambia el valor predeterminado ni siquiera dentro de una misma serie.

| Situación | Núcleo que se inicia después de reiniciar |
|---|---|
| Actualización dentro de la serie 6.1 | El núcleo nuevo, aunque antes se hubiera elegido el antiguo como predeterminado |
| Instalación de otra serie, como pasar de 6.1 a 6.18 | El núcleo antiguo. Debes cambiarlo con `grubby --set-default` ([procedimiento de AWS](https://docs.aws.amazon.com/linux/al2023/ug/kernel-update.html)) |
| Alguien vuelve a establecer el núcleo antiguo como predeterminado **después** de la instalación | El núcleo antiguo. Este caso se crea en el último paso del laboratorio |

Las herramientas y el comportamiento predeterminado varían según la distribución.

## 4. Qué cambia al reiniciar

Un reinicio repite desde el principio el proceso de la sección 1. El cargador de arranque carga en memoria lo que sea el valor predeterminado en ese momento; solo entonces cambia el núcleo en ejecución.

Dos valores permiten saber si hubo un reinicio.

- **`uname -r`**: la versión del núcleo en ejecución. Si el equipo vuelve a arrancar con el mismo núcleo, el valor no cambia, aunque haya habido un reinicio.
- **`boot_id`**: un valor aleatorio en `/proc/sys/kernel/random/boot_id`. Según la [documentación del núcleo](https://docs.kernel.org/admin-guide/sysctl/kernel.html#random), se genera la primera vez que se lee y no varía después. Solo existe en memoria, así que cada arranque obtiene uno nuevo.

Leerlos juntos permite distinguir los casos.

| `boot_id` | `uname -r` | Significado |
|---|---|---|
| Igual | Igual | No se ha reiniciado |
| Cambió | Cambió | Se reinició con un núcleo diferente |
| Cambió | Igual | Se reinició, pero con el mismo núcleo. Comprueba el valor predeterminado |

También existe `kexec`, que pasa directamente a un núcleo nuevo sin pasar por el firmware ni por el cargador de arranque. Reemplaza todo el núcleo en ejecución y vuelve a empezar ([kexec(8)](https://man7.org/linux/man-pages/man8/kexec.8.html)); por eso, igual que con un reinicio normal, los programas en ejecución no continúan.

## 5. Un parche en vivo solo cambia funciones

Un **parche en vivo** corrige un defecto urgente sin reiniciar. No reemplaza el núcleo. Inserta en el núcleo en ejecución un módulo que contiene las funciones corregidas.

Funciona como una señal de desvío. Cuando se llama a la función que hay que corregir, un enlace al principio de esta (ftrace) **redirige la llamada a la función nueva**. El código de la función antigua permanece en memoria. Las tareas pasan a usar la función nueva una por una, cada una en un momento que es seguro para ella ([documentación de Livepatch](https://docs.kernel.org/livepatch/livepatch.html)).

Por eso `uname -r` no cambia. La versión quedó fijada cuando se compiló el núcleo, y el parche en vivo solo redirige unas pocas funciones. La documentación de AWS también indica que [la versión del núcleo no se actualiza después de aplicar parches en vivo y solo cambia después de un reinicio](https://docs.aws.amazon.com/linux/al2023/ug/live-patching.html). Para ver qué parches están cargados, usa `kpatch list` o `/sys/kernel/livepatch/`.

Las [mediciones del blog](https://blog.atomai.click/running-kernel-after-patch/#livepatch) (en coreano) muestran lo mismo. En 5 servidores EC2 (Amazon Linux 2023.12.20261029, región de Seúl, 24 de diciembre de 2026), después de aplicar los parches en vivo, `kpatch list` mostró dos módulos `[enabled]` y `uname -r` se mantuvo en `6.1.189-236.399` ([datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/089fbef/assets/data/running-kernel-after-patch/measured), `c2-1` a `c2-5`).

Las limitaciones se derivan de cómo funciona.

- **El estado aplicado solo existe en memoria.** El archivo del módulo del parche permanece en el disco, pero las funciones corregidas desaparecen después de un reinicio, así que hay que volver a cargarlo al arrancar, o el equipo debe arrancar con un núcleo nuevo que incluya la corrección.
- **Solo se pueden parchear las funciones que se pueden rastrear.** No todos los defectos se pueden corregir con un parche en vivo.
- Cada parche corrige defectos diferentes. Que haya algo cargado no significa que esté corregido **el defecto que te interesa**.

## De un vistazo

Las partes resaltadas indican lo que cambió en ese paso. La fila del parche en vivo parte del estado anterior a la actualización.

![Estado del disco y la memoria en cuatro pasos. Antes de la actualización, el núcleo A está en el disco y en la memoria. Después de la actualización, el núcleo B se añade al disco y pasa a ser el valor predeterminado para el siguiente arranque, mientras que la memoria sigue conteniendo el núcleo A con boot_id 1. Después del reinicio, el disco no cambia y la memoria contiene el núcleo B con boot_id 2. Un parche en vivo aplicado al estado anterior a la actualización añade un módulo de parche al disco y reemplaza una función del núcleo A en la memoria; uname -r sigue siendo A y boot_id sigue siendo 1.](../.gitbook/assets/en-kernel-06-installed-vs-running-kernel-0.svg)

## 6. Los programas normales se comportan de forma parecida, pero no igual

Después de actualizar el paquete de un servidor web, la versión antigua sigue ejecutándose hasta que lo reinicies. Los gestores de paquetes suelen escribir un archivo nuevo por separado y luego cambiarle el nombre para colocarlo en su sitio. El proceso en ejecución sigue teniendo el **inode antiguo**, así que continúa usando el contenido antiguo, y `/proc/<PID>/exe` [muestra `(deleted)`](https://man7.org/linux/man-pages/man5/proc_pid_exe.5.html).

El resultado es igual que con el núcleo: cambiar el disco no cambia lo que se está ejecutando. La razón es diferente.

| | Programa normal | Núcleo |
|---|---|---|
| Relación con el archivo del disco | El archivo está **mapeado** en memoria. Cuando la ejecución necesita una parte que aún no se ha leído, esa parte se lee entonces desde el archivo | El cargador de arranque **lo lee una sola vez** durante el arranque. No se vuelve a consultar `vmlinuz` |
| Si se elimina el nombre del archivo antiguo | El proceso conserva el inode, así que el contenido permanece | El núcleo no conserva el archivo. Solo tiene una copia en memoria |
| Cómo cambiar al nuevo | Reiniciar únicamente ese programa | Reiniciar el equipo. Todos los programas se ejecutan sobre el núcleo |

La analogía deja de funcionar en otros dos aspectos. Si un archivo se **sobrescribe directamente** en lugar de reemplazarse, el inode no cambia, así que la explicación para los programas ya no sirve. Linux normalmente bloquea esa escritura en un archivo en ejecución con el error `Text file busy` (`ETXTBSY` en [open(2)](https://man7.org/linux/man-pages/man2/open.2.html)). Además, el núcleo solo lee una vez su imagen principal. Los módulos se leen desde `/lib/modules/<version>/` cuando hacen falta. Por eso no deberías eliminar de inmediato los módulos del núcleo antiguo.

## 7. Los contenedores y los Pods usan el núcleo en ejecución del nodo

Una imagen de contenedor contiene bibliotecas y programas; al iniciarla no se arranca ningún núcleo. Iniciar un contenedor significa **iniciar un proceso** en el nodo, no realizar el arranque descrito en la sección 1. Por eso el núcleo del nodo responde a `uname -r` dentro de un contenedor. Aunque incluyas un archivo `vmlinuz` en la imagen, no se arranca. [Contenedores que comparten el núcleo](./04-containers-share-kernel.md) mide qué separan los espacios de nombres y qué no.

De ello se desprenden dos cosas.

- **Implementar una imagen nueva deja intacto el núcleo del nodo.** Para cambiarlo, reinicia o reemplaza el nodo.
- **Todos los Pods de un nodo usan el mismo núcleo.** Un Pod que se traslada a otro nodo usa el núcleo de ese nodo.

Hay excepciones. Con entornos de ejecución que usan un entorno aislado o una VM, como [gVisor](https://gvisor.dev/docs/) y [Kata Containers](https://katacontainers.io/), un Pod ve un núcleo diferente del del nodo. Docker Desktop en macOS y Windows ejecuta los contenedores [dentro de una VM Linux](https://docs.docker.com/desktop/features/vmm/), por lo que el núcleo que ve un contenedor es el núcleo de esa VM.

### Qué significa kernelVersion en un nodo

Puedes ver el núcleo en ejecución sin iniciar sesión en el nodo.

```bash
kubectl get nodes -o custom-columns='NAME:.metadata.name,KERNEL:.status.nodeInfo.kernelVersion,BOOT_ID:.status.nodeInfo.bootID,OS_IMAGE:.status.nodeInfo.osImage'
```

`kubectl explain node.status.nodeInfo` (v1.37) describe los tres campos de la siguiente manera.

| Campo | Significado | Lo que no puede indicar |
|---|---|---|
| `kernelVersion` | La versión que el nodo informó mediante `uname -r`. **El núcleo en ejecución** | Si hay un núcleo nuevo instalado en el disco que está esperando un reinicio, o si hay un parche en vivo cargado |
| `bootID` | El identificador de arranque que informó el nodo | |
| `osImage` | El nombre de la distribución obtenido de `/etc/os-release` | El núcleo. El nombre procede de un archivo del disco, así que no demuestra qué núcleo está en ejecución |

Si hay varios nodos, cada línea puede ser diferente. No juzgues todo el clúster por el resultado de `uname -r` de un Pod en un solo nodo.

## Dónde consultar

| Pregunta | Dónde consultar | Qué indica |
|---|---|---|
| Núcleos instalados en el disco | `rpm -q kernel` (el nombre del paquete varía según la distribución y la serie del núcleo; la serie 6.18 en AL2023 se llama `kernel6.18`), `ls /boot` | Disco |
| Núcleo del siguiente arranque | `sudo grubby --default-kernel` | Configuración de arranque en el disco |
| Núcleo en ejecución | `uname -r`, `kernelVersion` del nodo | Memoria |
| De qué arranque se trata | `/proc/sys/kernel/random/boot_id`, `bootID` del nodo | Memoria |
| Parches en vivo cargados | `kpatch list`, `/sys/kernel/livepatch/` | Memoria |

Comprueba los dos primeros valores en el propio nodo. Ejecutar `rpm -q kernel` dentro de un contenedor muestra los paquetes de la **imagen**, no los del nodo.

Todo esto responde a «qué se está ejecutando». Si ese núcleo **incluye una corrección de seguridad** es otra cuestión. Los problemas de comparar números de versión, las versiones fijadas en los repositorios, un script que emite un veredicto y el orden en que se debe reiniciar se explican en [la entrada del blog sobre los núcleos en ejecución después de un parche de seguridad](https://blog.atomai.click/running-kernel-after-patch/) (en coreano). Para saber qué comprobar al elegir y cambiar la versión del núcleo de un nodo, consulta [Ajuste del núcleo de nodos de EKS](./03-eks-node-tuning.md#kernel-version-al2023-s-6-1-→-6-18-transition).

## Comprueba lo que has entendido

Instalaste un núcleo nuevo en un nodo y lo reiniciaste. `boot_id` cambió, pero `uname -r` muestra la versión antigua. ¿Qué compruebas primero?

<details>
<summary>Mostrar respuesta</summary>

El valor predeterminado para el siguiente arranque. `boot_id` cambió, así que sí hubo un reinicio. Si a pesar de eso se inició el núcleo antiguo, el cargador de arranque eligió el núcleo antiguo. Compruébalo con `sudo grubby --default-kernel`. Si el valor predeterminado es el núcleo nuevo y aun así ves esto, considera también que el núcleo nuevo quizá no pudo arrancar y que el equipo volvió al antiguo.

</details>

## Pruébalo

- [Laboratorio sobre núcleos instalados y en ejecución](../labs/kernel/06-installed-vs-running-kernel-lab.md): reemplaza el archivo de un programa, compara el núcleo en contenedores y Pods y actualiza el núcleo de una VM desechable.
- [Interpreta los resultados del cuestionario](../quizzes/kernel/06-installed-vs-running-kernel-quiz.md)

## Referencias

- Documentación del núcleo de Linux: [Livepatch](https://docs.kernel.org/livepatch/livepatch.html) · [ramfs, rootfs e initramfs](https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html) · [/proc/sys/kernel](https://docs.kernel.org/admin-guide/sysctl/kernel.html)
- Páginas del manual de Linux: [bootup(7)](https://man7.org/linux/man-pages/man7/bootup.7.html) · [boot(7)](https://man7.org/linux/man-pages/man7/boot.7.html) · [uname(2)](https://man7.org/linux/man-pages/man2/uname.2.html) · [proc_pid_exe(5)](https://man7.org/linux/man-pages/man5/proc_pid_exe.5.html) · [kexec(8)](https://man7.org/linux/man-pages/man8/kexec.8.html)
- [Especificación del cargador de arranque](https://uapi-group.org/specifications/specs/boot_loader_specification/)
- AWS: [Actualización del núcleo en AL2023](https://docs.aws.amazon.com/linux/al2023/ug/kernel-update.html) · [Aplicación de parches en vivo al núcleo en AL2023](https://docs.aws.amazon.com/linux/al2023/ug/live-patching.html)
- [Documentación de Kubernetes · Estado del nodo](https://kubernetes.io/docs/reference/node/node-status/#info)
- Mediciones y decisiones operativas: [la entrada del blog sobre los núcleos en ejecución después de un parche de seguridad](https://blog.atomai.click/running-kernel-after-patch/) (en coreano)
