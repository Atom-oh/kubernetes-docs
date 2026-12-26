# Ajuste del kernel de nodos de EKS

> **Versiones compatibles**: Amazon Linux 2023 (kernel 6.1 / 6.12 / 6.18), Kubernetes 1.33+ (Amazon EKS)
> **Última actualización**: 13 de septiembre de 2026

## Qué abarca este documento

- Qué cambiar y qué dejar con los valores predeterminados en los nodos de EKS, y cómo decidirlo
- Las rutas concretas para aplicar parámetros del kernel en EKS y el inconveniente de cada una
- Qué implica operativamente la transición del kernel de AL2023 (6.1 → 6.18)

## Primero: deje la mayoría de los valores como están

Este es el consejo más importante de este documento.

Los valores predeterminados del kernel se eligen para **comportarse razonablemente en una amplia variedad de cargas de trabajo**, y el kernel ajusta muchos de ellos automáticamente bajo carga (por ejemplo, el ajuste automático de los búferes TCP). Los ajustes sin fundamento tienen tres costos.

| Problema | Ejemplo |
|---|---|
| **Configuración irreproducible** | Los valores difieren entre nodos, por lo que no se pueden reproducir los incidentes |
| **Fallos tras actualizar el kernel** | Un parámetro ajustable válido en 6.1 cambia de nombre, de ubicación o desaparece en 6.18 |
| **Anulación del ajuste automático** | Establecer explícitamente SO_RCVBUF/SO_SNDBUF por socket desactiva el ajuste automático de tamaño de ese socket; los límites de sysctl son un control diferente |

**La condición previa para ajustar es medir.** Siga este orden.

1. Identifique el síntoma (¿latencia? ¿pérdidas? ¿rendimiento?)
2. **Revise primero los contadores de descartes**: `insert_failed` en `conntrack -S`, `dropped` en `tc -s qdisc`, descartes de la NIC en `ethtool -S`
3. Modifique solo los parámetros correspondientes al punto donde aumenta ese contador
4. Mida antes y después en condiciones idénticas
5. Registre el cambio y su justificación como código (consulte las rutas de aplicación más abajo)

Para conocer el método de medición, consulte los experimentos del [Pod Network Benchmark](../networking/06-pod-network-benchmark.md).

## Rutas de aplicación: cómo cambiar los parámetros del kernel en EKS

Hay varias maneras, y **cada una tiene un alcance y un inconveniente distintos.** En la práctica, es importante entender bien estas diferencias.

| Ruta | Alcance | Persistencia | Notas |
|---|---|---|---|
| **Arranque del nodo** (User Data / `nodeadm`) | Nodo completo | Se vuelve a aplicar al reemplazar el nodo | AL2023 usa la configuración de `nodeadm`. Es la opción más estándar |
| **Configuración de Bottlerocket** (`settings.kernel.sysctl`) | Nodo completo | Se administra como configuración del nodo | Bottlerocket es inmutable, así que esta es la única ruta |
| **`securityContext.sysctls` del Pod** | **Solo el espacio de nombres de red del Pod** | Especificación del Pod | **Solo sysctls con espacio de nombres.** Muchos valores `net.*` cumplen esta condición |
| **DaemonSet de inicialización con privilegios** | Nodo completo | Se vuelve a aplicar cuando se reinicia el Pod | Se usa con frecuencia, pero requiere privilegios (un aspecto que debe revisarse por seguridad) |
| **ConfigMap `kube-proxy-config`** | Relacionado con conntrack | Administrado por kube-proxy | **En EKS, esto tiene prioridad sobre los argumentos de la CLI** |
| **`EC2NodeClass` de Karpenter** | Grupo de nodos | Durante el aprovisionamiento del nodo | Administra User Data de forma declarativa |

### Dos aspectos que se pasan por alto fácilmente

**Primero, la diferencia entre sysctls con espacio de nombres y los que no lo tienen.** Muchos valores `net.*` se pueden establecer por espacio de nombres de red, así que `securityContext.sysctls` del Pod puede modificarlos. En cambio, `vm.*`, `fs.*` y **algunos valores como `net.netfilter.nf_conntrack_max` son globales al nodo** y no se pueden cambiar desde la especificación de un Pod.

Además, kubelet rechaza los sysctls «inseguros» de forma predeterminada. Si necesita uno, permítalo explícitamente con `--allowed-unsafe-sysctls`, que es una configuración del nodo.

**Segundo, kube-proxy sobrescribe conntrack.** Esto se mencionó en [Container Kernel Features](./01-container-primitives.md), pero es el inconveniente que se encuentra con más frecuencia en la práctica, así que vale la pena repetirlo: EKS incluye de forma predeterminada un ConfigMap `kube-proxy-config` y **este tiene prioridad sobre los argumentos de la línea de comandos.** kube-proxy puede revertir un aumento de sysctl aplicado durante el arranque.

::: warning Requiere verificación
En Bottlerocket, aumentar el límite de conntrack mediante `settings.kernel.sysctl` no surte efecto ([bottlerocket-os/bottlerocket#4221](https://github.com/bottlerocket-os/bottlerocket/issues/4221), presentado en septiembre de 2024). La causa es que **el archivo de configuración de kube-proxy (`/var/lib/kube-proxy-config/config`) tiene prioridad sobre los argumentos de la línea de comandos.**

Al usar un archivo de configuración de kube-proxy, cambie los campos **`conntrack.maxPerCore`/`conntrack.min`** si delega intencionalmente la administración del límite al sysctl del nodo. Que ambos estén configurados en 0 no justifica depender de indicadores de la CLI que se ignoran por `--config`. Antes del despliegue, confirme la conciliación del complemento administrado y que haya memoria disponible suficiente.

**No se pudo confirmar si esto se resolvió en una versión específica de Bottlerocket.** Independientemente de la ruta que use, verifique el valor real en el nodo después de aplicarlo.

```bash
# Check the actually applied values on the node
cat /proc/sys/net/netfilter/nf_conntrack_max
cat /proc/sys/net/netfilter/nf_conntrack_count
conntrack -S | head
```
:::

## Versión del kernel: transición de AL2023 de 6.1 → 6.18

Este es el cambio que conviene conocer ahora mismo.

| Fecha | Qué |
|---|---|
| Marzo de 2023 | AL2023 se lanzó con el kernel **6.1** |
| Abril de 2025 | Se añadió compatibilidad con el kernel **6.12** |
| **17 de agosto de 2026** | **El kernel predeterminado de las AMI `al2023-ami-kernel-default` cambió de 6.1 a 6.18** |

**De esto se desprenden dos consecuencias.**

Cambió la **familia de AMI** con el kernel predeterminado, pero el reemplazo usa la AMI seleccionada por la plantilla de lanzamiento o la política de aprovisionamiento. Un ID de AMI fijado no cambia el kernel solo porque se inicie un nodo nuevo. Una búsqueda actualizada de la AMI más reciente o predeterminada puede seleccionar un kernel nuevo; las AMI optimizadas para EKS tienen su propio proceso de selección de versiones.

Si necesita fijar una versión del kernel, use explícitamente **AMI específicas de la versión** (`al2023-ami-kernel-6.1-*`, etc.).

[Principios sobre kernels instalados y en ejecución](./06-installed-vs-running-kernel.md) explica por qué el kernel instalado y el kernel en ejecución de un nodo pueden diferir, y qué significa `kernelVersion` de un nodo.

**Qué revisar cuando cambia el kernel:**

| Elemento | Motivo |
|---|---|
| Existencia y ubicación de los parámetros ajustables | Los nombres pueden cambiar o pasar de sysctl a debugfs entre versiones |
| Componentes que dependen de módulos del kernel | Programas eBPF, funciones específicas de CNI, controladores de GPU, módulos personalizados |
| Comportamiento del planificador | EEVDF en 6.6 y versiones posteriores (más abajo); puede notarse en cargas de trabajo sensibles a la latencia |
| Regresiones de rendimiento | Vuelva a medir los benchmarks para cada versión del kernel |

**Recomendación**: trate una transición del kernel **con la misma importancia que una actualización de versión de Kubernetes.** Valide en un entorno de pruebas con el mismo kernel, vuelva a medir su línea base de rendimiento y después impleméntela en producción.

## CPU: planificación y limitación

### EEVDF: qué cambió en 6.6

En Linux 6.6, la lógica de selección de tareas de CFS se reemplazó por **EEVDF** (Earliest Eligible Virtual Deadline First).

Lo importante es entender con precisión **qué cambió y qué no.**

| Cambió | No cambió |
|---|---|
| **Cómo se elige la siguiente tarea** (en función de plazos virtuales) | Mecanismo de vruntime, cálculo de pesos |
| Decisión de desalojo preventivo para una tarea que se despierta: **comparación de plazos** en lugar de una heurística (`sched_wakeup_granularity_ns`) | Planificación por grupos (cgroup cpu.weight), balanceo de carga |

Por lo tanto, es correcto entenderlo como **una evolución que reemplazó la lógica de selección, no como un reemplazo total de CFS.** El cambio se encuentra dentro de `fair_sched_class`.

En la práctica: **las características de latencia al despertar pueden cambiar para las cargas de trabajo sensibles a la latencia.** Por lo general, mejoran, pero si el p99 cambia al pasar del kernel 6.1 al 6.18, este es un posible factor.

### Dónde están realmente los parámetros ajustables

Confirmado en el código fuente del kernel (`kernel/sched/debug.c`):

| Elemento | Estado |
|---|---|
| `sched_latency_ns` | **Eliminado**: ya no hay referencias en `kernel/sched/fair.c` |
| `sched_wakeup_granularity_ns` | **Eliminado** (igual que el anterior) |
| **`/sys/kernel/debug/sched/base_slice_ns`** | **El equivalente actual.** La variable interna es `sysctl_sched_base_slice`, expuesta en debugfs como `base_slice_ns` |

Así que los parámetros ajustables de latencia y de heurística de desalojo preventivo de la época de CFS ya no existen: se consolidaron en **un único intervalo de tiempo base (`base_slice_ns`)**. Tenga en cuenta que el nombre no lleva el prefijo `sched_`; la ruta es `/sys/kernel/debug/sched/base_slice_ns`.

Por otra parte, EEVDF permite que una tarea **solicite su propio intervalo de tiempo** mediante la llamada al sistema `sched_setattr()`. Para las aplicaciones sensibles a la latencia, esa ruta es más adecuada que modificar un parámetro ajustable global.

**Los parámetros ajustables del planificador siguen sin ser un objetivo de ajuste recomendado.** debugfs es una interfaz de depuración del kernel y puede no estar montada en producción; además, en la mayoría de los casos, es mejor ajustar la cantidad de hilos de la aplicación o los límites del cgroup.

### Límites de CPU: cuándo la limitación es el verdadero problema

Como se explica en [Container Kernel Features](./01-container-primitives.md), un límite de CPU es un límite de ancho de banda, por lo que causa latencia incluso con un uso bajo.

**Diagnóstico:**

```bash
# cgroup v2: from the container's cgroup path
cat cpu.stat
# nr_periods, nr_throttled, throttled_usec
```

Si `nr_throttled / nr_periods` representa una fracción significativa, el límite es la causa.

**Prioridad de las respuestas** (consulte [Resource Optimization](../ops/10-resource-optimization.md) para ver el diseño):

1. **Haga coincidir la cantidad de CPU que percibe la aplicación con el límite.** Esta es la causa raíz que más se pasa por alto: si el entorno de ejecución dentro del contenedor detecta todos los núcleos del nodo y crea esa cantidad de hilos, agotará la cuota de inmediato. Configure `-XX:ActiveProcessorCount` de JVM, `GOMAXPROCS` de Go, `UV_THREADPOOL_SIZE` de Node.js, etc., para que coincidan con el límite
2. **Aumente el límite**, a costa de la estabilidad del nodo
3. **Si la sensibilidad a la latencia es extrema, considere eliminar el límite**, pero gestione el riesgo de que un vecino ruidoso consuma recursos mediante las solicitudes y la separación de nodos
4. Compruebe el tiempo real de espera con PSI `cpu.pressure`

La **política estática de CPU Manager** (núcleos dedicados) es un mecanismo distinto y válido para las cargas de trabajo sensibles a la latencia. Reduce el uso del nodo, por lo que debe estar justificada.

## Memoria: OOM y presión

### Qué ajustar y qué dejar como está

| Parámetro | Recomendación |
|---|---|
| `vm.swappiness` | Tradicionalmente, Kubernetes da por hecho que el intercambio está desactivado. La compatibilidad con el intercambio ha madurado, pero **confirme el estado de compatibilidad antes de habilitarlo en EKS** |
| `vm.overcommit_memory` | **Mantenga el valor predeterminado.** Cambiarlo dificulta predecir los modos de fallo de asignación de los contenedores |
| `vm.min_free_kbytes` | Margen para recuperación de memoria. Un valor demasiado bajo aumenta el riesgo de OOM ante asignaciones bruscas. **Considérelo solo en nodos con mucha memoria y ráfagas intensas** |
| `vm.max_map_count` | **Un ajuste realmente necesario para Elasticsearch/OpenSearch** y similares; el valor predeterminado es bajo y se alcanza el límite de mmap |
| `kernel.pid_max` | Cuando se agotan los PID en nodos de alta densidad |

`vm.max_map_count` suele ser un caso real: el software de la familia OpenSearch asigna mediante mmap muchos archivos y no puede iniciarse con el valor predeterminado. Es un buen ejemplo de «ajuste justificado»: hay un síntoma claro, el parámetro es la causa directa y el proveedor documenta un valor.

### Reservas de kubelet: antes que los parámetros del kernel

Para la estabilidad del nodo, **las reservas de recursos de kubelet tienen más impacto que los ajustes del kernel.**

| Configuración | Propósito |
|---|---|
| `--system-reserved` | Reserva recursos para el sistema operativo y los demonios del sistema |
| `--kube-reserved` | Reserva recursos para kubelet y el entorno de ejecución de contenedores |
| `--eviction-hard` | Desaloja Pods al alcanzar este umbral |

Si las reservas son insuficientes, los Pods consumen toda la memoria del nodo y **el propio kernel o kubelet se queda sin memoria (OOM).** El nodo pasa a `NotReady` y todos los Pods que se ejecutan en él se ven afectados; es un resultado mucho peor que un OOM de un Pod individual.

**Es mejor desalojar que sufrir un OOM.** El desalojo es la forma controlada en que Kubernetes mueve un Pod; el asesino de OOM es el kernel, que termina un proceso abruptamente. El objetivo es establecer `--eviction-hard` para que Kubernetes intervenga antes de que se produzca un OOM del kernel.

### Observar la presión con PSI

PSI de cgroup v2 ofrece una señal mejor que el uso.

```bash
# Whole node
cat /proc/pressure/memory
cat /proc/pressure/cpu
cat /proc/pressure/io

# A specific cgroup
: "${KERNEL_CGROUP_PATH:?Set the inspected cgroup directory}"
cat "$KERNEL_CGROUP_PATH/memory.pressure"
```

`some avg10` es la fracción de los últimos 10 segundos durante la cual **al menos una tarea estuvo esperando por ese recurso.** Si el gráfico de uso parece tranquilo, pero este valor aumenta, significa que se está dedicando tiempo a la recuperación de memoria o a la contención.

## Red: ajustes justificados

### conntrack

Como se explicó, **es el elemento que más a menudo provoca incidentes reales.**

| Elemento | Contenido |
|---|---|
| Síntoma | Se descartan conexiones nuevas de forma silenciosa. La aplicación solo ve tiempos de espera o rechazos |
| Evidencia que debe correlacionarse | Aumento de **`insert_failed`** en `conntrack -S`; esto por sí solo no demuestra que la tabla esté agotada |
| Señales secundarias | `nf_conntrack: table full` en `dmesg`, proporción de `nf_conntrack_count` / `nf_conntrack_max` |
| Ruta de ajuste | **`conntrack.maxPerCore` / `conntrack.min` en el ConfigMap `kube-proxy-config`** (tiene prioridad en EKS) |
| Costo | Memoria del nodo por entrada. No se puede aumentar sin límite |
| Solución de fondo | Reducir la rotación de conexiones; investigar la presión sobre el plano de datos o los mapas. El DNS sin cabecera, por sí solo, no desactiva el seguimiento |

Conviene saber **por qué se usa `maxPerCore`**. Al ser por núcleo y no un valor absoluto, el mismo ajuste escala proporcionalmente según el tamaño del nodo. Fijar un valor absoluto (`nf_conntrack_max`) asigna recursos de más a los nodos pequeños y de menos a los grandes.

También se pueden ajustar los tiempos de espera: reducir `nf_conntrack_tcp_timeout_established` (cuyo valor predeterminado es muy largo) libera entradas antes. Tenga cuidado de no interrumpir conexiones legítimas de larga duración.

### Búferes y colas de sockets

| Parámetro | Cuándo |
|---|---|
| `net.core.somaxconn` | **Cuando se desborda la cola de aceptación.** Es un ajuste común en servidores que reciben ráfagas de conexiones |
| `net.ipv4.tcp_max_syn_backlog` | Durante ráfagas de SYN |
| `net.core.netdev_max_backlog` | **Cuando softirq de recepción no puede seguir el ritmo** |
| `net.ipv4.tcp_rmem` / `tcp_wmem` | Límites y valores predeterminados para el tamaño de TCP; cambiar estos valores no desactiva por sí solo el ajuste automático. Ajuste solo si hay mediciones de BDP y memoria que lo justifiquen |
| `net.ipv4.ip_local_port_range` | **Cuando se agotan los puertos de origen.** En la práctica, sucede en nodos con mucho tráfico de salida |
| `net.ipv4.tcp_tw_reuse` | Cuando se acumula TIME_WAIT. Aplíquelo comprendiendo su comportamiento |

**`somaxconn` e `ip_local_port_range` son ejemplos representativos de ajustes justificados.** El primero tiene un contador de evidencia (`TcpExtListenOverflows` en `nstat`), y el segundo aparece directamente como fallos de conexión.

Mantenga límites razonables para `tcp_rmem`/`tcp_wmem` salvo que las mediciones justifiquen cambios. Linux documenta que establecer explícitamente **los valores SO_RCVBUF/SO_SNDBUF del socket** desactiva el ajuste automático correspondiente por socket; no confunda esto con establecer los valores mínimo, predeterminado y máximo de sysctl.

### qdisc

Si se confirman descartes dentro del nodo (`dropped` en `tc -s qdisc`), este es el objetivo.

- **`fq_codel`**: mitigación del bufferbloat (cuando el problema es la latencia)
- **`fq`**: control de ritmo (cuando se usa bbr)
- Aumentar la longitud de la cola (`txqueuelen`) reduce los descartes, pero **aumenta la latencia.** Decida teniendo en cuenta esta compensación

### Distribución de interrupciones

Si `/proc/interrupts` muestra una concentración en un solo núcleo y `mpstat -P ALL` muestra un aumento de `%soft` en ese núcleo, revise RSS/RPS/RFS. Dicho esto, **los controladores ENA y los tipos de instancia actuales usan varias colas con RSS de forma predeterminada**, por lo que rara vez se convierte en un problema.

### Modo de kube-proxy

No es un parámetro del kernel del nodo, pero es el factor que más influye en el rendimiento del plano de datos.

| Situación | Recomendación |
|---|---|
| Muchos Services, modo iptables | **Considere el modo nftables**: disponibilidad general en 1.33, búsquedas O(1) y actualizaciones incrementales. Requiere el kernel 5.13 o posterior (AL2023 cumple este requisito) |
| **Uso del modo IPVS** | **Se necesita un plan de migración**: obsoleto en 1.35; el proyecto de upstream prevé desactivarlo de forma predeterminada en 1.40 y eliminarlo en 1.43. nftables es el reemplazo recomendado |
| Mantener el valor predeterminado | Incluso con nftables disponible de forma general, **iptables sigue siendo el modo predeterminado**; cambiarlo es una decisión explícita |

## Almacenamiento

| Parámetro | Contenido |
|---|---|
| **Planificador de E/S** | `none` (o `mq-deadline`) es lo habitual para NVMe. Los planificadores complejos aportan poco en NVMe |
| `vm.dirty_ratio` / `dirty_background_ratio` | Volumen de almacenamiento en búfer para escrituras. Afecta el comportamiento de la latencia durante las ráfagas de escritura |
| **Almacenamiento efímero** | Más que los parámetros del kernel, **el verdadero problema es el costo de copy-up de overlayfs**; traslade las rutas con muchas escrituras a volúmenes ([Container Kernel Features](./01-container-primitives.md)) |
| **Rendimiento de EBS** | No es un asunto del kernel, sino del tipo de volumen y de la configuración de IOPS y rendimiento ([EBS gp2 vs gp3 Benchmark](../storage/01-ebs-gp2-gp3-benchmark.md)) |

## Según la carga de trabajo

Una tabla organizada a partir de los síntomas.

| Carga de trabajo | Ajustes que suelen ser necesarios | Contadores de evidencia |
|---|---|---|
| **Gateways/proxies con muchas conexiones** | Límite de conntrack, `somaxconn`, `ip_local_port_range` | `insert_failed`, `TcpExtListenOverflows`, agotamiento de puertos |
| **Sensible a la latencia (trading, tiempo real)** | Revisar los límites de CPU, la política estática de CPU Manager, `fq_codel` | Limitación en `cpu.stat`, `cpu.pressure` |
| **Alto rendimiento (procesamiento por lotes, datos)** | Límites de búfer (solo para grandes distancias), `netdev_max_backlog` | `dropped` de qdisc, desequilibrio de softirq |
| **Búsqueda/indexación (OpenSearch, etc.)** | **`vm.max_map_count`**, límites de descriptores de archivos | Registros de fallos al iniciar |
| **Nodos de alta densidad** | `kernel.pid_max`, reservas de kubelet, umbrales de desalojo | Agotamiento de PID, nodo `NotReady` |
| **Nodos de blockchain** | Descriptores de archivos, IOPS de disco, búferes de sockets | [Blockchain Node Operations](../blockchain/02-nodes-on-eks.md) |

## Cómo administrar los cambios

A largo plazo, **la manera de administrar los ajustes es más importante que los ajustes en sí.**

| Principio | Motivo |
|---|---|
| **Administrar como código** (`EC2NodeClass` de Karpenter, plantillas de lanzamiento, configuración de Bottlerocket) | Evita que los valores difieran entre nodos |
| **Registrar la justificación en comentarios** | Si nadie recuerda «por qué este valor» seis meses después, nadie podrá revertirlo |
| **Separar los grupos de nodos** | Las distintas características de las cargas de trabajo requieren ajustes distintos. No imponga el mismo perfil a todo |
| **Fijar el kernel o planificar la transición** | Las AMI `kernel-default` cambian de kernel sin avisar |
| **Verificar los valores reales después de aplicarlos** | Especialmente conntrack (otro componente podría sobrescribirlo) |
| **Medir antes y después en condiciones idénticas** | Sin mediciones, los ajustes se convierten en superstición |

## Resumen

- **Deje la mayoría de los valores predeterminados.** El kernel se ajusta automáticamente bajo carga, y los ajustes sin fundamento generan configuraciones irreproducibles y fallos al actualizar el kernel.
- La condición previa para ajustar es medir. **Empiece por los contadores de descartes**: `insert_failed`, `dropped` de qdisc y descartes de la NIC.
- Verifique la AMI seleccionada y el kernel en ejecución. Las familias de AMI predeterminadas pueden avanzar; los ID de AMI fijados no cambian automáticamente al reemplazar nodos.
- La causa raíz de la limitación de CPU suele ser **la discrepancia entre la cantidad de CPU que percibe la aplicación y su cuota.** Empiece por `GOMAXPROCS`/`ActiveProcessorCount`.
- Para la estabilidad del nodo, **las reservas de kubelet y los umbrales de desalojo** son más eficaces que los ajustes del kernel. Es mejor desalojar que sufrir un OOM del kernel.
- Los ajustes justificados representativos son **el límite de conntrack, `somaxconn`, `ip_local_port_range` y `vm.max_map_count`**; todos tienen contadores de evidencia directos.
- Los límites de sysctl de TCP y las anulaciones del ajuste automático por socket son cosas distintas; ajuste solo cuando haya mediciones que lo justifiquen.
- **Si utiliza el modo IPVS, necesita un plan de migración** (obsoleto en 1.35; se prevé desactivarlo de forma predeterminada en 1.40 y eliminarlo en 1.43). Antes del despliegue, confirme el cronograma vigente de KEP-5495 enlazado más abajo.

## Referencias

- [Amazon Linux 2023: actualización del kernel de Linux](https://docs.aws.amazon.com/linux/al2023/ug/kernel-update.html)
- [AMI de Amazon Linux 2023 optimizadas para Amazon EKS](https://aws.amazon.com/blogs/containers/amazon-eks-optimized-amazon-linux-2023-amis-now-available/)
- [Aumentar el límite de nf_conntrack_max en nodos de EKS](https://repost.aws/knowledge-center/eks-increase-nf-conntrack-max-limit)
- [Ejecutar kube-proxy en modo nftables: prácticas recomendadas para EKS](https://docs.aws.amazon.com/eks/latest/best-practices/nftables.html)
- [KEP-5495: dejar obsoleto el modo IPVS en kube-proxy](https://github.com/kubernetes/enhancements/blob/master/keps/sig-network/5495-deprecate-ipvs-mode-in-kube-proxy/README.md)
- [Planificador EEVDF: documentación del kernel de Linux](https://docs.kernel.org/scheduler/sched-eevdf.html)
- [kernel/sched/debug.c: definiciones de parámetros ajustables de debugfs](https://github.com/torvalds/linux/blob/master/kernel/sched/debug.c)
- [bottlerocket-os/bottlerocket#4221: no se aplica el límite de conntrack](https://github.com/bottlerocket-os/bottlerocket/issues/4221)
- [PSI: información sobre bloqueos por presión](https://docs.kernel.org/accounting/psi.html)
- [Reservar recursos de cómputo para demonios del sistema (Kubernetes)](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/)
- [Uso de sysctls en un clúster de Kubernetes](https://kubernetes.io/docs/tasks/administer-cluster/sysctl-cluster/)
- [Resource Optimization](../ops/10-resource-optimization.md) / [Pod Network Benchmark](../networking/06-pod-network-benchmark.md)
