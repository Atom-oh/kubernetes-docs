# Principios de las listas de paquetes en imágenes de contenedor

> **Versiones compatibles**: Kubernetes v1.37; ejemplos de containerd 2.3 y Syft 1.58.0\
> **Última actualización**: 26 de diciembre de 2026

Te enteras de que un paquete tiene un problema. Analizas `app:1.0` en tu registro y el paquete no aparece. **¿Significa eso que los Pods que ejecutan `app:1.0` también están a salvo?**

Aún no lo sabes. Una etiqueta puede moverse a otra imagen, así que la imagen que acabas de analizar y la que ejecuta el Pod podrían ser distintas. Además, la lista de un analizador proviene, en su mayor parte, de leer un **registro** que se dejó dentro de la imagen. Si no existe ese registro, puede que los elementos presentes no aparezcan en la lista. Este documento explica de dónde procede la lista y luego muestra cómo asociarla con precisión a los Pods en ejecución.

## Lo que debes saber primero

| Concepto | Lo necesario para este documento | Más información |
|---|---|---|
| Imagen, registro, etiqueta | Una imagen es un conjunto de archivos y ajustes, un registro almacena imágenes y una etiqueta es un nombre legible para las personas | [Tecnología de contenedores](../basics/03-container-technology.md#container-images) |
| SBOM | Una lista de los componentes de un programa informático | [SBOM y atestaciones en Seguridad de imágenes](./07-image-security.md#sbom-and-attestations) |
| Gestor de paquetes | Herramienta que instala programas y registra lo que instaló, como `dpkg` en Debian y `apk` en Alpine | Sección 2, más abajo |

## Resumen

Este es el estado después de que la etiqueta `app:1.0` pasó de la imagen A a la imagen B. Ambos Pods muestran la misma etiqueta, pero ejecutan imágenes distintas.

![La etiqueta app:1.0 antes apuntaba a la imagen A y ahora apunta a la imagen B. La capa 2 de la imagen A contiene lab-tool y su registro de dpkg; la capa 2 de la imagen B solo contiene un archivo de nota. Una herramienta SBOM lee el registro, así que la lista del digest A incluye lab-tool 1.0-1 y la lista del digest B no. Tanto el Pod antiguo como el nuevo tienen la imagen app:1.0, pero el imageID del antiguo es A y el del nuevo es B. Las listas y los Pods se emparejan cuando sus digests coinciden.](../.gitbook/assets/en-security-19-image-package-records-0.svg)

## 1. Una imagen consta de capas y una configuración

Una imagen no es un único archivo sólido. En la [especificación de imágenes OCI](https://github.com/opencontainers/image-spec/blob/main/manifest.md), una imagen para una plataforma tiene tres partes.

| Parte | Contenido |
|---|---|
| **Capas** | Archivos comprimidos con adiciones, cambios y eliminaciones de archivos. Apiladas de abajo arriba, forman el sistema de archivos que ve el contenedor |
| **Configuración** | JSON con el comando que se debe ejecutar, las variables de entorno, la arquitectura de CPU, etc. |
| **Manifiesto** | JSON con los digests de los dos elementos anteriores: «esta imagen consta de esta configuración y estas capas» |

No hay un campo independiente para una «lista de paquetes». Entonces, ¿de dónde sale la lista que muestran las herramientas?

## 2. El registro de paquetes también es un archivo de una capa

Cuando un gestor de paquetes instala algo, coloca los archivos del programa y **también registra lo que instaló en un archivo**. Necesita esta información más adelante para actualizar o eliminar el paquete.

| Distribución | Archivo de registro |
|---|---|
| Debian, Ubuntu | [`/var/lib/dpkg/status`](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html#FILES) |
| Alpine | [`/lib/apk/db/installed`](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk.8.scd) |
| Amazon Linux, RHEL | Un archivo de base de datos en [`/var/lib/rpm` o una ruta similar](https://github.com/anchore/syft/blob/v1.58.0/syft/pkg/rpm.go). La ubicación y el formato varían según la versión, y no es texto sin formato, así que se lee con `rpm -qa` |

Cuando una compilación de imagen ejecuta `RUN dpkg -i …` o `RUN apt-get install …`, el archivo de registro modificado se incluye en esa capa junto con el programa. Esto es lo que contiene la capa superior de la imagen del [laboratorio](../labs/security/19-image-package-records-lab.md).

```text
usr/bin/lab-tool
var/lib/dpkg/info/lab-tool.list
var/lib/dpkg/info/lab-tool.md5sums
var/lib/dpkg/status
```

El archivo `status` es texto legible.

```text
Package: lab-tool
Status: install ok installed
Maintainer: lab <lab@example.invalid>
Architecture: all
Version: 1.0-1
```

Del hecho de que el registro sea un archivo normal se desprenden dos cosas. La lista se puede leer **sin ejecutar la imagen** y, como cualquier archivo normal, el registro puede **faltar o haberse eliminado**.

## 3. Una herramienta SBOM encuentra el registro y lo lee

Una herramienta como [Syft](https://github.com/anchore/syft) apila las capas para formar el sistema de archivos final y luego busca archivos de registro en las ubicaciones acordadas. Syft llama **catalogador** a la parte responsable de cada tipo de registro. Por ejemplo, `dpkg-db-cataloger` busca [rutas que terminan en `lib/dpkg/status`](https://github.com/anchore/syft/blob/v1.58.0/syft/pkg/cataloger/debian/cataloger.go), y `apk-db-cataloger` busca `lib/apk/db/installed`.

Este es el resultado para la imagen del laboratorio, reducido a los campos que necesitamos. `record` corresponde a `locations[0].path` de Syft. `foundBy` y `record` indican **en qué se basa la afirmación**.

```json
{
  "name": "lab-tool",
  "version": "1.0-1",
  "foundBy": "dpkg-db-cataloger",
  "purl": "pkg:deb/debian/lab-tool@1.0-1?arch=all&distro=debian-13.8",
  "record": "/var/lib/dpkg/status"
}
```

Para entregar el resultado a otra herramienta, se escribe en un formato estándar, como [SPDX](https://spdx.github.io/spdx-spec/v2.3/) o [CycloneDX](https://cyclonedx.org/specification/overview/). Un formato es un acuerdo sobre **cómo escribir la lista**. Escribirla en SPDX no incluye un paquete que faltaba.

## 4. Sin un registro, un paquete puede no aparecer en la lista

Añadimos el mismo programa, `lab-tool`, a imágenes de tres maneras y las analizamos con Syft. `lab-tool` funciona correctamente en los tres contenedores.

| Imagen | Cómo se añadió | Paquetes en la lista | `lab-tool` |
|---|---|---|---|
| `app` | Instalado como paquete | 79 | Incluido |
| `copied` | Solo el archivo, mediante `COPY` | 78 | **No aparece** |
| `erased` | Instalado como paquete y luego se eliminó `/var/lib/dpkg/status` | 7 | **No aparece** |

*Resultados del entorno del laboratorio (basado en Debian 13, Linux arm64 y Syft 1.58.0). Lo ejecutamos dos veces y los recuentos fueron iguales.*

**`copied` es el caso más peligroso.** Los otros 78 paquetes aparecen como de costumbre, así que nada en la lista parece incorrecto. Los casos de imágenes que incluyen un binario descargado o lo instalan con `curl` pertenecen a esta categoría.

`erased` muestra 7 paquetes en lugar de 0 porque Syft también busca otras pistas. [Reconoce algunos programas conocidos mediante patrones en el archivo](https://oss.anchore.com/docs/capabilities/binary/) y lee notas que llevan el nombre del paquete integrado en los ejecutables ([notas de paquetes ELF](https://uapi-group.org/specifications/specs/package_metadata_for_executable_files/)) cuando existen. Los binarios de Go y los paquetes de npm o pip incluyen sus propios registros. Por eso, «si no hay registro, siempre falta» no es del todo cierto. Lo que sí es cierto es que **«falta cuando no hay ninguna pista que la herramienta entienda»**. `lab-tool`, un script de shell que escribimos nosotros, no tiene ninguna pista de ese tipo.

::: tip Un archivo eliminado permanece en la capa inferior
Las capas solo se apilan; no modifican las capas que tienen debajo. Eliminar un archivo en una capa superior crea un [marcador de borrado](https://github.com/opencontainers/image-spec/blob/main/layer.md#whiteouts), como `.wh.status`. De forma predeterminada, Syft solo examina la vista final (`squashed`). Cuando examinamos todas las capas con `--scope all-layers`, los 79 paquetes, incluido `lab-tool`, volvieron a aparecer también para `erased`. A cambio, esta opción también muestra elementos que ya se habían eliminado y que ya no pueden ejecutarse. Si una compilación de varias etapas copia solo el resultado final, las capas anteriores no están en la imagen, así que esto no sirve de ayuda.
:::

### Que no aparezca en la lista ≠ que no esté en la imagen

Por lo tanto, es más seguro dividir la respuesta en tres categorías.

- **Encontrado**: aparece en la lista.
- **No aparece en la lista**: se leyó el registro de paquetes y el paquete no está allí. Se desconoce si hay archivos que no se instalaron como paquetes.
- **Desconocido**: no se pudo leer la imagen o no tiene ningún registro de paquetes. No anotes esto como «ausente».

### La lista solo sabe lo que existía cuando se compiló la imagen

Todo lo que se instala dentro de un contenedor después de su inicio va a [la capa de escritura del contenedor](../basics/03-container-technology.md#layer-management-through-overlayfs). La imagen no cambia, así que tampoco cambian su digest ni la lista creada a partir de ella. En el laboratorio, instalamos un paquete en un Pod en ejecución. `dpkg-query`, dentro del contenedor, respondió `installed`, pero la lista de la misma imageID nunca lo mostró. Los cambios en tiempo de ejecución deben observarse con herramientas de [seguridad en tiempo de ejecución](./08-runtime-security.md).

## 5. Las etiquetas se mueven; los digests se determinan por el contenido

En un registro, una **etiqueta** es un [puntero](https://github.com/opencontainers/distribution-spec/blob/main/spec.md#definitions) a un manifiesto. Si se envía una nueva imagen con la misma etiqueta, el puntero cambia de destino. La imagen anterior no desaparece de inmediato; simplemente pierde su etiqueta.

Un **digest** es distinto. Es el [resultado de aplicar una función hash a los bytes del manifiesto](https://github.com/opencontainers/image-spec/blob/main/descriptor.md#digests). Nadie lo asigna: se calcula. El manifiesto contiene los digests de la configuración y las capas, así que cambiar incluso un solo archivo de una capa cambia el digest de esa capa, lo que cambia el contenido del manifiesto y, a su vez, cambia el digest de la imagen.

```text
file changes → layer digest changes → manifest content changes → image digest changes
```

En el laboratorio, descargas un manifiesto del registro y ejecutas `sha256sum` sobre él. El resultado coincide exactamente con el valor de `imageID` del Pod.

También puedes configurar un registro para que [rechace los cambios de etiquetas](../container-registry/04-best-practices.md). Aun así, una etiqueta depende de la configuración del registro, mientras que un digest depende del contenido mismo.

## 6. `image` e `imageID` en un Pod

Un Pod indica su imagen en varios lugares.

| Campo | Significado |
|---|---|
| `spec.containers[].image` | La **solicitud**: «inicia esto usando la imagen con este nombre» |
| `status.containerStatuses[].image` | El nombre de la imagen en ejecución. El entorno de ejecución la resolvió, así que [puede diferir](https://pkg.go.dev/k8s.io/api/core/v1#ContainerStatus) de la solicitud |
| `status.containerStatuses[].imageID` | El **resultado**: el ID de la imagen que el entorno de ejecución usó realmente |

En el laboratorio, enviamos `app:1.0`, iniciamos `old`, enviamos otra imagen con la misma etiqueta e iniciamos dos Pods más.

```text
POD      PULL           IMAGE                    IMAGE_ID (shortened)
old      IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d…
cached   IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d…
new      Always         localhost:5050/app:1.0   localhost:5050/app@sha256:00f50f…
```

A juzgar por `IMAGE`, los tres son iguales. Sin embargo, `cached` ejecuta la imagen antigua, aunque se inició **después** de que cambiara el destino de la etiqueta. Para las etiquetas distintas de `:latest`, la [política predeterminada es `IfNotPresent`](https://kubernetes.io/docs/concepts/containers/images/#imagepullpolicy-defaulting), así que un nodo que ya tiene una imagen con ese nombre no vuelve a descargarla. Si los nodos descargaron la imagen en momentos distintos, hasta los Pods de un mismo Deployment pueden diferir.

Analizar por etiqueta examina la imagen que hay ahora en el registro. Solo una búsqueda por `imageID` revela que `old` y `cached` contienen `lab-tool`. Las [mediciones del blog](https://blog.atomai.click/backdoored-package-locator/#images) (en coreano) muestran lo mismo. En EKS 1.37 (2 nodos arm64, región de Seúl, 26 de diciembre de 2026, Syft 1.58.0), la búsqueda por etiqueta pasó por alto la única imagen cuya etiqueta había cambiado de destino, mientras que la búsqueda por `imageID` del Pod la encontró en las 5 ejecuciones.

### Varios valores reciben el nombre de ID de imagen

Distintas herramientas usan «ID de imagen» para referirse a cosas distintas. [La especificación OCI](https://github.com/opencontainers/image-spec/blob/main/config.md#imageid) señala que las implementaciones han divergido y ya no define el valor.

| Dónde aparece | A qué correspondía en nuestro entorno |
|---|---|
| `imageID` de un Pod | `repository@digest`: el manifiesto o índice solicitado al registro |
| `IMAGE ID` en `crictl images`, `source.metadata.imageID` en el JSON de Syft | El digest de la **configuración** |
| `source.metadata.manifestDigest` en el JSON de Syft | El manifiesto de la plataforma que se leyó realmente |

El digest de la configuración no es el valor que debes comparar con el `imageID` de un Pod. El entorno de ejecución determina el formato de `imageID`, así que puede diferir en otros entornos. Por ejemplo, una imagen cargada con `kind load`, sin usar un registro, apareció como `docker.io/library/import-2026-12-26@sha256:…` (la fecha corresponde al día en que se cargó). Ningún registro tiene una imagen con ese nombre, así que no se puede analizar tal cual. Por eso, el laboratorio usa un registro local.

### Una imagen multi-arquitectura tiene dos niveles de digests

La etiqueta de una imagen compatible con amd64 y arm64 apunta a un [**índice**](https://github.com/opencontainers/image-spec/blob/main/image-index.md), no a un manifiesto. El índice es una lista que indica «este manifiesto para amd64, aquel manifiesto para arm64», y tiene su propio digest.

```text
alpine:3.24.1 → index sha256:28bd5f…            ← the Pod's imageID
                 ├─ amd64 manifest sha256:79ff19…
                 └─ arm64 manifest sha256:e7a1a9…   ← the image Syft actually read
```

El Pod estaba en un nodo arm64, pero su `imageID` mostraba el digest del índice. Si el SBOM solo registra el digest del manifiesto, los dos valores difieren y obtienes **«no hay una lista coincidente»**. Por otro lado, el digest del índice por sí solo no indica para qué arquitectura es una lista. Al guardar una lista, registra conjuntamente **el digest que solicitaste, el digest que se leyó realmente y la arquitectura**.

## 7. Asocia las listas con los Pods en ejecución

Ahora se pueden unir las dos piezas. La clave que las relaciona es el **digest**.

1. **Recopila los `imageID` de los Pods.** Necesitas incluir todos los espacios de nombres, así que usa `kubectl get pods -A`. Examina también `initContainerStatuses` y `ephemeralContainerStatuses`, además de los contenedores principales.
2. **Prepara una lista para cada combinación de `imageID` y arquitectura del nodo.** Si el `imageID` es un índice, la imagen que se ejecuta depende de la CPU del nodo. Indica a Syft la arquitectura **del nodo en que se encuentra el Pod**, como en `--platform linux/arm64`. Si existe un SBOM guardado durante la compilación, úsalo. De lo contrario, analiza ese digest ahora.
3. **Busca por nombre de paquete y asocia la respuesta con los Pods.** Compara los nombres para obtener una coincidencia exacta y marca como «desconocido» todo lo que no hayas podido leer.

[La tabla final del laboratorio](../labs/security/19-image-package-records-lab.md#step-7-connect-the-lists-to-pods) muestra el resultado de este procedimiento.

| Elemento fácil de pasar por alto | Motivo |
|---|---|
| Imágenes sin etiqueta | Puede que ahora mismo se esté ejecutando una imagen antigua que perdió su etiqueta |
| Imágenes ya eliminadas del registro | Un Pod puede seguir ejecutándose desde la copia que hay en su nodo. Sin un SBOM guardado, la respuesta es «desconocido» |
| Imágenes montadas como [volúmenes de imagen](https://kubernetes.io/docs/tasks/configure-pod-container/image-volumes/) | No aparecen en el `imageID` del contenedor. En v1.37, la función que escribe su digest en el estado del volumen (`ImageVolumeWithDigest`) está en fase [alfa y desactivada de forma predeterminada](https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/features/kube_features.go). Normalmente solo se ve la solicitud en `spec.volumes[].image.reference`, así que, si es una etiqueta, la respuesta es «desconocido» |
| Paquetes instalados en el nodo | Son archivos del nodo, no de la imagen de un Pod. Compruébalos [en el nodo](../kernel/06-installed-vs-running-kernel.md#where-to-look) por separado |

Esto responde a la pregunta «¿qué Pods **lo contienen**?». Una lista de paquetes no puede indicar si el programa se ejecutó o se usó de forma malintencionada. Para saber qué hacer después de encontrarlo, consulta [Respuesta ante una posible vulneración](./13-defense-in-depth-incident-response.md#_6-response-to-suspected-compromise).

## 8. No determines si un paquete es seguro basándote solo en su versión

¿Es peligroso un paquete si su versión es anterior a «la versión con la corrección», y seguro si es posterior? En los paquetes de distribuciones, no necesariamente.

En lugar de pasar a una versión nueva, las distribuciones suelen **incorporar únicamente la corrección a la versión que ya distribuyen**. Debian [explica que lo hace](https://www.debian.org/security/faq#version) para que una versión estable cambie lo menos posible. Por tanto, un paquete puede tener ya la corrección aunque su número de versión sea inferior al de la versión corregida del proyecto original.

La puerta trasera del paquete `anacron` que trata el blog ([CVE-2026-159651](https://security-tracker.debian.org/tracker/CVE-2026-159651)) es un ejemplo. El problema se corrigió en Debian sid en `2.3-53.1` y en Ubuntu 26.10 en [`2.3-50ubuntu1.1`](https://ubuntu.com/security/notices/USN-9926-1). Según las reglas de `dpkg --compare-versions`, la versión corregida de Ubuntu es la inferior. Una regla única que diga «cualquier versión anterior a `2.3-53.1` es peligrosa» marcaría incorrectamente el paquete de Ubuntu, que ya tiene la corrección. A la inversa, una versión con un número más alto aún puede tener otros defectos.

- Compara la versión con la versión corregida indicada en **el aviso de seguridad de esa distribución**. `distro=debian-13.8` en el purl del SBOM es una pista de qué aviso consultar.
- No compares alfabéticamente. Usa **las reglas del propio gestor de paquetes**, como `dpkg --compare-versions`.

## Qué debes consultar

| Pregunta | Dónde consultarlo | Qué no te puede decir |
|---|---|---|
| ¿A qué imagen apunta ahora esta etiqueta? | La etiqueta en el registro | Qué imagen está ejecutando realmente un Pod |
| ¿Qué imagen ejecuta este Pod? | `imageID` en `status` | Qué paquetes contiene |
| ¿Qué paquetes registra la imagen? | El SBOM de ese digest | Los archivos copiados sin registro ni los cambios posteriores al inicio |
| ¿Qué paquetes están instalados ahora en el contenedor? | `dpkg-query`, `apk info` o `rpm -q` dentro del contenedor | Los archivos copiados sin registro. No se puede ejecutar si la imagen no tiene un shell ni estas herramientas |

Para conocer la velocidad y los puntos ciegos de cinco métodos para buscar en servidores y contenedores de AWS, y obtener comandos listos para usar, consulta [Cómo localizar servidores y contenedores con un paquete que contiene una puerta trasera](https://blog.atomai.click/backdoored-package-locator/) (en coreano). Para firmar un SBOM y conservarlo junto con la imagen, consulta [Seguridad de imágenes](./07-image-security.md#sbom-and-attestations).

## Comprueba lo que has aprendido

Analizaste todas las etiquetas del registro y el paquete en cuestión no apareció. ¿Puedes afirmar que ningún Pod en ejecución lo tiene?

<details>
<summary>Mostrar respuesta</summary>

Todavía no. Puede que un Pod esté ejecutando una imagen antigua que perdió su etiqueta o una imagen de otro registro. Recopila los valores de `imageID` de los Pods y consulta las listas correspondientes a esos digests. Si tampoco aparece allí, puedes decir «no aparece en la lista». Este método no puede revelar archivos que no se instalaron como paquetes ni nada que se haya instalado después de iniciar el contenedor.

</details>

## Pruébalo por tu cuenta

- [Laboratorio de listas de paquetes de imágenes y Pods](../labs/security/19-image-package-records-lab.md): en un clúster local de kind, elimina un registro, cambia una etiqueta y busca por `imageID`.
- [Practica la lectura de resultados con el cuestionario](../quizzes/security/19-image-package-records-quiz.md)

## Referencias

- Especificación de imágenes OCI: [manifiesto](https://github.com/opencontainers/image-spec/blob/main/manifest.md) · [índice](https://github.com/opencontainers/image-spec/blob/main/image-index.md) · [capa](https://github.com/opencontainers/image-spec/blob/main/layer.md) · [configuración](https://github.com/opencontainers/image-spec/blob/main/config.md) · [digests](https://github.com/opencontainers/image-spec/blob/main/descriptor.md#digests)
- [Especificación de distribución OCI](https://github.com/opencontainers/distribution-spec/blob/main/spec.md)
- Kubernetes: [Imágenes](https://kubernetes.io/docs/concepts/containers/images/) · [API ContainerStatus](https://pkg.go.dev/k8s.io/api/core/v1#ContainerStatus)
- Registros de paquetes: [dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html) · [apk(8)](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk.8.scd) · [campos de paquetes apk](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk-package.5.scd)
- SBOM: [catalogadores de Syft](https://oss.anchore.com/docs/guides/sbom/catalogers/) · [análisis de binarios de Syft](https://oss.anchore.com/docs/capabilities/binary/) · [SPDX 2.3](https://spdx.github.io/spdx-spec/v2.3/) · [CycloneDX](https://cyclonedx.org/specification/overview/)
- [Preguntas frecuentes sobre seguridad de Debian](https://www.debian.org/security/faq)
- Mediciones y comandos: [Cómo localizar servidores y contenedores con un paquete que contiene una puerta trasera](https://blog.atomai.click/backdoored-package-locator/) (en coreano)
