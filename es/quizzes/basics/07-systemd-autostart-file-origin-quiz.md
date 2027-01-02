# Cuestionario sobre los principios del inicio automático de systemd y el origen de los archivos

Este cuestionario sirve para practicar cómo leer la salida de los comandos y determinar qué se inicia automáticamente y de dónde procede un archivo. Solo se muestran las líneas pertinentes, y nombres como `app` y `report` son inventados.

1. Revisaste un servidor después de reiniciarlo. `report.service` se ejecuta todos los días. ¿Cuál es la razón más probable?

   ```text
   $ systemctl is-enabled report.service
   static
   $ systemctl list-timers
   NEXT                        LEFT  UNIT          ACTIVATES
   Sun 2026-12-27 03:00:00 UTC 9h    report.timer  report.service
   ```

   - A) `static` significa que siempre está activo, así que se ejecuta en cada arranque.
   - B) Se inició durante el arranque y ha seguido ejecutándose sin detenerse desde entonces.
   - C) `report.timer` inicia `report.service` cuando llega la hora.
   - D) Las salidas se contradicen, así que la configuración de systemd está dañada.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) `report.timer` inicia `report.service` cuando llega la hora.**

**Explicación:**
`static` significa que la unidad no tiene una sección `[Install]` y no se puede habilitar. No significa que la unidad nunca se ejecute. Un temporizador, un socket u otra unidad pueden iniciarla. Si al buscar entradas de inicio automático solo revisas los servicios `enabled`, no encontrarás casos como este.

</details>

2. Una actualización de un paquete incorporó una configuración nueva en `/usr/lib/systemd/system/app.service`. El servicio sigue ejecutándose con la configuración anterior después de reiniciarlo. ¿Por qué?

   ```text
   $ systemctl show app.service -p FragmentPath -p DropInPaths
   FragmentPath=/etc/systemd/system/app.service
   DropInPaths=
   $ rpm -V app
   $ rpm -qf /etc/systemd/system/app.service
   file /etc/systemd/system/app.service is not owned by any package
   ```

   - A) Solo se lee la unidad con el mismo nombre que está en `/etc`.
   - B) `rpm -V` no mostró nada, así que el paquete no se instaló correctamente.
   - C) systemd combina los dos archivos y usa el valor de `/usr/lib` cuando hay valores superpuestos.
   - D) Cambiar un archivo de unidad siempre requiere reiniciar el servidor.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Solo se lee la unidad con el mismo nombre que está en `/etc`.**

**Explicación:**
`FragmentPath` indica el archivo que realmente se leyó. Si tienen el mismo nombre, prevalece el de `/etc` y no se lee el archivo de `/usr/lib`. La combinación de archivos es lo que hacen los archivos drop-in. Que `rpm -V` no muestre nada solo significa que los archivos del paquete no han cambiado, no que estén en uso.

</details>

3. En un servidor Debian 13, comprobaste el origen del shell que invoca un servicio. ¿Cuál interpretación es correcta?

   ```text
   $ dpkg -S /bin/bash
   dpkg-query: no path found matching pattern /bin/bash
   $ realpath /bin/bash
   /usr/bin/bash
   ```

   - A) `bash` procede de fuera de los paquetes, lo que significa que alguien lo sustituyó.
   - B) Los registros de dpkg están dañados y hay que reconstruirlos.
   - C) `bash` no está instalado.
   - D) Todavía no lo sabes. Vuelve a consultarlo usando la ruta resuelta.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Todavía no lo sabes. Vuelve a consultarlo usando la ruta resuelta.**

**Explicación:**
dpkg busca la ruta tal como está registrada. En esta distribución, el paquete `bash` registra el archivo como `/usr/bin/bash`, por lo que no encuentra `/bin/bash`. Cuando la respuesta es «ninguno», primero comprueba si resolviste la ruta.

</details>

4. Estás buscando entradas de inicio automático en un servidor. Un colega dice: «`rpm -Va` no muestra ninguna línea sobre servicios, así que no se agregó ningún servicio nuevo». ¿Qué deberías responder?
   - A) Correcto. `rpm -Va` compara todos los archivos del disco con los registros.
   - B) Incorrecto. Los archivos agregados recientemente no aparecen en `rpm -Va`.
   - C) Correcto, pero ejecutar también `dpkg -V` da más certeza.
   - D) Incorrecto. `rpm -Va` no comprueba archivos de configuración, como las unidades.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Incorrecto. Los archivos agregados recientemente no aparecen en `rpm -Va`.**

**Explicación:**
La comprobación del contenido determina si los archivos instalados por un paquete siguen sin cambios. Un archivo que no instaló ningún paquete no forma parte de la comprobación, así que se omite sin aviso. `dpkg -V` tiene la misma limitación. También se comprueban los archivos de unidad instalados por un paquete. La marca `c` solo aparece en los archivos que el paquete registra como archivos de configuración (principalmente en `/etc`), y normalmente no en las unidades, así que no busques únicamente líneas con `c`.

</details>

5. Comprobaste el origen de ambas partes. ¿Qué deberías hacer a continuación?

   ```text
   $ systemctl show app.service -p FragmentPath
   FragmentPath=/usr/lib/systemd/system/app.service
   $ rpm -qf /usr/lib/systemd/system/app.service /usr/sbin/appd
   app-1.4-2.x86_64
   app-1.4-2.x86_64
   $ rpm -V app
   S.5....T.    /usr/sbin/appd
   ```

   - A) Seguir adelante, porque ambos archivos pertenecen al paquete `app`.
   - B) El archivo de unidad cambió, así que restaura la versión del paquete y reinicia el servicio.
   - C) Cambió el contenido del ejecutable, así que averigua quién lo cambió.
   - D) Hay una `T`, así que solo cambió la hora y el contenido sigue igual.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Cambió el contenido del ejecutable, así que averigua quién lo cambió.**

**Explicación:**
`5` significa que la huella digital del contenido es diferente, y `S` significa que el tamaño es diferente. Consultar únicamente quién es el propietario parece correcto, y comprobar solo la unidad también. Este estado solo aparece cuando haces ambas comprobaciones para cada parte. La causa podría ser una sustitución manual legítima, así que primero averíguala.

</details>

6. Un colega examinó el ejecutable de un servicio desconocido y concluyó: «Es un archivo normal del paquete `bash`, así que no hay ningún problema». ¿Qué pasó por alto?

   ```text
   $ systemctl cat helper.service
   # /etc/systemd/system/helper.service
   [Service]
   ExecStart=/usr/bin/bash /opt/helper/run.sh
   $ rpm -qf /usr/bin/bash
   bash-5.2.15-1.amzn2023.0.2.x86_64
   ```

   - A) Si `bash` es la versión más reciente.
   - B) No se comprobaron el archivo de unidad ni `/opt/helper/run.sh`.
   - C) Nada. El único programa que se ejecuta es `bash`.
   - D) Todos los servicios que invocan `bash` son maliciosos, así que habría que eliminarlos de inmediato.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) No se comprobaron el archivo de unidad ni `/opt/helper/run.sh`.**

**Explicación:**
La primera palabra de `ExecStart` es únicamente el programa que lee el script. También debes comprobar el archivo que se le pasa. Muchos servicios normales invocan scripts mediante un shell (el kubelet de un nodo kind también lo hace), así que esto por sí solo no demuestra que haya actividad maliciosa.

</details>

7. Una automatización que comprueba los nodos informa lo siguiente y pregunta: «¿Hay que eliminar los servicios que no pertenecen a ningún paquete?». ¿Qué deberías hacer?

   ```text
   $ rpm -qf /etc/systemd/system/kubelet.service /usr/bin/kubelet
   file /etc/systemd/system/kubelet.service is not owned by any package
   file /usr/bin/kubelet is not owned by any package
   ```

   - A) Eliminarlos, porque un ejecutable ajeno a los paquetes es señal de que el sistema está comprometido.
   - B) No los elimines. Comprueba si proceden de la imagen del nodo.
   - C) Elimínalos y reinstala el kubelet con `rpm`, así quedarán en el mismo estado.
   - D) Agrega los dos archivos a los registros de `rpm` para silenciar la advertencia.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) No los elimines. Comprueba si proceden de la imagen del nodo.**

**Explicación:**
«No pertenece a ningún paquete» significa que los registros de paquetes no saben quién puso el archivo allí. Compáralo con un nodo nuevo de la misma imagen y consulta los registros sobre cómo se creó la imagen. En la imagen de Amazon Linux 2023 para EKS y en los nodos kind, el kubelet realmente está fuera de los paquetes. Sin el kubelet, el nodo no puede ejecutar Pods. Por otra parte, el nombre `kubelet` por sí solo no demuestra que sea normal, así que confirma su origen.

</details>

8. Un nodo tenía dos programas desconocidos. Lo reemplazaste por un nodo nuevo que usa la misma AMI y los mismos datos de usuario. ¿Qué afirmación explica mejor el resultado?

   | | Nodo antiguo | Nodo nuevo |
   |---|---|---|
   | `/etc/systemd/system/sync-x.service` | Presente, en ejecución | Ausente |
   | Contenedor `agent-y` | En ejecución | En ejecución |

   - A) La configuración que inicia `agent-y` existe en algún lugar fuera del disco del nodo antiguo.
   - B) El reemplazo aún no ha terminado, así que el contenedor del nodo antiguo se trasladó al nuevo.
   - C) `agent-y` también es una unidad de systemd, así que búscala en `/etc/systemd/system` del nodo nuevo.
   - D) Ambos problemas están resueltos. `agent-y` desaparecerá pronto.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) La configuración que inicia `agent-y` existe en algún lugar fuera del disco del nodo antiguo.**

**Explicación:**
Al reemplazar el nodo, se elimina todo lo que solo estaba en su disco, como `sync-x`. Un DaemonSet del servidor API del clúster también crea un Pod en el nodo nuevo. Búscalo con `kubectl get daemonsets -A`. Los datos de usuario o la AMI también pueden iniciar un contenedor, así que revísalos si el clúster no da ninguna respuesta. Pero la desaparición de `sync-x` tampoco es el final. Si no sabes cómo llegó allí, puede volver a aparecer.

</details>

9. El directorio personal del usuario `dev` contiene `~/.config/systemd/user/notify.service`, habilitado como unidad de ese usuario. Se reinició el servidor y todavía nadie ha iniciado sesión. ¿Qué afirmación es correcta en este estado?

   ```text
   $ sudo systemctl list-unit-files | grep notify
   $ ls /var/lib/systemd/linger
   dev
   ```

   - A) `notify.service` no se ejecuta porque no aparece en la lista de `systemctl`.
   - B) Solo se ejecuta cuando `dev` inicia sesión, como todas las unidades de usuario.
   - C) El archivo está en el directorio equivocado porque ni siquiera `systemctl`, ejecutado como root, lo muestra.
   - D) Se ejecutó durante el arranque, aunque `dev` no haya iniciado sesión.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Se ejecutó durante el arranque, aunque `dev` no haya iniciado sesión.**

**Explicación:**
`/var/lib/systemd/linger` contiene los nombres de los usuarios que tienen habilitada la persistencia. La instancia de systemd de uno de esos usuarios se inicia durante el arranque e inicia las unidades del usuario. Por defecto, `systemctl` informa sobre las unidades del sistema, así que las unidades de usuario no aparecen ni siquiera cuando lo ejecutas como root. Revisa por separado los archivos de unidad de los directorios personales.

</details>

10. En un servidor, un programa desconocido llamado `backup-x` se ejecuta cada cinco minutos. Mientras se ejecutaba, consultaste su PID. ¿Dónde deberías buscar a continuación?

    ```text
    $ systemctl status 2417
    ● cron.service - Regular background program processing daemon
         CGroup: /system.slice/cron.service
                 ├─ 611 /usr/sbin/cron -f
                 ├─2415 /usr/sbin/CRON -f
                 └─2417 /opt/backup-x/run
    $ dpkg -S /usr/lib/systemd/system/cron.service /usr/sbin/cron
    cron: /usr/lib/systemd/system/cron.service
    cron: /usr/sbin/cron
    ```

    - A) `systemctl list-timers`. Se ejecuta cada cinco minutos, así que debe haber un temporizador.
    - B) En ningún sitio. Tanto la unidad como el ejecutable pertenecen a un paquete, así que es normal.
    - C) `/etc/crontab`, `/etc/cron.d/` y las crontabs de cada usuario.
    - D) `ExecStart` en `systemctl cat cron.service`. Ahí aparece `backup-x`.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) `/etc/crontab`, `/etc/cron.d/` y las crontabs de cada usuario.**

**Explicación:**
systemd solo conoce el servicio llamado cron. La línea que indica que se ejecute `backup-x` cada cinco minutos está en un archivo que lee cron. Aunque cron en sí sea un programa normal de un paquete, de todos modos tienes que comprobar qué escribió alguien en esos archivos. Después, averigua de dónde proceden tanto el archivo que contiene esa línea como `/opt/backup-x/run`.

</details>

## Documentos relacionados

- [Principios del inicio automático de systemd y del origen de los archivos](../../basics/07-systemd-autostart-file-origin.md)
- [Laboratorio sobre el inicio automático de systemd y el origen de los archivos](../../labs/basics/07-systemd-autostart-file-origin-lab.md)
