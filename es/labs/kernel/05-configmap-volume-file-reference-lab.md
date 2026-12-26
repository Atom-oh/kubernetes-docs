# Laboratorio de actualización de volúmenes ConfigMap y referencias a archivos

> **Dificultad**: Intermedia
> **Tiempo estimado**: 25 minutos (incluye hasta 3 minutos de espera para las actualizaciones del volumen)
> **Verificado con**: kind v0.33.0 (Kubernetes v1.37.0), kubectl v1.36.2, Linux arm64 (kernel 6.18.35)
> **Última actualización**: 22 de diciembre de 2026

## Objetivos de aprendizaje

- Comparar el enlace `..data` y los inodos de un volumen ConfigMap antes y después de un cambio.
- Ver cómo un descriptor de archivo (fd) abierto y mantenido, un archivo que se vuelve a abrir y un valor guardado en memoria divergen dentro de un mismo proceso.
- Encontrar en `mountinfo` el archivo que mantiene montado un `subPath` y ver qué cambia al reiniciar un contenedor.
- Observar cuándo una recarga recoge el nuevo valor y cómo una vigilancia de archivo no detecta el segundo cambio.

[Principios de las actualizaciones de volúmenes ConfigMap y las referencias a archivos](../../kernel/05-configmap-volume-file-reference.md) explica la razón de cada resultado. Para conocer los conceptos básicos de la creación e inyección de ConfigMaps, empieza con el [Laboratorio de ConfigMap y Secret](../core/05-configuration-secrets-lab.md).

## Requisitos previos

- [ ] Docker en ejecución, [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0 y kubectl v1.36 o posterior
- [ ] bash. Ejecuta los comandos en orden en **una única terminal recién abierta**. Comparten variables y funciones de shell, así que no cambies de terminal a mitad del proceso. Una terminal nueva no tiene el `KUBECONFIG` dedicado, por lo que `kubectl` enviaría los comandos a tu clúster habitual.
- [ ] Acceso a Internet (para descargar la imagen del nodo kind y una imagen de Python)
- [ ] Un host Linux. Solo lo ejecutamos en arm64 y no lo probamos en macOS ni Windows.

La segunda terminal es opcional. Solo la necesitas si quieres seguir los registros en tiempo real durante el paso 1.

Las marcas de tiempo en los nombres de directorios, los números de inodo y los tiempos de espera varían en cada ejecución. **Compara si los valores se mantienen iguales o cambian**, no los valores en sí.

## Paso 0: Un clúster dedicado

Este laboratorio usa un directorio temporal y su propio kubeconfig. Tu `~/.kube/config` habitual y el contexto actual no cambian.

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/cm-ref-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
kind create cluster --name cm-ref-lab --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
kubectl create namespace cm-ref-lab
kubectl config set-context --current --namespace=cm-ref-lab
kubectl get nodes
```

Resultado esperado del último comando. Continúa cuando muestre `Ready`.

```text
NAME                       STATUS   ROLES           AGE   VERSION
cm-ref-lab-control-plane   Ready    control-plane   22s   v1.37.0
```

<details>
<summary>Si el nodo no llega a estar listo</summary>

Si los registros del nodo kind muestran `too many open files`, el host ha agotado sus límites de inotify. Consulta [los problemas conocidos de kind](https://kind.sigs.k8s.io/docs/user/known-issues/#pod-errors-due-to-too-many-open-files). En un servidor compartido, habla con el administrador antes de cambiar los límites.

</details>

## Paso 1: ConfigMap y montajes de volúmenes

Primero, crea un programa pequeño que lea el valor de tres maneras. Recoge los tres valores cada 0.2 segundos e imprime una línea cuando alguno cambie.

```bash
cat > "$LAB_DIR/reader.py" <<'EOF'
import os, signal, sys, time

PATH = "/config/log_level"

def read_path():                      # path: open the path again every time
    with open(PATH) as f:
        return f.read().strip()

fd = os.open(PATH, os.O_RDONLY)       # fd: open once and never close
memory = read_path()                  # memory: keep the value read at startup

def reload(signum, frame):            # SIGHUP: open the path again, update memory
    global memory
    memory = read_path()

signal.signal(signal.SIGHUP, reload)
signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(0))

last = None
while True:
    held = os.pread(fd, 100, 0).decode().strip()   # read the held fd from offset 0
    now = f"path={read_path()} fd={held} memory={memory}"
    if now != last:
        print(time.strftime("%H:%M:%S"), now, flush=True)
        last = now
    time.sleep(0.2)
EOF
kubectl create configmap app-config --from-literal=log_level=INFO
kubectl create configmap lab-code --from-file="$LAB_DIR/reader.py"
```

Ahora inicia tres contenedores en un mismo Pod.

| Contenedor | Código | Cómo se adjunta el ConfigMap |
|---|---|---|
| `dir` | `reader.py` | Directorio del volumen montado en `/config` |
| `subpath` | `reader.py` (el mismo código) | Un solo archivo montado en `/config/log_level` con `subPath` |
| `watch` | `inotifyd` de BusyBox | Directorio de su propio volumen montado en `/config` |

```bash
cat > "$LAB_DIR/pod.yaml" <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: reader
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: dir
    image: public.ecr.aws/docker/library/python:3.13-alpine
    command: ["python3", "/lab/reader.py"]
    volumeMounts:
    - name: config
      mountPath: /config
      readOnly: true
    - name: code
      mountPath: /lab
      readOnly: true
  - name: subpath
    image: public.ecr.aws/docker/library/python:3.13-alpine
    command: ["python3", "/lab/reader.py"]
    volumeMounts:
    - name: config
      mountPath: /config/log_level
      subPath: log_level
      readOnly: true
    - name: code
      mountPath: /lab
      readOnly: true
  - name: watch
    image: public.ecr.aws/docker/library/python:3.13-alpine
    command: ["inotifyd", "-", "/config/log_level:cweDMx", "/config:y"]
    volumeMounts:
    - name: config-watch
      mountPath: /config
      readOnly: true
  volumes:
  - name: config
    configMap:
      name: app-config
  - name: config-watch
    configMap:
      name: app-config
  - name: code
    configMap:
      name: lab-code
EOF
kubectl apply -f "$LAB_DIR/pod.yaml"
kubectl wait --for=condition=Ready pod/reader --timeout=180s
```

Define cuatro funciones que volverás a usar.

```bash
in_dir() { kubectl exec reader -c dir -- "$@"; }
in_sub() { kubectl exec reader -c subpath -- "$@"; }

# Print the inode of the link itself, then the inode of the file it leads to.
show_inode() {
  in_dir stat -c 'link   inode=%i  %N' /config/log_level
  in_dir stat -L -c 'target inode=%i  links=%h' /config/log_level
}

# Open the path once a second until it shows the wanted value.
wait_level() {
  local start=$SECONDS
  while [ $((SECONDS - start)) -lt 180 ]; do
    if [ "$(in_dir cat /config/log_level)" = "$1" ]; then
      echo "$1 visible after $((SECONDS - start))s"
      return 0
    fi
    sleep 1
  done
  echo "still not $1 after 180s: run 'kubectl describe pod reader'" >&2
  return 1
}
```

Comprueba los registros de inicio.

```bash
kubectl logs reader -c dir
kubectl logs reader -c subpath
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:33:50 path=INFO fd=INFO memory=INFO
```

Los tres valores siguen coincidiendo en ambos contenedores.

<details>
<summary>Opcional: sigue los registros en tiempo real desde una segunda terminal</summary>

Imprime la ruta con `echo "$KUBECONFIG"` en la primera terminal y luego úsala en lugar de `<path>` en la segunda.

```sh
export KUBECONFIG=<path>
kubectl logs -f reader -c dir
```

</details>

## Paso 2: Observa el enlace `..data`

```bash
in_dir ls -la /config
in_dir readlink -f /config/log_level
```

```text
total 0
drwxrwxrwx    3 root     root            77 Dec 22 13:33 .
drwxr-xr-x    1 root     root            82 Dec 22 13:33 ..
drwxr-xr-x    2 root     root            23 Dec 22 13:33 ..2026_12_22_13_33_46.3752568784
lrwxrwxrwx    1 root     root            32 Dec 22 13:33 ..data -> ..2026_12_22_13_33_46.3752568784
lrwxrwxrwx    1 root     root            16 Dec 22 13:33 log_level -> ..data/log_level
/config/..2026_12_22_13_33_46.3752568784/log_level
```

`log_level`, que parecía un archivo, es un enlace, y `..data` también lo es. Se necesitan dos enlaces para llegar al archivo real dentro del directorio con marca de tiempo.

## Paso 3: Compara los inodos antes y después de un cambio

Registra el estado antes del cambio. `stat` muestra el enlace en sí. `stat -L` muestra el archivo al que llegas siguiendo los enlaces hasta el final.

```bash
show_inode
```

```text
link   inode=104664341  '/config/log_level' -> '..data/log_level'
target inode=127562822  links=1
```

Cambia el valor a `DEBUG` y lee el archivo enseguida.

```bash
kubectl patch configmap app-config -p '{"data":{"log_level":"DEBUG"}}'
kubectl get configmap app-config -o jsonpath='{.data.log_level}{"\n"}'
in_dir cat /config/log_level; echo
```

```text
configmap/app-config patched
DEBUG
INFO
```

La API ya tiene `DEBUG`, pero el archivo todavía dice `INFO`. Cambiará la próxima vez que kubelet sincronice este Pod. Si el cambio se produjo justo antes de una sincronización, ambas líneas pueden mostrar `DEBUG`.

**Espera a que se actualice.** En vez de esperar un tiempo fijo, abre la ruta una vez por segundo hasta que aparezca el valor. Con la configuración predeterminada, esto suele tardar menos de 90 segundos.

```bash
wait_level DEBUG
```

```text
DEBUG visible after 59s
```

Vuelve a comparar.

```bash
show_inode
in_dir ls -la /config
```

```text
link   inode=104664341  '/config/log_level' -> '..data/log_level'
target inode=631049549  links=1
total 0
drwxrwxrwx    3 root     root            77 Dec 22 13:35 .
drwxr-xr-x    1 root     root            82 Dec 22 13:33 ..
drwxr-xr-x    2 root     root            23 Dec 22 13:35 ..2026_12_22_13_35_20.3270150209
lrwxrwxrwx    1 root     root            32 Dec 22 13:35 ..data -> ..2026_12_22_13_35_20.3270150209
lrwxrwxrwx    1 root     root            16 Dec 22 13:33 log_level -> ..data/log_level
```

- El inodo del enlace `log_level` es **el mismo**. El texto almacenado en él, `..data/log_level`, tampoco ha cambiado.
- El inodo del archivo al que lleva el enlace es **diferente**. El archivo no se editó: es otro archivo.
- `..data` apunta a un directorio nuevo y el directorio anterior ya no aparece en la lista.

## Paso 4: Compara el fd mantenido con un archivo abierto de nuevo

`reader.py` es el PID 1 del contenedor y nunca cerró el fd 3 que abrió al inicio.

```bash
in_dir cat /config/log_level; echo
in_dir cat /proc/1/fd/3; echo
in_dir readlink /proc/1/fd/3
in_dir stat -L -c 'fd 3 inode=%i  links=%h' /proc/1/fd/3
```

```text
DEBUG
INFO
/config/..2026_12_22_13_33_46.3752568784/log_level (deleted)
fd 3 inode=127562822  links=0
```

Abrir la ruta da `DEBUG`. Leer a través del fd que mantiene abierto el proceso da `INFO`. Compara el inodo del fd 3 con el valor anterior al cambio del paso 3. Es el mismo número. Todos sus nombres han desaparecido y su recuento de enlaces es 0, pero el archivo sigue ahí.

El proceso observó lo mismo.

```bash
kubectl logs reader -c dir
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:35:20 path=DEBUG fd=INFO memory=INFO
```

`memory` también es `INFO`. El síntoma parece igual al del fd, pero este valor está en una variable, no en un archivo. Ambos divergen en el paso 6.

## Paso 5: Compara `subPath` y reinicia el contenedor

El contenedor `subpath` ejecuta el mismo código que `dir`. También abre la ruta de nuevo cada vez.

```bash
in_sub cat /config/log_level; echo
in_sub stat -c 'inode=%i  links=%h  %F' /config/log_level
```

```text
INFO
inode=127562822  links=0  regular file
```

El archivo se acaba de abrir, pero dice `INFO`, y su inodo coincide con el del fd 3 del paso 4. También es un archivo normal, no un enlace simbólico. Compara las fuentes de montaje de los dos contenedores. `/proc/1/mountinfo` enumera los montajes que ve el PID 1. Su cuarto campo es la ruta de la fuente y el quinto es el punto de montaje. `show_mount` conserva solo esos dos campos de las líneas bajo `/config` y recorta el largo prefijo de kubelet. Está escrito para el Pod de este laboratorio, cuyos nombres de volumen comienzan con `config`. En otros Pods, examina la línea completa con `grep ' /config' /proc/1/mountinfo`.

```bash
show_mount() { sed -nE 's#^.*kubernetes.io~configmap/(config[^ ]*) (/config[^ ]*) .*#\1  ->  \2#p'; }
in_dir cat /proc/1/mountinfo | show_mount
in_sub cat /proc/1/mountinfo | show_mount
```

```text
config  ->  /config
config/..2026_12_22_13_33_46.3752568784/log_level//deleted  ->  /config/log_level
```

`dir` tiene montado el directorio del volumen. `subpath` tiene montado un único archivo del directorio anterior. `//deleted` significa que se eliminó el nombre de ese archivo.

Ahora reinicia solo el contenedor `subpath`. El programa sale al recibir `SIGTERM` y kubelet vuelve a iniciar el contenedor en el mismo Pod. Ejecuta este bloque una sola vez. Espera a que el recuento de reinicios llegue a 1, así que una segunda ejecución acabará en tiempo de espera agotado.

```bash
in_sub kill -TERM 1
kubectl wait pod/reader --timeout=60s \
  --for=jsonpath='{.status.containerStatuses[?(@.name=="subpath")].restartCount}'=1
kubectl wait --for=condition=Ready pod/reader --timeout=60s
sleep 1
kubectl logs reader -c subpath
in_sub cat /proc/1/mountinfo | show_mount
in_dir readlink /proc/1/fd/3
```

```text
pod/reader condition met
pod/reader condition met
13:35:52 path=DEBUG fd=DEBUG memory=DEBUG
config/..2026_12_22_13_35_20.3270150209/log_level  ->  /config/log_level
/config/..2026_12_22_13_33_46.3752568784/log_level (deleted)
```

El contenedor reiniciado montó el archivo nuevo, así que los tres valores son `DEBUG`. En `dir`, que no se reinició, el fd 3 sigue apuntando al archivo eliminado. Lo que mantenía el archivo anterior no era el Pod, sino **el contenedor en ejecución y su proceso**.

## Paso 6: Comprueba las recargas

Al recibir `SIGHUP`, el programa de `dir` vuelve a abrir la ruta y actualiza `memory`.

```bash
in_dir kill -HUP 1
sleep 1
kubectl logs reader -c dir --tail=1
```

```text
13:36:00 path=DEBUG fd=INFO memory=DEBUG
```

`memory` ahora es `DEBUG` y `fd` sigue siendo `INFO`. Esta recarga vuelve a abrir la ruta para actualizar la variable. No cierra ni vuelve a abrir el fd que mantenía abierto.

A continuación, hazlo en el orden incorrecto. Cambia el valor a `WARN` y vuelve a cargar **antes de que se actualice el archivo**.

```bash
kubectl patch configmap app-config -p '{"data":{"log_level":"WARN"}}'
in_dir kill -HUP 1
wait_level WARN
sleep 1
kubectl logs reader -c dir --tail=1
```

```text
configmap/app-config patched
WARN visible after 50s
13:36:56 path=WARN fd=INFO memory=DEBUG
```

El archivo dice `WARN`, pero `memory` dice `DEBUG`. La recarga no falló. En ese momento, la ruta todavía llevaba al archivo anterior. Si la sincronización se produjo justo antes de la señal, puede que veas `memory=WARN`. Ahora que el archivo ha cambiado, vuelve a enviar la señal.

```bash
in_dir kill -HUP 1
sleep 1
kubectl logs reader -c dir
```

```text
13:33:50 path=INFO fd=INFO memory=INFO
13:35:20 path=DEBUG fd=INFO memory=INFO
13:36:00 path=DEBUG fd=INFO memory=DEBUG
13:36:56 path=WARN fd=INFO memory=DEBUG
13:37:02 path=WARN fd=INFO memory=WARN
```

En la última línea, `fd` sigue siendo el `INFO` que abrió al principio, dos cambios atrás.

Ahora observa cómo funcionó la vigilancia del archivo. El contenedor `watch` vigilaba tanto el archivo `/config/log_level` como el directorio `/config` del mismo volumen.

```bash
kubectl logs reader -c watch
```

```text
y	/config	..data
e	/config/log_level
D	/config/log_level
x	/config/log_level
y	/config	..data
```

| Letra | Significado (`inotifyd` de BusyBox) |
|---|---|
| `y` | Se movió un nombre al directorio (`IN_MOVED_TO`) |
| `e` | Cambiaron los metadatos (`IN_ATTRIB`). En este caso, disminuyó el recuento de enlaces |
| `D` | Se eliminó el archivo vigilado (`IN_DELETE_SELF`) |
| `x` | Ya no se puede vigilar el archivo (`IN_IGNORED`) |

El ConfigMap cambió dos veces, pero la vigilancia del archivo (`/config/log_level`) terminó con el primer cambio. La vigilancia del directorio (`/config`) detectó los dos cambios de `..data`. No aparece ninguna `c` (contenido modificado) ni `w` (archivo escribible cerrado).

## Paso 7: Limpia los recursos

```bash
kind delete cluster --name cm-ref-lab
rm -f -- "$LAB_DIR/reader.py" "$LAB_DIR/pod.yaml" "$LAB_DIR/kubeconfig"
rmdir -- "$LAB_DIR"
unset KUBECONFIG LAB_DIR
kind get clusters
```

Has terminado cuando `cm-ref-lab` no aparezca en la última línea. Si no tienes otros clústeres kind, se imprimirá `No kind clusters found.` Puedes cerrar esta terminal.

En un host ocupado, puede aparecer `failed to delete cluster` y el clúster puede quedarse. Esto ocurrió una vez mientras verificábamos este documento, cuando Docker no detectó a tiempo que el contenedor del nodo había salido. Volver a ejecutar `kind delete cluster --name cm-ref-lab` lo eliminó.

## Resume tus resultados

Completa los espacios en blanco con tus propios resultados.

| Observación | Antes del primer cambio | Después del primer cambio |
|---|---|---|
| Inodo del enlace `log_level` | | Igual / diferente |
| Inodo del archivo al que lleva el enlace | | Igual / diferente |
| Inodo y recuento de enlaces del archivo detrás del fd 3 en `dir` | | |
| Inodo y recuento de enlaces del archivo que abre `subpath` | | |

<details>
<summary>Mostrar respuestas de ejemplo (valores de la ejecución de verificación)</summary>

| Observación | Antes del primer cambio | Después del primer cambio |
|---|---|---|
| Inodo del enlace `log_level` | 104664341 | 104664341 (igual) |
| Inodo del archivo al que lleva el enlace | 127562822 | 631049549 (diferente) |
| Inodo y recuento de enlaces del archivo detrás del fd 3 en `dir` | 127562822, 1 | 127562822, 0 |
| Inodo y recuento de enlaces del archivo que abre `subpath` | 127562822, 1 | 127562822, 0 |

El laboratorio no imprime los valores del fd 3 ni de `subpath` anteriores al cambio. En ese momento, las tres referencias apuntan al mismo archivo, así que sus valores se deducen del paso 3.

</details>

## Alcance de la verificación

El 22 de diciembre de 2026, ejecutamos de principio a fin los bloques `bash` de este documento en el entorno indicado, sin modificaciones y con una pausa de 5 segundos entre bloques, y copiamos la salida. Estas salidas corresponden a una sola ejecución, por lo que el tiempo de espera no es representativo. El [documento de principios](../../kernel/05-configmap-volume-file-reference.md#when-the-swap-happens) contiene resultados de mediciones repetidas de los tiempos de espera.

## Próximos pasos

- [Cuestionario sobre los principios de las actualizaciones de volúmenes ConfigMap y las referencias a archivos](../../quizzes/kernel/05-configmap-volume-file-reference-quiz.md)
- Para elegir entre reiniciar, recargar y esperar en producción, consulta la [tabla de decisión sobre reinicios](https://blog.atomai.click/configmap-stale-value/#decision) del blog (en coreano).
