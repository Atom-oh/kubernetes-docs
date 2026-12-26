# Cuestionario sobre los principios de las listas de paquetes en imágenes de contenedor

Este cuestionario sirve para practicar qué conclusiones puedes extraer de un resultado o un estado, y cuáles no. Los resúmenes criptográficos están abreviados, como en `sha256:A…`. La misma letra representa el mismo valor.

1. Buscas un paquete con un problema: `libdemo`. Estos son los resultados. ¿Qué conclusión es correcta?

   ```text
   $ syft registry:registry.example.com/shop/api:2.4 | grep libdemo
   (no output)

   $ kubectl get pods -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
   POD     IMAGE                              IMAGE_ID
   api-1   registry.example.com/shop/api:2.4  registry.example.com/shop/api@sha256:A…
   api-2   registry.example.com/shop/api:2.4  registry.example.com/shop/api@sha256:B…
   ```

   - A) Ambos Pods usan `2.4`, y `2.4` no tiene `libdemo`, así que ninguno está afectado.
   - B) Los imageID son distintos, así que el registro está dañado.
   - C) Solo se comprobó la imagen a la que apunta la etiqueta ahora. Hay que analizar tanto `sha256:A…` como `sha256:B…`.
   - D) Probablemente `api-2` se inició más tarde, así que basta con volver a analizar `api-2`.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Solo se comprobó la imagen a la que apunta la etiqueta ahora. Hay que analizar tanto `sha256:A…` como `sha256:B…`.**

**Explicación:**
Dos Pods con la misma etiqueta están ejecutando imágenes distintas. Esto sucede normalmente cuando una imagen se descargó antes de que cambiara la etiqueta y la otra, después. El análisis por etiqueta cubrió como máximo una de las dos, y este resultado ni siquiera indica cuál. No hagas suposiciones basándote en los nombres o el orden; analiza ambos resúmenes criptográficos.

</details>

2. Analizaste la misma imagen con dos alcances. ¿Qué puedes concluir a partir de esta tabla?

   | Alcance | Paquetes | Encontrados por `dpkg-db-cataloger` |
   |---|---|---|
   | `squashed` (predeterminado) | 7 | 0 |
   | `all-layers` | 79 | 79 |

   - A) El registro del paquete se eliminó en una capa superior, pero sigue en una capa inferior.
   - B) Solo hay 7 paquetes instalados en la imagen; los otros 72 son un error del analizador.
   - C) Se eliminaron todos los archivos de programa de 72 paquetes.
   - D) El resumen criptográfico de la imagen cambió entre los análisis.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) El registro del paquete se eliminó en una capa superior, pero sigue en una capa inferior.**

**Explicación:**
Las capas se apilan. Al eliminar un archivo de una capa superior se crea un marcador de eliminación, y el archivo desaparece solo de la vista final. `squashed` examina la vista final, mientras que `all-layers` examina todas las capas. Otros catalogadores reconocieron los 7 paquetes de `squashed` a partir del contenido de los ejecutables. Que falte un registro no significa que se hayan eliminado los programas. Esta tabla por sí sola no muestra si siguen ahí, así que comprueba los archivos directamente.

</details>

3. Un Dockerfile contiene las líneas siguientes. `mytool` es un script de shell escrito internamente. La lista de Syft muestra los otros 78 paquetes Debian, pero no `mytool`. ¿Cuál es la mejor explicación?

   ```dockerfile
   FROM debian:trixie-slim
   COPY mytool /usr/local/bin/mytool
   ```

   - A) Los archivos agregados con `COPY` no se incluyen en una capa.
   - B) La imagen debe ejecutarse una vez antes de que se actualice la lista.
   - C) Syft no puede ver nada en `/usr/local`.
   - D) El archivo está en una capa, pero no figura en el registro de dpkg ni contiene ninguna otra pista que la herramienta pueda reconocer.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) El archivo está en una capa, pero no figura en el registro de dpkg ni contiene ninguna otra pista que la herramienta pueda reconocer.**

**Explicación:**
`COPY` solo coloca el archivo en su sitio; no informa a dpkg. Syft también reconoce binarios conocidos, ejecutables con anotaciones de paquetes y registros de paquetes de lenguajes, pero un script que escribiste tú no tiene ninguna de esas pistas. Como los otros 78 paquetes aparecen como de costumbre, es fácil pasar por alto que falta algo.

</details>

4. Estás relacionando SBOM guardados con Pods en ejecución. Para un Pod en un nodo arm64, el resultado indica que no hay ningún SBOM coincidente. ¿Qué deberías sospechar primero?

   ```text
   Pod imageID:              registry.example.com/web@sha256:I…
   Digest in the SBOM:       sha256:M…  (arm64)

   Content of sha256:I… :
     amd64 → sha256:K…
     arm64 → sha256:M…
   ```

   - A) El Pod está ejecutando una imagen manipulada.
   - B) `I` es el índice y `M` es el manifiesto arm64 que contiene. Se compararon dos niveles de la misma imagen.
   - C) El SBOM se generó a partir de la imagen amd64.
   - D) La etiqueta cambió, así que el SBOM no sirve.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) `I` es el índice y `M` es el manifiesto arm64 que contiene. Se compararon dos niveles de la misma imagen.**

**Explicación:**
Cuando se descarga una imagen multiarquitectura mediante una etiqueta, imageID puede mostrar el resumen criptográfico del índice. Al abrir el índice se ve que su entrada arm64 es `M`, así que este SBOM es el correcto. Para evitarlo, al guardar un SBOM registra conjuntamente el resumen criptográfico que solicitaste (`I`), el que realmente se leyó (`M`) y la arquitectura.

</details>

5. Un script de investigación dio las respuestas siguientes. Tu gerente pregunta: «Entonces, ¿cuántas son seguras?». ¿Cuál es el informe más preciso?

   ```text
   web      sha256:A…  not listed
   batch    sha256:B…  found
   legacy   sha256:C…  unknown: no package record
   vendor   sha256:D…  unknown: cannot read the image
   ```

   - A) Se encontró una, una no aparece en la lista y dos son desconocidas. Hay que comprobar `legacy` y `vendor` de otra manera.
   - B) Corrige `batch` y las otras tres son seguras.
   - C) `unknown` es un error del script, así que descarta todos los resultados.
   - D) `legacy` no tiene registro de paquetes, así que no tiene paquetes. Solo hay que comprobar `vendor`.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Se encontró una, una no aparece en la lista y dos son desconocidas. Hay que comprobar `legacy` y `vendor` de otra manera.**

**Explicación:**
`unknown` significa que no se obtuvo una respuesta, no que el elemento esté ausente. Puede que `legacy` sea una imagen cuyo registro se eliminó o nunca existió; por eso, comprueba su proceso de compilación o sus archivos directamente. Para `vendor`, consigue permiso para leer la imagen o busca un SBOM guardado. Incluso de `web` solo puedes decir «no aparece en la lista», no que sea «segura». Alguien podría haber copiado únicamente el archivo.

</details>

6. Esto es lo que ocurrió en un nodo. Después del evento 5, ¿qué imagen está ejecutando `job-2`?

   ```text
   1. In the registry, tool:1.0 → sha256:A…
   2. job-1 starts (image: tool:1.0)          the node pulls sha256:A…
   3. A new image is pushed under the same tag. tool:1.0 → sha256:B…
   4. The images on the node are not deleted
   5. job-2 starts (image: tool:1.0, imagePullPolicy: IfNotPresent)
   ```

   - A) `sha256:B…`. Un Pod recién iniciado siempre usa la imagen más reciente del registro.
   - B) Una imagen nueva que combina las dos
   - C) `sha256:A…`. El nodo ya tiene `tool:1.0`, así que no vuelve a descargarla.
   - D) La etiqueta cambió, así que `job-2` no puede iniciarse.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) `sha256:A…`. El nodo ya tiene `tool:1.0`, así que no vuelve a descargarla.**

**Explicación:**
Con `IfNotPresent`, el nodo usa la imagen que ya tiene con ese nombre. Por lo tanto, no puedes dar por sentado que «se inició después de que cambiara la etiqueta, así que ejecuta la imagen nueva». En otro nodo que nunca hubiera descargado la imagen, sería `sha256:B…`. Para asegurarte, comprueba imageID. Para evitar desde el principio que se mezclen, implementa mediante el resumen criptográfico, como en `tool@sha256:…`.

</details>

7. Un Pod en ejecución dio estos resultados. ¿Qué motivo explica la diferencia?

   ```text
   $ kubectl exec web -- dpkg-query -W -f '${db:Status-Status} ${Version}' nettool
   installed 1.2-1

   $ syft registry:registry.example.com/web@sha256:A… | grep nettool     # imageID of web
   (no output)
   ```

   - A) El imageID es incorrecto. Instalar un paquete debería haberlo cambiado por un valor nuevo.
   - B) Es posible que se haya instalado después de iniciarse el contenedor. Ese cambio permanece en la capa escribible del contenedor, no en la imagen.
   - C) `dpkg-query` muestra los paquetes instalados en el nodo.
   - D) Syft no puede leer una imagen que está en ejecución.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Es posible que se haya instalado después de iniciarse el contenedor. Ese cambio permanece en la capa escribible del contenedor, no en la imagen.**

**Explicación:**
La imagen no cambia, así que imageID permanece igual, y una lista generada a partir de la imagen no sabe nada de lo que ocurrió después del inicio. `dpkg-query` dentro del contenedor examina el sistema de archivos del contenedor, no el del nodo. Quién lo instaló en un contenedor de producción y por qué requiere una investigación aparte. Al recrear el Pod se elimina la capa escribible y también sus rastros; por tanto, si necesitas pruebas, consérvala primero.

</details>

8. Un proyecto upstream anunció que corrigió un defecto en la versión `4.0`. Encuentras la entrada siguiente en un SBOM. ¿Cuál es el mejor paso siguiente?

   ```text
   pkg:deb/debian/demo@3.8-2+deb13u4?arch=arm64&distro=debian-13.8
   ```

   - A) `3.8` es inferior a `4.0`, así que concluye que es vulnerable.
   - B) Tiene `+deb13u4`, así que concluye que este defecto está corregido.
   - C) Compara `3.8-2+deb13u4` y `4.0` alfabéticamente.
   - D) Busca la versión que corrige este defecto en los avisos de seguridad de Debian 13 y compárala según las reglas de dpkg.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Busca la versión que corrige este defecto en los avisos de seguridad de Debian 13 y compárala según las reglas de dpkg.**

**Explicación:**
En una versión estable, Debian suele incorporar solo la corrección a la versión que ya distribuye, en lugar de pasar a una nueva. Por lo tanto, es posible que el paquete ya esté corregido aunque su versión sea inferior a `4.0`. `+deb13u4` solo indica que el paquete se actualizó dentro de Debian 13; no demuestra que se haya corregido **este defecto**. Usa `distro=debian-13.8` para encontrar el aviso de esa distribución.

</details>

## Documentos relacionados

- [Principios de las listas de paquetes en imágenes de contenedor](../../security/19-image-package-records.md)
- [Laboratorio sobre listas de paquetes de imágenes y Pods](../../labs/security/19-image-package-records-lab.md)
