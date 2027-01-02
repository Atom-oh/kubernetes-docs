# Cuestionario sobre los principios de los kernels instalados y en ejecución

Este cuestionario sirve para practicar cómo interpretar el estado del disco y de la memoria a partir de la salida de comandos. `A` representa la versión del kernel antiguo y `B` la del nuevo; solo se muestra la primera parte de cada `boot_id`.

1. Revisaste un servidor después de actualizar su paquete del kernel. ¿Qué afirmación describe este servidor?

   ```text
   $ rpm -q kernel
   kernel-A
   kernel-B
   $ sudo grubby --default-kernel
   /boot/vmlinuz-B
   $ uname -r
   A
   ```

   - A) La instalación falló a mitad de camino. Elimina el kernel antiguo y vuelve a instalarlo.
   - B) `B` está instalado en el disco y se usará en el próximo arranque. `A` está en ejecución ahora.
   - C) `B` está en ejecución, pero `uname -r` muestra un valor antiguo. Cambiará si esperas.
   - D) Ambos kernels están en ejecución en la memoria al mismo tiempo.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) `B` está instalado en el disco y se usará en el próximo arranque. `A` está en ejecución ahora.**

**Explicación:**
`rpm` y `grubby` muestran el estado del disco, mientras que `uname -r` muestra el kernel que se está ejecutando en la memoria. El kernel se carga en la memoria durante el arranque, así que esperar no lo cambia. También es normal que los archivos del kernel antiguo sigan ahí. Son la forma de volver atrás si el nuevo kernel no arranca.

</details>

2. Una comprobación de seguridad informó que el kernel de tus nodos es antiguo. El equipo cambió la imagen base de todas las aplicaciones de Alpine a Debian y las volvió a implementar. ¿Cómo interpretas el resultado?

   | | Antes del despliegue | Después del despliegue |
   |---|---|---|
   | `/etc/os-release` en el Pod | Alpine | Debian |
   | `uname -r` en el Pod | `A` | `A` |
   | `bootID` del nodo | `3f0c…` | `3f0c…` |

   - A) La imagen no tiene un paquete del kernel. Añádelo y vuelve a implementar; el kernel cambiará.
   - B) El despliegue aún no ha terminado y estás viendo un Pod antiguo.
   - C) El valor de `uname -r` está almacenado en caché en la imagen. Reinicia el Pod una vez más.
   - D) Es lo esperado. Un Pod usa el kernel del nodo, así que hay que reiniciar o reemplazar el nodo.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Es lo esperado. Un Pod usa el kernel del nodo, así que hay que reiniciar o reemplazar el nodo.**

**Explicación:**
`/etc/os-release` cambió, así que este es un Pod de la imagen nueva. Una imagen aporta bibliotecas y programas; al iniciar un contenedor, se inicia un proceso, no se arranca el sistema. Un archivo del kernel dentro de la imagen no se arrancaría, así que no se usaría. El `bootID` es el mismo, por lo que el nodo no se ha reiniciado.

</details>

3. Aplicaste un parche en vivo para corregir un defecto. Un colega dice: «`uname -r` no cambió, así que falló». ¿Cuál es la mejor respuesta?

   ```text
   $ uname -r
   A
   $ sudo kpatch list
   Loaded patch modules:
   livepatch_example [enabled]
   ```

   - A) `uname -r` no permite saberlo. Hay un parche cargado, así que comprueba si ese parche cubre el defecto en cuestión.
   - B) Correcto. Cuando se aplica correctamente un parche en vivo, `uname -r` cambia a la nueva versión.
   - C) `[enabled]` significa que se aplicará en el próximo reinicio, así que reinicia ahora.
   - D) Si hay algún parche en vivo cargado, se corrigen todos los defectos conocidos.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) `uname -r` no permite saberlo. Hay un parche cargado, así que comprueba si ese parche cubre el defecto en cuestión.**

**Explicación:**
Un parche en vivo solo redirige las llamadas a funciones nuevas dentro del kernel en ejecución. El kernel en sí es el mismo, por lo que su versión también lo es. `kpatch list` muestra si hay un parche cargado. Sin embargo, cada parche corrige defectos distintos, así que saber que «hay algo cargado» no basta.

</details>

4. Instalaste el nuevo kernel `B` y reiniciaste el servidor. ¿Cuál es la causa más probable de este resultado?

   | | Antes del reinicio | Después del reinicio |
   |---|---|---|
   | `boot_id` | `ad1c…` | `72e9…` |
   | `uname -r` | `A` | `A` |
   | Kernels instalados | `A`, `B` | `A`, `B` |
   | `grubby --default-kernel` | `vmlinuz-A` | `vmlinuz-A` |

   - A) Se ignoró el comando de reinicio y el servidor nunca se apagó.
   - B) Los archivos de `B` no están en el disco.
   - C) El valor predeterminado para el próximo arranque es `A`, así que el cargador de arranque volvió a elegir `A`.
   - D) El kernel solo cambia después de dos reinicios.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) El valor predeterminado para el próximo arranque es `A`, así que el cargador de arranque volvió a elegir `A`.**

**Explicación:**
`boot_id` cambió, así que el reinicio se produjo. El cargador de arranque lee el kernel marcado como predeterminado, no el más reciente. Averigua por qué el valor predeterminado es `A` (alguien podría haberlo cambiado después de la instalación, o en AL2023 podría haberse instalado un kernel de otra serie, como 6.18 en lugar de 6.1), cámbialo a `B` y vuelve a reiniciar. Por eso debes volver a comprobar `uname -r` en vez de dar por sentado que un reinicio significa que se está usando el kernel nuevo.

</details>

5. Actualizaste el paquete de un servidor web y luego comprobaste su proceso. ¿Cuál es la interpretación correcta?

   ```text
   $ readlink /proc/812/exe
   /usr/sbin/webd (deleted)
   $ ls /usr/sbin/webd
   /usr/sbin/webd
   ```

   - A) El ejecutable del servidor web ya no está, así que pronto se detendrá.
   - B) El archivo nuevo está en el disco y el proceso 812 se está ejecutando desde el archivo antiguo, cuyo nombre se eliminó. Basta con reiniciar el servidor web.
   - C) Al igual que con el kernel, solo un reinicio permite usar el servidor web nuevo.
   - D) El proceso 812 ya se está ejecutando desde el archivo nuevo, y `(deleted)` significa que se limpió el archivo antiguo.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) El archivo nuevo está en el disco y el proceso 812 se está ejecutando desde el archivo antiguo, cuyo nombre se eliminó. Basta con reiniciar el servidor web.**

**Explicación:**
Hay un archivo en la misma ruta y sigue apareciendo `(deleted)`, así que el inodo que conserva el proceso no es el inodo que está ahora en esa ruta. El proceso conserva el contenido antiguo, por lo que no se detiene. Se puede reiniciar un programa normal por separado. El kernel es la base de todos los programas, así que para actualizarlo hace falta reiniciar.

</details>

6. Estás reemplazando nodos por nodos que ejecutan un kernel nuevo. `uname -r` en uno de los Pods de la aplicación muestra `B`. La lista de nodos en ese mismo momento es la siguiente. ¿Cuál es el juicio correcto?

   ```text
   NAME     KERNEL   BOOT_ID
   node-1   A        3f0c…
   node-3   B        c81d…
   node-4   B        09be…
   ```

   - A) El proceso no ha terminado. `node-1` y los Pods que se ejecutan en él usan el kernel antiguo.
   - B) El Pod mostró `B`, así que todo el clúster ejecuta el kernel nuevo.
   - C) `node-1` también debe tener instalado el kernel nuevo; espera a que se actualice la lista.
   - D) Un clúster no puede funcionar con distintos kernels en cada nodo, así que la salida es incorrecta.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) El proceso no ha terminado. `node-1` y los Pods que se ejecutan en él usan el kernel antiguo.**

**Explicación:**
`uname -r` en un Pod solo te indica el kernel del nodo en el que se ejecuta ese Pod. `kernelVersion` es el kernel en ejecución de cada nodo, así que comprueba todas las líneas. Es normal ver dos kernels durante un reemplazo. Esta lista no permite saber si `node-1` tiene un kernel nuevo en el disco y, aunque lo tenga, `A` seguirá ejecutándose hasta que se reinicie.

</details>

7. Ejecutaste un script de comprobación como Pod y obtuviste esta salida. ¿Cuál es la conclusión correcta?

   ```text
   $ rpm -q kernel
   package kernel is not installed
   $ uname -r
   A
   ```

   - A) El nodo no tiene kernel. Crea un nodo nuevo.
   - B) `uname -r` está equivocado. Un kernel que no está instalado no puede estar en ejecución.
   - C) El contenedor es una VM y arrancó su propio kernel `A`.
   - D) `rpm` respondió con los paquetes de la imagen y `uname -r`, con el kernel del nodo. Comprueba en el propio nodo qué kernels tiene instalados.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) `rpm` respondió con los paquetes de la imagen y `uname -r`, con el kernel del nodo. Comprueba en el propio nodo qué kernels tiene instalados.**

**Explicación:**
Un contenedor tiene su propio sistema de archivos y comparte el kernel. Los comandos que leen archivos muestran la imagen, y los comandos que consultan el kernel muestran el nodo. Por tanto, desde dentro de un Pod solo puedes averiguar qué kernel está **en ejecución**. Además, en el nodo el paquete quizá tampoco se llame `kernel`, así que primero comprueba su nombre.

</details>

8. En un servidor que ejecuta el kernel `A`, alguien eliminó `/boot/vmlinuz-A`. El valor predeterminado para el próximo arranque también es `A`. ¿Qué ocurre?
   - A) El kernel conserva el archivo, así que su contenido permanece en el disco y el próximo arranque no tendrá problemas.
   - B) El kernel pierde su ejecutable y el servidor se detiene de inmediato.
   - C) Por ahora, el servidor sigue en ejecución, pero habrá un problema en el próximo arranque porque el cargador de arranque no tendrá ningún archivo que leer.
   - D) `uname -r` empieza a devolver un valor vacío inmediatamente.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Por ahora, el servidor sigue en ejecución, pero habrá un problema en el próximo arranque porque el cargador de arranque no tendrá ningún archivo que leer.**

**Explicación:**
El cargador de arranque leyó el kernel en la memoria durante el arranque, y el kernel no vuelve a consultar `vmlinuz`. En esto se diferencia de un programa normal. Un proceso conserva el inodo de su ejecutable, pero el kernel no conserva `vmlinuz`, así que al eliminar el nombre se elimina el archivo. En este sentido, estar instalado y estar en ejecución también son cosas distintas.

</details>

## Documentos relacionados

- [Principios de los kernels instalados y en ejecución](../../kernel/06-installed-vs-running-kernel.md)
- [Laboratorio sobre kernels instalados y en ejecución](../../labs/kernel/06-installed-vs-running-kernel-lab.md)
