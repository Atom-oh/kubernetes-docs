# Listas de paquetes de imágenes y laboratorio de Pods

> **Dificultad**: Intermedia
> **Tiempo estimado**: 30 minutos (unos 5 minutos si solo ejecutas los comandos seguidos; la primera ejecución también tarda en descargar las imágenes)
> **Verificado con**: Docker Engine 25.0.16, kind v0.33.0 (Kubernetes v1.37.0, containerd 2.3.4), kubectl v1.36.2, Syft 1.58.0, jq 1.8.1, Linux arm64
> **Última actualización**: 26 de diciembre de 2026

## Objetivos de aprendizaje

- Descomprimir por tu cuenta una capa de una imagen y encontrar el archivo que registra los paquetes.
- Comparar las listas de una imagen con un paquete instalado, una imagen en la que solo se copió el archivo y una imagen cuyo registro se eliminó.
- Publicar contenidos distintos con la misma etiqueta y observar cómo difieren el resultado por etiqueta y el resultado por imageID.
- Etiquetar cada Pod que inicies en el laboratorio como «encontrado», «no listado» o «desconocido».

[Principios de las listas de paquetes en imágenes de contenedor](../../security/19-image-package-records.md) explica el motivo de cada resultado.

## Qué crea este laboratorio

El paquete que se buscará es `lab-tool`, uno inocuo que compilarás tú mismo. Contiene un único script que imprime su propia versión. El laboratorio no instala paquetes en tu ordenador, y Syft también se ejecuta en un contenedor. El registro local solo escucha en `127.0.0.1`, y no se modifica tu `~/.kube/config` habitual.

## Requisitos previos

- [ ] Docker en ejecución, con buildx; [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0; kubectl v1.36 o posterior; `jq` y `curl`
- [ ] bash. Ejecuta los comandos en orden en **una única terminal recién abierta**. Comparten variables y funciones del shell, así que no cambies de terminal a mitad del proceso. Una terminal nueva no tiene el `KUBECONFIG` específico, por lo que `kubectl` enviaría los comandos a tu clúster habitual.
- [ ] El puerto 5050 libre, acceso a Internet y 3 GB de espacio libre en disco

No probamos este laboratorio con el almacén de imágenes de containerd, que es el predeterminado en las instalaciones nuevas de Docker Engine 29. Lo tienes si `driver-type` en `docker info` muestra `io.containerd.snapshotter.v1`.

**Valores de la salida esperada.** Los valores `sha256:` de las imágenes que compiles, los ID de los contenedores y las fechas serán distintos en tu pantalla. Fíjate en **si los valores son iguales o diferentes, no en los valores mismos**. La imagen de Alpine está fijada por digest, así que sus valores son iguales para todos. La excepción es el valor «leído por Syft» del paso 5, que depende de la CPU de tu ordenador.

## Paso 0: Registro y clúster

Inicia un registro local y un clúster de kind. Todas las imágenes que se descargan aquí están fijadas por digest.

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/pkg-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
REG=localhost:5050
DEBIAN=public.ecr.aws/docker/library/debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979
ALPINE=public.ecr.aws/docker/library/alpine:3.24.1@sha256:28bd5fe8b56d1bd048e5babf5b10710ebe0bae67db86916198a6eec434943f8b
REGISTRY=public.ecr.aws/docker/library/registry:3.1.5@sha256:b16f50434f3fc0f545c4b340b166b0d80f229c027859729bff1407396d006586
SYFT=anchore/syft:v1.58.0@sha256:1be4f32a53fdf0e20751603b88a26853044648089a017cc5cad7f5778a9fda03

docker run -d --name pkg-lab-registry -p 127.0.0.1:5050:5050 \
  -e REGISTRY_HTTP_ADDR=:5050 "$REGISTRY"
kind create cluster --name pkg-lab --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
```

Un nodo de kind es en sí un contenedor, así que `localhost` en el nodo se refiere al propio nodo. [Indícale al nodo](https://kind.sigs.k8s.io/docs/user/local-registry/) que se conecte al contenedor del registro cuando encuentre `localhost:5050`. Syft se ejecuta conectado a la red del contenedor del registro. De esta forma, tu ordenador, el nodo y Syft usan **el mismo nombre**, `localhost:5050/…`, y puedes analizar la imagen de un Pod por imageID sin modificarlo.

```bash
docker network connect kind pkg-lab-registry
docker exec -i pkg-lab-control-plane sh -c \
  'd=/etc/containerd/certs.d/localhost:5050; mkdir -p "$d" && cat > "$d/hosts.toml"' <<'TOML'
[host."http://pkg-lab-registry:5050"]
TOML

syft() {
  docker run --rm --network container:pkg-lab-registry \
    -e SYFT_CHECK_FOR_APP_UPDATE=false "$SYFT" -q "$@"
}
syft version | grep -E '^(Application|Version)'
kubectl get nodes
```

Salida esperada. Continúa cuando el nodo esté `Ready`.

```text
Application:   syft
Version:       1.58.0
NAME                    STATUS   ROLES           AGE   VERSION
pkg-lab-control-plane   Ready    control-plane   20s   v1.37.0
```

::: tip ¿Y si usas kind load en vez de un registro?
Los Pods también se inician con imágenes cargadas mediante `kind load`, pero su imageID difiere del digest del registro. Lo verás en el paso 6.
:::

## Paso 1: Compilar las imágenes

Un Dockerfile compila varias imágenes. `make-package` es una etapa intermedia que genera el archivo del paquete.

| Destino | Contenido |
|---|---|
| `installed` | `lab-tool` **instalado como paquete** |
| `without` | Sin `lab-tool` |
| `copied` | **Solo se copia** el archivo de `lab-tool` |
| `erased` | Instalado y, luego, **eliminado el registro del paquete** |
| `loaded` | Instalado. En el paso 6 se carga en el nodo sin pasar por un registro |

```bash
cat > "$LAB_DIR/Dockerfile" <<DOCKERFILE
FROM $DEBIAN AS base
LABEL pkg-lab=true
CMD ["sleep", "infinity"]

# A harmless package: one script that prints its own version.
FROM base AS make-package
RUN mkdir -p /pkg/DEBIAN /pkg/usr/bin \\
 && printf '%s\n' 'Package: lab-tool' 'Version: 1.0-1' 'Architecture: all' \\
      'Maintainer: lab <lab@example.invalid>' 'Description: harmless lab package' \\
      > /pkg/DEBIAN/control \\
 && printf '%s\n' '#!/bin/sh' 'echo lab-tool 1.0-1' > /pkg/usr/bin/lab-tool \\
 && chmod 755 /pkg/usr/bin/lab-tool \\
 && dpkg-deb --root-owner-group --build /pkg /lab-tool.deb

FROM base AS installed
RUN --mount=from=make-package,source=/lab-tool.deb,target=/tmp/lab-tool.deb \\
    dpkg -i /tmp/lab-tool.deb

FROM base AS without
RUN echo 'lab-tool is not here' > /etc/lab-note

FROM base AS copied
COPY --from=make-package /pkg/usr/bin/lab-tool /usr/bin/lab-tool

FROM installed AS erased
RUN rm /var/lib/dpkg/status

FROM installed AS loaded
RUN echo 'loaded without a registry' > /etc/lab-note
DOCKERFILE

# push <target in the Dockerfile> <name:tag>
push() {
  docker build -q --load --provenance=false --target "$1" -t "$REG/$2" "$LAB_DIR" > /dev/null &&
    docker push -q "$REG/$2"
}
push installed app:1.0
push copied copied:1.0
push erased erased:1.0
```

```text
localhost:5050/app:1.0
localhost:5050/copied:1.0
localhost:5050/erased:1.0
```

`--provenance=false` impide que la compilación adjunte un manifiesto con información de compilación. Sin esta opción, la etiqueta apuntaría a un índice incluso para una sola plataforma, con dos niveles de digests desde el principio. El paso 5 examina ese caso por separado.

## Paso 2: El registro en la capa y la lista de Syft

Obtén el manifiesto del registro, descarga la capa superior y examínala.

```bash
accept='application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json'
manifest() { curl -fsS -H "Accept: $accept" "http://$REG/v2/$1/manifests/$2"; }
top_layer() {
  curl -fsS "http://$REG/v2/$1/blobs/$(manifest "$1" 1.0 | jq -r '.layers[-1].digest')"
}

manifest app 1.0 | jq '{config: .config.digest, layers: [.layers[].digest]}'
echo "== files in the top layer"
top_layer app | tar -tzf - | grep -E 'lab-tool|dpkg/status$'
echo "== the record"
top_layer app | tar -xzOf - var/lib/dpkg/status | grep -A 5 '^Package: lab-tool$'
```

```text
{
  "config": "sha256:af9b32c61be682ea69b6ec1bf60c2ce2cb3354df75b02eb7c343afcf0b053879",
  "layers": [
    "sha256:fea7d73563aaea6ecb39998adc821871db7149fdec2a431a653b1161d7b5ab2f",
    "sha256:c7442e6a76d02e61cac59c147b0acbd7d2ad580e8a361dfa35eebc32081b6368"
  ]
}
== files in the top layer
usr/bin/lab-tool
var/lib/dpkg/info/lab-tool.list
var/lib/dpkg/info/lab-tool.md5sums
var/lib/dpkg/status
== the record
Package: lab-tool
Status: install ok installed
Maintainer: lab <lab@example.invalid>
Architecture: all
Version: 1.0-1
Description: harmless lab package
```

El programa (`usr/bin/lab-tool`) y el registro (`var/lib/dpkg/status`) están en la misma capa. Leíste ambos sin ejecutar el contenedor.

Ahora deja que Syft genere la lista.

```bash
syft "registry:$REG/app:1.0" -o json > "$LAB_DIR/app.json"
jq '.artifacts | length' "$LAB_DIR/app.json"
jq '.artifacts[] | select(.name == "lab-tool")
  | {name, version, foundBy, purl, record: .locations[0].path}' "$LAB_DIR/app.json"
```

```text
79
{
  "name": "lab-tool",
  "version": "1.0-1",
  "foundBy": "dpkg-db-cataloger",
  "purl": "pkg:deb/debian/lab-tool@1.0-1?arch=all&distro=debian-13.8",
  "record": "/var/lib/dpkg/status"
}
```

`lab-tool` es uno de los 79 paquetes, y la evidencia es el archivo de registro que acabas de ver. ¿Qué ocurre con una imagen de Alpine?

```bash
docker run --rm "$ALPINE" sh -c 'head -3 /lib/apk/db/installed'
syft "registry:$ALPINE" -o json |
  jq -c '.artifacts[0] | {name, version, foundBy, record: .locations[0].path}'
```

```text
C:Q17hOhjufinXWHIBdAPVnASE2s2WM=
P:alpine-baselayout
V:3.7.2-r1
{"name":"alpine-baselayout","version":"3.7.2-r1","foundBy":"apk-db-cataloger","record":"/lib/apk/db/installed"}
```

La ubicación y el formato del archivo varían según la distribución, pero el principio es el mismo. `P:` indica el nombre y `V:` la versión.

## Paso 3: Cuando no hay registro

Ejecuta `lab-tool` en tres imágenes y compáralas con las listas de Syft. **Se ejecuta en las tres. ¿Son iguales las tres listas?**

```bash
for name in app copied erased; do
  echo "== $name: $(docker run --rm "$REG/$name:1.0" lab-tool)"
  syft "registry:$REG/$name:1.0" -o json |
    jq -c '{packages: (.artifacts | length),
            lab_tool: ([.artifacts[] | select(.name == "lab-tool")] | length),
            found_by: (.artifacts | group_by(.foundBy) | map({(.[0].foundBy): length}) | add)}'
done
```

```text
== app: lab-tool 1.0-1
{"packages":79,"lab_tool":1,"found_by":{"dpkg-db-cataloger":79}}
== copied: lab-tool 1.0-1
{"packages":78,"lab_tool":0,"found_by":{"dpkg-db-cataloger":78}}
== erased: lab-tool 1.0-1
{"packages":7,"lab_tool":0,"found_by":{"binary-classifier-cataloger":2,"elf-binary-package-cataloger":5}}
```

- `copied`: el archivo está ahí, pero no tiene registro, así que no aparece. Los otros 78 paquetes parecen estar bien, por lo que nada en la lista parece incorrecto.
- `erased`: los paquetes pasaron de 79 a 7. `dpkg-db-cataloger` desapareció, y solo queda lo que se pudo reconocer a partir del contenido de los ejecutables. Los programas no cambiaron; esto se debe a **la eliminación de un único archivo de registro**.

¿De verdad desapareció el registro eliminado? Examina la capa superior y, luego, todas las capas.

```bash
top_layer erased | tar -tzf - | grep dpkg/
syft "registry:$REG/erased:1.0" --scope all-layers -o json |
  jq -c '{packages: (.artifacts | length), lab_tool: [.artifacts[] | select(.name == "lab-tool") | .version]}'
```

```text
var/lib/dpkg/
var/lib/dpkg/.wh.status
{"packages":79,"lab_tool":["1.0-1"]}
```

La capa superior solo contiene un marcador (`.wh.status`) que indica «oculta el archivo `status` de abajo». El registro original sigue en la capa inferior, así que vuelve a aparecer con `--scope all-layers`.

## Paso 4: Cambiar la etiqueta y comparar Pods

Inicia el Pod `old` a partir de `app:1.0`. Después, publica una imagen sin `lab-tool` con **la misma etiqueta** e inicia otros dos Pods. `cached` usa la política predeterminada, y `new` usa la política que siempre consulta el registro.

```bash
kubectl run old --image="$REG/app:1.0"
kubectl wait --for=condition=Ready pod/old --timeout=60s

push without app:1.0

kubectl run cached --image="$REG/app:1.0"
kubectl wait --for=condition=Ready pod/cached --timeout=60s
kubectl run new --image="$REG/app:1.0" --image-pull-policy=Always
kubectl wait --for=condition=Ready pod/new --timeout=60s
```

Antes de ejecutar el siguiente comando, haz una predicción. ¿Cuáles de los tres Pods contienen `lab-tool`?

```bash
kubectl get pods -o custom-columns='POD:.metadata.name,PULL:.spec.containers[0].imagePullPolicy,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
```

```text
POD      PULL           IMAGE                    IMAGE_ID
cached   IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d692dfd17a9aed1c907775fc3bbb1877e0b4613ae6fcf6dca54f2eec160
new      Always         localhost:5050/app:1.0   localhost:5050/app@sha256:00f50f0ef6aab4b010940d26a5cd694719a88a1d0eb3d1f3bb1df656a6a4a43c
old      IfNotPresent   localhost:5050/app:1.0   localhost:5050/app@sha256:4f745d692dfd17a9aed1c907775fc3bbb1877e0b4613ae6fcf6dca54f2eec160
```

`IMAGE` es igual para los tres. `IMAGE_ID` solo difiere en el caso de `new`. `cached` se inició después de que cambiara la etiqueta, pero el nodo ya tenía `app:1.0`, así que usó la imagen anterior sin consultar el registro.

Compara una búsqueda por etiqueta con una búsqueda por el imageID de `old`. La última línea es el hash que calculas por tu cuenta a partir del manifiesto con ese digest.

```bash
count_tool() { syft "registry:$1" -o json | jq '[.artifacts[] | select(.name == "lab-tool")] | length'; }
echo "by tag:     $(count_tool "$REG/app:1.0")"
old_id=$(kubectl get pod old -o jsonpath='{.status.containerStatuses[0].imageID}')
echo "by imageID: $(count_tool "$old_id")"
manifest app "${old_id#*@}" | sha256sum
```

```text
by tag:     0
by imageID: 1
4f745d692dfd17a9aed1c907775fc3bbb1877e0b4613ae6fcf6dca54f2eec160  -
```

La búsqueda por etiqueta da 0. Esa es la respuesta correcta para la imagen a la que apunta ahora la etiqueta, pero **la respuesta incorrecta para el Pod `old` en ejecución**. El hash calculado coincide con el valor de `IMAGE_ID` de `old` en la tabla anterior. Un digest no es un nombre asignado por alguien: se obtiene del contenido.

La imagen de `old` ya no tiene una etiqueta en el registro. Si solo consultas las imágenes etiquetadas, esta es precisamente la imagen que no encontrarás.

## Paso 5: Una imagen con dos niveles de digests

Inicia un Pod a partir de la imagen pública de Alpine, que admite varias arquitecturas, y compara los digests.

```bash
kubectl run multi --image="$ALPINE" -- sleep infinity
kubectl wait --for=condition=Ready pod/multi --timeout=60s
multi_id=$(kubectl get pod multi -o jsonpath='{.status.containerStatuses[0].imageID}')
echo "Pod imageID:      ${multi_id#*@}"
syft "registry:$multi_id" -o json |
  jq -r '.source.metadata | "asked for:        \(.userInput | split("@")[1])\nread by Syft:     \(.manifestDigest) (\(.architecture))"'
echo "== the index lists"
docker buildx imagetools inspect --raw "$ALPINE" |
  jq -r '.manifests[] | select(.platform.architecture | test("^(amd64|arm64)$")) | "\(.platform.architecture)  \(.digest)"'
```

```text
pod/multi created
pod/multi condition met
Pod imageID:      sha256:28bd5fe8b56d1bd048e5babf5b10710ebe0bae67db86916198a6eec434943f8b
asked for:        sha256:28bd5fe8b56d1bd048e5babf5b10710ebe0bae67db86916198a6eec434943f8b
read by Syft:     sha256:e7a1a92a5bfeee40966aea60f0796b0e7917cc35591542701834f03a68fa3d18 (arm64)
== the index lists
amd64  sha256:79ff19e9084a00eece421b2523fb93e22d730e2c0e525905de047e848e56d95f
arm64  sha256:e7a1a92a5bfeee40966aea60f0796b0e7917cc35591542701834f03a68fa3d18
```

El imageID del Pod es el digest del **índice**, y lo que leyó Syft es el **manifiesto arm64** que contiene. En un ordenador x86_64, debería aparecer el valor de la línea `amd64`. Si una SBOM registra solo el valor «leído por Syft», no coincide con el imageID del Pod. Por eso también hay que conservar «solicitado», el digest que se pidió.

## Paso 6: Una imagen que no pasó por el registro

Inicia los Pods restantes. `loaded` no se publica en el registro; `kind load` la coloca directamente en el nodo.

```bash
docker build -q --load --provenance=false --target loaded -t pkg-lab-loaded:1.0 "$LAB_DIR" > /dev/null
kind load docker-image pkg-lab-loaded:1.0 --name pkg-lab
kubectl run loaded --image=pkg-lab-loaded:1.0
kubectl run copied --image="$REG/copied:1.0"
kubectl run erased --image="$REG/erased:1.0"
kubectl wait --for=condition=Ready pod/loaded pod/copied pod/erased --timeout=60s
kubectl get pods loaded copied -o custom-columns='POD:.metadata.name,IMAGE_ID:.status.containerStatuses[0].imageID'
```

El final de la salida esperada:

```text
POD      IMAGE_ID
loaded   docker.io/library/import-2026-12-26@sha256:b1091f0396e30d848e5c70a28f53626136b6bbf69ce284077d63a5d86a837097
copied   localhost:5050/copied@sha256:edb3687287908f307ef2852c66b71906b50dd2dedeb43689f9cdd72c687b71ac
```

El imageID de `loaded` es un nombre creado cuando se colocó la imagen en el nodo. Empieza por `docker.io`, pero Docker Hub no tiene esa imagen. Este valor por sí solo no indica dónde obtener la imagen para analizarla.

::: warning Si el nodo ya tiene una imagen con el mismo contenido
Al verificar este laboratorio, observamos algo más. Después de cargar una imagen con `kind load`, iniciamos un Pod con un nombre `localhost:5050/…` cuyo contenido era exactamente el mismo. El imageID de ese Pod también mostraba `import-…`. Por lo tanto, el nombre del repositorio en imageID puede diferir del nombre en `spec`. Este laboratorio evita esa situación al darle deliberadamente a `loaded` un contenido distinto.
:::

## Paso 7: Relacionar las listas con los Pods

Combina todo. Recopila el imageID y la arquitectura del nodo de cada Pod que no haya terminado, analiza una vez cada combinación y asigna el resultado. Cuando el imageID es un índice, como con Alpine en el paso 5, Syft necesita la arquitectura para leer la imagen que usa realmente el nodo. Si no se la indicas, Syft usa la CPU del ordenador en el que se ejecuta. Cuando la imagen no se puede leer o no tiene un registro de paquetes, la función `answer` responde `unknown` en vez de «ausente».

```bash
# answer <image> <arch>: "found", "not listed", or "unknown" with the reason.
answer() {
  local sbom
  sbom=$(syft "registry:$1" --platform "linux/$2" -o json 2>/dev/null) || { echo "unknown: cannot read the image"; return; }
  jq -r 'if any(.artifacts[]; .name == "lab-tool") then "found"
         elif any(.artifacts[]; .foundBy | test("^(dpkg|apk|rpm)-db-cataloger$")) then "not listed"
         else "unknown: no package record" end' <<< "$sbom"
}

# One line per container: namespace/Pod, container, node architecture, imageID.
kubectl get nodes,pods -o json | jq -r '
  (.items | map(select(.kind == "Node") | {(.metadata.name): .status.nodeInfo.architecture}) | add) as $arch
  | .items[] | select(.kind == "Pod" and (.status.phase | IN("Succeeded", "Failed") | not))
  | "\(.metadata.namespace)/\(.metadata.name)" as $pod | ($arch[.spec.nodeName // ""] // "unknown") as $a
  | (.status.initContainerStatuses, .status.containerStatuses, .status.ephemeralContainerStatuses)[]?
  | select(.imageID != "") | [$pod, .name, $a, .imageID] | @tsv' > "$LAB_DIR/pods.tsv"
cut -f3,4 "$LAB_DIR/pods.tsv" | sort -u | while read -r arch id; do
  printf '%s\t%s\t%s\n' "$arch" "$id" "$(answer "$id" "$arch")"
done > "$LAB_DIR/images.tsv"

awk -F'\t' 'NR == FNR { answer[$1, $2] = $3; next }
  { split($4, id, "@"); printf "%-16s %-20s %s\n", $1, substr(id[2], 1, 19), answer[$3, $4] }' \
  "$LAB_DIR/images.tsv" "$LAB_DIR/pods.tsv"
```

```text
default/cached   sha256:4f745d692dfd  found
default/copied   sha256:edb368728790  not listed
default/erased   sha256:b65f0d5f52e6  unknown: no package record
default/loaded   sha256:b1091f0396e3  unknown: cannot read the image
default/multi    sha256:28bd5fe8b56d  not listed
default/new      sha256:00f50f0ef6aa  not listed
default/old      sha256:4f745d692dfd  found
```

Interpreta el significado de cada línea.

- `old`, `cached`: lo contienen. La búsqueda por etiqueta no dio esta respuesta.
- `new`, `multi`: no aparecen en la lista y, de hecho, están ausentes.
- `erased`, `loaded`: ambos **contienen** `lab-tool`. Si hubieras anotado `unknown` como «ausente», no los habrías detectado.
- `copied`: contiene `lab-tool`, pero la respuesta es `not listed`. **Este método no puede detectar este caso.** Por eso hay que distinguir «no listado» de «ausente».

::: warning En un clúster real, revisa todos los espacios de nombres
El comando anterior solo consulta el espacio de nombres `default`, donde están los Pods del laboratorio. Los demás espacios de nombres se **omiten sin mostrar ningún mensaje**. Para hacer una búsqueda real, cámbialo por `kubectl get nodes,pods -A`. También necesitas permiso para leer los nodos. Las imágenes de un registro privado aparecerán como `unknown` a menos que le des permiso a Syft para leerlas.
:::

La función solo busca registros de Debian, Alpine y RPM. Para buscar paquetes de lenguajes, cambia los criterios.

## Paso 8: Instalar dentro de un contenedor en ejecución

`new` no tiene `lab-tool`. Si lo instalas dentro del contenedor en ejecución, ¿cambia la lista?

```bash
docker build -q --load --provenance=false --target make-package -t pkg-lab-make "$LAB_DIR" > /dev/null
docker run --rm pkg-lab-make cat /lab-tool.deb > "$LAB_DIR/lab-tool.deb"
kubectl exec -i new -- sh -c 'cat > /tmp/lab-tool.deb && dpkg -i /tmp/lab-tool.deb' < "$LAB_DIR/lab-tool.deb"

arch=$(kubectl get nodes -o jsonpath='{.items[0].status.nodeInfo.architecture}')
new_id=$(kubectl get pod new -o jsonpath='{.status.containerStatuses[0].imageID}')
echo "inside the container: $(kubectl exec new -- dpkg-query -W -f '${db:Status-Status} ${Version}' lab-tool)"
echo "in the image's list:  $(answer "$new_id" "$arch")"
echo "imageID:              ${new_id#*@}"
```

El final de la salida esperada:

```text
inside the container: installed 1.0-1
in the image's list:  not listed
imageID:              sha256:00f50f0ef6aab4b010940d26a5cd694719a88a1d0eb3d1f3bb1df656a6a4a43c
```

Está instalado dentro del contenedor, pero no aparece en la lista de la imagen. Los archivos instalados existen únicamente en la capa escribible de este contenedor, y la imagen y su imageID son los mismos que en el paso 4.

## Paso 9: La trampa de comparar versiones

Por último, las versiones. Para la puerta trasera del paquete `anacron` que se explica en el artículo ([CVE-2026-159651](https://security-tracker.debian.org/tracker/CVE-2026-159651)), la versión corregida es `2.3-53.1` en Debian sid y [`2.3-50ubuntu1.1`](https://ubuntu.com/security/notices/USN-9926-1) en Ubuntu 26.10. Sin descargar ningún paquete, compara **solo las cadenas de versión** según las reglas de dpkg.

```bash
docker run --rm "$DEBIAN" sh -c '
  if dpkg --compare-versions 2.3-50ubuntu1.1 lt 2.3-53.1; then echo "2.3-50ubuntu1.1 is lower than 2.3-53.1"; fi'
```

```text
2.3-50ubuntu1.1 is lower than 2.3-53.1
```

La versión de Ubuntu que ya está corregida es inferior a la versión corregida de Debian. Evaluar todas las imágenes con la regla única «cualquier versión inferior a `2.3-53.1` es peligrosa» marca erróneamente el paquete corregido de Ubuntu. Comprueba por separado la versión corregida de cada distribución.

## Limpieza

Elimina únicamente lo que creó este laboratorio. Las imágenes que compilaste llevan la etiqueta `pkg-lab=true`, así que se seleccionan mediante esa etiqueta.

```bash
kind delete cluster --name pkg-lab
docker rm -f -v pkg-lab-registry > /dev/null
docker image rm -f $(docker image ls -aq --filter label=pkg-lab=true | sort -u) > /dev/null
rm -f -- "${LAB_DIR:?}"/{kubeconfig,Dockerfile,app.json,pods.tsv,images.tsv,lab-tool.deb}
rmdir -- "${LAB_DIR:?}"
unset KUBECONFIG LAB_DIR
docker ps -a --filter name=pkg-lab --format '{{.Names}}'
docker image ls -a --filter label=pkg-lab=true
```

```text
Deleting cluster "pkg-lab" ...
Deleted nodes: ["pkg-lab-control-plane"]
REPOSITORY   TAG       IMAGE ID   CREATED   SIZE
```

Los dos últimos comandos muestran los contenedores y las imágenes que **quedan**. Si solo ves la línea de encabezado, como arriba, ya se eliminó todo. Puedes cerrar esta terminal.

Las imágenes descargadas de Debian, Alpine, Syft, registry y los nodos de kind se dejan intactas porque otros trabajos podrían usarlas. También quedan la red de Docker `kind`, que crea kind, y la caché de compilación. Si no necesitas las imágenes, compruébalo con `docker image ls` y elimínalas tú mismo.

## Registrar los resultados

Completa los espacios con los datos de tu propia ejecución. Escribe ambas respuestas como en el paso 7: «encontrado», «no listado» o «desconocido».

| Pod | ¿`lab-tool` está realmente en la imagen? | Respuesta por etiqueta | Respuesta por imageID |
|---|---|---|---|
| `old` | | | |
| `new` | | | |
| `copied` | | | |
| `erased` | | | |

<details>
<summary>Mostrar respuestas de ejemplo</summary>

| Pod | ¿`lab-tool` está realmente en la imagen? | Respuesta por etiqueta | Respuesta por imageID |
|---|---|---|---|
| `old` | Sí | No listado (se consultó otra imagen) | **Encontrado** |
| `new` | No | No listado | No listado |
| `copied` | Sí | No listado (no se detectó) | No listado (no se detectó) |
| `erased` | Sí | Desconocido | Desconocido |

Solo cambia la respuesta de `old`. El imageID corrige **qué imagen estás consultando**. No resuelve el problema de que falte un registro. Las etiquetas de `copied` y `erased` no cambiaron, así que ambas búsquedas consultan la misma imagen y dan la misma respuesta. El recuento de `lab_tool` de 0 para `erased` en el paso 3 debe interpretarse como «desconocido», no como «ausente».

</details>

## Alcance de la verificación

El 26 de diciembre de 2026, extrajimos los 17 bloques `bash` de este documento, los ejecutamos en orden de principio a fin en el entorno descrito arriba y copiamos la salida. Las imágenes ya se habían descargado. Este ordenador tiene varios constructores de buildx, así que establecimos la variable de entorno `BUILDX_BUILDER=default` antes de la ejecución.

No ejecutamos el laboratorio en Linux x86_64, macOS ni Windows. Tampoco probamos un entorno con el almacén de imágenes de containerd de Docker habilitado.

Para conocer formas de buscar el mismo problema en EKS y ECR, y cuánto tardaron, consulta [las mediciones del artículo](https://blog.atomai.click/backdoored-package-locator/) (en coreano).

## Próximos pasos

- [Cuestionario sobre los principios de las listas de paquetes en imágenes de contenedor](../../quizzes/security/19-image-package-records-quiz.md)
- Para crear, firmar y conservar una SBOM al compilar una imagen, consulta [Seguridad de imágenes de contenedor](../../security/07-image-security.md#sbom-and-attestations).
