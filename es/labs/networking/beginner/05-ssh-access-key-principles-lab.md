# Laboratorio de intercambio de claves SSH, clave de host y clave de usuario

> **Dificultad**: Principiante
> **Tiempo estimado**: 30 minutos
> **Verificado con**: contenedores Docker 25.0.16 y Ubuntu 26.04 LTS (OpenSSH 10.2p1), Linux arm64
> **Última actualización**: 23 de diciembre de 2026

## Objetivos de aprendizaje

- Encontrar en la salida de `ssh -v` las líneas donde se usan el intercambio de claves, la clave de host y la clave de usuario.
- Comparar la huella digital leída directamente en el servidor con la que se muestra al conectarse y la que se registra en `known_hosts`.
- Distinguir en qué punto se detiene una conexión cuando cambia la clave de host y cuando falta la clave de usuario.
- Cambiar cada una de las tres partes por separado y comprobar que las otras dos no cambien.

[Principios del intercambio de claves SSH, las claves de host y las claves de usuario](../../../networking/beginner/05-ssh-access-key-principles.md) explica el motivo de cada resultado.

## Requisitos previos

- [ ] Docker en ejecución y acceso a Internet (para descargar una imagen y paquetes). Docker está listo si `docker version` muestra una sección `Server`. Si Docker es nuevo para ti, empieza con el [Laboratorio de tecnología de contenedores](../../basics/03-container-technology-lab.md).
- [ ] bash. Ejecuta todo en orden en **una sola terminal recién abierta**. Si cambias de terminal a mitad del proceso, vuelve a definir las dos funciones del paso 0.

Solo lo ejecutamos en Linux arm64; no lo probamos en Linux x86_64, macOS ni Windows (WSL2).

**El laboratorio no utiliza tu configuración de SSH.** Tanto el cliente como el servidor se ejecutan en contenedores, y todas las claves y los registros se crean solo dentro de ellos. No se lee ni se modifica `~/.ssh`, ssh-agent ni sshd de tu computadora, y no se abre ningún puerto.

Las huellas digitales, las direcciones IP y los ID de los contenedores serán distintos en cada ejecución. Compara **qué valores coinciden entre sí**, no los valores en sí.

## Paso 0: Preparar el cliente y el servidor

Crea una imagen para el cliente y el servidor. Puede tardar alrededor de un minuto y, al terminar, muestra un único ID de imagen.

```bash
docker build -q -t sshkey-lab - <<'EOF'
FROM public.ecr.aws/docker/library/ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssh-server openssh-client \
 && rm -f /etc/ssh/ssh_host_* \
 && useradd -m -s /bin/bash lab
EOF
```

La instalación del paquete también genera claves de host. Si se quedaran en la imagen, todos los servidores iniciados a partir de ella tendrían **las mismas claves de host**, así que las eliminamos. El servidor crea las suyas con `ssh-keygen -A` al iniciarse.

Inicia dos contenedores en una red dedicada sin conexión externa.

```bash
docker network create --internal sshkey-lab
docker run -d --init --name sshkey-lab-server \
  --network sshkey-lab --network-alias server --hostname server sshkey-lab \
  sh -c 'mkdir -p /run/sshd && ssh-keygen -A && exec /usr/sbin/sshd -D -e \
    -o LogLevel=VERBOSE -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no'
docker run -d --init --name sshkey-lab-client \
  --network sshkey-lab --hostname client --user lab --workdir /home/lab sshkey-lab \
  sleep infinity
```

Define dos funciones para que cada comando indique en qué computadora se ejecuta. `on_server` es como estar en la consola del servidor. No pasa por SSH, por lo que es una **vía de confianza** para comprobar la huella digital real del servidor.

```bash
on_client() { docker exec sshkey-lab-client "$@"; }
on_server() { docker exec sshkey-lab-server "$@"; }
on_client ssh -V
```

```text
OpenSSH_10.2p1 Ubuntu-2ubuntu3.8, OpenSSL 3.5.5 27 Jan 2026
```

## Paso 1: Crear una clave de usuario para el laboratorio

Crea un par de claves en el cliente. `-N ''` significa que no se usa frase de contraseña. Lo hacemos **solo porque esta clave se desechará**. Protege las claves reales con una frase de contraseña, como se explica en [Acceso remoto con SSH](../../../networking/beginner/05-ssh-access.md).

```bash
on_client ssh-keygen -q -t ed25519 -N '' -C lab-user-key -f id_ed25519
on_client ls
on_client ssh-keygen -lf id_ed25519.pub
```

```text
id_ed25519
id_ed25519.pub
256 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q lab-user-key (ED25519)
```

`id_ed25519` es la clave privada y `id_ed25519.pub` es la clave pública. La última línea muestra la **huella digital de la clave de usuario**. Volverá a aparecer en el paso 2, así que recuerda sus primeros caracteres.

Añade solo la clave pública a `authorized_keys` del servidor. En un servidor real, esto se hace con `ssh-copy-id` o una herramienta de administración.

```bash
on_server install -d -m 700 -o lab -g lab /home/lab/.ssh
on_client cat id_ed25519.pub | docker exec -i sshkey-lab-server \
  sh -c 'cd /home/lab/.ssh && cat >> authorized_keys && chown lab: authorized_keys && chmod 600 authorized_keys'
on_server ls /home/lab/.ssh
on_server ssh-keygen -lf /home/lab/.ssh/authorized_keys
```

```text
authorized_keys
256 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q lab-user-key (ED25519)
```

Se envió al servidor una sola línea de clave pública. Su huella digital coincide con la de la clave de usuario del cliente, y no hay ningún archivo de clave privada.

Guarda los ajustes de conexión en un archivo dedicado y selecciónalo cada vez con `-F lab.conf`. Al usar `-F`, ssh no lee `~/.ssh/config` ni la configuración de todo el sistema.

```bash
docker exec -i sshkey-lab-client sh -c 'cat > lab.conf' <<'EOF'
Host server
  User lab
  IdentitiesOnly yes
  IdentityAgent none
  PreferredAuthentications publickey
  UserKnownHostsFile /home/lab/known_hosts
  GlobalKnownHostsFile /dev/null
  StrictHostKeyChecking ask
EOF
```

| Ajuste | Qué hace en este laboratorio |
|---|---|
| `IdentitiesOnly yes`, `IdentityAgent none` | Ofrece únicamente la clave indicada con `-i`, de modo que un inicio de sesión con otra clave no pueda pasar por exitoso |
| `UserKnownHostsFile`, `GlobalKnownHostsFile` | Lee y escribe los registros del servidor solo en el archivo del laboratorio |
| `StrictHostKeyChecking ask` | Pregunta qué hacer con un servidor desconocido y rechaza uno que no coincida con el registro. Es el valor predeterminado de OpenSSH |

## Paso 2: Encontrar las tres partes en `ssh -v`

**Antes** de conectarte, lee la huella digital de la clave de host desde la consola del servidor.

```bash
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 root@server (ED25519)
```

Ahora conéctate por primera vez. `-v` muestra cada paso con detalle, y `-E first.log` guarda esa salida en un archivo. Los comandos que deben hacerte una pregunta se ejecutan con `docker exec -it`.

```bash
docker exec -it sshkey-lab-client \
  ssh -v -E first.log -F lab.conf -i id_ed25519 server whoami
```

Cuando aparezca la pregunta, no escribas `yes`. **Pega la huella digital `SHA256:…` que acabas de leer en la consola del servidor.** ssh continúa solo si es idéntica a la que envió el servidor, así que no puedes pasar por alto una diferencia a simple vista.

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
lab
```

La última línea, `lab`, es el resultado de `whoami` en el servidor. Has iniciado sesión. Debido a `-E`, el aviso `Permanently added` sobre el registro del servidor se guardó en el archivo en vez de aparecer en pantalla. Busca las líneas importantes del registro.

```bash
on_client grep -E 'remote software|kex: (algorithm|host key)|Server host key|NEWKEYS received|Offering|accepts key|Authenticated' first.log
```

```text
debug1: Remote protocol version 2.0, remote software version OpenSSH_10.2p1 Ubuntu-2ubuntu3.8
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: kex: host key algorithm: ssh-ed25519
debug1: Server host key: ssh-ed25519 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
debug1: SSH2_MSG_NEWKEYS received
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
Authenticated to server ([172.26.0.2]:22) using "publickey".
```

De arriba abajo, las líneas siguen el orden de la conexión.

| Línea | Significado | Parte |
|---|---|---|
| `Remote protocol version` | La versión del otro extremo | Negociación |
| `kex: algorithm` | El método de intercambio de claves elegido | **Intercambio de claves** |
| `kex: host key algorithm` | El método de firma de la clave de host elegido | **Clave de host** |
| `Server host key` | La huella digital de la clave de host enviada por el servidor | **Clave de host** |
| `SSH2_MSG_NEWKEYS received` | A partir de aquí, lo que envía el servidor se cifra con las nuevas claves de sesión | Resultado del intercambio de claves |
| `Offering public key` | Pregunta si se acepta mi clave pública | **Clave de usuario** |
| `Server accepts key` | Está en la lista de claves permitidas. Aún no se ha iniciado sesión | **Clave de usuario** |
| `Authenticated to` | Se verificó la firma y has iniciado sesión | **Clave de usuario** |

Hay dos huellas digitales distintas. La de `Server host key` debe coincidir con la que leíste en la consola del servidor al comienzo del paso 2. La de `Offering public key` debe coincidir con la clave de usuario del paso 1.

## Paso 3: El registro `known_hosts` y su huella digital

Confirmaste la huella digital, así que ssh registró la clave pública de host del servidor.

```bash
on_client cat known_hosts
on_client ssh-keygen -lf known_hosts
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
server ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAzrgJuFTSoVSQeZlhfO/ZBdFXY2nCqO/wQaBLVhrO2d
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 server (ED25519)
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 root@server (ED25519)
```

La primera línea registra que el servidor llamado `server` usa esta clave pública. Las dos huellas digitales que aparecen debajo coinciden. Una huella digital es un hash de la clave pública, por lo que las huellas digitales iguales se pueden considerar la misma clave. En tu archivo habitual `~/.ssh/known_hosts`, los nombres de los servidores podrían aparecer ocultos como hashes. En ese caso, busca una entrada con `ssh-keygen -F servername`.

Vuelve a conectarte y no aparecerá ninguna pregunta.

```bash
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 | grep -E 'Server host key|is known|Authenticated'
```

```text
debug1: Server host key: ssh-ed25519 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
debug1: Host 'server' is known and matches the ED25519 host key.
Authenticated to server ([172.26.0.2]:22) using "publickey".
```

`is known and matches` significa que se comparó la clave enviada por el servidor con el registro y que la comparación fue satisfactoria.

## Paso 4: Cambiar la clave de host y ver la advertencia

Simula que se reinstaló el servidor. Elimina la clave de host y reinicia el servidor; `ssh-keygen -A` creará una nueva.

```bash
on_server rm /etc/ssh/ssh_host_ed25519_key /etc/ssh/ssh_host_ed25519_key.pub
docker restart -t 2 sshkey-lab-server
sleep 2
on_client ssh -v -E changed.log -F lab.conf -i id_ed25519 server true
echo "exit code: $?"
```

```text
sshkey-lab-server
exit code: 255
```

El registro contiene el motivo.

```bash
on_client grep -v '^debug1' changed.log
echo "--- Offering: $(on_client grep -c 'Offering public key' changed.log)"
```

```text
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
IT IS POSSIBLE THAT SOMEONE IS DOING SOMETHING NASTY!
Someone could be eavesdropping on you right now (man-in-the-middle attack)!
It is also possible that a host key has just been changed.
The fingerprint for the ED25519 key sent by the remote host is
SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40.
Please contact your system administrator.
Add correct host key in /home/lab/known_hosts to get rid of this message.
Offending ED25519 key in /home/lab/known_hosts:1
  remove with:
  ssh-keygen -f '/home/lab/known_hosts' -R 'server'
Host key for server has changed and you have requested strict checking.
Host key verification failed.
--- Offering: 0
```

La advertencia señala dos posibilidades: alguien se interpuso en la conexión o la clave de host realmente cambió. **ssh no puede distinguir entre ellas.** El 0 de la última línea significa que la conexión se detuvo antes de que se ofreciera siquiera tu clave pública.

Para distinguirlas, vuelve a leer la huella digital en la consola del servidor.

```bash
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
256 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40 root@server (ED25519)
```

Coincide con la huella digital de la advertencia, así que esta es la clave que acabamos de cambiar. **Ahora que lo has comprobado**, elimina únicamente el registro antiguo.

```bash
on_client ssh-keygen -R server -f known_hosts
```

```text
# Host server found: line 1
known_hosts updated.
Original contents retained as known_hosts.old
```

Ten cuidado: si no usas `-f known_hosts`, este comando modifica `~/.ssh/known_hosts`. Vuelve a conectarte y responde a la pregunta con la **nueva huella digital** que acabas de leer.

```bash
docker exec -it sshkey-lab-client ssh -F lab.conf -i id_ed25519 server whoami
```

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
Warning: Permanently added 'server' (ED25519) to the list of known hosts.
lab
```

<details>
<summary>Si no puedes verificar la huella digital del servidor</summary>

No elimines el registro. Detente, pregunta al administrador del servidor si se cambió la clave de host y consigue la nueva huella digital por una vía distinta de SSH. Desactivar la comprobación (`StrictHostKeyChecking no`) no resuelve la advertencia. Solo elimina tu medio para detectar un servidor falso.

</details>

## Paso 5: Eliminar y restaurar la clave en `authorized_keys`

Ahora cambia la lista del otro extremo. Vacía `authorized_keys` en el servidor e intenta conectarte.

```bash
on_server cp -p /home/lab/.ssh/authorized_keys /home/lab/.ssh/saved_keys
on_server truncate -s 0 /home/lab/.ssh/authorized_keys
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 |
  grep -E 'is known|NEWKEYS received|Offering|accepts key|Authenticated|Permission denied'
```

```text
debug1: Host 'server' is known and matches the ED25519 host key.
debug1: SSH2_MSG_NEWKEYS received
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
lab@server: Permission denied (publickey).
```

La conexión se detuvo en un punto distinto al del paso 4. La comprobación de la clave de host se superó y `NEWKEYS` se completó. **Se rechazó la clave de usuario, pero el canal cifrado ya existe.** Esto demuestra que la clave de usuario no es lo que cifra el tráfico. Aparece `Offering`, pero no `Server accepts key`, así que el servidor no permitió esta clave pública.

Restaura la clave y vuelve a conectarte.

```bash
on_server mv /home/lab/.ssh/saved_keys /home/lab/.ssh/authorized_keys
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 |
  grep -E 'Offering|accepts key|Authenticated|Permission denied'
docker logs sshkey-lab-server 2>&1 | grep 'Accepted publickey' | tail -n 1
```

```text
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
Authenticated to server ([172.26.0.2]:22) using "publickey".
Accepted publickey for lab from 172.26.0.3 port 42602 ssh2: ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q
```

La última línea proviene del registro del servidor. Indica con qué clave se inició sesión en cada cuenta. Coincide con la clave de usuario del paso 1.

## Paso 6: Cambiar las tres partes, una por una

Define una función que muestre solo las tres partes y observa el estado actual.

```bash
show_three() {
  on_client ssh -v -F lab.conf "$@" server true 2>&1 |
    grep -E 'kex: algorithm|Server host key|accepts key|^\*\*|IDENTIFICATION|Offending|verification failed|Permission denied'
}
show_three -i id_ed25519
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

**Cambia solo el intercambio de claves.** Configura el servidor para que ofrezca únicamente `curve25519-sha256`. El comando del cliente no cambia.

```bash
on_server sh -c 'echo "KexAlgorithms curve25519-sha256" > /etc/ssh/sshd_config.d/10-lab.conf'
docker restart -t 2 sshkey-lab-server
sleep 2
show_three -i id_ed25519
```

```text
sshkey-lab-server
debug1: kex: algorithm: curve25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
** WARNING: connection is not using a post-quantum key exchange algorithm.
** This session may be vulnerable to "store now, decrypt later" attacks.
** The server may need to be upgraded. See https://openssh.com/pq.html
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

El servidor dejó de ofrecer la primera opción del cliente, así que ambos acordaron usar otro método compatible. Las huellas digitales de la clave de host y de la clave de usuario no cambiaron. Las tres líneas que empiezan con `**` son un aviso añadido en OpenSSH 10.1, explicado en la [sección poscuántica](../../../networking/beginner/05-ssh-access-key-principles.md#post-quantum) de la página de principios. Deshaz el cambio de configuración.

```bash
on_server rm /etc/ssh/sshd_config.d/10-lab.conf
docker restart -t 2 sshkey-lab-server
sleep 2
```

**Cambia solo la clave de host.** El servidor también tiene una clave de host ECDSA creada por `ssh-keygen -A`. Indica al cliente que acepte solo ese tipo.

```bash
show_three -i id_ed25519 -o HostKeyAlgorithms=ecdsa-sha2-nistp256
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ecdsa-sha2-nistp256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM
@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
Offending ED25519 key in /home/lab/known_hosts:1
Host key verification failed.
```

El servidor no cambió, pero volvió a aparecer la advertencia del paso 4. `Offending ED25519 key` es la pista. `known_hosts` solo tiene la clave ED25519 de `server`, y el servidor envió una clave ECDSA. Las claves de host deben verificarse y registrarse **por tipo**.

Esta vez, en lugar de responder a una pregunta, lee la clave pública desde la consola del servidor, una vía de confianza, y regístrala tú mismo.

```bash
echo "server $(on_server cat /etc/ssh/ssh_host_ecdsa_key.pub)" |
  docker exec -i sshkey-lab-client sh -c 'cat >> known_hosts'
on_client ssh-keygen -lf known_hosts
show_three -i id_ed25519 -o HostKeyAlgorithms=ecdsa-sha2-nistp256
```

```text
256 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40 server (ED25519)
256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM root@server (ECDSA)
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ecdsa-sha2-nistp256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

Solo cambió `Server host key`.

**Cambia solo la clave de usuario.** Crea una nueva clave de usuario ECDSA, añádela al servidor y conéctate con ella.

```bash
on_client ssh-keygen -q -t ecdsa -N '' -C lab-user-key-2 -f id_ecdsa
on_client cat id_ecdsa.pub | docker exec -i sshkey-lab-server \
  sh -c 'cat >> /home/lab/.ssh/authorized_keys'
show_three -i id_ecdsa
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
debug1: Server accepts key: id_ecdsa ECDSA SHA256:Yc3QrDWaZnb/Li4qHTe8DzB8vZ7E8HkIWrguG7sHvwg explicit
```

Esta vez solo cambió `Server accepts key`. Estos son los resultados en conjunto.

| Qué cambió | Intercambio de claves | Clave de host | Clave de usuario |
|---|---|---|---|
| Nada | `mlkem768x25519-sha256` | ED25519 | ED25519 |
| `KexAlgorithms` en el servidor | **`curve25519-sha256`** | ED25519 | ED25519 |
| `HostKeyAlgorithms` en el cliente | `mlkem768x25519-sha256` | **ECDSA** | ED25519 |
| La clave seleccionada con `-i` | `mlkem768x25519-sha256` | ED25519 | **ECDSA** |

No puedes deducir las otras partes a partir de una sola. Comprueba las tres líneas por separado.

## Paso 7: Limpiar

Todas las claves y los registros están dentro de los contenedores, así que al eliminarlos también se eliminan esos datos. Elimina únicamente los nombres creados en este laboratorio.

```bash
docker rm -f sshkey-lab-client sshkey-lab-server
docker network rm sshkey-lab
docker image rm sshkey-lab
unset -f on_client on_server show_three
docker ps -a --filter name=sshkey-lab --format '{{.Names}}'
docker network ls --filter name=sshkey-lab --format '{{.Name}}'
```

El proceso habrá terminado si los dos últimos comandos no muestran nada. La imagen de Ubuntu descargada y la caché de compilación de Docker se conservan, porque podrían utilizarse en otras tareas.

## Si tienes problemas

| Síntoma | Qué comprobar |
|---|---|
| `Conflict. The container name … is already in use` | Sigue ahí un contenedor de una ejecución anterior. Ejecuta el paso 7 y vuelve a empezar desde el paso 0 |
| `Could not resolve hostname server` | Si `docker ps` no muestra el servidor, consulta `docker logs sshkey-lab-server` |
| `Connection refused` | El servidor acaba de reiniciarse. Vuelve a intentarlo dentro de unos segundos |
| `Permission denied (publickey)` en el paso 2 | Comprueba que registraste la clave pública en el paso 1 con `on_server ssh-keygen -lf /home/lab/.ssh/authorized_keys` |
| `Please type 'yes', 'no' or the fingerprint` después de pegar la huella | Las huellas digitales son distintas. Comprueba que copiaste todo desde `SHA256:` hasta el final y que se trata de la huella ED25519 |

## Alcance de la verificación

Ejecutamos los bloques de `bash` de esta página en orden, de principio a fin, el 23 de diciembre de 2026 en el entorno indicado y copiamos la salida. En las dos preguntas sobre huellas digitales, introdujimos la huella leída en el paso anterior. Las actualizaciones de paquetes de Ubuntu pueden cambiar la versión exacta de OpenSSH y el texto mostrado.

## Pasos siguientes

- [Interpretar la salida y los síntomas en el cuestionario](../../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)
- [Acceso remoto con SSH](../../../networking/beginner/05-ssh-access.md): cambia una política real de inicio de sesión en dos máquinas virtuales.
