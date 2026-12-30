# Laboratorio de inicio automático de systemd y origen de archivos

> **Dificultad**: Principiante (los pasos 6 y 8 son de nivel intermedio)\
> **Tiempo estimado**: 30 minutos, más las primeras descargas de imágenes\
> **Verificado con**: Docker Engine 25.0.16, kind v0.33.0 (Kubernetes v1.37.0, Debian 13, systemd 257, dpkg 1.22.22), un contenedor de Amazon Linux 2023 (rpm 4.16), kubectl v1.36.2, Linux arm64\
> **Última actualización**: 26 de diciembre de 2026

## Objetivos de aprendizaje

- Encontrar el archivo de configuración y el ejecutable que hay detrás de un programa que se inicia automáticamente.
- Preguntar qué paquete instaló cada archivo y descubrir un archivo normal que no pertenece a ningún paquete.
- Añadir servicios, reiniciar el contenedor del nodo y confirmar que solo vuelve a ejecutarse el servicio que habilitaste con `enable`.
- Comparar lo que indican `dpkg` y `rpm` cuando **modificas** un archivo de un paquete y cuando **añades** uno nuevo.
- Ver qué desaparece y qué vuelve a aparecer cuando se reemplaza un nodo.
- (Opcional) Confirmar que los trabajos de cron y las unidades de usuario no aparecen en la lista de unidades del sistema.

[Principios del inicio automático de systemd y el origen de los archivos](../../basics/07-systemd-autostart-file-origin.md) explica el motivo de cada resultado.

## Lo que este laboratorio no modifica

No modifica las unidades de systemd, cron ni los paquetes de tu computadora. Todos los cambios se realizan dentro de contenedores de laboratorio, que eliminarás al final. Tampoco se toca tu `~/.kube/config` habitual.

::: warning Los nodos de kind son contenedores privilegiados
Para ejecutar systemd y kubelet dentro de un contenedor, kind inicia sus nodos con `--privileged`. La cuenta root dentro de un contenedor privilegiado puede acceder a los dispositivos y a la configuración del kernel del host, por lo que el **aislamiento es débil**. Usa una computadora personal o una VM desechable, y no ejecutes dentro del nodo comandos que no aparezcan en este documento ni programas en los que no confíes.

Todos los comandos `systemctl` de este documento se ejecutan dentro del contenedor mediante una función llamada `node`. Si omites `node`, el comando se ejecutará en **tu propia computadora**.
:::

## Requisitos previos

- [ ] Docker en ejecución, [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0 y kubectl v1.36 o posterior
- [ ] bash. Ejecuta los comandos en orden en **una sola terminal recién abierta**. Comparten variables y funciones de shell, así que no cambies de terminal a mitad del proceso. Una terminal nueva no tendrá el `KUBECONFIG` específico, por lo que `kubectl` enviaría los comandos a tu clúster habitual.
- [ ] Acceso a Internet

No ejecutamos este laboratorio con Docker Desktop en macOS ni en Windows.

**Valores de la salida esperada.** Los horarios, los nombres de los Pods, las direcciones IP y los ID de los contenedores varían en cada ejecución. El valor de `boot_id` se sustituye por `11111111-2222-4333-8444-555555555555` para mantener privado el valor de la computadora usada para la verificación. Las versiones de los paquetes también pueden cambiar más adelante.

## Paso 0: Preparación

Crea un clúster con un nodo del plano de control y un nodo worker. Solo se modifica el worker.

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/autostart-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
NODE_IMAGE=kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
WORKER=autostart-lab-worker
cat > "$LAB_DIR/kind.yaml" <<'EOF'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
EOF
kind create cluster --name autostart-lab --config "$LAB_DIR/kind.yaml" --image "$NODE_IMAGE" --wait 120s
kubectl wait --for=condition=Ready node --all --timeout=120s

# Run a command inside the worker node, never on your own computer.
node() { docker exec "$WORKER" "$@"; }

# Wait up to 60 seconds for a service in the worker node to become active.
wait_active() {
  for _ in $(seq 60); do
    node systemctl is-active --quiet "$1" 2>/dev/null && return 0
    sleep 1
  done
  echo "$1 is not active. Check: docker logs $WORKER" >&2
  return 1
}
```

Continúa cuando las dos últimas líneas tengan este aspecto.

```text
node/autostart-lab-control-plane condition met
node/autostart-lab-worker condition met
```

## Paso 1: Sigue una entrada de inicio automático hasta sus archivos

Observa cuál fue el primer programa que se ejecutó en el nodo y qué está programado para ejecutarse más adelante.

```bash
node ps -p 1 -o pid,args
node realpath /sbin/init
node systemctl list-timers --all --no-pager
```

```text
    PID COMMAND
      1 /sbin/init
/usr/lib/systemd/systemd
NEXT                         LEFT LAST PASSED UNIT                         ACTIVATES
Sat 2026-12-26 09:32:25 UTC 14min -         - systemd-tmpfiles-clean.timer systemd-tmpfiles-clean.service

1 timers listed.
```

PID 1 es `/sbin/init`, y al resolver el enlace se ve que el archivo real es systemd. Cuando llegue la hora, el temporizador `systemd-tmpfiles-clean.timer` iniciará el servicio del mismo nombre (`ACTIVATES`).

Ahora pregunta qué archivos componen una unidad.

```bash
# Show which files a unit is made of: the unit file, its drop-ins, and the programs it starts.
parts() {
  node systemctl show "$1" -p FragmentPath -p DropInPaths --no-pager
  node systemctl show "$1" -p ExecStartPre -p ExecStart -p ExecStartPost --no-pager |
    sed -n 's/^\(Exec[A-Za-z]*\)=.*argv\[\]=\(.*\) ; ignore_errors=.*/\1: \2/p'
}
parts systemd-tmpfiles-clean.timer
echo ---
parts systemd-tmpfiles-clean.service
echo ---
parts kubelet.service
```

```text
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.timer
DropInPaths=
---
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.service
DropInPaths=
ExecStart: systemd-tmpfiles --clean
---
FragmentPath=/etc/systemd/system/kubelet.service
DropInPaths=/etc/systemd/system/kubelet.service.d/10-kubeadm.conf /etc/systemd/system/kubelet.service.d/11-kind.conf
ExecStartPre: /bin/sh -euc if [ -f /sys/fs/cgroup/cgroup.controllers ]; then /kind/bin/create-kubelet-cgroup-v2.sh; fi
ExecStartPre: /bin/sh -euc if [ ! -f /sys/fs/cgroup/cgroup.controllers ] && [ ! -d /sys/fs/cgroup/systemd/kubelet ]; then mkdir -p /sys/fs/cgroup/systemd/kubelet; fi
ExecStart: /usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS $KUBELET_KUBEADM_ARGS $KUBELET_EXTRA_ARGS
```

- `FragmentPath` es el archivo de unidad que systemd leyó realmente. Las unidades de limpieza están en `/usr/lib`, y la unidad de kubelet está en `/etc`.
- `DropInPaths` enumera los fragmentos de configuración añadidos a la unidad. kubelet tiene dos.
- Las líneas `Exec…` son los comandos que ejecuta. Antes de ejecutar su programa principal, la unidad de kubelet también ejecuta otro script mediante `/bin/sh`.

Para un programa escrito sin una ruta, como `systemd-tmpfiles`, obtén la ruta completa. Después, averigua en qué archivo está escrita cada línea `Exec…` de kubelet.

```bash
node sh -c 'command -v systemd-tmpfiles'
node systemctl cat kubelet.service --no-pager | grep -E '^# /|^Exec'
```

```text
/usr/bin/systemd-tmpfiles
# /etc/systemd/system/kubelet.service
ExecStart=/usr/bin/kubelet
# /etc/systemd/system/kubelet.service.d/10-kubeadm.conf
ExecStart=
ExecStart=/usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS $KUBELET_KUBEADM_ARGS $KUBELET_EXTRA_ARGS
# /etc/systemd/system/kubelet.service.d/11-kind.conf
ExecStartPre=/bin/sh -euc "if [ -f /sys/fs/cgroup/cgroup.controllers ]; then /kind/bin/create-kubelet-cgroup-v2.sh; fi"
ExecStartPre=/bin/sh -euc "if [ ! -f /sys/fs/cgroup/cgroup.controllers ] && [ ! -d /sys/fs/cgroup/systemd/kubelet ]; then mkdir -p /sys/fs/cgroup/systemd/kubelet; fi"
```

Las líneas que empiezan con `#` son rutas de archivos. `10-kubeadm.conf` borró el comando del archivo de unidad mediante un `ExecStart=` vacío y escribió uno nuevo, mientras que `11-kind.conf` añadió los scripts que se ejecutan primero. Si solo hubieras leído el archivo de unidad, no habrías descubierto ninguna de estas cosas.

## Paso 2: ¿Qué paquete lo instaló?

Los nodos de kind se basan en Debian, así que debes consultar `dpkg` en lugar de `rpm`. `-S` encuentra el paquete al que pertenece una ruta.

```bash
node dpkg -S /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles
node dpkg -S /etc/systemd/system/kubelet.service
node dpkg -S /usr/bin/kubelet
```

```text
systemd: /usr/lib/systemd/system/systemd-tmpfiles-clean.service
systemd: /usr/bin/systemd-tmpfiles
dpkg-query: no path found matching pattern /etc/systemd/system/kubelet.service
dpkg-query: no path found matching pattern /usr/bin/kubelet
```

En el caso del servicio de limpieza, tanto el archivo de configuración como el ejecutable pertenecen al paquete `systemd`. **En el caso de kubelet, ninguno de los dos aparece en los registros de paquetes.** Aun así, es el programa central de este nodo, y esto es normal: kind copió los archivos al crear la imagen, en lugar de instalar un paquete. Que algo «no pertenezca a un paquete» no significa que sea malicioso. Significa que **tienes que averiguar por otro medio quién lo puso ahí**.

### Resuelve la ruta antes de preguntar

`dpkg -S` tiene una trampa.

```bash
node dpkg -S /bin/bash
node realpath /bin/bash
node dpkg -S /usr/bin/bash
```

```text
dpkg-query: no path found matching pattern /bin/bash
/usr/bin/bash
bash: /usr/bin/bash
```

Es el mismo archivo, pero al preguntar por `/bin/bash` no se encuentra nada. En esta distribución, `/bin` es un enlace a `/usr/bin`, y dpkg solo busca la ruta tal como quedó registrada. **Primero obtén la ruta real con `realpath`** y luego pregunta.

## Paso 3: Añade servicios y reinicia

Añade un script que solo registre la hora y dos servicios que lo invoquen. Habilita `lab-clock` con `enable` y solo inicia `lab-manual` con `start`.

```bash
docker exec -i "$WORKER" sh -c 'cat > /usr/local/bin/lab-clock && chmod 755 /usr/local/bin/lab-clock' <<'EOF'
#!/bin/sh
# Harmless: append the time to a log file, then sleep.
echo "$(date -u +%FT%TZ) started by $1" >> /var/log/lab-clock.log
exec sleep infinity
EOF
for name in lab-clock lab-manual; do
  docker exec -i "$WORKER" sh -c "cat > /etc/systemd/system/$name.service" <<EOF
[Unit]
Description=Lab: record the start time ($name)

[Service]
ExecStart=/usr/local/bin/lab-clock $name

[Install]
WantedBy=multi-user.target
EOF
done
node systemctl daemon-reload
node systemctl enable --now lab-clock.service
node systemctl start lab-manual.service
node systemctl is-enabled lab-clock.service lab-manual.service
node ls -l /etc/systemd/system/multi-user.target.wants/
node cat /var/log/lab-clock.log
```

```text
Created symlink '/etc/systemd/system/multi-user.target.wants/lab-clock.service' → '/etc/systemd/system/lab-clock.service'.
enabled
disabled
total 0
lrwxrwxrwx. 1 root root 38 Aug 20 11:30 containerd.service -> /etc/systemd/system/containerd.service
lrwxrwxrwx. 1 root root 35 Aug 20 11:30 kubelet.service -> /etc/systemd/system/kubelet.service
lrwxrwxrwx. 1 root root 37 Dec 26 09:18 lab-clock.service -> /etc/systemd/system/lab-clock.service
lrwxrwxrwx. 1 root root 44 Aug 20 11:30 undo-mount-hacks.service -> /etc/systemd/system/undo-mount-hacks.service
2026-12-26T09:18:01Z started by lab-clock
2026-12-26T09:18:01Z started by lab-manual
```

Los dos están en ejecución ahora, pero solo `lab-clock` tiene un enlace en el directorio `multi-user.target.wants`. Eso es lo que hizo `enable` al crear el enlace.

Ahora reinicia el contenedor del nodo.

```bash
boot_info() {
  echo "PID 1 started: $(node ps -p 1 -o lstart=)"
  echo "boot_id:       $(node cat /proc/sys/kernel/random/boot_id)"
}
boot_info
docker restart "$WORKER"
wait_active lab-clock.service
boot_info
node systemctl is-active lab-clock.service lab-manual.service
node cat /var/log/lab-clock.log
```

```text
PID 1 started: Sat Dec 26 09:17:24 2026
boot_id:       11111111-2222-4333-8444-555555555555
autostart-lab-worker
PID 1 started: Sat Dec 26 09:18:02 2026
boot_id:       11111111-2222-4333-8444-555555555555
active
inactive
2026-12-26T09:18:01Z started by lab-clock
2026-12-26T09:18:01Z started by lab-manual
2026-12-26T09:18:03Z started by lab-clock
```

Solo volvió a ejecutarse `lab-clock`. La tercera línea del registro es la prueba. Los archivos de `lab-manual` siguen ahí, pero no hay ningún enlace que lo invoque, así que está `inactive`.

### Sigue el rastro desde un programa en ejecución

Hasta ahora ya conocías el nombre del servicio. En la práctica, lo primero que ves suele ser un **programa desconocido**. Supongamos que la lista de procesos muestra `sleep infinity`. ¿Qué lo inició? Proporciona un PID a `systemctl status` y te dirá a qué unidad pertenece el proceso.

```bash
node ps -eo pid,ppid,lstart,args | grep -E 'PID|[s]leep infinity'
PID=$(node ps -eo pid,args | awk '/[s]leep infinity/ {print $1; exit}')
node systemctl status "$PID" --no-pager --lines=0
echo ---
node systemctl list-dependencies --reverse --no-pager lab-clock.service
echo ---
node systemctl cat lab-clock.service --no-pager
```

Valores como el PID y la memoria varían en cada ejecución.

```text
    PID    PPID                  STARTED COMMAND
    131       1 Sat Dec 26 09:18:02 2026 sleep infinity
● lab-clock.service - Lab: record the start time (lab-clock)
     Loaded: loaded (/etc/systemd/system/lab-clock.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:18:03 UTC; 1s ago
 Invocation: c72a4e1131e94e2f85fb7200f21825f3
   Main PID: 131 (sleep)
      Tasks: 1 (limit: 22769)
     Memory: 176K (peak: 1.7M)
        CPU: 6ms
     CGroup: /system.slice/lab-clock.service
             └─131 sleep infinity
---
lab-clock.service
● └─multi-user.target
●   └─graphical.target
---
# /etc/systemd/system/lab-clock.service
[Unit]
Description=Lab: record the start time (lab-clock)

[Service]
ExecStart=/usr/local/bin/lab-clock lab-clock

[Install]
WantedBy=multi-user.target
```

1. El proceso se llama `sleep`, pero la unidad es `lab-clock.service`. Al final, el script se reemplazó a sí mismo con `exec sleep`, así que el nombre por sí solo no te lo indica.
2. Quien invoca esta unidad es `multi-user.target`, que a su vez es invocado por `graphical.target`. En este nodo, `default.target` es `graphical.target`, así que ambos se activan durante el arranque.
3. Al leer el archivo de unidad se ve que el ejecutable real es `/usr/local/bin/lab-clock`.

Ya encontraste tanto el archivo de configuración como el ejecutable. En el paso 4 averiguarás de dónde proceden estos dos archivos.

### Reiniciar un contenedor no es reiniciar un servidor

En la salida que aparece justo después del reinicio, la hora de inicio de PID 1 cambió, pero **`boot_id` no cambió**. Reiniciar el contenedor vuelve a ejecutar systemd desde el principio, pero el kernel no vuelve a arrancar.

| | Reiniciar el contenedor del nodo | Reiniciar un servidor |
|---|---|---|
| systemd (PID 1) lee las unidades y vuelve a iniciarlas | Sí | Sí |
| Firmware, cargador de arranque, kernel e initramfs | Se omiten | Se ejecutan |
| `boot_id` | Igual | Nuevo |

Este laboratorio solo muestra la primera fila. En un servidor puedes usar `boot_id` para determinar si algo volvió a ejecutarse después de un reinicio. Aquí no puedes hacerlo.

## Paso 4: ¿La comprobación de paquetes muestra los archivos añadidos?

Define una función que haga dos preguntas sobre cada archivo: **qué paquete lo instaló y si su contenido sigue siendo el mismo**.

```bash
# Ask two questions about each file: which package put it here, and is the content still the same?
origin() {
  docker exec -i "$WORKER" bash -s -- "$@" <<'EOF'
for path in "$@"; do
  real=$(realpath "$path")
  if owner=$(dpkg -S "$real" 2>/dev/null); then
    package=${owner%%: *}
    if dpkg -V "$package" | grep -q "^..5.* $real\$"; then state=CHANGED; else state="no change found"; fi
    echo "$path -> package $package, $state"
  else
    echo "$path -> no package"
  fi
done
EOF
}
origin /etc/systemd/system/lab-clock.service /usr/local/bin/lab-clock
origin /etc/systemd/system/kubelet.service /usr/bin/kubelet
origin /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles
```

```text
/etc/systemd/system/lab-clock.service -> no package
/usr/local/bin/lab-clock -> no package
/etc/systemd/system/kubelet.service -> no package
/usr/bin/kubelet -> no package
/usr/lib/systemd/system/systemd-tmpfiles-clean.service -> package systemd, no change found
/usr/bin/systemd-tmpfiles -> package systemd, no change found
```

Las respuestas para `lab-clock` y kubelet son **idénticas**. Acabas de añadir uno hace un momento, y el otro es un programa normal que venía con la imagen. Los registros de paquetes no permiten distinguirlos.

`dpkg -V` compara los archivos de todos los paquetes instalados con sus registros. ¿Aparecerá el servicio que añadiste?

```bash
# "missing" lines are files this slim image left out on purpose, such as manuals.
node dpkg -V > "$LAB_DIR/verify.txt"
echo "exit code: $?"
grep -c '^missing' "$LAB_DIR/verify.txt"
grep -v '^missing' "$LAB_DIR/verify.txt"
grep -c lab-clock "$LAB_DIR/verify.txt"
```

```text
exit code: 0
5446
??5?????? c /etc/systemd/journald.conf
0
```

- El último `0` es la cantidad de líneas que mencionan `lab-clock`. **Los archivos recién añadidos no aparecen en la comprobación.**
- Las 5.446 líneas `missing` corresponden a manuales, traducciones y archivos similares que esta imagen omite para ahorrar espacio. Son normales en esta imagen, así que en los pasos posteriores se filtran. En un servidor común, `missing` significa que falta un archivo que debería estar ahí, así que investígalo en vez de filtrarlo.
- El `5` de `journald.conf` significa que la huella de su contenido difiere de la registrada, y `c` indica que el paquete registró el archivo como archivo de configuración. kind lo modificó al crear la imagen, así que esto también es normal.
- Hay diferencias, pero el **código de salida es 0**. No confíes en el código de salida de `dpkg -V` en tus scripts.

## Paso 5: ¿Qué ocurre si modificas un archivo de un paquete?

Ahora haz lo contrario y toca archivos instalados por un paquete. Añade un comentario al archivo de unidad del servicio, agrega una línea vacía al final del ejecutable y cambia únicamente los permisos del archivo del temporizador. Nada de esto afecta su funcionamiento.

```bash
node sh -c 'echo "# edited in the lab" >> /usr/lib/systemd/system/systemd-tmpfiles-clean.service'
node sh -c 'echo >> /usr/bin/systemd-tmpfiles'
node chmod 600 /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
node dpkg -V systemd | grep -v '^missing'
origin /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles \
  /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
```

```text
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
/usr/lib/systemd/system/systemd-tmpfiles-clean.service -> package systemd, CHANGED
/usr/bin/systemd-tmpfiles -> package systemd, CHANGED
/usr/lib/systemd/system/systemd-tmpfiles-clean.timer -> package systemd, no change found
```

Aparecen los dos archivos cuyo contenido cambió. **El temporizador, cuyos permisos cambiaron, no aparece.** Un `?` significa que no se realizó la comprobación. Actualmente, dpkg solo compara la huella (md5) del contenido.

### Cambiar el comportamiento sin modificar archivos: extender y sobrescribir

Puedes cambiar el comportamiento sin tocar los archivos del paquete. Coloca un fragmento en `/etc` y copia la unidad del temporizador a `/etc`.

```bash
node mkdir /etc/systemd/system/systemd-tmpfiles-clean.service.d
docker exec -i "$WORKER" sh -c 'cat > /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf' <<'EOF'
[Service]
ExecStartPost=/bin/sh -c 'echo "$(date -u +%%FT%%TZ) started by drop-in" >> /var/log/lab-clock.log'
EOF
node cp /usr/lib/systemd/system/systemd-tmpfiles-clean.timer /etc/systemd/system/
node systemctl daemon-reload
parts systemd-tmpfiles-clean.timer
echo ---
parts systemd-tmpfiles-clean.service
echo ---
node systemctl start systemd-tmpfiles-clean.service
node tail -n 1 /var/log/lab-clock.log
node dpkg -V systemd | grep -v '^missing'
```

```text
FragmentPath=/etc/systemd/system/systemd-tmpfiles-clean.timer
DropInPaths=
---
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.service
DropInPaths=/etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
ExecStart: systemd-tmpfiles --clean
ExecStartPost: /bin/sh -c echo "$(date -u +%FT%TZ) started by drop-in" >> /var/log/lab-clock.log
---
2026-12-26T09:18:08Z started by drop-in
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
```

- El `FragmentPath` del temporizador pasó a estar en `/etc`. Ya no se lee el archivo original de `/usr/lib`.
- El servicio sigue usando el archivo de unidad de `/usr/lib`, pero el `ExecStartPost` añadido por el fragmento sí se ejecutó.
- La salida de `dpkg -V` es **igual que antes**, porque ambos archivos son adiciones nuevas.

Consulta a systemd y estos cambios serán visibles.

```bash
node systemd-delta --no-pager --diff=false systemd/system | grep tmpfiles-clean
origin /etc/systemd/system/systemd-tmpfiles-clean.timer \
  /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf /bin/sh
```

```text
[OVERRIDDEN] /etc/systemd/system/systemd-tmpfiles-clean.timer → /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
[EXTENDED]   /usr/lib/systemd/system/systemd-tmpfiles-clean.service → /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
/etc/systemd/system/systemd-tmpfiles-clean.timer -> no package
/etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf -> no package
/bin/sh -> package dash, no change found
```

`[OVERRIDDEN]` marca un archivo oculto y `[EXTENDED]`, un fragmento añadido. Fíjate también en la última línea. El primer programa que invoca el fragmento, `/bin/sh`, es un archivo normal del paquete `dash`. **Si solo hubieras preguntado por el ejecutable, la respuesta habría sido «no hay ningún problema».** También tienes que revisar el archivo de configuración y lo que se le pasa al shell.

## Paso 6: ¿Qué ocurre si se reemplaza el nodo?

Inicia un DaemonSet y comprueba si contiene systemd.

```bash
kubectl apply -f - <<'EOF'
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: lab-agent
spec:
  selector:
    matchLabels: {app: lab-agent}
  template:
    metadata:
      labels: {app: lab-agent}
    spec:
      terminationGracePeriodSeconds: 1
      containers:
        - name: agent
          image: public.ecr.aws/docker/library/debian:trixie-slim
          command: ["sleep", "infinity"]
EOF
kubectl rollout status daemonset/lab-agent --timeout=120s
kubectl exec daemonset/lab-agent -- sh -c 'echo "PID 1: $(cat /proc/1/comm)"; command -v systemctl || echo "no systemctl"'
kubectl get pods -l app=lab-agent -o wide
```

Esta es la última parte de la salida esperada.

```text
daemon set "lab-agent" successfully rolled out
PID 1: sleep
no systemctl
NAME              READY   STATUS    RESTARTS   AGE   IP           NODE                   NOMINATED NODE   READINESS GATES
lab-agent-zw6bw   1/1     Running   0          4s    10.244.1.2   autostart-lab-worker   <none>           <none>
```

PID 1 de este contenedor es `sleep`, no systemd. El método que usaste en el nodo no puede decirte quién inició este Pod. La configuración que lo inició no es un archivo del nodo, sino el DaemonSet del clúster.

Ahora elimina el nodo worker, crea uno nuevo a partir de la misma imagen y únelo al clúster. En un clúster real, esto lo haría un grupo de nodos o un escalador automático. Las opciones de `docker run` siguen las que kind usa para crear un nodo. Esta no es una función oficial de kind, así que puede que no funcione con otras versiones.

```bash
kubectl delete node "$WORKER"
docker rm -f -v "$WORKER"

WORKER=autostart-lab-worker2
docker run -d --name "$WORKER" --hostname "$WORKER" \
  --label io.x-k8s.kind.cluster=autostart-lab --label io.x-k8s.kind.role=worker \
  --privileged --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
  --cgroupns=private --network kind --tmpfs /tmp --tmpfs /run --volume /var \
  --volume /lib/modules:/lib/modules:ro "$NODE_IMAGE"
wait_active containerd.service

JOIN=$(docker exec autostart-lab-control-plane kubeadm token create --print-join-command)
node $JOIN --ignore-preflight-errors=all > "$LAB_DIR/join.log" 2>&1
kubectl wait --for=create "node/$WORKER" --timeout=60s
kubectl wait --for=condition=Ready "node/$WORKER" --timeout=120s
kubectl rollout status daemonset/lab-agent --timeout=120s
```

Estas son las líneas que debes comprobar en la salida esperada.

```text
node/autostart-lab-worker2 condition met
node/autostart-lab-worker2 condition met
daemon set "lab-agent" successfully rolled out
```

Comprueba qué tiene el nodo nuevo.

```bash
kubectl get pods -l app=lab-agent -o wide --field-selector "spec.nodeName=$WORKER"
node ls /etc/systemd/system/lab-clock.service /usr/local/bin/lab-clock
node systemctl is-active kubelet.service
```

```text
NAME              READY   STATUS    RESTARTS   AGE   IP           NODE                    NOMINATED NODE   READINESS GATES
lab-agent-z9d5r   1/1     Running   0          4s    10.244.2.2   autostart-lab-worker2   <none>           <none>
ls: cannot access '/etc/systemd/system/lab-clock.service': No such file or directory
ls: cannot access '/usr/local/bin/lab-clock': No such file or directory
active
```

| | En el nodo nuevo | Motivo |
|---|---|---|
| `lab-clock` | Ya no está | Solo existía en el disco del nodo anterior |
| `kubelet` | Está presente | Forma parte de la imagen del nodo |
| Pod `lab-agent` | Vuelve a ejecutarse | El DaemonSet almacenado en el clúster también lo creó en el nodo nuevo |

**Tras reemplazar un nodo, vuelve a aparecer aquello cuya configuración está fuera del nodo.**

## Paso 7: Haz las mismas preguntas a rpm

En los servidores que usan rpm, como Amazon Linux 2023, los comandos y las respuestas varían un poco. Comprobar paquetes no requiere systemd, así que esta vez usarás un contenedor normal **sin privilegios**. Instala el paquete `cronie`, que contiene cron, y haz las consultas.

```bash
docker run -d --name autostart-lab-rpm public.ecr.aws/amazonlinux/amazonlinux:2023 sleep infinity
rpm_box() { docker exec autostart-lab-rpm "$@"; }
rpm_box dnf -q -y install cronie > "$LAB_DIR/dnf.log" 2>&1
UNIT=/usr/lib/systemd/system/crond.service
rpm_box rpm -qf "$UNIT" /usr/sbin/crond /bin/bash
rpm_box rpm -V cronie
echo "exit code: $?"
```

Esta es la salida esperada después del ID del contenedor.

```text
cronie-1.5.7-1.amzn2023.0.2.aarch64
cronie-1.5.7-1.amzn2023.0.2.aarch64
bash-5.2.15-1.amzn2023.0.2.aarch64
exit code: 0
```

rpm respondió para las tres rutas, incluida `/bin/bash`. Si no hay ningún problema, `rpm -V` no muestra nada.

Cambia el contenido del archivo de unidad, cambia únicamente los permisos del ejecutable y añade una unidad nueva.

```bash
rpm_box sh -c "echo '# edited in the lab' >> $UNIT"
rpm_box chmod 600 /usr/sbin/crond
rpm_box sh -c 'echo "# added in the lab" > /usr/lib/systemd/system/lab-clock.service'
rpm_box rpm -V cronie
echo "exit code: $?"
rpm_box rpm -qf /usr/lib/systemd/system/lab-clock.service
```

```text
S.5....T.    /lib/systemd/system/crond.service
.M.......    /usr/sbin/crond
exit code: 1
file /usr/lib/systemd/system/lab-clock.service is not owned by any package
```

Editaste `/usr/lib/systemd/system/crond.service`, pero la salida indica `/lib/systemd/system/crond.service`. `rpm -V` imprime **la ruta registrada en el paquete**, y en este caso `/lib` es un enlace a `/usr/lib`. Cuando busques una ruta en la salida, resuelve los enlaces de ambas rutas antes de compararlas.

| | dpkg (pasos 4 y 5) | rpm (paso 7) |
|---|---|---|
| Archivo recién añadido | No aparece en la comprobación | No aparece en la comprobación |
| Archivo cuyo contenido cambió | Marcado con `5` | Marcado con `S` (tamaño), `5` (huella), `T` (hora) |
| Archivo cuyos permisos son lo único que cambió | No aparece | Marcado con `M` |
| Código de salida cuando hay diferencias | 0 | 1 |
| Consultar el paquete propietario | `dpkg -S`, después de resolver la ruta | `rpm -qf` |

La primera fila es igual en ambas herramientas. **`-V` no puede encontrar un archivo que no figure en los registros. Tienes que consultar quién es el propietario de cada archivo.**

## Paso 8: cron y unidades de usuario (opcional)

Hasta ahora, todas las entradas eran unidades del sistema. Ahora crearás dos que pasarían inadvertidas si solo consultaras la lista de unidades. Un nodo de kind no tiene cron, y su gestor de inicio de sesión (`systemd-logind`) no está en ejecución, así que instálalos e inícialos en el nodo nuevo del paso 6.

Primero, cron. Añade un trabajo que ejecute `sleep 45` cada minuto y luego consulta la unidad de ese proceso.

```bash
node sh -c 'apt-get -qq update && DEBIAN_FRONTEND=noninteractive apt-get -qq install -y --no-install-recommends cron libpam-systemd' > "$LAB_DIR/apt.log" 2>&1
node systemctl start cron.service systemd-logind.service
echo '* * * * * root exec sleep 45' | docker exec -i "$WORKER" sh -c 'cat > /etc/cron.d/lab-cron'
# cron runs this job at the start of every minute, so wait up to 90 seconds.
for _ in $(seq 90); do PID=$(node pgrep -xf 'sleep 45') && break; sleep 1; done
node systemctl status "$PID" --no-pager --lines=0
echo ---
node dpkg -S /usr/sbin/cron
node dpkg -S /etc/cron.d/lab-cron
```

```text
● cron.service - Regular background program processing daemon
     Loaded: loaded (/usr/lib/systemd/system/cron.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:19:00 UTC; 1min 1s ago
 Invocation: 4128ded07a974543acf079aa30af30cd
       Docs: man:cron(8)
   Main PID: 1064 (cron)
      Tasks: 3 (limit: 22769)
     Memory: 1M (peak: 1.7M)
        CPU: 12ms
     CGroup: /system.slice/cron.service
             ├─1064 /usr/sbin/cron -f
             ├─1424 /usr/sbin/CRON -f
             └─1426 sleep 45
---
cron: /usr/sbin/cron
dpkg-query: no path found matching pattern /etc/cron.d/lab-cron
```

La unidad es `cron.service`, un programa normal del paquete `cron`. Pero el comando `sleep 45` está escrito en **`/etc/cron.d/lab-cron`, que no pertenece a ningún paquete**. Si te detienes en la unidad, no lo encontrarás.

A continuación, una unidad que pertenece a un usuario normal. Crea `labuser` y coloca una unidad y su enlace de habilitación en el directorio personal. Así se hace manualmente lo que hace `systemctl --user enable`. Después, activa el modo linger.

```bash
node useradd -m labuser
node mkdir -p /home/labuser/.config/systemd/user/default.target.wants
docker exec -i "$WORKER" sh -c 'cat > /home/labuser/.config/systemd/user/lab-user.service' <<'EOF'
[Unit]
Description=Lab: a user service

[Service]
ExecStart=/usr/bin/sleep infinity

[Install]
WantedBy=default.target
EOF
node ln -s ../lab-user.service /home/labuser/.config/systemd/user/default.target.wants/
echo "linger off: $(node pgrep -u labuser -xf '/usr/bin/sleep infinity' || echo 'not running')"
node loginctl enable-linger labuser
for _ in $(seq 30); do PID=$(node pgrep -u labuser -xf '/usr/bin/sleep infinity') && break; sleep 1; done
echo "linger on:  running, PID $PID"
node loginctl list-users --no-pager
echo ---
node systemctl status "$PID" --no-pager --lines=0
echo ---
node systemctl list-unit-files --no-pager 'lab-*'
node ls /var/lib/systemd/linger
node find /home -path '*/systemd/user/*' -name '*.service'
```

```text
linger off: not running
linger on:  running, PID 1506
 UID USER    LINGER STATE
1000 labuser yes    lingering

1 users listed.
---
● user@1000.service - User Manager for UID 1000
     Loaded: loaded (/usr/lib/systemd/system/user@.service; static)
    Drop-In: /usr/lib/systemd/system/user@.service.d
             └─10-login-barrier.conf
     Active: active (running) since Sat 2026-12-26 09:20:02 UTC; 1s ago
 Invocation: dd3e90297176417696158c6bb4ebbedc
       Docs: man:user@.service(5)
   Main PID: 1493 (systemd)
     Status: "Ready."
      Tasks: 3
     Memory: 4.5M (peak: 8.5M)
        CPU: 43ms
     CGroup: /user.slice/user-1000.slice/user@1000.service
             ├─app.slice
             │ └─lab-user.service
             │   └─1506 /usr/bin/sleep infinity
             └─init.scope
               ├─1493 /usr/lib/systemd/systemd --user
               └─1495 "(sd-pam)"
---
UNIT FILE STATE PRESET

0 unit files listed.
labuser
/home/labuser/.config/systemd/user/default.target.wants/lab-user.service
/home/labuser/.config/systemd/user/lab-user.service
```

- El servicio se inició **sin que hubiera una sesión de inicio de sesión** al activar linger. `lingering` en `STATE` significa que el usuario no tiene una sesión de inicio de sesión y que está presente únicamente gracias a linger. Activar linger inicia inmediatamente el systemd de ese usuario y, a partir del siguiente arranque, hace que se inicie durante el arranque.
- `systemctl status` solo llega hasta `user@1000.service`. `lab-user.service` aparece debajo, en `CGroup`.
- Hiciste la consulta como root y aun así obtuviste **0** unidades `lab-*`. Las unidades de otros usuarios no aparecen en la lista de unidades del sistema. Puedes encontrarlas revisando los archivos del directorio linger y de los directorios personales, como hacen los dos últimos comandos.

## Limpieza

Elimina únicamente el clúster, el contenedor y los archivos creados por este laboratorio. El nodo añadido tiene las etiquetas de kind, por lo que se elimina junto con el clúster.

```bash
kind delete cluster --name autostart-lab
docker rm -f -v autostart-lab-rpm
rm -f -- "${LAB_DIR:?}"/{kubeconfig,kind.yaml,verify.txt,join.log,dnf.log,apt.log}
rmdir -- "${LAB_DIR:?}"
unset KUBECONFIG LAB_DIR NODE_IMAGE WORKER PID JOIN UNIT
unset -f node wait_active parts boot_info origin rpm_box
docker ps -a --filter name=autostart-lab --format '{{.Names}}'
```

```text
Deleting cluster "autostart-lab" ...
Deleted nodes: ["autostart-lab-worker2" "autostart-lab-control-plane"]
autostart-lab-rpm
```

El último `docker ps` muestra los nombres de los contenedores del laboratorio que **quedan**, así que, si la limpieza se completa correctamente, no aparecerá nada. Puedes cerrar esta terminal. No se eliminaron la imagen del nodo de kind, las imágenes de Debian y Amazon Linux ni la red Docker `kind`, ya que podrían estar usándose para otras tareas. Si no necesitas las imágenes, compruébalo con `docker image ls` y elimínalas tú mismo.

## Resume los resultados

Completa los espacios en blanco con tus resultados.

| Archivo | ¿A qué paquete pertenece? | ¿Lo muestra `dpkg -V`? | ¿Se ejecuta después del reinicio? |
|---|---|---|---|
| `kubelet.service` y `/usr/bin/kubelet` | | | |
| `lab-clock.service` y su script | | | |
| `lab-manual.service` | | | |
| `systemd-tmpfiles-clean.service` con el comentario añadido | | | (lo invoca el temporizador) |
| El fragmento `lab.conf` | | | (cuando se ejecuta el servicio) |

<details>
<summary>Mostrar una respuesta de ejemplo</summary>

| Archivo | ¿A qué paquete pertenece? | ¿Lo muestra `dpkg -V`? | ¿Se ejecuta después del reinicio? |
|---|---|---|---|
| `kubelet.service` y `/usr/bin/kubelet` | Ninguno (proceden de la imagen de kind) | No | Sí |
| `lab-clock.service` y su script | Ninguno (los añadiste tú) | No | Sí |
| `lab-manual.service` | Ninguno (lo añadiste tú) | No | No |
| `systemd-tmpfiles-clean.service` con el comentario añadido | `systemd` | Sí | (lo invoca el temporizador) |
| El fragmento `lab.conf` | Ninguno (lo añadiste tú) | No | (cuando se ejecuta el servicio) |

</details>

## Alcance de la verificación

El 26 de diciembre de 2026, extrajimos los 22 bloques `bash` de este documento, los ejecutamos sin cambios de principio a fin en el entorno indicado y copiamos la salida. El único valor sustituido es `boot_id`. No ejecutamos el laboratorio en x86_64, macOS ni Windows.

El paso 8 solo muestra el momento en que se activa linger. Las [mediciones de la publicación del blog](https://blog.atomai.click/unpackaged-autostart-services/#survive) (en coreano) abarcan reinicios reales, inicios de sesión y cierres de sesión en servidores.

## Próximos pasos

- [Cuestionario sobre los principios del inicio automático de systemd y el origen de los archivos](../../quizzes/basics/07-systemd-autostart-file-origin-quiz.md)
- Para ver un script que comprueba tus propios servidores y saber qué hacer antes de eliminar una entrada desconocida, consulta [cómo comprobarlo](https://blog.atomai.click/unpackaged-autostart-services/#check) y [el orden de respuesta](https://blog.atomai.click/unpackaged-autostart-services/#found) en la publicación del blog (en coreano).
