# 5. Acceso remoto con SSH

> **Versiones compatibles**: Ubuntu Server 24.04 LTS (principal), Rocky Linux 9 (alternativa)
> **Última actualización**: 23 de diciembre de 2026

[Anterior: DNS y conectividad](04-dns-connectivity.md) | [Curso](README.md) | [Cuestionario](../../quizzes/networking/beginner/05-ssh-access-quiz.md) | [Siguiente: Seguridad del host](06-firewalls-host-security.md)

SSH te proporciona una terminal cifrada en otro equipo. El cifrado por sí solo no basta: el cliente debe identificar el servidor, y el servidor debe autenticar tu cuenta. Estableceremos esas dos identidades por separado antes de cambiar la política de inicio de sesión.

[Principios del intercambio de claves de SSH, las claves de host y las claves de usuario](05-ssh-access-key-principles.md) explica en qué momento de una conexión se utiliza cada clave y qué es lo que realmente cifra el tráfico. Para observar primero cómo funciona con contenedores y sin máquinas virtuales, empieza por el [laboratorio](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md).

## Requisitos previos, resultados y límites de recuperación

Completa las lecciones 1–4. El cliente `192.0.2.10/24` y el servidor `192.0.2.20/24` usan sus NIC internas, verificadas mediante MAC y de uso exclusivo interno, sin DHCP, puerta de enlace ni enlace ascendente del laboratorio. Las NIC de administración independientes con NAT/DHCP permanecen sin cambios. Usa cuentas normales y **mantén abierta durante todo el proceso la consola del hipervisor del servidor**. Necesitas sudo en el servidor, la contraseña de su cuenta normal o acceso a la consola para instalar una clave pública, y la conexión de administración existente para descargar paquetes.

Instalarás y comprobarás las herramientas SSH, verificarás una huella digital de host, crearás una clave de usuario protegida con frase de contraseña, instalarás solo su parte pública, demostrarás un segundo inicio de sesión independiente solo con clave, comprobarás la configuración efectiva del servidor y desharás tus cambios. Todos los ejemplos son ilustrativos; **no son transcripciones de máquinas virtuales probadas en directo**. Cada comando de abajo corresponde a la máquina invitada indicada, nunca al host físico ni al host de documentación. Detente ante cualquier error inesperado.

Crea instantáneas de ambas máquinas invitadas con el nombre `before-ssh-lesson`. Registra los servicios que escuchan por SSH y el estado de los servicios y sockets antes de la instalación. Una instantánea permite revertir completamente los cambios de paquetes y dependencias; quitar un paquete no es exactamente lo contrario de instalarlo. No reemplaces claves ni archivos de configuración existentes para que coincidan con un ejemplo.

## 1. Identifica el cliente y el servidor

El **cliente SSH** es el comando `ssh` que ejecutas para conectarte. El **servidor SSH** es `sshd`, que espera conexiones, normalmente en TCP 22. Una **clave de host** pertenece al servidor y demuestra su identidad. Una **clave de usuario** te pertenece y demuestra que tienes permiso para usar una cuenta. Una huella digital es una representación breve de una clave pública, adecuada para compararla a través de un canal confiable.

**En ambas máquinas invitadas, con el usuario normal; primero inspecciona:**

```bash
hostname
cat /etc/os-release
ip -br link
ip -4 -br address
command -v ssh
```

Compara las MAC de las NIC con los registros del hipervisor y confirma las direcciones correspondientes a cada función. En el cliente, `ip -4 route get 192.0.2.20` debería seleccionar la NIC del laboratorio y el origen `.10`; consulta la lección 2 para interpretar el resultado.

**Servidor Ubuntu, con el usuario normal; registra el estado y luego instala solo si hace falta:**

```bash
dpkg-query -W openssh-server
systemctl status ssh.service ssh.socket --no-pager
```

Si no está instalado, ejecuta `sudo apt update` y luego `sudo apt install openssh-server`. Las instalaciones de Ubuntu 24.04 pueden usar la activación por socket de `ssh.socket`; `ssh.service` sigue siendo el nombre del servicio. Inspecciona ambos en lugar de desactivar el socket. Esta lección conserva las direcciones y el puerto de escucha existentes, así que no es necesario cambiar las vinculaciones del socket.

**Servidor Rocky, con el usuario normal; registra el estado y luego instala solo si hace falta:**

```bash
rpm -q openssh-server
systemctl status sshd.service --no-pager
```

Si no está instalado, ejecuta `sudo dnf install openssh-server`. En un cliente Ubuntu, las herramientas las proporciona `openssh-client`; en un cliente Rocky, las proporciona `openssh-clients`. Si falta el paquete, instala el paquete indicado mediante el procedimiento de gestión de paquetes de la distribución descrito en la lección 1. Revisa las transacciones; no agregues repositorios para OpenSSH.

En el **servidor**, establece una variable de servicio después de comprobar la distribución:

```bash
# Ubuntu server only:
SSH_UNIT=ssh.service
```

```bash
# Rocky server only:
SSH_UNIT=sshd.service
```

**Servidor, con el usuario normal e invocando sudo donde se indique:**

```bash
sudo /usr/sbin/sshd -t
sudo systemctl start "$SSH_UNIT"
systemctl cat "$SSH_UNIT"
systemctl status "$SSH_UNIT" --no-pager
sudo ss -ltnp 'sport = :22'
```

`sshd -t` comprueba la configuración y la validez de las claves; si todo está bien, normalmente no muestra nada. No inicies ni recargues el servicio después de un error de validación. `start` afecta al estado actual en tiempo de ejecución, no a la habilitación durante el arranque. `systemctl cat` muestra la unidad y sus modificaciones: este procedimiento presupone la ruta de configuración normal. Si las opciones personalizadas de `ExecStart`/entorno proporcionan `-f` o `-o`, reproduce esas opciones en las comprobaciones de validación y de configuración efectiva posteriores, en lugar de probar una configuración diferente. Un servicio que escucha en `0.0.0.0:22`/`[::]:22` cubre más que la dirección del laboratorio; no restringe el origen. No cambies aquí las vinculaciones de red, porque podrías perder el acceso de administración. La lección 6 restringe el tráfico del laboratorio por origen e interfaz.

Si un firewall bloquea actualmente la conexión del laboratorio, completa **solo la rama correspondiente del firewall en la lección 6** para permitir TCP 22 desde `.10` hasta `.20` y luego vuelve aquí. Mantén el acceso a la consola; no desactives el firewall. «Connection refused» suele indicar que no hay ningún servicio escuchando o que se rechazó la conexión; un tiempo de espera puede señalar filtrado o un fallo en la ruta. Sigue la secuencia de comprobación de la lección 4.

## 2. Verifica la clave de host del servidor desde su consola

**Consola del hipervisor del servidor, con el usuario normal e invocando sudo:**

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Anota la huella digital completa `SHA256:...` y confirma que es la **clave de host ED25519**. Esta ruta corresponde a la clave pública de host, no a tu futura clave de usuario. Nunca muestres ni copies `/etc/ssh/ssh_host_ed25519_key`, su contraparte privada. Esta ruta presupone una máquina invitada con una configuración normal que no usa FIPS; si una política criptográfica no permite Ed25519, necesitas una ruta con un algoritmo aprobado, no desactivar la política de seguridad.

**Cliente, con el usuario normal:**

```bash
SSH_LAB_DIR=$(mktemp -d "$HOME/network-beginner-ssh.XXXXXX")
printf '%s\n' "$SSH_LAB_DIR"
read -r -p 'Normal account name on the server: ' SERVER_USER
```

Anota el directorio y la cuenta; detente si falla la creación, la ruta está vacía o la cuenta es root. Este directorio privado contiene una clave exclusiva para el curso y el registro del host, y deja intactos los archivos existentes del cliente en `~/.ssh`.

**Cliente, con el usuario normal:**

```bash
ssh -o HostKeyAlgorithms=ssh-ed25519 \
  -o UserKnownHostsFile="$SSH_LAB_DIR/known_hosts" \
  -o StrictHostKeyChecking=ask \
  "$SERVER_USER@192.0.2.20"
```

Cuando aparezca por primera vez la solicitud para confirmar la clave de host, compara la **huella digital completa** con la de la consola del servidor. Escribe `yes` solo si coinciden exactamente. Si no coincide, detente y comprueba la máquina virtual y la dirección; no desactives la comprobación de la clave de host ni elimines a ciegas un registro guardado. `ssh-keyscan` puede recopilar una clave, pero por sí solo no puede demostrar quién la proporcionó.

Si se permite el inicio de sesión con contraseña, introduce la **contraseña de la cuenta del servidor** y comprueba `hostname`, `whoami` y `printf '%s\n' "$SSH_CONNECTION"` en la sesión remota; después, ejecuta `exit` para volver al cliente. `SSH_CONNECTION` contiene la IP y el puerto del cliente, y la IP y el puerto del servidor; espera las direcciones del laboratorio `.10` y `.20`. Mantén disponible la consola independiente del hipervisor. Si el inicio de sesión con contraseña ya está desactivado, la verificación de la clave de host puede completarse antes de que falle la autenticación; usa la alternativa de instalación desde la consola que aparece abajo, sin habilitar las contraseñas.

## 3. Crea tu clave de usuario y prepara los permisos del servidor

**Cliente, con el usuario normal y en el mismo intérprete de comandos:**

```bash
ssh-keygen -t ed25519 -a 64 -f "$SSH_LAB_DIR/id_ed25519" \
  -C "network-beginner-$(basename "$SSH_LAB_DIR")"
ssh-keygen -lf "$SSH_LAB_DIR/id_ed25519.pub"
ls -l "$SSH_LAB_DIR"
```

Introduce dos veces una frase de contraseña que no esté vacía. Esta cifra la clave privada en el disco; no es la contraseña de la cuenta del servidor. `-a 64` establece el factor de trabajo para la derivación de la clave. `id_ed25519` permanece en el cliente; solo `id_ed25519.pub` va al servidor. El directorio exclusivo evita reemplazar accidentalmente una clave existente. Detente en lugar de responder «yes» ante una solicitud de sobrescritura inesperada.

Antes de instalar la clave, prepara un registro de recuperación para la **misma cuenta normal del servidor** que utilizas en `SERVER_USER`.

**Consola del servidor, con la sesión iniciada como esa cuenta normal:**

```bash
SERVER_NOTE=$(mktemp -d "$HOME/network-beginner-ssh-state.XXXXXX")
printf '%s\n' "$SERVER_NOTE"
stat -c '%a %U %n' "$HOME"
ls -ld "$HOME/.ssh" "$HOME/.ssh/authorized_keys"
```

Detente si falla la creación del directorio o la ruta impresa está vacía. Anota la nueva ruta y los permisos originales del directorio personal. Si `.ssh` o `authorized_keys` no existen, es normal en una cuenta nueva; anota cuál faltaba. Si existen, anota sus permisos numéricos con `stat -c '%a %U %n'` y comprueba su propietario. Si alguno es un enlace simbólico, tiene otro propietario, tiene ACL inesperadas o lo administra otro sistema, detente y resuelve el problema de propiedad en lugar de cambiarla de forma recursiva.

Si `authorized_keys` ya existe, ejecuta como **usuario normal del servidor**: `cp -p -- "$HOME/.ssh/authorized_keys" "$SERVER_NOTE/authorized_keys.before"` para hacer una copia de seguridad en el nuevo directorio. Anota también los permisos de `.ssh` antes de cambiarlos. Crea `.ssh` solo si no existe, con `mkdir -m 700 -- "$HOME/.ssh"`. Para esta cuenta, ejecuta `chmod go-w "$HOME"` y `chmod 700 "$HOME/.ssh"`; anota los permisos originales para poder restaurarlos. Las comprobaciones estrictas de OpenSSH rechazan rutas con propiedad insegura o permisos de escritura para el grupo o para todos. No uses `chmod` de forma recursiva ni muevas claves de otra persona.

## 4. Instala la clave pública y demuestra el acceso solo con clave

**Cliente, con el usuario normal:**

```bash
ssh-copy-id -i "$SSH_LAB_DIR/id_ed25519.pub" \
  -o UserKnownHostsFile="$SSH_LAB_DIR/known_hosts" \
  -o StrictHostKeyChecking=yes \
  "$SERVER_USER@192.0.2.20"
```

`ssh-copy-id` utiliza un método de autenticación existente para añadir la clave pública seleccionada a `~/.ssh/authorized_keys` de la cuenta del servidor; no copia tu clave privada. Lee la cantidad de claves añadidas. Debería añadir tu única clave o indicar que ya está instalada. No uses un modo forzado para añadir claves duplicadas.

**Alternativa desde la consola cuando no se dispone de SSH con contraseña o de arranque inicial:** en el cliente, muestra solo `cat "$SSH_LAB_DIR/id_ed25519.pub"`. En la consola del servidor, como el usuario de destino, abre `nano "$HOME/.ssh/authorized_keys"` y **añade al final la línea completa de esa única clave pública**, conservando las líneas existentes. Guarda el archivo y compara `ssh-keygen -lf "$HOME/.ssh/authorized_keys"` con la huella digital de la clave de usuario del cliente. No es la huella digital de la clave de host del paso 2.

**Consola del servidor, con la cuenta normal de destino:**

```bash
chmod 600 "$HOME/.ssh/authorized_keys"
ls -ld "$HOME" "$HOME/.ssh"
ls -l "$HOME/.ssh/authorized_keys"
ssh-keygen -lf "$HOME/.ssh/authorized_keys"
```

Comprueba que el propietario sea la cuenta de destino, que `.ssh` tenga permisos privados y que la huella digital de la nueva clave pública aparezca entre las entradas existentes, si las hay. En Rocky con SELinux en modo de cumplimiento, ejecuta también `sudo restorecon -v "$HOME/.ssh" "$HOME/.ssh/authorized_keys"` cuando las etiquetas de las rutas normales del directorio personal sean incorrectas; la lección 6 explica por qué los permisos de Unix no son toda la política.

**Consola A del cliente, con el usuario normal; abre y mantén esta sesión:**

```bash
ssh -i "$SSH_LAB_DIR/id_ed25519" -o IdentitiesOnly=yes \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no \
  -o ControlMaster=no -o ControlPath=none \
  -o UserKnownHostsFile="$SSH_LAB_DIR/known_hosts" \
  -o StrictHostKeyChecking=yes "$SERVER_USER@192.0.2.20"
```

Es normal que se solicite la frase de contraseña de la clave privada. En esta prueba solo con clave no debería solicitarse la contraseña de la cuenta remota. `IdentitiesOnly` limita las claves que se ofrecen, y desactivar el uso compartido de conexiones garantiza que pruebes una autenticación nueva, en vez de reutilizar una sesión multiplexada.

En esa **sesión remota del servidor**, ejecuta `whoami` y `printf '%s\n' "$SSH_CONNECTION"` y déjala abierta. Ahora abre la **consola B del cliente**, asigna `SSH_LAB_DIR` a la ruta exacta del directorio del cliente que anotaste y `SERVER_USER` a la misma cuenta; después, repite el **comando completo de acceso solo con clave** de arriba. Vuelve a confirmar la cuenta y la conexión `.10`→`.20`. Esta condición solo se cumple después de un segundo inicio de sesión independiente satisfactorio.

Si ya usas SSH a través de la **NIC de administración**, repite la prueba de acceso solo con clave para cada cuenta o ruta de administración que deba seguir disponible antes de desactivar la autenticación con contraseña en todo el servidor. No basta con que exista una sesión. Si no puedes verificar una ruta necesaria, conserva la política de autenticación actual y completa la preparación; que la IP de la NIC no haya cambiado no garantiza que el acceso siga disponible.

## 5. Inspecciona la precedencia de la configuración antes de reforzarla

**Consola del servidor, con el usuario normal e invocando sudo:**

```bash
sudo cat /etc/ssh/sshd_config
sudo ls -la /etc/ssh/sshd_config.d
sudo grep -RnsE '^[[:space:]]*(Include|Match|PasswordAuthentication|KbdInteractiveAuthentication|PermitRootLogin|PubkeyAuthentication|AuthenticationMethods|AuthorizedKeysFile)' \
  /etc/ssh/sshd_config /etc/ssh/sshd_config.d
```

Lee los archivos incluidos, incluidos otros archivos indicados por `Include`; `grep` es una ayuda, no un analizador completo. OpenSSH normalmente usa el **primer valor obtenido** para una palabra clave. Los archivos incluidos se procesan en el punto donde aparece la directiva y los nombres de archivo de los patrones glob se ordenan lexicográficamente. Un bloque `Match` aplicable puede anular valores globales para esa conexión; entre las asignaciones `Match` aplicables, el orden vuelve a ser importante. Un archivo `99-...conf` añadido al final no es una anulación fiable.

Este ejercicio usa un **archivo adicional nuevo que solo contiene directivas globales** y requiere una directiva `Include` activa para `/etc/ssh/sshd_config.d/*.conf` en la parte global del archivo principal. Comprueba que ninguna asignación anterior lo invalide. No incluyas bloques `Match` en el archivo adicional del curso ni edites archivos incluidos que no estén relacionados para forzar la precedencia. Si la disposición instalada no permite usar el nuevo archivo como se espera, detén el paso de refuerzo e investiga quién administra la configuración y cómo está organizada, conservando el acceso funcional.

**Consola del servidor; vuelve a establecer la cuenta de destino en este intérprete de comandos:**

```bash
read -r -p 'Normal SSH account on this server: ' SERVER_USER
SSH_CASE="user=$SERVER_USER,addr=192.0.2.10,host=net-client,laddr=192.0.2.20,lport=22"
sudo /usr/sbin/sshd -T -C "$SSH_CASE"
```

`-T` muestra la configuración efectiva; `-C` proporciona una conexión hipotética para evaluar las reglas `Match`. `host` describe el host que se conecta para las coincidencias por nombre de host, no el nombre del servidor. Este curso no depende de reglas `Match` basadas en nombres de host; si tu configuración sí lo hace, usa el nombre real que evalúa sshd. Comprueba `pubkeyauthentication`, `passwordauthentication`, `kbdinteractiveauthentication`, `permitrootlogin`, `authenticationmethods` y `authorizedkeysfile`. Aunque la configuración sea válida, puede que la cuenta sea rechazada por `AllowUsers`, `DenyUsers`, restricciones de grupo, PAM o el estado de la cuenta.

Guarda la configuración efectiva de referencia antes de añadir nada:

```bash
sudo /usr/sbin/sshd -T -C "$SSH_CASE" > "$SERVER_NOTE/effective.before"
sudo /usr/sbin/sshd -T -C \
  'user=root,addr=192.0.2.10,host=net-client,laddr=192.0.2.20,lport=22' \
  > "$SERVER_NOTE/root-effective.before"
```

Guarda configuraciones de referencia equivalentes para cualquier ruta SSH de administración existente, utilizando sus direcciones reales de origen y locales y sus cuentas. Ninguna dirección de ejemplo debe reemplazar un punto de conexión de administración real.

## 6. Añade un archivo de política propio, valídalo, recarga el servicio y vuelve a probar

Continúa solo después de que el segundo inicio de sesión solo con clave y las pruebas de las rutas de administración necesarias hayan tenido éxito. Estos ajustes cambian la **autenticación en todo el servidor**, sujeta a las reglas `Match` efectivas; no cambian la configuración de las NIC.

**Consola del servidor, con el usuario normal e invocando sudo; creación exclusiva:**

```bash
sudo sh -c 'umask 077; set -C; : > /etc/ssh/sshd_config.d/00-network-beginner.conf'
sudoedit /etc/ssh/sshd_config.d/00-network-beginner.conf
```

`set -C` impide sobrescribir un archivo existente. Si falla, detente: no edites ni elimines un intento anterior sin el registro de recuperación correspondiente. Escribe solo este **texto de configuración** en el archivo que acabas de crear:

```text
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
```

`PasswordAuthentication no` por sí solo no desactiva la autenticación interactiva por teclado, similar a una contraseña, ni la autenticación de PAM. Mantener el acceso con clave para usuarios normales y usar sudo evita el inicio de sesión SSH directo como root. No desactives PAM globalmente.

**Consola del servidor, con el usuario normal e invocando sudo:**

```bash
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T -C "$SSH_CASE"
sudo /usr/sbin/sshd -T -C \
  'user=root,addr=192.0.2.10,host=net-client,laddr=192.0.2.20,lport=22'
```

Continúa solo si la sintaxis es válida y las conexiones previstas muestran `pubkeyauthentication yes`, `no` para la autenticación por contraseña e interactiva por teclado y `permitrootlogin no`. Repite las comprobaciones de configuración efectiva para las rutas de administración necesarias. Si prevalece un ajuste anterior o un bloque `Match`, **no recargues el servicio**: elimina solo el archivo nuevo, valida la configuración restaurada e investiga la precedencia. Cambiar nombres de archivo al azar no lo soluciona.

**Consola del servidor, con el usuario normal e invocando sudo:**

```bash
sudo systemctl reload "$SSH_UNIT"
systemctl status "$SSH_UNIT" --no-pager
sudo journalctl -u "$SSH_UNIT" -b -n 30 --no-pager
```

La recarga solicita al daemon en ejecución que vuelva a leer su configuración. No recarga el firewall ni cambia las vinculaciones del socket. Mantén abiertas la consola y las sesiones originales; después, inicia **otra sesión nueva del cliente, solo con clave**, siguiendo el paso 4, y vuelve a comprobar las rutas SSH de administración. Que siga existiendo una sesión autenticada anteriormente no demuestra que funcionen los nuevos inicios de sesión.

## Finalización y recuperación exacta

El resultado es satisfactorio si se verifican la huella digital del host, la clave de usuario exclusiva protegida con frase de contraseña, la propiedad y los permisos correctos, un segundo inicio de sesión nuevo antes del refuerzo, los resultados esperados de `-T -C` para las cuentas y rutas pertinentes, y un inicio de sesión nuevo satisfactorio **después** de la recarga. Explica por qué un fallo de autenticación es distinto de una conexión TCP rechazada.

Practica la reversión de la política desde la **consola del servidor**:

```bash
sudo rm -i -- /etc/ssh/sshd_config.d/00-network-beginner.conf
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T -C "$SSH_CASE" > "$SERVER_NOTE/effective.restored"
diff -u "$SERVER_NOTE/effective.before" "$SERVER_NOTE/effective.restored"
sudo /usr/sbin/sshd -T -C \
  'user=root,addr=192.0.2.10,host=net-client,laddr=192.0.2.20,lport=22' \
  > "$SERVER_NOTE/root-effective.restored"
diff -u "$SERVER_NOTE/root-effective.before" "$SERVER_NOTE/root-effective.restored"
```

Confirma que se elimine únicamente el archivo que creaste. Si no aparece ninguna salida de `diff`, la configuración efectiva de la cuenta normal coincide con la de referencia; comprueba también el caso de root y los casos de administración anotados. Si otros administradores o gestores de configuración cambiaron el estado mientras tanto, investiga las diferencias en lugar de restaurar un directorio antiguo entero. Recarga `$SSH_UNIT` **solo después** de que la sintaxis y los valores restaurados previstos sean correctos; luego, verifica un nuevo inicio de sesión. Si los nuevos inicios de sesión fallaron después del refuerzo, este mismo procedimiento desde la consola es la vía de recuperación.

Puedes volver a aplicar el archivo adicional propio con las mismas condiciones de validación si quieres conservar la configuración reforzada del curso. De lo contrario, completa la limpieza en este orden:

1. **Cuenta de destino del servidor:** abre `~/.ssh/authorized_keys` en nano y elimina solo la línea de la clave identificada por el comentario del curso y la huella digital de la clave de usuario que anotaste. Conserva todas las claves que no estén relacionadas. Compara el archivo con `"$SERVER_NOTE/authorized_keys.before"` si existía. Restaura sus permisos numéricos registrados. Si antes no existía y ahora está vacío, elimina solo ese archivo vacío; elimina `.ssh` con `rmdir` solo si lo creaste y está vacío. Restaura los permisos registrados del directorio personal y de `.ssh` si esas rutas ya existían. En una cuenta compartida, resuelve los cambios simultáneos en lugar de sobrescribirlos con la copia de seguridad.
2. **Cliente:** después de cerrar las sesiones del curso y revocar la clave pública, elimina solo `id_ed25519`, `id_ed25519.pub` y `known_hosts` dentro de la ruta registrada en `SSH_LAB_DIR` mediante `rm -i`; después, ejecuta `rmdir "$SSH_LAB_DIR"`. Si hay un archivo adicional, inspecciona su nombre exacto; no uses una eliminación recursiva. Los archivos SSH existentes del cliente nunca se reemplazaron.
3. **Servidor:** cuando hayas verificado los archivos exactos de referencia y de copia de seguridad creados por la lección en `SERVER_NOTE`, elimínalos y luego elimina ese directorio vacío. Anota los nombres de los archivos de referencia de administración que hayas creado para que su limpieza sea explícita.
4. Restaura el estado **registrado** del servicio y del socket en tiempo de ejecución solo si lo cambiaste y ninguna lección posterior necesita SSH. Si la activación por socket de Ubuntu estaba activa originalmente, conserva ese socket; no lo desactives solo porque el servicio estuviera inactivo al principio. Si instalaste paquetes, es razonable conservarlos para las lecciones posteriores; la reversión completa de paquetes se hace con las instantáneas, que también descartan el trabajo posterior realizado en las máquinas invitadas.

## Referencias principales

Consultadas el 15 de septiembre de 2026:

- [OpenSSH de Ubuntu Server](https://documentation.ubuntu.com/server/how-to/security/openssh-server/): instalación, `ssh.service` y precedencia de las inclusiones.
- [Notas de la versión de Ubuntu 24.04](https://discourse.ubuntu.com/t/noble-numbat-release-notes/39890): activación por socket de OpenSSH y generador de configuración del socket.
- [Configuración de claves de OpenSSH en Rocky Linux](https://docs.rockylinux.org/9/guides/security/ssh_public_private_keys/): flujo de trabajo de OpenSSH en Rocky.
- [`ssh` de OpenSSH](https://man.openbsd.org/ssh), [`ssh-keygen`](https://man.openbsd.org/ssh-keygen), [`sshd`](https://man.openbsd.org/sshd) y [`sshd_config`](https://man.openbsd.org/sshd_config): identidades, claves, validación, `Include`/`Match` y ajustes efectivos.
- [`ssh-copy-id` de Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man1/ssh-copy-id.1.html): instalación de la clave seleccionada y gestión de claves existentes.

[Cuestionario](../../quizzes/networking/beginner/05-ssh-access-quiz.md) | [Continuar con seguridad del host](06-firewalls-host-security.md)
