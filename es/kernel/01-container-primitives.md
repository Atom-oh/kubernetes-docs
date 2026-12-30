# Funciones del kernel detrás de los contenedores

> **Versiones compatibles**: Linux 6.1 / 6.12 / 6.18 (Amazon Linux 2023), Kubernetes 1.25+ (cgroup v2)
> **Última actualización**: 16 de octubre de 2026

## Qué abarca este documento

- Qué funciones del kernel se combinan para crear un contenedor y el hecho de que no existe un objeto «contenedor» en el kernel
- Qué cambió realmente en las operaciones al pasar de cgroup v1 a v2 (especialmente el diagnóstico de OOM)
- Qué lugar ocupan netfilter y conntrack en las redes de Kubernetes

## Primero: no existe un «contenedor» en el kernel

Este es el punto de partida para entender los contenedores. No existe ningún `struct container` ni una sola llamada al sistema que cree uno.

Un contenedor es **una convención que se construye combinando varias funciones independientes del kernel**. Cuando un entorno de ejecución (containerd, runc) inicia un proceso, aplica estas funciones en conjunto.

| Propósito | Función del kernel |
|---|---|
| **Qué puede ver** (aislamiento) | espacios de nombres |
| **Cuánto puede usar** (límites) | cgroups |
| **Qué puede hacer** (privilegios) | capacidades, seccomp, LSM (AppArmor/SELinux) |
| **Cómo se compone el sistema de archivos** | overlayfs (montaje de unión) |
| **Cómo fluye el tráfico** | veth, puente/enrutamiento, netfilter |

De que se trate de una combinación se desprenden dos conclusiones prácticas.

**Primero, el aislamiento no es todo o nada.** Algunos espacios de nombres pueden compartirse mientras otros están aislados. Un Pod de Kubernetes es exactamente eso: los contenedores del mismo Pod **comparten** los espacios de nombres de red e IPC, mientras que los espacios de nombres de montaje y PID suelen estar **separados**. Por eso los contenedores de un Pod pueden comunicarse entre sí mediante `localhost` (red compartida), pero no pueden ver los sistemas de archivos de los demás (montajes separados).

**Segundo, el aislamiento que se olvida se convierte en una brecha silenciosa.** El kernel no sabe «crear un contenedor», así que, si el entorno de ejecución no aplica un perfil de seccomp, la carga de trabajo simplemente se ejecuta sin él. Por eso la seguridad de los contenedores depende de la configuración del entorno de ejecución y de las políticas.

## Espacios de nombres: qué puede ver

Un espacio de nombres **separa el «espacio de nombres» de un recurso del kernel**, de modo que un mismo nombre o número se refiere a cosas distintas en espacios de nombres diferentes.

| Espacio de nombres | Aísla | En un Pod |
|---|---|---|
| **mnt** | Puntos de montaje | Por contenedor |
| **pid** | ID de proceso | Por contenedor (`shareProcessNamespace: true` los comparte dentro del Pod) |
| **net** | Interfaces, tablas de enrutamiento, reglas de netfilter, sockets, puertos | **Compartido por Pod** |
| **ipc** | IPC de System V, colas de mensajes POSIX | Compartido por Pod |
| **uts** | hostname, domainname | Compartido por Pod |
| **user** | Asignación de UID/GID | No se usa de forma predeterminada (ver más abajo) |
| **cgroup** | Ruta raíz de cgroup | Por contenedor |
| **time** | Hora de arranque, reloj monótono (5.6+) | No se usa |

### Por qué el espacio de nombres net es el límite del Pod

La identidad de un Pod se determina aquí. Kubernetes crea un espacio de nombres net por Pod (que mantiene el contenedor pause) y coloca **todos los contenedores de ese Pod en el mismo espacio de nombres net**.

Consecuencias:

- Los contenedores de un Pod comparten **la misma IP y el mismo espacio de puertos** → dos contenedores de un Pod no pueden enlazarse ambos al puerto 8080
- La comunicación mediante `localhost` funciona → es la base del patrón sidecar
- **Las reglas de netfilter también son específicas de cada espacio de nombres net** → por eso el contenedor init de una malla sidecar puede instalar reglas de iptables dentro del espacio de nombres net del Pod, y por eso esas reglas no afectan a todo el nodo (ver [Plano de datos del kernel de VPC Lattice](../service-mesh/vpc-lattice/07-kernel-datapath.md))
- Las tablas de enrutamiento también son independientes → `ip route` dentro de un Pod no muestra las del nodo

### Espacios de nombres user: por qué tardaron tanto en ser la opción predeterminada

Un espacio de nombres user asigna los UID/GID del contenedor a un rango distinto en el host. Esto reduce los privilegios de muchas operaciones que escapan del contenedor, pero **no garantiza** la contención frente a una vulnerabilidad del kernel u otra vía de escalada de privilegios.

Aun así, durante mucho tiempo no fue la opción predeterminada. La razón es la **propiedad de los archivos**. Los archivos de un volumen se registran con los UID del host; si el contenedor ve un UID distinto, los permisos no coinciden. Para resolverlo hay que traducir los UID en el momento del montaje (montajes con idmapped, kernel 5.12+), y los controladores de almacenamiento y CSI también deben admitirlo.

### Estado de la compatibilidad con espacios de nombres user en Kubernetes

Según la [referencia de puertas de funciones de Kubernetes](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/) y el [anuncio de disponibilidad general de v1.36](https://kubernetes.io/blog/2026/04/23/kubernetes-v1-36-userns-ga/), las etapas de madurez son las siguientes (diseño: [KEP-127](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/127-user-namespaces/kep.yaml)):

| Etapa | Versión |
|---|---|
| alfa | v1.25 |
| beta | v1.30 (habilitada de forma predeterminada desde v1.33) |
| **estable (GA)** | **v1.36** |

La puerta de función es `UserNamespacesSupport` y se aplica a kubelet y kube-apiserver. **A partir de 1.36 es GA, por lo que `hostUsers: false` funciona sin habilitar una puerta de función.**

::: warning Requiere verificación
Estas etapas de madurez corresponden a Kubernetes upstream. **Que EKS ofrezca esa versión y que el entorno de ejecución de contenedores y los controladores CSI admitan montajes con idmapped son cuestiones distintas.** Confirma la versión compatible con EKS y la combinación de entorno de ejecución y almacenamiento antes de adoptarla.
:::

Probado personalmente en Linux, no en un clúster: [cómo los espacios de nombres de montaje permiten que dos procesos abran la misma ruta y lean archivos distintos, aplicado a volúmenes ConfigMap en Pods de EKS](https://blog.atomai.click/eks-root-user-mode/) (en coreano).

## cgroups: cuánto puede usar

Los cgroups (grupos de control) **miden y limitan el uso de recursos de un grupo de procesos**. Aquí es donde acaban llegando, en última instancia, los `requests`/`limits` de Kubernetes.

### Diferencias estructurales entre v1 y v2

| Elemento | cgroup v1 | cgroup v2 |
|---|---|---|
| **Jerarquía** | **Un árbol independiente por controlador** (cpu, memory, blkio…) | **Un único árbol unificado** |
| **Pertenencia de procesos** | Puede pertenecer a grupos distintos según el controlador | Pertenece exactamente a un grupo |
| **Coordinación de memoria y E/S** | Difícil (los árboles separados no pueden coordinarse) | Posible (mismo árbol) |
| **Información de presión** | Ninguna | **PSI** (`cpu.pressure`, `memory.pressure`, `io.pressure`) |
| **Representación del límite de CPU** | `cpu.cfs_quota_us` / `cpu.cfs_period_us` | `cpu.max` (un archivo: «cuota período») |
| **Representación del límite de memoria** | `memory.limit_in_bytes` | `memory.max`, además de `memory.high` (presión suave) |
| **AMI de EKS AL2023** | - | **Predeterminada** |

El aspecto en que realmente perjudicaba el «árbol independiente por controlador» de v1 era **la coordinación de la recuperación de memoria con la E/S**. Cuando queda poca memoria y hay que descartar la caché de páginas, esa recuperación genera E/S de disco, y en v1 los dos controladores no sabían nada el uno del otro. El árbol unificado de v2 gestiona ambos en la misma jerarquía.

### Actualización de octubre de 2026: avanza la obsolescencia de cgroup v1

El blog de Kubernetes resumió el estado de la transición de cgroup v1 a v2 ([El cambio a cgroup v2 en Kubernetes](https://kubernetes.io/blog/2026/10/06/kubernetes-cgroups-v2-shift/), 6 de octubre de 2026). La gestión de cgroup v2 es estable desde v1.25 y la compatibilidad con cgroup v1 está en modo de mantenimiento desde v1.31; **a partir de v1.35, `failCgroupV1` de kubelet tiene el valor predeterminado `true`, por lo que kubelet ya no se inicia de forma predeterminada en un nodo con cgroup v1**. Establecer `failCgroupV1: false` en la configuración de kubelet es una excepción temporal; la eliminación total se sigue en KEP-5573. En los clústeres kubeadm, la comprobación previa SystemVerification trata cgroup v1 como un error con kubelet v1.35 o posterior (y como una advertencia con versiones anteriores de kubelet). Si usas una versión anterior a v1.35, migra todos los nodos Linux a cgroup v2 antes de actualizar.

### El mayor cambio operativo: el diagnóstico de OOM

Este es el hecho que debes conocer sobre cgroup v2.

> **`memory.current` incluye la caché de páginas.**

Por lo tanto, aunque la memoria que retiene realmente la aplicación (anon/RSS) esté muy por debajo del límite, leer muchos archivos acumula caché de páginas y hace que `memory.current` alcance el límite.

Aquí hay una distinción importante. **La caché de páginas se puede recuperar.** En condiciones normales, el kernel alcanza el límite, descarta la caché de páginas para hacer sitio y no se produce ningún OOM. El problema surge **cuando la recuperación no puede seguir el ritmo de las asignaciones**. Es entonces cuando actúa el OOM killer.

Implicaciones prácticas:

| Idea equivocada | Realidad |
|---|---|
| «Que `memory.current` esté cerca del límite significa que el OOM es inminente» | Puede incluir caché de archivos recuperable; inspecciona el uso de anon/file/kernel y la presión en vez de dar por sentada su composición |
| «Basta con mirar RSS» | Puede producirse un OOM con un RSS bajo (cuando la recuperación no puede seguir el ritmo) |
| «Aumentar el límite lo soluciona» | Si la causa es una recuperación lenta, volverá a ocurrir |

**Valores que hay que consultar al diagnosticar:**

| Archivo/valor | Significado |
|---|---|
| `memory.current` | Uso actual (incluye la caché de páginas) |
| `memory.stat` → `anon` | Memoria anónima (lo que retiene realmente la aplicación) |
| `memory.stat` → `file` | Caché de páginas |
| `memory.events` → `oom` / `oom_kill` | Casos de OOM / terminaciones por OOM |
| `memory.events` → `high` / `max` | Veces que se alcanzó el límite suave/duro |
| `memory.pressure` (PSI) | **Fracción de tiempo bloqueado** por la presión de memoria |

**PSI es especialmente útil** porque informa sobre la **presión (cuánto tiempo se esperó como consecuencia)** en lugar del uso (cuánto se usa). Un valor `some avg10` creciente en `memory.pressure` indica que se está dedicando tiempo a recuperar memoria, algo que un gráfico de uso por sí solo no mostrará.

### Límites y limitación de CPU: por qué puede haber lentitud incluso con poco uso

Un límite de CPU es un **límite de ancho de banda**. Un `cpu.max` de `20000 100000` significa «hasta 20 ms por período de 100 ms».

De ello se deriva algo contrario a la intuición. Si la aplicación realiza su trabajo en una ráfaga breve repartida entre varios subprocesos, **consume toda la cuota al principio del período y se detiene por la fuerza hasta que termina el período**. El uso promedio parece ser un 20 % bajo, mientras se disparan las latencias.

La situación empeora con varios subprocesos. Con 4 subprocesos ejecutándose a la vez, una cuota de 20 ms se consume en 5 ms de tiempo real. Los 95 ms restantes se pasan esperando.

**Diagnóstico:** `cpu.stat` → `nr_throttled` (períodos con limitación) y `throttled_usec` (tiempo total bajo limitación). Si `nr_throttled` representa una fracción significativa de `nr_periods`, el límite es la causa.

**Opciones de respuesta** (consulta [Optimización de recursos](../ops/10-resource-optimization.md) para el diseño de requests/limits):

- Aumentar o eliminar el límite (a cambio de reducir la estabilidad del nodo)
- Ajustar la cantidad de subprocesos de la aplicación al límite (`-XX:ActiveProcessorCount` de JVM, `GOMAXPROCS` de Go, etc.); **una discrepancia entre la cantidad de CPU que percibe el contenedor y su cuota real suele ser la causa raíz**
- Comprobar el tiempo real de bloqueo con PSI de `cpu.pressure`

## Privilegios: qué puede hacer

Incluso con el aislamiento (espacios de nombres) y los límites (cgroups) ya establecidos, reducir las **acciones** que puede realizar un proceso es una capa aparte.

| Función | Qué hace | En Kubernetes |
|---|---|---|
| **capacidades** | Conceder/eliminar privilegios de root como unidades específicas (`CAP_NET_ADMIN`, `CAP_SYS_ADMIN`, …) | `securityContext.capabilities.add/drop` |
| **seccomp** | Restringir el conjunto permitido de **llamadas al sistema** | `securityContext.seccompProfile` (se recomienda `RuntimeDefault`) |
| **LSM** (AppArmor/SELinux) | Controlar el acceso a archivos y a la red mediante políticas | `securityContext.appArmorProfile`, etc. |
| **no_new_privs** | Bloquear la escalada de privilegios mediante binarios setuid | `allowPrivilegeEscalation: false` |

Las tres capas responden a preguntas diferentes: las capacidades preguntan «¿tienes este privilegio?», seccomp pregunta «¿puedes llamar a esta llamada al sistema?» y LSM pregunta «¿puedes acceder a este objeto?». **Ninguna basta por sí sola; lo normal es combinarlas en capas.**

Cabe mencionar `CAP_NET_ADMIN`. El contenedor init de una malla sidecar lo necesita para instalar reglas de iptables, por eso la adopción de una malla plantea la pregunta en la revisión de seguridad: «¿Por qué tiene este Pod NET_ADMIN?».

## netfilter y conntrack: la realidad de las redes de Kubernetes

### netfilter

netfilter es un marco que proporciona **puntos de enganche** en lugares definidos de la pila de red del kernel. `iptables`, `nftables` e `ipvs` son herramientas de espacio de usuario que utilizan esos puntos de enganche o implementaciones basadas en ellos.

Principales puntos de enganche:

| Punto de enganche | Cuándo |
|---|---|
| `PREROUTING` | Llega un paquete, **antes** de la decisión de enrutamiento (punto de DNAT) |
| `INPUT` | Paquetes dirigidos a procesos locales |
| `FORWARD` | Paquetes que atraviesan el sistema |
| `OUTPUT` | Paquetes que salen desde el sistema |
| `POSTROUTING` | **Después** del enrutamiento, justo antes de salir (punto de SNAT/MASQUERADE) |

Dónde se usan estos puntos de enganche en Kubernetes:

- **Traducción de Service ClusterIP → IP del Pod**: DNAT en `PREROUTING`/`OUTPUT`
- **Traducción de origen para el tráfico del Pod → externo**: MASQUERADE en `POSTROUTING`
- **NetworkPolicy**: CNI inserta reglas en `FORWARD` y otros puntos (plano de datos de iptables de Calico)
- **Interceptación del tráfico de la malla sidecar**: REDIRECT en `OUTPUT`/`PREROUTING` dentro del espacio de nombres net del Pod

### Modos de kube-proxy: iptables, IPVS, nftables

La implementación de Service tiene tres variantes, y **el panorama cambió en 2025–2026**.

| Modo | Evaluación de reglas | Estado |
|---|---|---|
| **iptables** | El costo de búsqueda en la cadena de reglas depende de su disposición; la versión actual de kube-proxy optimiza las actualizaciones | Predeterminado si no se cambia explícitamente; verifica la implementación instalada |
| **IPVS** | Balanceador de carga L4 en el kernel, basado en hash, O(1) | **Obsoleto en Kubernetes 1.35 (diciembre de 2025)**; se prevé deshabilitarlo de forma predeterminada en 1.40 y eliminarlo en 1.43 |
| **nftables** | Búsqueda O(1) y **actualizaciones incrementales de reglas** | **GA en Kubernetes 1.33** (alfa en 1.29 → beta en 1.31). Requiere **kernel 5.13+** en los nodos de trabajo |

Cómo interpretar esto:

- **En los clústeres grandes, el cuello de botella del modo iptables es la cantidad de reglas y el costo de actualizarlas.** Cuantos más Services y Endpoints haya, más tarda la sincronización de kube-proxy y, durante ese intervalo, las reglas no están al día.
- **Si usas IPVS, necesitas un plan de migración.** El proyecto upstream prevé deshabilitarlo de forma predeterminada en 1.40 y eliminarlo en 1.43; consulta el [calendario vigente de KEP-5495](https://github.com/kubernetes/enhancements/blob/master/keps/sig-network/5495-deprecate-ipvs-mode-in-kube-proxy/README.md) al planificar. La alternativa recomendada es el modo nftables.
- Los nodos AL2023 ejecutan kernel 6.x, por lo que cumplen el requisito de kernel del modo nftables.
- Aunque nftables sea GA, **el valor predeterminado sigue siendo iptables**; debes cambiarlo explícitamente.

### conntrack: la fuente más frecuente de incidentes

Para que netfilter haga NAT, debe **recordar las conexiones**. Si reescribiste la dirección a la ida, tienes que deshacerlo a la vuelta. La tabla del kernel que guarda esa información es `nf_conntrack`.

En los modos de netfilter de kube-proxy, el NAT de Service depende del seguimiento de conexiones. Sin embargo, **también puede hacerse seguimiento del tráfico que no es NAT**, y los Services sin cabecera, los endpoints externos y las implementaciones de eBPF siguen rutas distintas. No des por hecho que todos los Services de Kubernetes usan obligatoriamente una única ruta de DNAT.

**El aspecto crucial es lo que ocurre cuando se agota la tabla.** No hay ningún error llamativo. Las conexiones nuevas **se descartan silenciosamente**, y la aplicación observa tiempos de espera o rechazos de conexión. Desde el lado de la aplicación no hay forma de saber por qué.

| Punto de observación | Significado |
|---|---|
| `/proc/sys/net/netfilter/nf_conntrack_count` | Entradas actuales |
| `/proc/sys/net/netfilter/nf_conntrack_max` | Límite máximo |
| `conntrack -S` → `insert_failed` | Fallos de inserción; correlaciónalos con count/max, los descartes y los registros del kernel en lugar de considerarlos, por sí solos, una prueba de agotamiento |
| `conntrack -S` → `drop` | Paquetes descartados |
| `dmesg` → `nf_conntrack: table full, dropping packet` | Advertencia del kernel |

**Una precaución específica de EKS.** kube-proxy también administra los valores de conntrack, y **EKS incluye de forma predeterminada un ConfigMap `kube-proxy-config` que tiene precedencia sobre los argumentos de la línea de comandos**. Por eso puedes aumentar el valor de sysctl en el nodo y kube-proxy puede volver a establecerlo. La manera correcta es ajustar `conntrack.maxPerCore`/`conntrack.min` en el ConfigMap y reiniciar el DaemonSet de kube-proxy.

Aumentar `nf_conntrack_max` **incrementa el uso de memoria del nodo**. Cada entrada consume memoria, así que no se puede aumentar sin límite; el valor debe ajustarse al tamaño del nodo. Encontrarás valores concretos en [Ajuste del kernel de nodos EKS](./03-eks-node-tuning.md).

::: warning Verifica la configuración activa de kube-proxy
Un informe histórico de Bottlerocket muestra que kube-proxy sobrescribía los valores de sysctl del nodo. Cuando se usa `--config`, edita la **configuración activa** (`conntrack.maxPerCore` y `conntrack.min`), no los indicadores CLI que esta sobrescribe. Establecer ambos en 0 delega intencionadamente el límite máximo al sysctl del nodo; confirma el comportamiento con la versión del complemento/versión desplegada y verifica el valor resultante en el nodo. Respeta el presupuesto de memoria del nodo.
:::

El problema histórico no demuestra que todas las versiones actuales de Bottlerocket se comporten igual. Lee la configuración efectiva y el valor real de sysctl después del despliegue.

### Cómo reducir la presión de conntrack

Hay enfoques que reducen la carga en sí.

- Los Services sin cabecera evitan el DNAT de Service VIP, pero **no eluden conntrack por sí mismos**.
- Cilium puede sustituir las funciones de kube-proxy/netfilter por mapas de eBPF; mide la presión que generan sus propios mapas y seguimiento, así como cualquier ruta de netfilter que siga activa.
- Reutilizar conexiones reduce la rotación de conexiones; verifica tanto la capacidad para conexiones establecidas como el comportamiento de los tiempos de espera.

## overlayfs: cómo se componen las capas de imagen

La superposición de las capas de las imágenes de contenedor, que aparecen como un único sistema de archivos, es un **montaje de unión**, concretamente `overlayfs`.

Tiene tres partes:

| Capa | Función |
|---|---|
| **lowerdir** | Solo lectura: capas de imagen (se pueden apilar varias) |
| **upperdir** | Escritura: cambios del contenedor |
| **merged** | Vista combinada que ve el contenedor |

La propiedad importante para las operaciones es **copy-up**. Al modificar un archivo de lowerdir, primero se copia **el archivo entero a upperdir** y luego se modifica. Por lo tanto:

- **Modificar ligeramente un archivo grande sigue teniendo el costo completo de la copia.** Cambiar un byte de un archivo de 1 GB copia 1 GB
- Las escrituras intensivas dentro de un contenedor consumen el disco del nodo (almacenamiento efímero)
- **Las rutas con muchas escrituras deben estar en volúmenes** (emptyDir, PVC, etc.)

## Resumen

- No existe un «contenedor» en el kernel. Es una **combinación** de espacios de nombres (aislamiento) + cgroups (límites) + capacidades/seccomp/LSM (privilegios) + overlayfs (sistema de archivos) + netfilter (red). Por eso el aislamiento es selectivo y el aislamiento que se olvida se convierte en una brecha silenciosa.
- **El espacio de nombres net es el límite del Pod.** De él se derivan el espacio compartido de IP/puertos, la comunicación mediante `localhost` y las reglas de netfilter específicas del Pod.
- En cgroup v2, **`memory.current` incluye la caché de páginas**. Para diagnosticar OOM se necesitan juntos `memory.stat` → `anon`, `memory.events` y **PSI (`memory.pressure`)**.
- Un límite de CPU es un **límite de ancho de banda**, por lo que la limitación genera picos de latencia incluso con poco uso. `cpu.stat` → `nr_throttled` proporciona pruebas.
- Para kube-proxy, **nftables es GA en 1.33 e IPVS está obsoleto en 1.35**; el proyecto upstream prevé deshabilitar IPVS de forma predeterminada en 1.40 y eliminarlo en 1.43. El valor predeterminado sigue siendo iptables.
- El agotamiento de conntrack puede hacer que se descarten conexiones nuevas. Diagnostica el problema con los contadores count/max, drop/insert y los registros; comprueba la configuración efectiva de kube-proxy antes de cambiar los límites.

Siguiente: [Pila de red del kernel](./02-network-stack.md) recorre la ruta completa que sigue un paquete.

## Referencias

- [Control Group v2: documentación del kernel de Linux](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [PSI: información sobre bloqueos por presión](https://docs.kernel.org/accounting/psi.html)
- [namespaces(7): manual de Linux](https://man7.org/linux/man-pages/man7/namespaces.7.html)
- [KEP-127: compatibilidad con espacios de nombres user](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/127-user-namespaces/README.md)
- [bottlerocket-os/bottlerocket#4221: límite de conntrack no aplicado](https://github.com/bottlerocket-os/bottlerocket/issues/4221)
- [Modo NFTables para kube-proxy (blog de Kubernetes)](https://kubernetes.io/blog/2025/02/28/nftables-kube-proxy/)
- [KEP-5495: obsolescencia del modo IPVS en kube-proxy](https://github.com/kubernetes/enhancements/blob/master/keps/sig-network/5495-deprecate-ipvs-mode-in-kube-proxy/README.md)
- [Ejecución de kube-proxy en modo nftables: prácticas recomendadas de EKS](https://docs.aws.amazon.com/eks/latest/best-practices/nftables.html)
- [Aumentar el límite de nf_conntrack_max en los nodos de EKS](https://repost.aws/knowledge-center/eks-increase-nf-conntrack-max-limit)
- [AMI de Amazon Linux 2023 optimizadas para Amazon EKS](https://aws.amazon.com/blogs/containers/amazon-eks-optimized-amazon-linux-2023-amis-now-available/)
