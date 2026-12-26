# Principios de las actualizaciones de volúmenes ConfigMap y las referencias a archivos

> **Versiones compatibles**: Kubernetes v1.37 (código fuente y versión de referencia del laboratorio), nodos Linux\
> **Última actualización**: 22 de diciembre de 2026

Cambias un ConfigMap, esperas y ejecutas `cat /config/log_level` en el contenedor. Imprime el nuevo valor. Sin embargo, un proceso que se ejecuta en ese mismo contenedor sigue leyendo el valor anterior. **La ruta es la misma, así que ¿por qué los valores son distintos?**

La respuesta breve es que están leyendo **archivos distintos**. `cat` acaba de seguir la ruta y ha abierto el archivo nuevo. El proceso todavía conserva el archivo antiguo que abrió antes. Este documento explica cómo sucede esto desde el punto de vista de las rutas, los inodes y los descriptores de archivo (fd).

## Qué necesitas saber primero

| Concepto | Lo necesario para este documento | Más información |
|---|---|---|
| Descriptor de archivo | Un número que hace referencia a un archivo que abrió el proceso | [Qué hace el kernel cuando cat lee un archivo](./00-cat-system-calls.md) |
| Espacio de nombres de montajes | Cada contenedor puede tener un sistema de archivos distinto en la misma ruta | [Características del kernel detrás de los contenedores](./01-container-primitives.md) |
| Pods y volúmenes | Un volumen se monta en una ruta del contenedor | [Almacenamiento](../core/04-storage.md) |
| Uso de ConfigMaps | Se inyectan como variables de entorno, volúmenes o `subPath` | [Configuración](../core/05-configuration-secrets.md) |

A continuación se explican los inodes y los enlaces simbólicos.

## 1. Una ruta indica cómo llegar; un inode es el archivo

El contenido, los permisos y el tamaño de un archivo pertenecen a su **inode**, al que el sistema de archivos identifica mediante un número. Un directorio es una lista de entradas «nombre → número de inode». Por tanto, los nombres y los archivos son cosas distintas. Eliminar un nombre o asociarlo a otro archivo no modifica el contenido del archivo original.

Un inode mantiene un **recuento de enlaces**, que indica cuántos nombres hacen referencia a él. Al eliminar un nombre, el recuento disminuye en uno.

Un **enlace simbólico** es un archivo especial cuyo contenido es otra ruta. El kernel sigue la ruta componente por componente y, al encontrar un enlace simbólico, continúa por la ruta que allí está escrita ([path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html)). Lo importante es que **esto vuelve a ocurrir cada vez que se utiliza la ruta**. Si cambia un enlace que está en medio, la misma cadena de ruta conduce a otro inode.

Un volumen ConfigMap se construye exactamente de esta manera. Monta en `/config` un volumen con una sola clave, `log_level`, y hay dos enlaces entre la ruta y el archivo real.

```text
/config/log_level  →  ..data/log_level
/config/..data     →  ..2026_12_22_10_38_44.2911705480   (timestamped directory)
```

## 2. `open` convierte una ruta en un inode y lo conserva

`open()` sigue la ruta hasta el final, encuentra un inode y registra el resultado en una **descripción de archivo abierto** dentro del kernel. Esta conserva qué archivo es y hasta dónde se ha leído. El fd que recibe el proceso es un número que hace referencia a ella.

```text
path  ──(resolved once, at open)──▶  inode
fd    ──▶  open file description  ──▶  inode      (the path is no longer involved)
```

[open(2)](https://man7.org/linux/man-pages/man2/open.2.html) indica que esta referencia no se ve afectada si posteriormente se elimina la ruta o se cambia para que haga referencia a otro archivo. Por eso, rebobinar el fd con `lseek()` vuelve **al principio del mismo archivo**. No vuelve a buscar la ruta.

Con eso basta para distinguir estos dos fragmentos de código.

| Lo que hace el código | ¿Resuelve la ruta cada vez? | Archivo que lee después de que cambie el enlace |
|---|---|---|
| `open` → `read` → `close` en cada lectura | Sí | El archivo nuevo |
| `open` una vez y luego repetir `lseek` → `read` | No | El archivo que abrió primero |

## 3. kubelet intercambia un enlace en lugar de editar el archivo

Los archivos de un volumen ConfigMap los escribe kubelet en el nodo mediante un código llamado **AtomicWriter**. Cuando detecta que el contenido ha cambiado, sigue este orden ([atomic_writer.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/atomic_writer.go), condensado para Linux).

1. Crea un **directorio nuevo** con el nombre de la hora actual.
2. Escribe en él cada clave como un **archivo nuevo**. Los archivos nuevos tienen inodes nuevos.
3. Crea un enlace simbólico `..data_tmp` que apunta al directorio nuevo.
4. Cambia el nombre de `..data_tmp` a `..data`.
5. Elimina el directorio antiguo y los archivos que contiene.

El paso 4 es la clave. [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html) reemplaza atómicamente un nombre que ya existe. Si ese nombre es un enlace simbólico, se reemplaza **el enlace en sí**, no aquello a lo que apunta. Quien siga `..data` verá el directorio antiguo o el nuevo, nunca un archivo escrito a medias. Sobrescribir un archivo en el mismo lugar podría exponer al lector a contenido modificado parcialmente.

La atomicidad solo abarca una resolución individual de `..data`. Si un ConfigMap tiene varias claves y el intercambio ocurre entre dos aperturas, el primer archivo puede proceder de la versión antigua y el segundo, de la nueva.

El diagrama muestra a qué archivo llega cada una de tres referencias antes y después del intercambio. Omite el enlace `log_level`, que no cambia, y solo muestra `..data`.

![A qué apuntan tres referencias antes y después del intercambio de un volumen ConfigMap. Antes del intercambio, la ruta /config/log_level, el fd 3 conservado y el montaje subPath apuntan al inode A (INFO, recuento de enlaces 1) en el directorio antiguo. Después del intercambio, el enlace ..data apunta al directorio nuevo, de modo que solo la ruta llega al inode B (DEBUG, recuento de enlaces 1). El fd 3 y el montaje subPath siguen apuntando al inode A (INFO), que ya no tiene ningún nombre y cuyo recuento de enlaces es 0.](../.gitbook/assets/en-kernel-05-configmap-volume-file-reference-0.svg)

### Cuándo ocurre el intercambio

Cambiar un ConfigMap no provoca el intercambio de inmediato. kubelet debe llegar a la siguiente sincronización de ese Pod. El intervalo de sincronización predeterminado es de 60 segundos, y el código fuente de v1.37 añade una demora aleatoria de hasta el 50 % ([pod_workers.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/kubelet/pod_workers.go)). A esto se suma el tiempo que tarda el nuevo valor en llegar a kubelet, que depende de la estrategia de detección de cambios. Las mediciones siguientes usan el valor predeterminado, `Watch`.

Una [publicación de blog que midió este fenómeno](https://blog.atomai.click/configmap-stale-value/#sync) (en coreano) registró el tiempo transcurrido desde que se completó el cambio en la API hasta que el nuevo archivo estuvo visible. Cada vez que aparecía un archivo nuevo, la prueba esperaba entre 5 y 95 segundos, elegidos al azar, antes del siguiente cambio. En cada entorno se utilizó un Pod en un solo nodo.

| Entorno | Muestras | Mediana | Máximo |
|---|---|---|---|
| kind (Kubernetes v1.37.0) | 30 | 43.9 s | 83.3 s |
| EKS (nodo v1.37.4, región de Seúl) | 30 | 41.7 s | 82.2 s |

La misma publicación incluye una ejecución con un intervalo de sincronización más corto y una forma de activar antes la actualización.

## 4. Un archivo abierto sobrevive a su nombre

El último paso de AtomicWriter elimina el archivo antiguo. Podrías esperar que un proceso que lo tiene abierto provoque un error, pero no es así. Según [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html), si un proceso todavía tiene abierto el archivo cuando se elimina su último nombre, el archivo permanece hasta que se cierre el último fd. Lo que se elimina es el **nombre**. El archivo desaparece solo cuando ya no hay nada que haga referencia a él.

La publicación registró estos valores en torno a un cambio, en un Pod de EKS (nodo v1.37.4).

| | Antes del cambio | Después del cambio |
|---|---|---|
| Inode al que se llega mediante la ruta | 35718116 (`INFO`) | 18943584 (`DEBUG`) |
| Inode al que apunta el fd 3 del proceso | 35718116 | 35718116 |
| Recuento de enlaces de ese inode | 1 | 0 |
| Lo que muestra `/proc/<PID>/fd/3` | `…/log_level` | `…/log_level (deleted)` |

Fuente: [snapshot.jsonl en los datos de medición](https://github.com/Atom-oh/tech-blog/blob/d3fdea1/assets/data/configmap-stale-value/eks/snapshot.jsonl). La ejecución en kind mostró números distintos, pero el mismo patrón.

El proceso lee `INFO` sin que se produzca ningún error. **Eso es lo que hace que el problema sea difícil de detectar.** La lectura se realizó correctamente; simplemente leyó el archivo antiguo.

### La misma situación sin Kubernetes

Nada de lo explicado hasta ahora es exclusivo de Kubernetes. Basta con usar directorios, enlaces simbólicos y `rename` en una terminal Linux para reproducirlo. GNU `mv -T` reemplaza el enlace en sí en lugar de moverlo dentro del directorio al que apunta.

```bash
(
  cd "$(mktemp -d)" || exit 1
  mkdir v1 && echo INFO > v1/log_level
  ln -s v1 ..data && ln -s ..data/log_level log_level
  exec 3< log_level                               # open it and never close it

  mkdir v2 && echo DEBUG > v2/log_level           # new directory, new file
  ln -s v2 ..data_tmp && mv -T ..data_tmp ..data  # swap the link with rename
  rm -r v1                                        # delete the old file's name

  echo "path: $(cat log_level)"
  echo "fd 3: $(cat <&3)"
  readlink /proc/self/fd/3
  rm -r v2 ..data log_level && rmdir "$PWD"
)
```

Este es el resultado en una máquina Linux local. El nombre del directorio temporal varía en cada ejecución.

```text
path: DEBUG
fd 3: INFO
/tmp/tmp.3zsDpelCal/v1/log_level (deleted)
```

`cat log_level` volvió a resolver la ruta. `cat <&3` heredó el fd que mantenía abierto el shell. Esa es la pregunta de la introducción, reproducida en unas pocas líneas.

## 5. `subPath` monta un solo archivo mediante un montaje de enlace

Un contenedor que monta mediante `subPath` lee el valor antiguo aunque abra la ruta de nuevo cada vez. Según la tabla de la sección 2, debería ver el valor nuevo. En este caso, lo que conserva el archivo antiguo es el **montaje**, no un fd.

Un montaje de enlace hace que un directorio o archivo existente sea visible en otra ruta. La diferencia está en lo que se monta.

| | Montaje de directorio | Montaje `subPath` |
|---|---|---|
| Qué se monta | El directorio completo del volumen | Un archivo, localizado al iniciar el contenedor |
| Qué ve el contenedor | Los enlaces `..data` y `log_level` | Un archivo normal, `log_level` |
| Qué ocurre al volver a abrir la ruta | Sigue el `..data` actual | No hay ningún enlace que seguir |

Al iniciar un contenedor, kubelet **resuelve de antemano y hasta el final los enlaces simbólicos de `subPath`**. Abre el archivo real que encontró y lo monta mediante un montaje de enlace usando ese fd (`/proc/<kubelet PID>/fd/<number>`) como origen ([subpath_linux.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/subpath/subpath_linux.go)). Este diseño evita que los enlaces salgan del volumen, pero también fija `/config/log_level` del contenedor a un solo inode.

Cuando `..data` cambia más adelante y el archivo antiguo pierde su nombre, el montaje sigue conservando el archivo, por lo que este permanece. En `/proc/<PID>/mountinfo`, la ruta de origen recibe el sufijo `//deleted`. El principio es el mismo que con un fd; lo único que cambia es qué lo mantiene.

Cuando el contenedor vuelve a iniciarse, kubelet compara el archivo montado con el archivo al que conduce ahora la ruta. Si son distintos, desmonta y vuelve a montar. Por eso basta con reiniciar solo el contenedor, sin volver a crear el Pod, para que `subPath` apunte al archivo nuevo.

## 6. Qué se les escapa a los sistemas de vigilancia de archivos

Muchos programas usan `inotify` para volver a leer un archivo solo cuando cambia, en lugar de abrir la ruta cada vez. Pero, al vigilar un archivo con `inotify`, el kernel vigila **el inode que encontró en ese momento**, no la ruta. Además, sigue los enlaces simbólicos de forma predeterminada ([inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)). Después de los fd y de `subPath`, esta es la tercera forma de quedar vinculado al archivo antiguo.

Esta es la secuencia de AtomicWriter desde el punto de vista del sistema de vigilancia.

| Acción de AtomicWriter | Vigilar el archivo `/config/log_level` | Vigilar el directorio `/config` |
|---|---|---|
| Escribe archivos nuevos en un directorio nuevo | Nada (es un inode distinto) | `IN_CREATE` para el directorio nuevo |
| Crea `..data_tmp` | Nada | `IN_CREATE`, nombre `..data_tmp` |
| Cambia el nombre de `..data_tmp` a `..data` | Nada | `IN_MOVED_FROM` `..data_tmp`, `IN_MOVED_TO` `..data` |
| Elimina el nombre del archivo antiguo | `IN_ATTRIB` → `IN_DELETE_SELF` → `IN_IGNORED` | `IN_DELETE` para el directorio antiguo |

De aquí se desprenden tres formas de no detectar una actualización.

- **Esperar eventos de cambio de contenido.** No se escribe nada en el archivo antiguo, así que nunca llegan `IN_MODIFY` ni `IN_CLOSE_WRITE`.
- **Vigilar el directorio, pero filtrar por el nombre `log_level`.** El nombre que cambia es `..data`. El propio enlace `log_level` no cambia.
- **No volver a añadir la vigilancia del archivo.** `IN_IGNORED` significa que el kernel eliminó la vigilancia. El programa detecta el primer cambio y, sin avisar, se pierde todos los posteriores.

La publicación comparó cinco métodos de vigilancia a lo largo de los 30 cambios posteriores al primero. Los tres métodos anteriores detectaron 0 de 30 tanto en kind (v1.37.0) como en EKS (v1.37.4). Vigilar `IN_MOVED_TO` para `..data` detectó 30 de 30 en ambos entornos ([resultados de vigilancia de archivos](https://blog.atomai.click/configmap-stale-value/#watch), en coreano). Los propios comentarios de AtomicWriter también indican a los consumidores que vigilen el enlace `..data`.

### Si alguien conserva abierto el archivo antiguo, la señal de eliminación se retrasa

Entonces, ¿basta con volver a añadir la vigilancia cada vez que llega un `IN_IGNORED`? En un volumen que solo usa el sistema de vigilancia, funciona. En la misma medición del blog, detectó 30 de 30 cambios en ambos entornos. La situación cambia cuando otro proceso tiene abierto el archivo antiguo. El inode permanece después de que se elimine su nombre, y `IN_DELETE_SELF` e `IN_IGNORED` no llegan hasta que el inode desaparece de verdad. Se pierde cualquier cambio que ocurra mientras tanto.

Lo comprobamos tres veces en kind (v1.37.0), con un Pod nuevo cada vez. Un volumen solo lo usó el sistema de vigilancia. En el otro, un proceso aparte mantuvo abierto `/config/log_level`. Cambiamos el ConfigMap dos veces y luego detuvimos ese proceso. La tabla enumera los eventos que recibió la **vigilancia del archivo**. Las tres ejecuciones dieron el mismo resultado.

| Cuándo | Volumen usado solo por el sistema de vigilancia | Volumen donde otro proceso tiene abierto el archivo antiguo |
|---|---|---|
| Primer cambio | `IN_ATTRIB`, `IN_DELETE_SELF`, `IN_IGNORED` | Solo `IN_ATTRIB` |
| Segundo cambio | Nada (la vigilancia ya había terminado) | Nada (la vigilancia sigue asociada al inode antiguo) |
| Después de detener el proceso que lo mantenía abierto | Nada | `IN_DELETE_SELF`, `IN_IGNORED` |

En la misma prueba, vigilar el directorio para detectar `..data` permitió detectar ambos cambios en los dos volúmenes. Observa el nombre en el momento del intercambio, así que no importa cuándo desaparezca el archivo antiguo. Para acortar la espera, la prueba cambió una anotación del Pod después de cada actualización, lo que desencadena una sincronización más temprana. El script y los resultados sin procesar están en el [directorio de ejemplos](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/kernel/configmap-file-reference/README.md).

## Averiguar la causa a partir de lo que observas

Cuando un proceso lee un valor antiguo, `/proc` muestra qué lo mantiene. Espera lo suficiente para que se produzca la actualización y, dentro del contenedor, comprueba tres cosas. Si el proceso no es el PID 1, sustituye el `1`.

```bash
cat /config/log_level                             # the value the path leads to now
ls -l /proc/1/fd | grep '/config/.*(deleted)'     # fds holding a deleted config file
grep ' /config' /proc/1/mountinfo                 # mounts under /config and their sources
```

| Lo que ves | Qué mantiene el valor antiguo |
|---|---|
| La ruta tiene el valor nuevo y la lista de `fd` muestra `/config/..<timestamp>/log_level (deleted)` | Un fd que abrió el proceso |
| La ruta también tiene el valor antiguo y el origen en `mountinfo` muestra `//deleted` | Un montaje `subPath` |
| La ruta también tiene el valor antiguo y no aparece `//deleted` | Nada. El volumen todavía no se ha actualizado. Espera un poco más o comprueba que hayas cambiado el ConfigMap correcto y que los eventos del Pod no indiquen errores |
| La ruta tiene el valor nuevo y no aparece ninguno de esos rastros | Un valor almacenado en la memoria del proceso o una variable de entorno. No es un problema de referencia a un archivo |

`(deleted)` también aparece en archivos temporales y registros eliminados, así que comprueba que la ruta corresponda a tu archivo de configuración. La última fila se refiere a **una copia dentro del proceso**, no a un archivo antiguo. Inspeccionar el archivo no te dará la respuesta.

Decidir si hay que reiniciar, recargar o esperar una vez que se conoce la causa es una decisión operativa. Consulta la [tabla de decisiones sobre reinicios](https://blog.atomai.click/configmap-stale-value/#decision) de la publicación (en coreano).

## Comprueba lo que has aprendido

Un programa abre `/config/log_level` una vez y, después, lo rebobina con `lseek` y lo lee cada segundo. Cambias el ConfigMap dos veces, de `INFO` a `DEBUG` y luego a `WARN`, esperando lo suficiente en cada ocasión. ¿Qué lee ahora el programa?

<details>
<summary>Mostrar respuesta</summary>

`INFO`. El fd conserva el inode que se abrió primero, y `lseek` solo mueve la posición de lectura dentro de ese archivo. Ten en cuenta que el programa se queda con **el primer valor que abrió**, no con el valor anterior, `DEBUG`. El programa nunca abrió el archivo `DEBUG`.

</details>

## Pruébalo tú mismo

- [Laboratorio de actualización de volúmenes ConfigMap y referencias a archivos](../labs/kernel/05-configmap-volume-file-reference-lab.md): observa paso a paso en kind los enlaces, los inodes, los fd, `subPath` y las recargas.
- [Interpretar las observaciones del cuestionario](../quizzes/kernel/05-configmap-volume-file-reference-quiz.md)

## Alcance de este documento

Este documento trata los volúmenes ConfigMap en nodos Linux. En Windows, AtomicWriter elimina y vuelve a crear el enlace en lugar de usar `rename`, por lo que la atomicidad descrita en la sección 3 no se aplica. Aquí no comprobamos las actualizaciones de volúmenes Secret, de la API downward ni de volúmenes proyectados. Las descripciones del código fuente se basan en v1.37.0 y pueden diferir en otras versiones.

## Referencias

- Páginas del manual de Linux: [open(2)](https://man7.org/linux/man-pages/man2/open.2.html) · [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html) · [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html) · [path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html) · [inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)
- Código fuente de Kubernetes v1.37.0: [atomic_writer.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/atomic_writer.go) · [subpath_linux.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/volume/util/subpath/subpath_linux.go) · [pod_workers.go](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/kubelet/pod_workers.go)
- [Documentación de Kubernetes · ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- Mediciones y orientación operativa: [la publicación sobre valores obsoletos de ConfigMap](https://blog.atomai.click/configmap-stale-value/) (en coreano)
