# Cuestionario sobre los principios de las actualizaciones de volúmenes ConfigMap y las referencias a archivos

Este cuestionario sirve para practicar la interpretación de observaciones y determinar qué archivo está usando un proceso. Salvo que se indique lo contrario, el volumen ConfigMap está montado como directorio en `/config` y ha transcurrido suficiente tiempo después de cada cambio.

1. Después de cambiar `log_level` de `INFO` a `DEBUG`, compruebas lo siguiente en el contenedor. ¿Qué valor está leyendo PID 1 y por qué?

   ```text
   $ cat /config/log_level
   DEBUG
   $ readlink /proc/1/fd/3
   /config/..2026_12_22_13_33_46.3752568784/log_level (deleted)
   ```

   PID 1 abrió este archivo al iniciarse y sigue leyéndolo a través de fd 3.
   - A) `DEBUG`. fd 3 también se obtuvo al abrir `/config/log_level`, así que lee el mismo archivo que `cat`.
   - B) `INFO`. fd 3 sigue apuntando al archivo antiguo, cuyo nombre se ha eliminado.
   - C) Un error de lectura. El archivo se eliminó, así que fd 3 ya no se puede usar.
   - D) Un valor vacío. Al eliminar el archivo también se vació su contenido.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) `INFO`. fd 3 sigue apuntando al archivo antiguo, cuyo nombre se ha eliminado.**

**Explicación:**
`cat` volvió a resolver la ruta y abrió el archivo del directorio nuevo al que apunta `..data`. El fd de PID 1 conserva el inodo que encontró al abrirse por primera vez. `(deleted)` solo indica que el nombre del archivo ya no existe. El archivo permanece mientras haya un fd abierto, por lo que las lecturas devuelven el contenido antiguo sin generar un error.

</details>

2. Compruebas `/config/log_level` con dos comandos antes y después de un cambio. Un colega mira solo la primera fila y dice: «El inodo es el mismo, así que el volumen no se actualizó». ¿Cuál es la respuesta correcta?

   | Comando | Antes | Después |
   |---|---|---|
   | `stat -c %i /config/log_level` | 104664341 | 104664341 |
   | `stat -L -c %i /config/log_level` | 127562822 | 631049549 |

   - A) Correcto. El mismo inodo significa que es el mismo archivo, así que no se actualizó nada.
   - B) Los dos comandos no coinciden, así que el volumen está dañado.
   - C) El primer inodo no cambió porque kubelet sobrescribió el contenido del archivo antiguo.
   - D) La primera fila muestra el inodo del enlace en sí. El inodo del archivo al que apunta el enlace cambió, así que el volumen se actualizó.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) La primera fila muestra el inodo del enlace en sí. El inodo del archivo al que apunta el enlace cambió, así que el volumen se actualizó.**

**Explicación:**
`log_level` es un enlace simbólico que contiene el texto `..data/log_level`. Lo que se intercambia es `..data`, así que el enlace `log_level` puede permanecer tal cual. Con `-L`, `stat` sigue los enlaces hasta llegar al archivo real. Si el archivo se hubiera sobrescrito en el sitio, el inodo de la segunda fila tampoco habría cambiado.

</details>

3. Dos contenedores ejecutan el mismo código, que abre `/config/log_level` cada vez que lo necesita. Uno lee `DEBUG` y el otro, `INFO`. Si tomas el origen y el punto de montaje de `mountinfo` en el contenedor que lee `INFO`, obtienes lo siguiente. ¿Cuál es la interpretación correcta?

   ```text
   config/..2026_12_22_13_33_46.3752568784/log_level//deleted  ->  /config/log_level
   ```

   - A) Se montó un único archivo con `subPath`, y ese montaje está fijado al archivo antiguo, cuyo nombre se ha eliminado.
   - B) kubelet todavía no ha sincronizado este Pod. Espera más y pasará a ser `DEBUG`.
   - C) Esto ocurrió porque el proceso del contenedor no cerró su fd.
   - D) Se eliminó el montaje y quedó expuesto un archivo de la imagen del contenedor.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Se montó un único archivo con `subPath`, y ese montaje está fijado al archivo antiguo, cuyo nombre se ha eliminado.**

**Explicación:**
El origen del montaje es un archivo dentro del directorio antiguo, no el directorio del volumen. Al iniciar el contenedor, se resolvieron los enlaces hasta el final y se montó el archivo resultante mediante bind mount. `//deleted` significa que kubelet ya eliminó el archivo antiguo, así que la actualización del volumen ha terminado y esperar más no cambiará nada. El código abre la ruta cada vez, por lo que tampoco se debe a que haya un fd abierto.

</details>

4. Cuando una aplicación recibe `SIGHUP`, vuelve a abrir la ruta y guarda en memoria el valor que lee. Envías `SIGHUP` justo después de `kubectl patch configmap`. Un minuto después, `cat /config/log_level` en el contenedor de la aplicación muestra `WARN`, pero la aplicación sigue usando el valor anterior, `DEBUG`. La señal se procesó con normalidad. ¿Cuál es la explicación más probable?
   - A) `SIGHUP` no puede cambiar un valor en memoria.
   - B) La aplicación leyó un archivo montado con `subPath`.
   - C) Cuando llegó la señal, la ruta todavía apuntaba al archivo antiguo, así que la aplicación volvió a leer el valor anterior.
   - D) El servidor de API tardó un minuto en guardar `WARN`.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Cuando llegó la señal, la ruta todavía apuntaba al archivo antiguo, así que la aplicación volvió a leer el valor anterior.**

**Explicación:**
El valor de la API y el `..data` del volumen cambian en momentos distintos. El intercambio se produce cuando kubelet sincroniza ese Pod. Si se abre la ruta antes de eso, se abre el archivo antiguo. `cat` en el mismo contenedor muestra `WARN`, así que no se trata de un problema con `subPath`. Confirma que el archivo haya cambiado, vuelve a enviar la señal y la aplicación leerá el valor nuevo.

</details>

5. Observas tanto el archivo `/config/log_level` como el directorio `/config` con BusyBox `inotifyd` y cambias el ConfigMap dos veces. Solo el observador usa este volumen. ¿Cuál es la interpretación correcta de la salida?

   ```text
   y	/config	..data
   e	/config/log_level
   D	/config/log_level
   x	/config/log_level
   y	/config	..data
   ```

   `y` significa que se movió un nombre al directorio, `e` indica un cambio de metadatos, `D` indica que se eliminó un archivo y `x` indica que ya no se puede observar el archivo.
   - A) El segundo cambio tenía el mismo contenido de archivo, así que no hubo ningún evento de archivo.
   - B) La observación del archivo terminó junto con el inodo antiguo, y solo la observación del directorio detectó el segundo cambio.
   - C) kubelet abrió `/config/log_level` y escribió en él el valor nuevo.
   - D) Apareció `D`, así que ya no se puede abrir la ruta `/config/log_level` después del segundo cambio.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La observación del archivo terminó junto con el inodo antiguo, y solo la observación del directorio detectó el segundo cambio.**

**Explicación:**
La observación de un archivo está vinculada al inodo que se encontró al añadirla. Cuando se eliminó ese archivo, el núcleo eliminó la observación (`x`), y ya no se observa el archivo nuevo. Por eso, probar un solo cambio parece funcionar bien. No hay ningún cambio de contenido (`c`) ni escritura completada (`w`), así que el archivo no se escribió en el sitio. El orden también coincide con AtomicWriter: primero intercambia `..data` (`y`) y después elimina el archivo antiguo.

</details>

6. Corriges un observador de archivos para que vuelva a añadir la observación de `/config/log_level` cuando recibe `IN_IGNORED`. Funciona en un volumen que usa exclusivamente. En un Pod donde otro proceso mantiene abierto el mismo archivo `/config/log_level`, recibe un único `IN_ATTRIB` con el primer cambio y no detecta nada desde el segundo cambio en adelante. ¿Por qué?
   - A) Otro proceso mantiene abierto el archivo antiguo, así que el archivo no desapareció y `IN_IGNORED` aún no ha llegado.
   - B) kubelet no actualiza un volumen mientras un proceso tenga un archivo abierto.
   - C) Con `inotify`, solo un proceso puede observar un archivo determinado.
   - D) `IN_ATTRIB` significa que se creó un archivo nuevo, así que la observación ya se había trasladado al archivo nuevo.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Otro proceso mantiene abierto el archivo antiguo, así que el archivo no desapareció y `IN_IGNORED` aún no ha llegado.**

**Explicación:**
Eliminar el nombre reduce el recuento de enlaces, lo que genera `IN_ATTRIB`. Pero mientras alguien tenga el archivo abierto, el archivo sigue existiendo, así que no llegan `IN_DELETE_SELF` ni `IN_IGNORED`. Solo llegan cuando ese proceso deja de usar el archivo. Hasta entonces, la observación sigue vinculada al inodo antiguo y no detecta los cambios que ocurren mientras tanto. Observar el directorio en busca de `IN_MOVED_TO` en `..data` detecta el intercambio, independientemente de que el archivo antiguo desaparezca o no.

</details>

7. El valor cambia de `INFO` a `DEBUG` y luego a `WARN`, y un proceso registra lo que lee de tres maneras. `SIGHUP` se envió una sola vez y su controlador vuelve a abrir la ruta para actualizar `memory`. ¿Qué indica el registro?

   ```text
   path=INFO fd=INFO memory=INFO
   path=DEBUG fd=INFO memory=INFO
   path=DEBUG fd=INFO memory=DEBUG
   path=WARN fd=INFO memory=DEBUG
   ```

   - A) `fd` es `INFO` porque kubelet falló con el segundo cambio.
   - B) `memory` sigue automáticamente cada cambio del archivo, con un paso de retraso.
   - C) `SIGHUP` se procesó después de que el archivo `DEBUG` estuviera visible, y aun entonces no se volvió a abrir `fd`.
   - D) `memory` y `fd` apuntan al mismo archivo.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) `SIGHUP` se procesó después de que el archivo `DEBUG` estuviera visible, y aun entonces no se volvió a abrir `fd`.**

**Explicación:**
En la tercera línea, `path` ya es `DEBUG` y solo `memory` cambia de `INFO` a `DEBUG`. La recarga se produjo después de que el archivo nuevo estuviera visible. `fd` conserva el inodo que abrió por primera vez, así que seguirá siendo `INFO` por muchos cambios de valor que haya. `memory` no apunta a un archivo. Es una copia del valor leído y permanece en `DEBUG` hasta la siguiente recarga.

</details>

## Documentos relacionados

- [Principios de las actualizaciones de volúmenes ConfigMap y las referencias a archivos](../../kernel/05-configmap-volume-file-reference.md)
- [Laboratorio sobre actualizaciones de volúmenes ConfigMap y referencias a archivos](../../labs/kernel/05-configmap-volume-file-reference-lab.md)
