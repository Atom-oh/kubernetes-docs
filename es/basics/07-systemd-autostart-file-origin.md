# Principios del inicio automático de systemd y el origen de los archivos

> **Versiones compatibles**: Kubernetes v1.37; ejemplos de systemd 257 (Debian 13)\
> **Última actualización**: 26 de diciembre de 2026

Reiniciaste un servidor y hay un programa en ejecución que nunca iniciaste. Nadie ha iniciado sesión.

```text
$ ps -eo pid,ppid,lstart,args
    PID    PPID                  STARTED COMMAND
…
    131       1 Sat Dec 26 09:18:02 2026 sleep infinity
…
```

El nombre es simplemente `sleep`, y su proceso padre (PPID) es el número 1. **¿Qué lo inició?** Recopilaremos cuatro pistas a lo largo del camino; la [última sección](#the-steps-in-order) da la respuesta.

Detrás de cada programa que se inicia por sí solo hay un **archivo de configuración** en algún lugar que indica qué ejecutar y cuándo. Así que la pregunta se divide en dos: qué configuración lo inició y **quién puso** esa configuración y el programa allí. Este documento sigue el camino desde el arranque hasta el archivo de configuración y, luego, explica cómo consultar los registros de paquetes para saber de dónde procede un archivo y qué no pueden decir esos registros.

El resultado de ejemplo procede del nodo kind v0.33.0 del [laboratorio](../labs/basics/07-systemd-autostart-file-origin-lab.md), ejecutado el 26 de diciembre de 2026; `…` indica que se omitieron partes. El «reinicio» de esta escena es un reinicio del contenedor del nodo. systemd vuelve a iniciarse desde el principio, pero el kernel no.

## Lo que conviene saber primero

| Concepto | Lo que necesitas saber aquí | Más información |
|---|---|---|
| Servicios y `systemctl` | Programas en segundo plano administrados por systemd y el comando que consulta y controla systemd | [Conceptos básicos de Linux](./01-linux-basics.md#systemd-and-service-management) |
| Arranque | Cómo se transfiere el control a systemd después de cargar el kernel en la memoria | [Principios de los kernels instalados y en ejecución](../kernel/06-installed-vs-running-kernel.md#_1-the-kernel-is-read-into-memory-at-boot) |
| Paquete | Unidad de instalación que agrupa programas y archivos de configuración. `dpkg` mantiene los registros en los sistemas basados en Debian y `rpm`, en Amazon Linux 2023 | [Conceptos básicos de Linux](./01-linux-basics.md#package-management) |

## 1. Todo comienza con el PID 1

Cuando el kernel termina de arrancar, ejecuta un programa. El ID de proceso (PID) de ese primer programa es 1 y, en la mayoría de las distribuciones actuales para servidores, es **systemd** ([systemd(1)](https://www.freedesktop.org/software/systemd/man/latest/systemd.html)). systemd lee archivos de configuración llamados **unidades** de un conjunto fijo de directorios y ejecuta los programas que indican.

Indica a systemd un PID y te dirá qué unidad corresponde a ese proceso.

```text
$ systemctl status 131
● lab-clock.service - Lab: record the start time (lab-clock)
     Loaded: loaded (/etc/systemd/system/lab-clock.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:18:03 UTC; 1s ago
…
$ systemctl cat lab-clock.service
# /etc/systemd/system/lab-clock.service
[Unit]
Description=Lab: record the start time (lab-clock)

[Service]
ExecStart=/usr/local/bin/lab-clock lab-clock

[Install]
WantedBy=multi-user.target
```

- `ExecStart` indica **qué** ejecutar, y `WantedBy` indica **cuándo**, una vez habilitada la unidad.
- **Pista 1**: en realidad, `sleep` es `lab-clock.service`. Al final, el script `lab-clock` se reemplaza a sí mismo por `sleep`, así que el nombre por sí solo no te lo revelaba.

Por lo tanto, el inicio automático siempre tiene **dos partes**: el archivo de configuración (la unidad) y el ejecutable al que apunta `ExecStart`. A lo largo de este documento, los analizaremos por separado.

## 2. Los directorios de unidades tienen un orden

systemd busca unidades en varios directorios. Estos son los cuatro más habituales, ordenados de mayor a menor prioridad ([systemd.unit(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#Unit%20File%20Load%20Path)).

| Directorio | Quién lo usa |
|---|---|
| `/etc/systemd/system` | El administrador |
| `/run/systemd/system` | Unidades creadas durante la ejecución. Está en memoria, así que se vacía al reiniciar |
| `/usr/local/lib/systemd/system` | Programas instalados manualmente por el administrador |
| `/usr/lib/systemd/system` | Paquetes de la distribución |

`systemctl show -p UnitPath --value` imprime la lista completa. Estas funciones son solo una **convención**. El usuario root también puede poner un archivo en `/usr/lib`, así que el directorio por sí solo no demuestra de dónde procede un archivo.

Esta estructura permite cambiar el comportamiento de dos maneras sin tocar el original.

- **Reemplazo**: poner en `/etc` una unidad con el **mismo nombre**. systemd lee solo esa unidad e ignora la de `/usr/lib`. Las mejoras que una actualización del paquete haga al original no se aplican.
- **Ampliación (drop-in)**: poner un fragmento `.conf` en un directorio `name.service.d/`. systemd lo lee **después** de la unidad original, así que permite agregar o cambiar opciones.

![Dos casos que muestran el orden de los directorios de unidades. La mitad superior representa un reemplazo. systemd busca systemd-tmpfiles-clean.timer en /etc, /run, /usr/local/lib y /usr/lib, en ese orden. Como hay un archivo con ese nombre en /etc, solo se lee ese y no se lee el original de /usr/lib. La mitad inferior representa una ampliación. Para systemd-tmpfiles-clean.service, systemd lee primero el original de /usr/lib y luego el fragmento drop-in lab.conf de /etc. Como resultado, se ejecutan tanto el ExecStart original como el ExecStartPost del drop-in.](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-2.svg)

Un drop-in no solo agrega opciones. Observa el kubelet en un nodo kind.

```text
$ systemctl cat kubelet.service | grep -E '^# /|^Exec'
# /etc/systemd/system/kubelet.service
ExecStart=/usr/bin/kubelet
# /etc/systemd/system/kubelet.service.d/10-kubeadm.conf
ExecStart=
ExecStart=/usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS …
…
```

El `ExecStart=` vacío del drop-in **borra** el comando leído antes, y la línea siguiente establece uno nuevo ([systemd.service(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#ExecStart=)). Si hubieras abierto solo el archivo de unidad, habrías interpretado mal lo que realmente se ejecuta. `systemctl cat` muestra la unidad original y todos los drop-ins, junto con sus rutas.

¿Y qué ocurre con la unidad de nuestra escena?

```text
$ systemctl show lab-clock.service -p FragmentPath -p DropInPaths
FragmentPath=/etc/systemd/system/lab-clock.service
DropInPaths=
```

**Pista 2**: la configuración está en `/etc`, el lugar del administrador, y no tiene drop-ins. Este es el único archivo de configuración que hay que leer.

## 3. `enable` crea un enlace

Que un archivo de unidad esté en uno de estos directorios no significa que se ejecute al arrancar. **Algo tiene que invocarlo.**

Al arrancar, systemd activa un objetivo llamado `default.target`. Suele ser un alias de `multi-user.target` o `graphical.target`, y este último, a su vez, invoca `multi-user.target`. systemd inicia las unidades que necesita el objetivo y, luego, las unidades que estas necesitan ([bootup(7)](https://www.freedesktop.org/software/systemd/man/latest/bootup.html)). Este es un recorrido habitual en un servidor.

![Recorrido desde el arranque hasta el ejecutable, de arriba abajo. systemd, que es el PID 1, activa default.target, un alias del objetivo de arranque. multi-user.target forma parte del recorrido y se activa directamente o mediante graphical.target. El directorio multi-user.target.wants tiene un enlace a lab-clock.service y ninguno a lab-manual.service. systemd lee el archivo de unidad lab-clock.service al que apunta el enlace y ejecuta /usr/local/bin/lab-clock, indicado en su ExecStart. lab-manual.service tiene un archivo de unidad, pero nada lo invoca, así que no se ejecuta.](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-1.svg)

`systemctl enable` lee la sección `[Install]` de la unidad, crea enlaces, normalmente en un directorio `.wants/`, y hace que systemd vuelva a cargar su configuración. No inicia la unidad en ese momento. En cambio, `start` ejecuta la unidad en ese momento y no crea ningún enlace.

| Comando | Se ejecuta ahora | Se ejecuta en el próximo arranque |
|---|---|---|
| `start` | Sí | Sin cambios (no, si no hay ningún enlace) |
| `enable` | No | Sí |
| `enable --now` | Sí | Sí |

En el laboratorio, se inició `lab-clock` con `enable --now` y `lab-manual` con `start`; después, se reinició el nodo. Este es el estado posterior.

```text
$ systemctl is-enabled lab-clock.service lab-manual.service
enabled
disabled
$ ls -l /etc/systemd/system/multi-user.target.wants/
…
lrwxrwxrwx. 1 root root 37 Dec 26 09:18 lab-clock.service -> /etc/systemd/system/lab-clock.service
…
$ systemctl is-active lab-clock.service lab-manual.service
active
inactive
```

**Pista 3**: lo que invocó el programa de nuestra escena es el enlace `lab-clock.service` de `multi-user.target.wants/`. `lab-manual` no tiene enlace, así que no se está ejecutando, aunque su archivo de unidad siga ahí.

Interpreta la respuesta de `systemctl is-enabled` en función de este enlace ([systemctl(1)](https://www.freedesktop.org/software/systemd/man/257/systemctl.html)). `disabled` significa que no hay ningún enlace de habilitación. `static` significa que la unidad no tiene una sección `[Install]`, así que no se puede habilitar. **Ninguno de estos estados significa «no se ejecuta».** Un timer, un socket u otra unidad aún pueden iniciarla. Los paquetes también pueden incluir enlaces `.wants/` en `/usr/lib`. Por eso el timer que aparece a continuación es `static` y, aun así, se activa al arrancar.

```text
$ systemctl is-enabled systemd-tmpfiles-clean.timer
static
$ systemctl is-active systemd-tmpfiles-clean.timer
active
$ ls -l /usr/lib/systemd/system/timers.target.wants/
…
lrwxrwxrwx. 1 root root 31 Apr 13  2026 systemd-tmpfiles-clean.timer -> ../systemd-tmpfiles-clean.timer
```

## 4. Ejecución según un horario: timers y cron

Un **timer** es una unidad que solo contiene el «cuándo». Cuando llega el momento, inicia el servicio con el mismo nombre u otra unidad indicada en `Unit=` ([systemd.timer(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)). Así que, cuando encuentras un timer, tienes que dar un paso más.

```text
$ systemctl list-timers --all
NEXT                         LEFT LAST PASSED UNIT                         ACTIVATES
Sat 2026-12-26 09:33:03 UTC 14min -         - systemd-tmpfiles-clean.timer systemd-tmpfiles-clean.service
…
```

`UNIT` es el timer que indica cuándo. Lo que ejecuta es el servicio indicado en `ACTIVATES`.

**cron** es el método más antiguo. El programa cron lee sus propios archivos de configuración y ejecuta cada comando cuando corresponde. Lee `/etc/crontab`, `/etc/cron.d/` y un directorio de archivos por usuario (`/var/spool/cron/crontabs/` en Debian, [cron(8)](https://manpages.debian.org/trixie/cron/cron.8.en.html); `/var/spool/cron/` en Amazon Linux 2023). Los scripts ubicados en `/etc/cron.hourly`, `cron.daily`, `cron.weekly` y `cron.monthly` también se ejecutan con esas frecuencias.

systemd solo conoce un servicio llamado **cron**. Los trabajos que hay dentro de cron no son unidades, así que no aparecen en las listas de `systemctl`. En el **nuevo nodo** que reemplaza al antiguo en el laboratorio, instalamos cron, añadimos a `/etc/cron.d/lab-cron` un trabajo que ejecuta `sleep 45` cada minuto y consultamos ese proceso.

```text
$ systemctl status 1426
● cron.service - Regular background program processing daemon
…
     CGroup: /system.slice/cron.service
             ├─1064 /usr/sbin/cron -f
             ├─1424 /usr/sbin/CRON -f
             └─1426 sleep 45
```

La respuesta llega hasta `cron.service`. `/etc/cron.d/lab-cron`, donde está escrito el trabajo, no aparece por ninguna parte. Aunque todos los archivos del servicio cron sean archivos de paquetes sin modificar, aun así tienes que comprobar qué puso alguien en esos directorios.

## 5. Unidades de usuario y linger

No hace falta ser administrador para configurar el inicio automático. Los usuarios pueden poner unidades en `~/.config/systemd/user/`, en su propio directorio personal (un administrador puede proporcionar unidades para todos los usuarios en `/etc/systemd/user`, [systemd.unit(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)), y una instancia independiente de systemd para ese usuario las lee ([user@.service(5)](https://www.freedesktop.org/software/systemd/man/latest/user@.service.html)).

Normalmente, estas unidades se inician cuando el usuario **inicia sesión** y se detienen cuando termina su última sesión. **Linger** cambia este comportamiento. Si está habilitado, la instancia de systemd del usuario se inicia al arrancar y sigue activa después de cerrar la sesión ([loginctl(1)](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html)).

![Cuatro líneas temporales que pasan por el arranque, el inicio de sesión y el cierre de sesión. Un servicio del sistema habilitado se ejecuta desde el arranque en adelante. Un servicio iniciado por un timer y un trabajo de cron se ejecutan a la hora programada, haya o no alguien conectado. Una unidad de un usuario con linger desactivado se ejecuta solo desde el inicio de sesión hasta el cierre de sesión. Una unidad de un usuario con linger activado se ejecuta desde el arranque hasta después del cierre de sesión. Las unidades de usuario también están habilitadas.](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-3.svg)

Las [mediciones de la publicación del blog](https://blog.atomai.click/unpackaged-autostart-services/#survive) (en coreano) concuerdan con la figura. Tras reiniciar cinco servidores (Amazon Linux 2023.12.20261219, systemd 252, 26 de diciembre de 2026), el servicio del usuario con linger activado se ejecutó sin que hubiera iniciado sesión, mientras que el servicio del usuario con linger desactivado solo se ejecutó después de que ese usuario iniciara sesión.

Salvo que se indique lo contrario, `systemctl` responde solo sobre **unidades del sistema**. Ni siquiera como root aparecerán en la lista las unidades de otros usuarios. En el mismo nodo nuevo, creamos `labuser`, añadimos la unidad `lab-user.service`, activamos linger y consultamos como root. Este no es el nodo de nuestra escena, así que aquí no está `lab-clock`.

```text
$ loginctl list-users
 UID USER    LINGER STATE
1000 labuser yes    lingering
…
$ systemctl list-unit-files 'lab-*'
UNIT FILE STATE PRESET

0 unit files listed.
$ ls /var/lib/systemd/linger
labuser
$ find /home -path '*/systemd/user/*' -name '*.service'
/home/labuser/.config/systemd/user/default.target.wants/lab-user.service
/home/labuser/.config/systemd/user/lab-user.service
```

`lingering` significa que el usuario no tiene ninguna sesión iniciada y que está ahí solo por linger. `lab-user.service` se está ejecutando, pero la lista de unidades muestra 0. Solo lo encontrarás si revisas los archivos del directorio de linger y de los directorios personales. **Lee los archivos** en lugar de pedirle a la instancia de systemd de otro usuario el estado de la unidad. En el experimento del blog, el simple hecho de consultar con `systemctl --user -M user@ status …` a un usuario que tenía linger desactivado y había cerrado sesión inició un servicio detenido ([en los cinco servidores Amazon Linux 2023](https://blog.atomai.click/unpackaged-autostart-services/#found), en coreano).

## 6. Lo que los registros de paquetes saben y lo que no

Una vez que hayas seguido el recorrido hasta un archivo, averigua de dónde procede. Al instalar un paquete, se registra **en qué rutas colocó archivos** y una **huella digital (hash) de su contenido**. Así puedes hacer dos preguntas.

| Pregunta | Basado en Debian | Basado en rpm |
|---|---|---|
| ¿Qué paquete es propietario de este archivo? | `dpkg -S <path>` | `rpm -qf <path>` |
| ¿Coinciden los archivos del paquete con los registros? | `dpkg -V <package>` | `rpm -V <package>` |

Cada comando no detecta algo distinto. Buscar el propietario **no examina el contenido**, y la comprobación del contenido solo revisa **los archivos incluidos en los registros**.

| Qué le ocurrió al archivo | Consultar el propietario (`-S`, `-qf`) | Comprobar el contenido (`-V`) |
|---|---|---|
| Nada | Nombre del paquete | No muestra nada |
| Se **modificó** un archivo del paquete | Nombre del paquete (parece estar bien) | **Lo informa** |
| Se **añadió** un archivo nuevo | **No tiene propietario** | No muestra nada (parece estar bien) |

En el laboratorio, añadimos un comentario a la unidad del paquete `systemd-tmpfiles-clean.service` y una línea en blanco al final de su ejecutable `systemd-tmpfiles`. `lab-clock.service` es un archivo recién añadido.

```text
$ dpkg -S /usr/lib/systemd/system/systemd-tmpfiles-clean.service
systemd: /usr/lib/systemd/system/systemd-tmpfiles-clean.service
$ dpkg -S /etc/systemd/system/lab-clock.service
dpkg-query: no path found matching pattern /etc/systemd/system/lab-clock.service
$ dpkg -V | grep -v '^missing'
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
```

Si solo preguntas quién es el propietario, el archivo modificado parece estar bien; `-V` lo informa con `5` (la huella digital del contenido es diferente). Lo contrario ocurre con el archivo `lab-clock` recién añadido: `-V` no muestra ninguna línea para él. kind modificó el `journald.conf` que aparece al principio cuando creó la imagen.

**Pista 4**: `lab-clock.service` no pertenece a ningún paquete. El ejecutable `/usr/local/bin/lab-clock` da la misma respuesta.

Necesitas hacer ambas preguntas para cerrar las brechas. Que `-V` no muestre nada no significa que «no se haya añadido ninguna entrada de inicio automático». En el experimento del blog (los mismos cinco servidores, con 12 entradas de inicio automático colocadas), `rpm -Va` informó solo de los dos archivos de paquetes que se modificaron y no informó de los diez que se añadieron ([resultados por método](https://blog.atomai.click/unpackaged-autostart-services/#results), en coreano).

### Diferencias entre dpkg y rpm

El [laboratorio](../labs/basics/07-systemd-autostart-file-origin-lab.md) confirma estas diferencias (dpkg 1.22.22, rpm 4.16).

| | dpkg | rpm |
|---|---|---|
| Qué compara | Actualmente, solo la huella MD5 del contenido ([dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html)) | Tamaño, huella digital, permisos, propietario, hora de modificación y más ([rpm(8)](https://rpm.org/docs/4.20.x/man/rpm.8.html), documentación de la versión 4.20) |
| Un archivo al que solo se le cambiaron los permisos | No lo informa | Lo informa como `M` |
| Código de salida cuando hay diferencias | 0 | 1 |
| Consultar el propietario a través de un enlace (`/bin/bash`) | No lo encuentra. Consulta la ruta resuelta con `realpath` | Lo encuentra |
| La ruta que imprime la comprobación del contenido | Tal como está registrada | Tal como está registrada. Un cambio en `/usr/lib/…` puede aparecer como `/lib/…`, así que resuelve los enlaces antes de comparar |

### Límites de los propios registros

- **Los registros no saben quiénes son las personas.** Solo indican qué paquete puso allí un archivo. Si el archivo no llegó mediante un paquete, «ninguno» es toda la respuesta.
- **Que un archivo pertenezca a un paquete no demuestra que sea seguro.** Si el paquete procede de una fuente confiable es otra cuestión.
- **root también puede modificar los registros.** Las huellas digitales de dpkg son archivos de texto en `/var/lib/dpkg/info/`. El propio manual de dpkg advierte que esta comprobación no debe considerarse una verificación de seguridad. Si sospechas que el servidor está en peligro, necesitas [un método que no confíe en las respuestas de ese servidor](https://blog.atomai.click/unpackaged-autostart-services/#found) (en coreano).

## 7. Por qué hay que consultar por separado el archivo de configuración y el ejecutable

Las dos partes pueden proceder de lugares distintos. Si consultas una, no verás la otra.

![Las dos partes del inicio automático y el origen de cada una. En cada par, el cuadro superior es el archivo de configuración y el inferior es el archivo que ejecuta. Primero, tanto systemd-tmpfiles-clean.service como systemd-tmpfiles pertenecen al paquete systemd y no se han modificado. Segundo, en el mismo servicio, la configuración no se ha modificado, pero sí el contenido del ejecutable; si solo consultas por la configuración, no lo detectas. Tercero, el drop-in lab.conf, que no pertenece a ningún paquete, invoca /bin/sh, un archivo normal del paquete dash; si solo consultas por el ejecutable, no lo detectas. Cuarto, kubelet.service y kubelet tampoco pertenecen a paquetes, pero son archivos normales de la imagen del nodo kind. Quinto, lab-clock.service y lab-clock tampoco pertenecen a paquetes y los añadió una persona en el laboratorio. Los registros de paquetes dan la misma respuesta para los casos cuarto y quinto.](../.gitbook/assets/en-basics-07-systemd-autostart-file-origin-0.svg)

- **Una configuración normal invoca un programa modificado** (número 2): si solo compruebas la unidad, nada parece estar mal. En la figura, solo se ha modificado el ejecutable.
- **Una configuración ajena a los paquetes invoca un programa normal** (número 3): el shell es un archivo normal de un paquete, y lo que realmente ocurre está en el comando o script que viene después.

Así se ve el caso número 3.

```text
$ cat /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
[Service]
ExecStartPost=/bin/sh -c 'echo "$(date -u +%%FT%%TZ) started by drop-in" >> /var/log/lab-clock.log'
$ dpkg -S /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
dpkg-query: no path found matching pattern /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
$ realpath /bin/sh
/usr/bin/dash
$ dpkg -S /usr/bin/dash
dash: /usr/bin/dash
```

Si solo hubieras consultado `/bin/sh`, te habrías quedado con «paquete `dash`, normal». No te detengas en la primera palabra de `Exec…`. Revisa también **el comando y los archivos que se le pasan**.

### Que un archivo no pertenezca a un paquete no significa que sea malicioso

Los números 4 y 5 de la figura dan la misma respuesta. Los registros de paquetes **no pueden distinguir** el kubelet normal de un archivo que alguien acaba de añadir. «No pertenece a un paquete» no es un veredicto, sino una lista de cosas que conviene investigar. Hay muchos archivos normales que no pertenecen a paquetes.

- Programas copiados directamente cuando se creó la imagen del nodo (AMI)
- Servicios creados durante el primer arranque por los datos de usuario (un script que se pasa a un servidor al iniciarlo) o por cloud-init, el programa que ejecuta ese script
- Programas instalados en `/usr/local` por una herramienta de despliegue o un administrador
- Unidades en `/run/systemd/generator`, que systemd crea en cada arranque

Así que la siguiente pregunta no es «¿puedo borrarlo?», sino **«¿cuál de estos elementos —la imagen, los datos de usuario o los registros de despliegue— indica que puso esto aquí?»** Compararlo con un servidor recién iniciado desde la misma imagen permite acotar la búsqueda rápidamente. Si nada lo explica, sigue [el orden de respuesta de la publicación del blog](https://blog.atomai.click/unpackaged-autostart-services/#found) (en coreano).

## 8. En un nodo de Kubernetes

### El kubelet también es un servicio de systemd

Cuando se inicia un nodo, systemd inicia containerd y el kubelet, y el kubelet inicia Pods. El kubelet tiene que ejecutarse todo el tiempo, así que algo debe administrarlo. Cuando se instala desde paquetes DEB o RPM, [se configura systemd para administrarlo](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/kubelet-integration/#the-kubelet-drop-in-file-for-systemd). Por lo tanto, puedes encontrar la configuración del kubelet en un nodo del mismo modo que la de cualquier otro servicio.

```text
$ systemctl is-active kubelet.service
active
$ dpkg -S /etc/systemd/system/kubelet.service /usr/bin/kubelet
dpkg-query: no path found matching pattern /etc/systemd/system/kubelet.service
dpkg-query: no path found matching pattern /usr/bin/kubelet
```

Este es un kubelet normal y funcional, aunque ninguna de sus dos partes aparece en los registros. Que pertenezca a un paquete **depende de cómo se haya creado el nodo**.

| Nodo | Unidad y ejecutable del kubelet | Evidencia |
|---|---|---|
| kind v0.33.0 (Kubernetes v1.37.0) | Ambos están fuera de los paquetes | Resultado del laboratorio |
| AMI de Amazon Linux 2023 para EKS 1.35 | Ambos están fuera de los paquetes | [Medición del blog](https://blog.atomai.click/unpackaged-autostart-services/#normal) (un servidor que no se unió a un clúster; versión indicada en el [plan de pruebas](https://blog.atomai.click/assets/data/unpackaged-autostart-services/plan.md); ambos en coreano) |
| Un nodo con DEB o RPM instalados según las instrucciones de kubeadm | Se espera que pertenezcan a un paquete | Documentación oficial. No lo hemos comprobado |

Una regla que diga «borra todo lo que no pertenezca a un paquete» eliminaría el kubelet de los dos primeros casos.

Bottlerocket se crea de otra manera. Su sistema de archivos raíz es de solo lectura y `/etc` está en memoria ([funciones de seguridad](https://github.com/bottlerocket-os/bottlerocket/blob/develop/SECURITY_FEATURES.md)), así que no puedes usar tal cual los directorios y comandos de paquetes de este documento. La publicación del blog describe [cómo comprobarlo](https://blog.atomai.click/unpackaged-autostart-services/#check) (en coreano).

### Los contenedores normalmente no tienen systemd

Cuando se inicia un contenedor, el programa indicado en la imagen se convierte directamente en el PID 1. Las imágenes de aplicaciones normalmente no incluyen systemd y, aunque lo incluyan, no leerá unidades a menos que se ejecute como PID 1. Por lo tanto, un archivo `.service` dentro de una imagen no se inicia por sí solo. La excepción son las imágenes diseñadas deliberadamente para ejecutar systemd como PID 1, como los nodos kind. Este es el interior del Pod del laboratorio.

```text
$ kubectl exec daemonset/lab-agent -- sh -c 'echo "PID 1: $(cat /proc/1/comm)"; command -v systemctl || echo "no systemctl"'
PID 1: sleep
no systemctl
```

También hay una trampa en el sentido contrario. Si investigas con `systemctl` o `dpkg` dentro de un contenedor, estarás investigando **ese contenedor**, no el nodo. Para revisar el inicio automático de un nodo, hazlo en el nodo.

### Por qué un DaemonSet vuelve a aparecer cuando se reemplaza un nodo

La configuración que inició el Pod no está en el disco del nodo, sino en el **servidor de API del clúster**. Cuando un nodo se une al clúster, un DaemonSet [también obtiene un Pod en ese nodo](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/). Por eso vuelve a aparecer incluso en un nodo completamente nuevo. **El lugar donde se almacena la configuración de inicio automático** determina qué ocurre después de un reemplazo.

| Dónde está la configuración | Reinicio del nodo | Reemplazo por un nodo nuevo |
|---|---|---|
| En el disco del nodo (unidades en `/etc`, cron) | Se ejecuta de nuevo | Desaparece |
| En el disco del nodo (manifiestos de Pods estáticos) | Se inicia de nuevo | Desaparece |
| Un servicio en la imagen del nodo (AMI) o un servicio creado por los datos de usuario | Se ejecuta de nuevo | Se vuelve a crear |
| En el clúster (DaemonSet, Deployment) | Se inicia de nuevo | Un DaemonSet también se inicia en el nodo nuevo |

Esto se aplica a nodos Linux normales con un disco en el que se puede escribir. La publicación del blog [midió las filas primera y tercera en Amazon Linux 2023](https://blog.atomai.click/unpackaged-autostart-services/#survive) (en coreano), y el laboratorio muestra el reemplazo de la última fila. De forma predeterminada, un script de datos de usuario [solo se ejecuta en el primer arranque](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html). Lo que vuelve a ejecutarse después de un reinicio es el servicio que creó el script.

El **Pod estático** de la segunda fila es un tipo excepcional de Pod. El kubelet [lee su manifiesto directamente](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/) de un directorio del nodo (`/etc/kubernetes/manifests` con kubeadm), sin pasar por el servidor de API. Por lo tanto, ese directorio, que se indica en la configuración del kubelet, también es un directorio de inicio automático.

Si encuentras un contenedor desconocido en un nodo, primero averigua quién creó su Pod.

```text
$ kubectl get pods -A -o custom-columns='NAME:.metadata.name,OWNER:.metadata.ownerReferences[*].kind'
NAME                                                  OWNER
lab-agent-z9d5r                                       DaemonSet
…
coredns-559f6c778d-9wkbp                              ReplicaSet
…
etcd-autostart-lab-control-plane                      Node
…
```

- `DaemonSet` o `ReplicaSet`: revisa la configuración del clúster.
- `Node`: es un Pod estático. Revisa el directorio de manifiestos de ese nodo.
- `<none>`: ningún controlador administra el Pod en este momento, a menudo porque alguien lo creó directamente.

Si no es un Pod, puede que se haya iniciado directamente con Docker o containerd, así que vuelve a revisar las unidades y los scripts del nodo.

Observar el **comportamiento** de los procesos en ejecución es tarea de otras herramientas, que se describen en [Seguridad en tiempo de ejecución](../security/08-runtime-security.md). La lista de lo que está configurado para iniciarse por sí solo es necesaria, aparte de esa supervisión.

## Los pasos en orden

Este es el orden para seguir hasta el final el recorrido de un programa desconocido.

| Paso | Pregunta | Dónde buscar |
|---|---|---|
| 1 | ¿Qué unidad lo inició? | `systemctl status <PID>` |
| 2 | ¿Qué invoca esa unidad? | `systemctl list-dependencies --reverse <unit>`, `systemctl list-timers --all` y la línea `TriggeredBy:` del paso 1 (timers, sockets) |
| 3 | ¿Qué archivos de configuración se leyeron realmente? | `systemctl cat <unit>`: el archivo de unidad y todos los drop-ins |
| 4 | ¿Qué archivos se ejecutan realmente? | Cada línea `Exec…`. Si invoca un shell, también el script que se le pasa |
| 5 | ¿Quién puso allí los archivos de los pasos 3 y 4, y siguen sin cambios? | Para cada archivo, consulta el propietario (`-S`, `-qf`) y el contenido (`-V`) |
| 6 | Si no pertenece a un paquete, ¿de dónde procede? | La imagen, los datos de usuario, los registros de despliegue, la persona responsable |

Estas son las respuestas, en el mismo orden, para `sleep infinity` de la escena inicial.

1. `lab-clock.service`
2. El enlace de `multi-user.target.wants/`
3. `/etc/systemd/system/lab-clock.service`
4. `/usr/local/bin/lab-clock`
5. Ninguno de los dos pertenece a un paquete
6. Los comandos del paso 3 del laboratorio

**Respuesta**: era un servicio que la persona que realizó el laboratorio añadió y habilitó. systemd y los registros de paquetes solo te llevan hasta el paso 5. La última respuesta procede de un registro de quién hizo qué; en este caso, ese registro es el documento del laboratorio. Sin un registro así, todavía no sabrías si es normal.

El recorrido también puede bifurcarse. Si el paso 1 lleva al servicio cron en vez de al servicio propio del programa, revisa la configuración de cron. Si aparece bajo `user@….service`, ve al directorio personal de ese usuario. Si se trata de un contenedor, ve a [lo que creó su Pod](#why-a-daemonset-comes-back-after-a-node-is-replaced). En Amazon Linux 2023, un trabajo de cron también puede aparecer como `session-<number>.scope` ([pam_systemd(8)](https://www.freedesktop.org/software/systemd/man/latest/pam_systemd.html)). Ese nombre también se usa para programas ejecutados por alguien que inició sesión, así que revisa la configuración de cron antes de concluir que lo ejecutó una persona.

Estos pasos no lo encuentran todo. Hay otras ubicaciones de inicio automático que no se cubren en este documento: `rc.local`, los scripts `per-boot` de cloud-init que se ejecutan en cada arranque, los trabajos `at`, los archivos de inicio del shell (`/etc/profile.d`, `.bashrc`), las reglas de udev y otros. Por ejemplo, si sigues hacia atrás un script `per-boot`, llegarás a cloud-init, un servicio normal de un paquete. **Aunque la unidad sea normal, revisa los directorios que lee su programa.** La [publicación del blog](https://blog.atomai.click/unpackaged-autostart-services/#check) (en coreano) incluye un script que comprueba varias ubicaciones a la vez y describe sus límites.

## Comprueba lo que has aprendido

Para comprobar si hay entradas de inicio automático en un servidor, ejecutaste `rpm -Va`. No aparece ninguna línea que mencione un archivo de unidad o un programa de servicio. ¿Puedes informar que no hay entradas de inicio automático desconocidas?

<details>
<summary>Mostrar respuesta</summary>

No. `rpm -Va` solo comprueba si los archivos instalados por paquetes coinciden con los registros. Las unidades y los scripts recién añadidos no están en los registros, así que no aparecen en el resultado. Para cada archivo de los directorios de inicio automático y para cada ejecutable que invoquen esos archivos, consulta también el propietario con `rpm -qf`. Que un archivo no tenga propietario no lo convierte por sí solo en malicioso; averigua quién lo puso allí.

</details>

## Pruébalo tú mismo

- [Laboratorio sobre el inicio automático de systemd y el origen de los archivos](../labs/basics/07-systemd-autostart-file-origin-lab.md): dentro de un nodo kind, añade un servicio, reinicia y compara los resultados de las comprobaciones de archivos modificados y añadidos.
- [Interpreta el resultado con el cuestionario](../quizzes/basics/07-systemd-autostart-file-origin-quiz.md)
