# Laboratorio sobre el kernel instalado y el que está en ejecución

> **Dificultad**: Principiante (la parte opcional es de nivel intermedio)
> **Tiempo estimado**: 15 minutos para la parte obligatoria, 20 minutos para la parte opcional (principalmente de espera)
> **Verificado con**: Docker Engine 25.0.16, kind v0.33.0 (Kubernetes v1.37.0), kubectl v1.36.2, Linux arm64
> **Última actualización**: 25 de diciembre de 2026

## Objetivos de aprendizaje

- Sustituir el archivo de un programa en ejecución y comprobar en `/proc/<PID>/exe` que el proceso antiguo no cambia.
- Usar `uname -r` y `boot_id` para confirmar que los contenedores y Pods con distintas imágenes comparten el kernel en ejecución del nodo.
- Confirmar que desplegar una imagen nueva deja el `kernelVersion` del nodo tal como estaba.
- (Opcional) En una VM desechable, comparar el estado antes de una actualización del kernel, después de ella y después de reiniciar.

[Principios de los kernels instalados y en ejecución](../../kernel/06-installed-vs-running-kernel.md) explica el motivo de cada resultado.

## Qué no cambia este laboratorio

No cambia el kernel, los paquetes ni la configuración de arranque de tu equipo, y tampoco lo reinicia. La actualización del kernel solo ocurre en una VM que se ejecuta dentro de un contenedor. Tampoco se modifica tu `~/.kube/config` habitual.

## Requisitos previos

- [ ] Docker en ejecución, [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0 y kubectl v1.36 o posterior
- [ ] bash. Ejecuta los comandos en orden en **una sola terminal recién abierta**. Comparten variables y funciones del shell, así que no cambies de terminal a mitad del proceso. Una terminal nueva no tiene el `KUBECONFIG` dedicado, por lo que `kubectl` enviaría los comandos a tu clúster habitual.
- [ ] Acceso a Internet
- [ ] La parte opcional también requiere 6 GB de espacio libre en disco y 3 GB de memoria libre.

::: tip Docker Desktop en macOS y Windows
Docker Desktop [ejecuta contenedores dentro de una VM de Linux](https://docs.docker.com/desktop/features/vmm/). Por lo tanto, el kernel que muestra un contenedor es **el kernel de Linux de esa VM**, no el kernel de macOS o Windows. Cuando este documento diga «el kernel del host», interprétalo como el kernel de esa VM. No ejecutamos este laboratorio en macOS ni en Windows.
:::

**Valores en la salida esperada.** En los pasos 2 a 6, la versión del kernel del host se sustituye por `6.12.0-example` y el ID de arranque por `11111111-2222-4333-8444-555555555555`. Así se mantienen privados los valores del equipo utilizado para la verificación, y los valores iguales se sustituyeron por el mismo ejemplo. En tu pantalla aparecerán otros valores. **Compara si son iguales**, no los valores en sí.

## Paso 0: Preparación

Crea un directorio y un kubeconfig dedicados y, después, inicia un clúster pequeño.

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/kernel-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
DEBIAN=public.ecr.aws/docker/library/debian:trixie-slim
ALPINE=public.ecr.aws/docker/library/alpine:3.22
kind create cluster --name kernel-lab --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
kubectl get nodes
```

Esta es la salida esperada del último comando. Continúa cuando indique `Ready`.

```text
NAME                       STATUS   ROLES           AGE   VERSION
kernel-lab-control-plane   Ready    control-plane   21s   v1.37.0
```

## Paso 1: Sustituir el archivo de un programa en ejecución

Antes de examinar el kernel, hazte la misma pregunta sobre un programa común. **Si sustituyes un archivo por otro nuevo, ¿también cambia el programa que ya está en ejecución?**

El programa de práctica es una copia de `sleep`. Para distinguir las versiones, se añade `v1` al final del archivo. El texto adicional no afecta a la ejecución.

```bash
docker run -d --name kernel-lab-app "$DEBIAN" sleep infinity
in_app() { docker exec kernel-lab-app sh -c "$1"; }

in_app 'mkdir /lab && cp /bin/sleep /lab/app && echo v1 >> /lab/app'
docker exec -d kernel-lab-app /lab/app infinity
sleep 1

# Compare the file on disk with the file the running process was started from.
show_app() {
  in_app 'pid=$(pidof app)
    echo "disk:    $(tail -c 3 /lab/app)  inode=$(stat -c %i /lab/app)"
    echo "process: $(tail -c 3 /proc/$pid/exe)  inode=$(stat -L -c %i /proc/$pid/exe)  pid=$pid"
    echo "exe ->   $(readlink /proc/$pid/exe)"'
}
show_app
```

Esta es la última parte de la salida esperada. El inodo y el PID serán distintos en cada ejecución.

```text
disk:    v1  inode=59758327
process: v1  inode=59758327  pid=15
exe ->   /lab/app
```

`/proc/<PID>/exe` apunta al archivo que está ejecutando el proceso. Por ahora, es el mismo inodo que el archivo en disco.

Ahora sustituye el archivo como lo haría un gestor de paquetes: escribe un archivo nuevo por separado y, después, cámbiale el nombre para colocarlo en su sitio.

```bash
in_app 'cp /bin/sleep /lab/app.new && echo v2 >> /lab/app.new && mv /lab/app.new /lab/app'
show_app
```

```text
disk:    v2  inode=59758328
process: v1  inode=59758327  pid=15
exe ->   /lab/app (deleted)
```

El disco contiene `v2`, pero el proceso tiene `v1`. El PID no ha cambiado, así que sigue siendo el mismo proceso. `(deleted)` significa que el **nombre** del archivo que está ejecutando el proceso ya no está en el disco. El proceso sigue conservando el archivo, por lo que aún se puede leer su contenido.

Reinicia el programa.

```bash
in_app 'kill $(pidof app)'
docker exec -d kernel-lab-app /lab/app infinity
sleep 1
show_app
```

```text
disk:    v2  inode=59758328
process: v2  inode=59758328  pid=60
exe ->   /lab/app
```

El nuevo proceso volvió a abrir la ruta y se inició como `v2`. Al igual que con el kernel, **cambiar el archivo y cambiar lo que está en ejecución son acciones distintas**. La diferencia es que, para reiniciar el kernel, hay que reiniciar el sistema.

## Paso 2: El kernel en contenedores con distintas imágenes

El contenedor Debian ya está en ejecución desde el paso 1. Inicia también un contenedor Alpine y hazles a ambos las mismas tres preguntas.

```bash
docker run -d --name kernel-lab-alpine "$ALPINE" sleep infinity
ask='grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
for c in kernel-lab-app kernel-lab-alpine; do
  echo "== $c"
  docker exec "$c" sh -c "$ask"
done
```

Esta es la parte final de la salida esperada.

```text
== kernel-lab-app
PRETTY_NAME="Debian GNU/Linux 13 (trixie)"
6.12.0-example
11111111-2222-4333-8444-555555555555
== kernel-lab-alpine
PRETTY_NAME="Alpine Linux v3.22"
6.12.0-example
11111111-2222-4333-8444-555555555555
```

Los nombres de las distribuciones son distintos, mientras que la versión del kernel y el ID de arranque son iguales. `boot_id` es un valor aleatorio que no cambia después del arranque, así que los valores iguales significan **el mismo kernel desde el mismo arranque**.

¿Las imágenes contienen siquiera un archivo de kernel?

```bash
for c in kernel-lab-app kernel-lab-alpine; do
  echo "$c: $(docker exec "$c" sh -c 'ls /boot 2>/dev/null | wc -l') files in /boot"
done
```

```text
kernel-lab-app: 0 files in /boot
kernel-lab-alpine: 0 files in /boot
```

`/boot` está vacío en ambas imágenes. `uname -r` sigue dando una respuesta porque no busca ningún archivo: consulta el kernel en ejecución.

## Paso 3: `kernelVersion` del nodo y `uname -r` en un Pod

Inicia un Pod y consulta los valores desde cada lugar para verlos uno al lado del otro.

```bash
kubectl create deployment web --image="$ALPINE" -- sleep infinity
kubectl rollout status deployment/web --timeout=120s

show_kernels() {
  echo "node API: $(kubectl get nodes -o jsonpath='{.items[0].status.nodeInfo.kernelVersion}  {.items[0].status.nodeInfo.bootID}')"
  echo "node OS:  $(kubectl get nodes -o jsonpath='{.items[0].status.nodeInfo.osImage}')"
  echo "in Pod:   $(kubectl exec deploy/web -- sh -c 'echo "$(uname -r)  $(cat /proc/sys/kernel/random/boot_id)"')"
  echo "Pod OS:   $(kubectl exec deploy/web -- sh -c '. /etc/os-release; echo "$PRETTY_NAME"')"
}
show_kernels
```

```text
node API: 6.12.0-example  11111111-2222-4333-8444-555555555555
node OS:  Debian GNU/Linux 13 (trixie)
in Pod:   6.12.0-example  11111111-2222-4333-8444-555555555555
Pod OS:   Alpine Linux v3.22
```

`node API` es lo que informó kubelet e `in Pod` es lo que consultamos directamente dentro del Pod. La versión del kernel y el ID de arranque son iguales y también coinciden con los de los dos contenedores del paso 2. Un nodo kind es un contenedor Docker, así que el nodo y el Pod terminan usando un mismo kernel. En un clúster cuyos nodos sean servidores físicos, cada nodo tiene su propio kernel.

`node OS` es el nombre de la distribución leído desde `/etc/os-release` en la imagen del nodo. **No es el nombre del kernel.**

## Paso 4: Desplegar una imagen nueva

Cambia la imagen de la aplicación de Alpine a Debian y aplícala. Se detiene durante unos 30 segundos mientras termina el Pod antiguo.

```bash
kubectl set image deployment/web alpine="$DEBIAN"
kubectl rollout status deployment/web --timeout=120s
kubectl wait --for=delete pod --timeout=90s \
  -l "app=web,pod-template-hash=$(kubectl get rs -l app=web -o jsonpath='{.items[?(@.spec.replicas==0)].metadata.labels.pod-template-hash}')"
show_kernels
```

Esta es la parte final de la salida esperada.

```text
node API: 6.12.0-example  11111111-2222-4333-8444-555555555555
node OS:  Debian GNU/Linux 13 (trixie)
in Pod:   6.12.0-example  11111111-2222-4333-8444-555555555555
Pod OS:   Debian GNU/Linux 13 (trixie)
```

Solo cambió `Pod OS`. La versión del kernel y el ID de arranque del nodo son los mismos que antes. Por muy nueva que sea la imagen, el kernel no cambia **a menos que reinicies o sustituyas el nodo**.

Aquí termina la parte obligatoria. Si vas a saltarte la parte opcional, ve a [Limpieza](#clean-up).

## Opcional: Actualizar el kernel en una VM desechable

Hasta ahora has visto que el kernel **no** cambia. Ahora cámbialo de verdad, en una VM que se ejecuta dentro de un contenedor, no en tu equipo.

```text
Your computer (or the Docker Desktop VM)
└─ container kernel-lab-vm      ← shares the host's kernel
   └─ QEMU
      └─ Amazon Linux 2023 VM   ← boots its own kernel; only this is updated and rebooted
```

QEMU emula la CPU por software, así que no necesitas funciones de virtualización como KVM, pero es **lento**. Se descargará una imagen de VM de unos 2 GB y algunos paquetes Debian. En cada paso se indica cuánto tardó en el equipo utilizado para la verificación (16 vCPU).

Para hacer la comparación, esta VM comienza con **un kernel antiguo al que le falta una corrección de seguridad**. No se puede acceder a ningún puerto desde fuera del contenedor. No guardes secretos ni otros datos de trabajo en ella y elimínala cuando termines.

### Paso 5: Preparar la VM

Crea los scripts que inician la VM y la imagen del contenedor. No necesitas entender cada línea. Crean una clave de inicio de sesión e inician una VM desde la imagen de disco descargada.

```bash
mkdir "$LAB_DIR/vm"
cat > "$LAB_DIR/vm/get-image" <<'EOF'
#!/bin/sh
# Download the Amazon Linux 2023 VM image for this CPU and verify its checksum.
set -eu
cd /vm
base=https://cdn.amazonlinux.com/al2023/os-images/2023.12.20261217.0
case $(uname -m) in
  aarch64) dir=kvm-arm64 arch=arm64 sum=df90d03b8a05c7373d50e69c4055094b88f0a6e1048e88f18e6862a969ce3042 ;;
  x86_64)  dir=kvm arch=x86_64 sum=e44b6391f224d7bf1fe03193a73ac3c913bbab127942edb2b3944b040e341762 ;;
esac
curl -fsS --retry 3 -o disk.qcow2 "$base/$dir/al2023-kvm-2023.12.20261217.0-kernel-6.1-$arch.xfs.gpt.qcow2"
echo "$sum  disk.qcow2" | sha256sum -c -
EOF
cat > "$LAB_DIR/vm/start-vm" <<'EOF'
#!/bin/sh
# Create a login key, hand it to the VM through cloud-init, then boot the VM.
set -eu
cd /vm
ssh-keygen -q -t ed25519 -N '' -f key
echo 'local-hostname: kernel-lab' > meta-data
cat > user-data <<CLOUD
#cloud-config
users:
  - name: ec2-user
    sudo: ALL=(ALL) NOPASSWD:ALL
    ssh_authorized_keys: ["$(cat key.pub)"]
CLOUD
genisoimage -quiet -output seed.iso -volid cidata -joliet -rock user-data meta-data
case $(uname -m) in
  aarch64)
    cp /usr/share/AAVMF/AAVMF_VARS.fd vars.fd
    set -- qemu-system-aarch64 -machine virt -cpu max,pauth-impdef=on \
      -drive if=pflash,format=raw,readonly=on,file=/usr/share/AAVMF/AAVMF_CODE.no-secboot.fd \
      -drive if=pflash,format=raw,file=vars.fd ;;
  x86_64)
    set -- qemu-system-x86_64 -machine q35 -cpu max ;;
esac
exec "$@" -accel tcg,thread=multi -smp 4 -m 2048 -display none -serial file:console.log \
  -device virtio-rng-pci \
  -drive if=virtio,format=qcow2,file=disk.qcow2 \
  -drive if=virtio,format=raw,readonly=on,file=seed.iso \
  -nic user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:2222-:22
EOF
cat > "$LAB_DIR/vm/in-vm" <<'EOF'
#!/bin/sh
# Run one command inside the VM over SSH.
exec ssh -q -i /vm/key -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
  -o ConnectTimeout=5 -o ServerAliveInterval=30 ec2-user@127.0.0.1 "$@"
EOF
cat > "$LAB_DIR/vm/Dockerfile" <<'EOF'
FROM public.ecr.aws/docker/library/debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl genisoimage openssh-client qemu-efi-aarch64 \
      qemu-system-arm qemu-system-x86 && rm -rf /var/lib/apt/lists/* && mkdir /vm
COPY --chmod=755 get-image start-vm in-vm /usr/local/bin/
CMD ["sleep", "infinity"]
EOF
docker build -q -t kernel-lab-vm "$LAB_DIR/vm"
docker run -d --name kernel-lab-vm kernel-lab-vm
docker exec kernel-lab-vm get-image
```

El último comando no muestra nada mientras descarga 2 GB. Cuando termine, aparecerá lo siguiente.

```text
disk.qcow2: OK
```

Inicia la VM y espera hasta que puedas iniciar sesión. En la verificación tardó aproximadamente un minuto.

```bash
vm() { docker exec kernel-lab-vm in-vm "$@"; }

# Wait until the VM answers with a boot_id different from the one given.
wait_boot() {
  local start=$SECONDS id
  while [ $((SECONDS - start)) -lt 900 ]; do
    if id=$(vm cat /proc/sys/kernel/random/boot_id) && [ -n "$id" ] && [ "$id" != "$1" ]; then
      echo "VM is up after $((SECONDS - start))s"
      return 0
    fi
    sleep 3
  done
  echo "VM did not answer: docker exec kernel-lab-vm tail /vm/console.log" >&2
  return 1
}

docker exec -d kernel-lab-vm start-vm
wait_boot none
```

```text
VM is up after 65s
```

### Paso 6: Antes de la actualización, después de ella y después de reiniciar

Define una función que consulte cuatro cosas a la vez.

```bash
show_vm() {
  vm 'echo "installed: $(rpm -q kernel | xargs)"
    echo "next boot: $(sudo grubby --default-kernel)"
    echo "running:   $(uname -r)"
    echo "boot_id:   $(cat /proc/sys/kernel/random/boot_id)"'
}
show_vm
```

Este es el estado **antes de la actualización**. A partir de este paso, los valores provienen del interior de la VM, así que se muestran sin modificar. En x86_64 verás `x86_64` en lugar de `aarch64`.

```text
installed: kernel-6.1.193-244.421.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.421.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   98da5df1-0b4c-4bcf-b47f-d6460119a8c4
```

Hazle la misma pregunta al contenedor que aloja la VM.

```bash
docker exec kernel-lab-vm uname -r
```

```text
6.12.0-example
```

El contenedor muestra el kernel del host y la VM muestra el kernel con el que arrancó. El límite que tiene su propio kernel es la VM, no el contenedor.

Ahora actualiza el kernel. El comando indica la versión del repositorio que contiene el kernel nuevo. **Debido a la emulación, tarda entre 10 y 15 minutos y la salida se detiene durante varios minutos cada vez.** Espera hasta que vuelva a aparecer el indicador del shell. Si reinicias a mitad de la instalación, es posible que el kernel nuevo no arranque.

```bash
vm sudo dnf upgrade -y --releasever=2023.12.20261219 kernel
echo "dnf exit code: $?"
```

Las líneas `depmod: WARNING`, `dracut[E]` y `efivar` que aparecen durante el proceso también aparecieron en la verificación y no impidieron que la VM arrancara. Esta es la parte final de la salida esperada. Comprueba que indique `dnf exit code: 0`.

```text
Installed:
  kernel-1:6.1.193-244.422.amzn2023.aarch64
  kernel-modules-extra-1:6.1.193-244.422.amzn2023.aarch64

Complete!
dnf exit code: 0
```

```bash
show_vm
vm 'ls /boot | grep -E "^(vmlinuz|initramfs)"'
```

Este es el estado **después de la actualización y antes de reiniciar**.

```text
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.422.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   98da5df1-0b4c-4bcf-b47f-d6460119a8c4
initramfs-6.1.193-244.421.amzn2023.aarch64.img
initramfs-6.1.193-244.422.amzn2023.aarch64.img
vmlinuz-6.1.193-244.421.amzn2023.aarch64
vmlinuz-6.1.193-244.422.amzn2023.aarch64
```

`installed` ahora incluye el kernel nuevo y `next boot` también apunta a él. `running` y `boot_id` **no han cambiado**. Tampoco se eliminaron los archivos del kernel antiguo.

Reinicia la VM. Es la VM, no tu equipo. `Connection to 127.0.0.1 closed by remote host.` significa que la conexión se interrumpió cuando se apagó la VM, así que sigue esperando.

```bash
old_boot=$(vm cat /proc/sys/kernel/random/boot_id)
vm sudo systemctl reboot
wait_boot "$old_boot"
show_vm
```

Este es el estado **después de reiniciar**. Tarda alrededor de un minuto, igual que el primer arranque.

```text
Connection to 127.0.0.1 closed by remote host.
VM is up after 64s
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.422.amzn2023.aarch64
running:   6.1.193-244.422.amzn2023.aarch64
boot_id:   411eabd2-5bf8-459f-b8ba-94e3f7eaa9ab
```

`installed` y `next boot` no han cambiado, y esta vez sí cambiaron `running` y `boot_id`.

### Paso 7: Un reinicio aún puede iniciarte con el kernel antiguo

Un reinicio inicia **el kernel establecido como predeterminado**, no «el kernel más reciente». Vuelve a establecer el kernel antiguo como predeterminado y compruébalo.

```bash
vm 'sudo grubby --set-default "$(ls /boot/vmlinuz-* | sort -V | head -1)"'
old_boot=$(vm cat /proc/sys/kernel/random/boot_id)
vm sudo systemctl reboot
wait_boot "$old_boot"
show_vm
```

```text
The default is /boot/loader/entries/ff23b237199c46668611c02a42c44b29-6.1.193-244.421.amzn2023.aarch64.conf with index 0 and kernel /boot/vmlinuz-6.1.193-244.421.amzn2023.aarch64
Connection to 127.0.0.1 closed by remote host.
VM is up after 63s
installed: kernel-6.1.193-244.421.amzn2023.aarch64 kernel-6.1.193-244.422.amzn2023.aarch64
next boot: /boot/vmlinuz-6.1.193-244.421.amzn2023.aarch64
running:   6.1.193-244.421.amzn2023.aarch64
boot_id:   ce24912c-c04b-4bd8-a86a-be5b57473157
```

`boot_id` volvió a cambiar, así que el reinicio sí se produjo. El kernel nuevo también está instalado. Sin embargo, el kernel en ejecución es el antiguo. Por eso debes volver a comprobar `uname -r` después de reiniciar.

## Limpieza

Elimina solo lo que creó este laboratorio. Ejecuta esto tal cual, incluso si te saltaste la parte opcional. Se omite todo lo que no exista.

```bash
kind delete cluster --name kernel-lab
for c in kernel-lab-app kernel-lab-alpine kernel-lab-vm; do
  docker rm -f "$c" 2>/dev/null
done
docker image rm kernel-lab-vm 2>/dev/null
rm -f -- "${LAB_DIR:?}"/kubeconfig "${LAB_DIR:?}"/vm/{get-image,start-vm,in-vm,Dockerfile}
[ ! -d "${LAB_DIR:?}/vm" ] || rmdir -- "${LAB_DIR:?}/vm"
rmdir -- "${LAB_DIR:?}"
unset KUBECONFIG LAB_DIR
docker ps -a --filter name=kernel-lab --format '{{.Names}}'
```

Esta es la salida esperada si también hiciste la parte opcional.

```text
Deleting cluster "kernel-lab" ...
Deleted nodes: ["kernel-lab-control-plane"]
kernel-lab-app
kernel-lab-alpine
kernel-lab-vm
Untagged: kernel-lab-vm:latest
Deleted: sha256:a8f919a7499fe306c66ed3a6cb076fcce8c8303c30fd95a4346712cd5c13d766
```

Los nombres `kernel-lab-…` confirman qué contenedores se eliminaron; el valor `sha256:` puede ser distinto en tu equipo. El último comando `docker ps` solo muestra los contenedores que **siguen existiendo**, así que no añade nada si la limpieza se realizó correctamente. Para comprobarlo, vuelve a ejecutar solo la última línea. El disco de la VM estaba dentro del contenedor, así que también se eliminó. Ya puedes cerrar esta terminal.

Las imágenes descargadas de Debian, Alpine y del nodo kind se dejan en su sitio porque puede que las necesites para otros trabajos. Si no las necesitas, compruébalo con `docker image ls` y elimínalas tú. También puede quedar la caché de compilación de la imagen de la parte opcional. `docker builder prune` la elimina, pero también borra la caché de tus otros proyectos.

## Registra tus resultados

Completa los espacios con «cambió» o «igual» según lo que observaste en tu propia ejecución.

| Acción | Archivo en disco | Lo que está en ejecución | `boot_id` |
|---|---|---|---|
| Se sustituyó el archivo del programa (paso 1) | | | |
| Se reinició el programa (paso 1) | | | |
| Se desplegó una imagen nueva (paso 4) | (el archivo del kernel del nodo) | (el kernel del nodo) | |
| Se actualizó el kernel en la VM (paso 6) | | | |
| Se reinició la VM (paso 6) | | | |

<details>
<summary>Mostrar respuestas de ejemplo</summary>

| Acción | Archivo en disco | Lo que está en ejecución | `boot_id` |
|---|---|---|---|
| Se sustituyó el archivo del programa | cambió (`v2`) | igual (`v1`) | igual |
| Se reinició el programa | igual | cambió (`v2`) | igual |
| Se desplegó una imagen nueva | igual | igual | igual |
| Se actualizó el kernel en la VM | cambió (se añadió un kernel nuevo) | igual | igual |
| Se reinició la VM | igual | cambió | cambió |

El laboratorio no mostró `boot_id` en el paso 1 ni el archivo del kernel en el paso 4. Reiniciar un programa no equivale a reiniciar el sistema y desplegar una imagen no escribe en `/boot` del nodo, así que ambos permanecen iguales.

</details>

## Alcance de la verificación

El 25 de diciembre de 2026, extrajimos los 17 bloques `bash` de este documento, los ejecutamos una vez de principio a fin en el entorno indicado y copiamos la salida. Solo se sustituyeron por valores de ejemplo la versión del kernel del host y el ID de arranque, que aparecen en los pasos 2 a 6. Los valores dentro de la VM son la salida real. Los tiempos se midieron una sola vez en un equipo que también estaba realizando otras tareas, así que no son representativos.

También iniciamos la VM x86_64 con QEMU en el mismo equipo arm64 y confirmamos el arranque, la actualización del kernel y el reinicio. No ejecutamos el documento completo en un equipo x86_64.

Para saber qué ocurre al hacer lo mismo en servidores EC2 y nodos EKS, consulta [las mediciones del blog](https://blog.atomai.click/running-kernel-after-patch/) (en coreano).

## Próximos pasos

- [Cuestionario sobre los kernels instalados y en ejecución](../../quizzes/kernel/06-installed-vs-running-kernel-quiz.md)
- Para decidir si tu servidor está ejecutando un kernel con las correcciones, sigue los [pasos de decisión](https://blog.atomai.click/running-kernel-after-patch/#decision) del blog (en coreano).
