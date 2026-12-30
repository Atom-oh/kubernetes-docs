# Experimentos de producción con Spot en EKS y evaluación de resultados

> **Última actualización**: 14 de septiembre de 2026
> **Estado de las mediciones**: MEDIDO PARCIALMENTE (carga estable, drenaje, una recuperación de Spot, bloqueo por PDB y una transición explícita a On-Demand). La sección 7 presenta los resultados y los registros sin procesar.
> **Alcance**: cargas de trabajo tolerantes a interrupciones en EKS Auto Mode, Karpenter autogestionado o grupos de nodos administrados de EKS

Evalúe la adopción de Spot según si **los SLO del servicio y la corrección de los datos sobreviven a la recuperación de nodos** y, después, según el ahorro. Mida una línea de base de On-Demand y compare la disponibilidad y el costo efectivo de una configuración mixta con una carga equivalente. Las cifras y duraciones propuestas en las secciones 1–6 son **ejemplos de diseño de experimentos**. La sección 7 identifica por separado las mediciones reales; ninguna de ellas constituye una garantía de AWS.

El diseño complementario es **más CPU al inicio → reducción de CPU en el mismo lugar después de la inicialización → conservación de Guaranteed QoS**. Su objetivo es acortar la inicialización del Pod de reemplazo y mantener coherentes los ajustes de recursos en estado estable. Consulte la [configuración de recursos por fase](#phase-aware-resizing) y el [experimento combinado E10](#e10-startup-resizing) que aparecen más abajo. Las mediciones existentes de E0–E9 no validaron esta configuración.

El [informe original del experimento y la correspondencia con las cargas de trabajo](#phase-aware-workloads) enlaza el documento proporcionado sobre el controlador en Go y describe su alcance para Deployment, StatefulSet, DaemonSet y Argo Rollouts.

La decisión actual es **DETENER la expansión en producción: corregir los errores durante la recuperación/transición, la compatibilidad de versiones y el manejo de interrupciones**. Estas mediciones HTTP sintéticas diagnostican la configuración instalada; no demuestran el funcionamiento ininterrumpido de un servicio empresarial ni una configuración con versiones compatibles.

Pruebas relacionadas de primera mano en la región de Seúl: [qué ocurre con las solicitudes prolongadas y los PDB cuando Karpenter pierde tres nodos Spot a la vez](https://blog.atomai.click/eks-karpenter-spot-surge/) (en coreano) y [la tasa de fallos y la pérdida de datos cuando una aplicación completa se ejecuta en Spot en EKS](https://blog.atomai.click/eks-all-spot-stability/) (en coreano).

## 1. Comportamiento y límites que hay que verificar

| Tema | Comportamiento o restricción documentados | Evidencia del experimento |
|---|---|---|
| Aviso de Spot | Los avisos de terminación/detención de EC2 suelen llegar dos minutos antes de la interrupción, con entrega según el mejor esfuerzo. La hibernación comienza de inmediato. [S1] | Latencia de entrega del evento y comportamiento cuando no se procesa el aviso |
| Tiempo de apagado del Pod | La ventana de dos minutos no está reservada para la aplicación. La detección, la expulsión, los hooks y la propagación del LB consumen tiempo. Es posible que algunos Pods de MNG no reciban ninguna señal de terminación. [S2] | Tiempo real entre SIGTERM y la salida, salidas forzadas y solicitudes fallidas |
| PDB | Un PodDisruptionBudget limita las interrupciones voluntarias mediante la API de Eviction. No puede impedir la pérdida de una instancia ni controlar la concurrencia de las actualizaciones progresivas de Deployment. [S3] | Evalúe por separado el drenaje voluntario y la pérdida forzada de nodos |
| Capacidad de reemplazo | Node Ready y que una aplicación sirva tráfico son hitos distintos. [S2], [S4] | Node Ready → descarga de imagen → Pod Ready → destino del LB en buen estado → recuperación del SLO |
| Proporción de Spot | La prioridad de NodePool y los tipos de capacidad permitidos no garantizan una proporción fija. [S5] | Mida por separado las proporciones de nodos, vCPU, Pods y solicitudes |

### Rutas según el administrador de cómputo

| Administrador de cómputo | Etiqueta de capacidad | Manejo de interrupciones | Recuperación a On-Demand |
|---|---|---|---|
| EKS Auto Mode | `karpenter.sh/capacity-type: spot` / `on-demand` | Observe la funcionalidad administrada, los eventos de Kubernetes y los NodeClaims. No copie en Auto Mode el procedimiento de instalación de Karpenter OSS. [S6] | Verifique que tanto NodePool como las restricciones de los Pods permitan On-Demand |
| Karpenter autogestionado | `karpenter.sh/capacity-type: spot` / `on-demand` | Verifique EventBridge → SQS → Karpenter `--interruption-queue`, IAM, eventos y registros del controlador. Una recomendación de rebalanceo se maneja de manera distinta a un aviso de interrupción. [S4] | Permita `spot` y `on-demand` en NodePool y en los selectores, la afinidad y las tolerations compatibles de los Pods. [S5] |
| Grupo de nodos administrado de EKS (MNG) | `eks.amazonaws.com/capacityType: SPOT` / `ON_DEMAND` | Verifique el Capacity Rebalancing administrado y la configuración real de ASG. El drenaje no siempre espera a que haya un reemplazo en estado Ready. [S2] | Un MNG Spot solo ofrece Spot. Pruebe un MNG On-Demand separado, la configuración de Cluster Autoscaler y la elegibilidad de los Pods. [S2] |

Un presupuesto de interrupciones de NodePool de `0` no detiene la recuperación de EC2. Registre por separado la consolidación o deriva voluntarias de Karpenter y las interrupciones. [S4] Instalar un Node Termination Handler aparte en Auto Mode no es un requisito previo para estos experimentos.

## 2. Entorno y grupos de comparación

Empiece en un **clúster de pruebas designado** que tenga el mismo artefacto de implementación, red y ruta del balanceador de carga que producción. No use por defecto un clúster de producción existente. Mantenga el generador de carga y los recolectores de telemetría fuera del objetivo de recuperación.

### Congele este registro antes de cada ejecución

| Campo | Registro |
|---|---|
| Identidad de la ejecución | ID de ejecución, responsable, inicio/finalización UTC, SHA de Git de la configuración, ID del experimento de FIS |
| Plataforma | Alias de cuenta de AWS y región, clúster de pruebas, versión de Kubernetes/plataforma, versión de Auto Mode o de Karpenter/CA |
| Nodos | AMI/SO, arquitectura, tipos de instancia y AZ, configuración de NodePool/MNG, límites, cuotas, margen de IP de subred |
| Aplicación | Digest de la imagen, réplicas, solicitudes/límites, HPA, PDB, ubicación, hooks de apagado, reintentos/tiempos de espera |
| Tráfico | Endpoint y operación, tamaño de carga útil, tasa de solicitudes/concurrencia, keep-alive, política de reintentos, datos de prueba |
| Telemetría | Intervalo de recopilación, consultas de paneles/registros, registros sin procesar del cliente, sincronización de relojes, ubicación de retención |
| Costo | Duración real de uso y base de tarifas por nodo, tratamiento de descuentos por compromisos, asignación de costos compartidos |

No incluya en resultados públicos los ID reales de cuenta, los endpoints internos ni los datos de clientes; conserve la trazabilidad en evidencias con control de acceso. Use la misma arquitectura de imagen en todos los grupos. Con MNG y Cluster Autoscaler, agrupe tipos de instancia con tamaños similares de vCPU/memoria. Evite confundir los cambios de arquitectura o tamaño de instancia con los efectos de Spot. [S2]

### Grupos de comparación

| Grupo | Configuración | Propósito |
|---|---|---|
| A | Solo On-Demand | Errores, latencia, rendimiento y costo de referencia con carga equivalente |
| B | Capacidad de servicio mínima en On-Demand más expansión en Spot | Candidato para producción; comparar continuidad y costo |
| C | Solo Spot | Poner al descubierto los riesgos de interrupción y capacidad; no es una recomendación para producción |

Un ejemplo de configuración B es un **Deployment solo de On-Demand con 3 réplicas más un Deployment solo de Spot con 3 réplicas**, atendidos por un Service común. Asigne a cada Deployment un selector distinto y no superpuesto; comparta solo la etiqueta del Service. Esto no implica una proporción del 50 % de nodos, costo ni solicitudes.

Mantenga este experimento de proporción fija separado de las pruebas de fallback con un **Deployment que prefiera Spot y también permita On-Demand**. Los selectores solo de Spot impiden que los Pods pasen a On-Demand aunque haya nodos disponibles. Permitir ambos tipos de capacidad en un mismo NodePool no reserva una capacidad mínima de On-Demand en ejecución. [S5]

Determine el piso de On-Demand según los requisitos de supervivencia, no según un porcentaje arbitrario:

```text
Required surviving replicas = ceil(required degraded-mode RPS / per-Pod RPS meeting SLO)
Surviving replicas after failure = all replicas - replicas on reclaimed nodes
Requirement: surviving replicas >= required surviving replicas
```

Por ejemplo, **suponiendo** que cada Pod puede mantener 100 RPS dentro del SLO y que la demanda en modo degradado es de 300 RPS, deben sobrevivir al menos 3 réplicas. Este cálculo supone que hay suficiente CPU, memoria, conexiones y capacidad aguas abajo; no demuestra que 3 réplicas basten en un sistema real. Si se contempla el fallo de una AZ, excluya también la capacidad de On-Demand de la AZ fallida.

Al principio, mantenga constantes HPA y los ajustes de consolidación voluntaria; después restablezca los ajustes de producción para una prueba de interacción aparte. Capture la ubicación real de los Pods: la distribución topológica por hostname/AZ, `DoNotSchedule`, `minDomains` y las restricciones de zona de PV pueden impedir la recuperación. [S8]

### Más CPU al inicio, conservando Guaranteed QoS {#phase-aware-resizing}

Aplique el prototipo MAP y de reducción de CPU por fases de la [sección 1.36 de la hoja de ruta de Kubernetes](../eks/12-kubernetes-version-roadmap.md#_4-8-kubernetes-1-36-haru-april-2026) a la ruta de reemplazo de Spot. **El redimensionamiento en el mismo lugar a nivel de contenedor pasó a GA en 1.35**; **MutatingAdmissionPolicy (MAP) pasó a GA en 1.36**. MAP usa CEL dentro del servidor de API como alternativa a un webhook de admisión mutante. Este ejemplo no implementa un servidor de webhook externo. [S14], [S16]

| Fase | Acción responsable | Condiciones que se deben conservar |
|---|---|---|
| Creación de un Pod nuevo | La plantilla de la carga de trabajo establece solicitudes y límites iguales para CPU y memoria de inicio. MAP inyecta las entradas `resizePolicy` que falten en los Pods que opten por ello | `Guaranteed` desde la creación; conservar las políticas de redimensionamiento explícitas existentes |
| Inicialización de la aplicación | Use el presupuesto mayor de CPU de inicio. Confirme la inicialización con un `startupProbe` real | `Running` por sí solo no basta; compruebe por separado readiness y readiness del LB |
| Solicitud de reducción de CPU | Un redimensionador aparte modifica mediante PATCH la solicitud y el límite de CPU a través de `pods/resize` | Política de CPU `NotRequired`, memoria sin cambios, el mismo UID de Pod y contenedor |
| Operación estable | Compruebe la CPU y la memoria aplicadas por kubelet y `qosClass`, y luego mida los SLO con carga representativa | Mantener `Guaranteed` después de la reducción; distinguir la aceptación de la API, la aplicación real y la calidad del servicio |

En este ejemplo, la **plantilla de la carga de trabajo** establece la CPU de inicio. MAP inyecta los valores predeterminados de `resizePolicy`; no supervisa la finalización del calentamiento ni reduce el tamaño de Pods en ejecución. Un controlador aparte gestiona la reducción después del inicio.

El «tiempo de inicialización» al que se apunta aquí es la **fase de inicialización o calentamiento de la aplicación que consume mucha CPU**. Este diseño no redimensiona los `initContainers` regulares ya finalizados. El tiempo dominado por la descarga de imágenes, el arranque del nodo, las esperas de E/S externa o un `sleep` simple no disminuirá proporcionalmente solo porque cambien los ajustes de CPU. El ejemplo `sleep` de BusyBox de la hoja de ruta ilustra transiciones de estado; no es una prueba de rendimiento de inicio.

Estos **perfiles de comparación ilustrativos** usan los valores de la hoja de ruta. Cada perfil mantiene en `64Mi` la igualdad entre la solicitud y el límite de memoria del contenedor. Mida el inicio, la carga máxima y el uso de memoria de la aplicación real antes de elegir los valores de recursos.

| Perfil | Solicitud de CPU de inicio=límite | Solicitud de CPU estable=límite | Propósito |
|---|---|---|---|
| G-steady | `50m` | `50m` | Línea de base pequeña con CPU fija |
| G-phase | `200m` | `50m` | Más CPU para la inicialización y luego reducción al finalizar |
| G-high | `200m` | `200m` | Control con CPU fija mayor para el rendimiento durante el inicio y en estado estable |

**Este diseño no empieza como Burstable para luego convertirse en Guaranteed.** La clase QoS de un Pod se determina al crearlo y no puede cambiarse mediante el redimensionamiento. En esta configuración a nivel de contenedor, establezca la misma solicitud y límite positivos de CPU y memoria para cada contenedor necesario, incluidos los contenedores de aplicación, los sidecars y los contenedores de inicialización. Al reducir el tamaño, cambie conjuntamente la solicitud y el límite de CPU. Que los valores de CPU sean iguales no satisface por sí solo los requisitos de Guaranteed si los valores de memoria difieren. [S14], [S15]

También se aplica el contrato del prototipo existente:

- Establezca un solo `WATCH_NAMESPACE` y un `MIN_STEADY_CPU` revisado. El enlace MAP selecciona espacios de nombres etiquetados con `map-demo: "true"`; la plantilla del Pod necesita la etiqueta `resize.example.com/managed: "true"` y la anotación `resize.example.com/enabled: "true"`. Estos selectores no sustituyen un límite de autorización.
- Use `resize.example.com/trigger: StartupProbePassed` y verifique tanto un `startupProbe` real como `status.containerStatuses[].started=true` para cada contenedor regular objetivo. Ni `started` por sí solo ni una demora fija demuestran que haya finalizado el calentamiento. [S17]
- Haga coincidir los nombres de contenedor de `resize.example.com/steady-resources` con los nombres reales. Para `http`, el nombre del contenedor en el ejemplo actual de Spot, el valor solo de CPU es `{"http":{"requests":{"cpu":"50m"},"limits":{"cpu":"50m"}}}`. Añadir únicamente esta anotación no instala MAP ni el redimensionador, ni aumenta la CPU de inicio.
- Seleccione explícitamente un SO Linux para el Pod y nodos Linux, y use recursos a nivel de contenedor. El prototipo existente rechaza presupuestos a nivel de Pod, cambios de memoria, aumentos de tamaño, políticas de CPU que requieran reiniciar, redimensionamientos en curso o recursos observados que no coincidan. No se dirige a contenedores de inicialización regulares ni efímeros. Compruebe las restricciones de redimensionamiento de los nodos seleccionados, incluidas las políticas estáticas del administrador de CPU/memoria. [S14]
- Reserve **margen de capacidad de inicio** para programar Pods nuevos con solicitudes mayores de CPU. Un Pod permanece Pending si su solicitud actual no cabe, aunque más adelante se prevea reducirla. El prototipo existente no restablece la CPU de inicio cuando un contenedor se reinicia dentro del mismo Pod; pruebe ese caso por separado. Un Pod nuevo que reemplace capacidad Spot recuperada vuelve a seguir la plantilla y la ruta de admisión.

Conservar Guaranteed mantiene la configuración de recursos y las condiciones de QoS, pero **los SLO de la aplicación deben establecer qué calidad de servicio es aceptable**. Un límite de CPU estable bajo puede provocar throttling y latencia; superar un límite de memoria puede provocar OOM. Guaranteed no impide la recuperación de un nodo Spot. Primero, establezca quién controla los ajustes de recursos entre HPA, VPA, GitOps y el redimensionador. En E7, verifique el efecto que tiene cambiar las solicitudes de CPU en el denominador utilizado por HPA basado en la utilización de CPU. [S1], [S14], [S15]

### Informe original del experimento y correspondencia con las cargas de trabajo {#phase-aware-workloads}

> **Fuente adjunta:** [Redimensionamiento automático por fases con un controlador en Go: Deployment / StatefulSet / DaemonSet / Argo Rollouts][N1]. Este documento de Notion incluye código Go, un Dockerfile, manifiestos de RBAC/implementación y las observaciones de EKS informadas. Puede que se necesiten permisos de uso compartido de Notion.

La idea central de la fuente es **usar presupuestos distintos de CPU para el inicio y el estado estable, conservando continuamente Guaranteed QoS**. Una vez aplicada efectivamente una reducción, unas solicitudes menores pueden dejar espacio para Pods adicionales, mientras que el límite de CPU estable conserva un tope de uso. La fuente describe la mitigación de interferencia entre cargas y una mejor distribución en nodos como ventajas de diseño que hay que evaluar; la tabla de CPU/QoS que aparece a continuación no mide una mejora del rendimiento, una mayor densidad de nodos ni un ahorro de costos.

El punto de entrada común es el **Pod, no el tipo de carga de trabajo**. Los Pods de Deployment y Rollout suelen tener un ReplicaSet como propietario controlador inmediato; StatefulSets y DaemonSets también crean Pods. Las rutas de propiedad que aparecen a continuación identifican cohortes del experimento; no exigen código de redimensionador independiente para cada tipo de controlador principal.

| Carga de trabajo | Ruta de propiedad del Pod | Evidencia presentada en la fuente |
|---|---|---|
| Deployment | `Deployment → ReplicaSet → Pod` | Las secciones 6.2–6.3 informan de registros de redimensionamiento automático y valores anteriores y posteriores para dos Pods |
| StatefulSet | `StatefulSet → Pod` | Las secciones 6.2–6.3 informan de registros de redimensionamiento automático y valores anteriores y posteriores |
| DaemonSet | `DaemonSet → Pod` | Las secciones 6.2–6.3 informan de registros de redimensionamiento automático y valores anteriores y posteriores |
| Argo Rollouts | `Rollout → ReplicaSet → Pod` | La sección 4.1 ofrece un ejemplo directo de `spec.template` y un argumento estructural de aplicabilidad; no aparece en la tabla de mediciones de la sección 6.3 |

Para las plantillas de Pod escritas directamente en la fuente, aplique los ajustes comunes a `spec.template` de cada recurso: las anotaciones bajo `spec.template.metadata.annotations`, y los recursos de inicio, `startupProbe` y `resizePolicy` en `spec.template.spec.containers[]` del objetivo. La fuente distingue entre las políticas escritas explícitamente y la inyección de MAP. **Cambiar solo el tipo de un manifiesto de Deployment no basta.** Conserve los ajustes específicos de cada carga de trabajo, incluidos serviceName/Service de StatefulSet, las políticas de almacenamiento y orden, la ubicación de DaemonSet y la estrategia de Rollout.

Los siguientes son **valores anteriores y posteriores informados por la fuente**. El entorno declarado es EKS `1.36.1`, containerd `2.2.3` y AL2023 con cgroup v2 en arm64/Graviton. Estos datos resumen el informe de experimento proporcionado; no se volvieron a ejecutar para esta actualización de la documentación.

| Carga de trabajo informada | Solicitud de CPU=límite | Solicitud de memoria=límite | QoS | restartCount / containerID |
|---|---|---|---|---|
| Dos Pods de Deployment | `200m → 50m` | Permanece en `64Mi` | `Guaranteed → Guaranteed` | `0 → 0` / sin cambios |
| Pod de StatefulSet | `200m → 50m` | Permanece en `64Mi` | `Guaranteed → Guaranteed` | `0 → 0` / sin cambios |
| Pod de DaemonSet | `200m → 50m` | Permanece en `64Mi` | `Guaranteed → Guaranteed` | `0 → 0` / sin cambios |

Distinga la **aplicabilidad estructural** de la **validación observada** para Argo Rollouts. La introducción de la fuente menciona los cuatro tipos, pero su tabla detallada de mediciones contiene los tres anteriores; el argumento sobre Argo se basa en la estructura de propiedad compartida de los Pods. Una etiqueta de registro `ReplicaSet`, por sí sola, no distingue Deployment de Rollout ni identifica una prueba completa de Rollout. Registre la cadena real de propiedad estable/canary y valide por separado la promoción, la cancelación/reversión, las métricas de tráfico/Analysis y el efecto de cambiar las solicitudes de CPU.

La supervisión de todo el clúster, el marcador `resized` y `sync.Map` de la fuente pertenecen a aquella implementación anterior. **Conserve el alcance actual del prototipo de la hoja de ruta, su ámbito de espacio de nombres, la etiqueta de gestión, el piso de CPU, el startupProbe real, las pruebas de UID/resourceVersion y la cola de reintentos**, en lugar de sustituir la especificación de implementación actual por el código antiguo. Que containerID/restartCount no haya cambiado no demuestra por sí solo que se haya aplicado cgroup ni que no se hayan perdido solicitudes: mantenga separado el informe de la fuente, las observaciones reales de recursos/SLO y la prueba combinada E10 de Spot, que aún no se ha ejecutado.

## 3. Experimentos y criterios de aceptación

**Protocolo común de ejemplo**: 10 minutos de calentamiento, 15 minutos de carga estable, inyección/recuperación y 15 minutos después de la recuperación, por separado. Empiece con al menos cinco ejecuciones independientes por escenario de fallo y varíe la hora y el tipo de instancia objetivo. Este tamaño de muestra no demuestra la fiabilidad en producción.

**SLO de ejemplo**: tasa de errores de solicitudes como máximo del 0,1 %, p99 como máximo de 500 ms en ventanas de un minuto, recuperación en un máximo de 120 segundos y cero pérdida de trabajo confirmado. Sustituya estos valores por el SLO y el presupuesto de error acordados para el servicio antes de realizar las pruebas. Cuente los tiempos de espera agotados, los fallos de conexión y el contenido de respuesta no válido como fallos, además de los errores HTTP. Informe por separado de los intentos sin procesar y del éxito de las operaciones del usuario después de los reintentos.

| ID | Hipótesis y estímulo | Procedimiento | Observación y decisión |
|---|---|---|---|
| E0 | B cumple el mismo SLO que A sin fallos | Carga representativa equivalente en A/B/C; excluya el calentamiento | Errores, distribución de latencia, rendimiento exitoso y proporción real de Spot |
| E1 | El drenaje y el apagado de la aplicación funcionan | Drene un nodo de prueba mediante la API de Eviction; restáurelo después | Esperas por PDB, hooks de apagado y finalización del trabajo en curso. **No sustituye la recuperación de Spot** |
| E2 | Una recuperación de Spot conserva el SLO | Interrumpa una instancia Spot real mediante el procedimiento de FIS que aparece a continuación | Aviso→drenaje→reemplazo→recuperación del servicio, fallos y terminación forzada |
| E3 | La recuperación concurrente conserva la capacidad de supervivencia | Después de que E2 pase, diríjase explícitamente a dos instancias Spot de la misma AZ/tipo | Indisponibilidad concurrente máxima, bloqueo por PDB, supervivientes y pérdida. N/A si no existen esos objetivos |
| E4 | On-Demand restaura el servicio cuando Spot no está disponible | Primero realice un cambio de Deployment solo de On-Demand; pruebe por separado los errores de capacidad que aparecen más abajo | Califique por separado el simulacro de transición y el fallback automático ante errores de capacidad |
| E5 | La recuperación funciona sin manejo de avisos | En infraestructura de pruebas dedicada, interrumpa el manejo de interrupciones o termine abruptamente la VM Spot designada en ejecuciones separadas | Separe esta prueba de las pruebas normales con aviso; mida demoras de detección/reprogramación y corrección del trabajo sin señales |
| E6 | Las restricciones y un apagado lento revelan fallos | Cambie una condición por ejecución: PDB bloqueante, preStop prolongado, afinidad solo de Spot o restricción de AZ | Detecte el fallo previsto; diagnostique, corrija la configuración de producción y vuelva a probar |
| E7 | El escalado y la recuperación pueden solaparse | Restablezca los ajustes de producción de HPA/CA/Karpenter; ejecute E2 durante una demanda máxima representativa | Pods Pending, cuotas/IP, descarga de imágenes y tiempo hasta que la nueva capacidad cumpla el SLO |
| E8 | El trabajo reintentado conserva la corrección | Use un conjunto fijo de ID de tareas de prueba y ejecute E2 durante el procesamiento | Concilie los resultados enviados/confirmados/persistentes; distinga la ejecución duplicada de los efectos duplicados |
| E9 | La mejora de costos se mantiene | Alterne períodos comparables de A/B o observe durante suficiente tiempo una carga equivalente | Costo por operación exitosa, incluidos reintentos, capacidad duplicada y sobrecarga; sin regresión del rendimiento |
| E10 | Más CPU de inicio reduce la inicialización del Pod de reemplazo y conserva la calidad tras la reducción | Compare G-steady/G-phase/G-high con la misma ubicación, aplicación y carga, y luego repita la recuperación E2 | Tiempo de inicio, aplicación real del redimensionamiento, conservación de Guaranteed QoS, reinicios, throttling y SLO de solicitudes |

E3 prueba la **recuperación concurrente de Spot**. No reproduce una interrupción completa de AZ que afecte a la red, el almacenamiento y la capacidad de On-Demand.

### E4: distinguir un simulacro de transición de un fallo de capacidad

Cambiar un NodePool para que solo admita On-Demand prueba la configuración, la programación y el inicio de la aplicación. **No verifica el fallback automático cuando EC2 devuelve capacidad Spot insuficiente**.

Para errores de capacidad controlados, compruebe si la acción de capacidad insuficiente de la API de EC2 o de ASG de AWS FIS coincide con la ruta de aprovisionamiento, usando la [referencia oficial de acciones][S9] y el resultado actual de `get-action`. Las llamadas Fleet de Karpenter, el ASG de un MNG y Auto Mode administrado por AWS son rutas distintas. Limite la inyección al rol/ASG y la AZ de pruebas designados, y verifique que no bloquee también la ruta de aprovisionamiento de On-Demand.

Si ningún método de inyección reproducible cubre la ruta real, deje el **fallback automático SIN VERIFICAR**. Los fallos naturales de capacidad pueden aportar evidencia complementaria. Restringir un tipo de instancia/AZ no garantiza que vaya a producirse una escasez.

### E10: verificar conjuntamente una inicialización más corta y la calidad en estado estable {#e10-startup-resizing}

Primero, mantenga constante la configuración A o B y varíe solo el perfil de CPU. Haga coincidir la imagen de la aplicación, la entrada, las réplicas, la memoria estable, el tipo de instancia, la AZ y las condiciones de caché de imágenes; use una inicialización que realice trabajo real de CPU. Compare la carga normal entre perfiles de CPU y luego repita la misma prueba de recuperación E2. Compruebe las interacciones con el autoescalador de E7 en una fase separada.

| Evaluación | Evidencia requerida |
|---|---|
| Inicialización más corta | Registre por separado el inicio/finalización de la inicialización de la aplicación, el inicio del contenedor, el éxito de startupProbe y las marcas de tiempo de Ready/LB. Compare las distribuciones entre ejecuciones sin confundir la inicialización con el arranque de nodos o la descarga de imágenes |
| Aplicación del redimensionamiento | Guarde juntos `spec.containers[].resources` deseado, `status.containerStatuses[].resources` informado por kubelet, generation/observed generation y `PodResizePending`/`PodResizeInProgress` |
| Continuidad de ejecución y QoS | Solicitudes/límites de CPU y memoria anteriores/posteriores, `qosClass=Guaranteed`, containerID y restartCount del mismo UID de Pod. Por sí solos, estos datos no demuestran que no se hayan perdido solicitudes |
| Calidad en estado estable | Después de la reducción, los errores, p99, rendimiento, throttling de CPU, OOM, cambios de readiness y corrección del trabajo empresarial deben cumplir los SLO existentes con carga representativa y máxima |
| Reemplazo y contención de recursos | Pods Pending, nodos adicionales y capacidad de inicio durante arranques simultáneos de Pods; reinicios dentro del mismo Pod; fallos del controlador, redimensionamiento Deferred/Infeasible y rutas de recuperación |

Un PATCH de redimensionamiento exitoso confirma la **aceptación de la solicitud**. Inspeccione `PodResizePending` con `Deferred` o `Infeasible`, `PodResizeInProgress` y los recursos realmente informados. No registre valores no aplicados como resultados en estado estable. Lo siguiente es una **instantánea de solo lectura** de un Pod de su propiedad; no sustituye la observación repetida. [S14]

```bash
set -euo pipefail
: "${KUBE_CONTEXT:?}"; : "${NAMESPACE:?}"; : "${POD_NAME:?}"
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s \
  -n "$NAMESPACE" get pod "$POD_NAME" -o json |
  jq '{
    capturedAt:(now|todateiso8601),
    uid:.metadata.uid,generation:.metadata.generation,
    observedGeneration:.status.observedGeneration,qosClass:.status.qosClass,
    desired:[.spec.containers[] | {name,resources}],
    reported:[.status.containerStatuses[]? |
      {name,started,ready,runningStartedAt:.state.running.startedAt,
       resources,restartCount,containerID}],
    resizeConditions:[.status.conditions[]? |
      select(.type=="PodResizePending" or .type=="PodResizeInProgress")]
  }'
```

Evalúe por separado la **mejora de inicialización de G-phase**, la **aplicación real de la reducción de CPU**, la **conservación del SLO después de la reducción** y los **criterios del servicio durante la recuperación de Spot**. Registre cualquier elemento no medido; el nombre de la clase QoS por sí solo no demuestra que «no haya problemas de calidad». Esta guía todavía no ha medido los efectos de aumentar la CPU de inicio y reducirla posteriormente.

## 4. Reproducir E2: recuperar un nodo Spot con AWS FIS

### Requisitos previos

Herramientas necesarias: Bash, AWS CLI, kubectl y jq.

1. Identifique el clúster de pruebas y el NodePool/MNG de experimentación dedicado. Inspeccione **todos los Pods** del nodo objetivo y excluya las cargas de trabajo empresariales y los controladores compartidos. Haga un inventario de los DaemonSets de nodo necesarios y su sobrecarga de recursos.
2. Prepare un rol de ejecución de FIS revisado y una alarma de detención de CloudWatch que observe los errores/latencia reales del servicio. Limite las acciones a las instancias/etiquetas de experimentación designadas; verifique la relación de confianza `fis.amazonaws.com`, las restricciones `SourceAccount`/`SourceArn` y el alcance de `iam:PassRole` de quien realiza la llamada. [S10]
3. Verifique que la alarma reciba métricas reales y esté en estado `OK`. Pruebe su transición antes de la inyección de fallos y registre los umbrales, los períodos de evaluación y el comportamiento ante la ausencia de datos.
4. Inicie los registros de carga del cliente con marcas de tiempo UTC y la observación de Kubernetes/controladores/LB **antes de la inyección**.

Establezca las siguientes entradas del shell solo después de identificar el objetivo de pruebas:

```bash
export SPOT_PROFILE=''
export SPOT_REGION=''
export SPOT_CLUSTER=''
export SPOT_NODE=''
export SPOT_INSTANCE_ID=''
export SPOT_RUN_ID=''
export SPOT_FIS_ROLE_ARN=''
export SPOT_STOP_ALARM_ARN=''
```

Use un kubeconfig dedicado para que el contexto actual predeterminado de la estación de trabajo permanezca intacto. Concilie el ARN del clúster, el ciclo de vida de EC2, providerID y los Pods mediante las siguientes operaciones de lectura. Que un nodo tenga una etiqueta no demuestra por sí solo que la capacidad de EC2 sea Spot.

```bash
set -euo pipefail
: "${SPOT_PROFILE:?}" "${SPOT_REGION:?}" "${SPOT_CLUSTER:?}"
: "${SPOT_NODE:?}" "${SPOT_INSTANCE_ID:?}" "${SPOT_RUN_ID:?}"
: "${SPOT_FIS_ROLE_ARN:?}" "${SPOT_STOP_ALARM_ARN:?}"
umask 077
SPOT_RESULT_DIR=$(mktemp -d "$PWD/eks-spot-run.XXXXXX")
SPOT_KUBECONFIG="$SPOT_RESULT_DIR/kubeconfig"
spot_aws() { aws --profile "$SPOT_PROFILE" --region "$SPOT_REGION" --output json "$@"; }
spot_kubectl() { kubectl --kubeconfig "$SPOT_KUBECONFIG" "$@"; }

spot_aws eks update-kubeconfig --name "$SPOT_CLUSTER" \
  --kubeconfig "$SPOT_KUBECONFIG" --alias "$SPOT_CLUSTER"
spot_aws sts get-caller-identity > "$SPOT_RESULT_DIR/caller.json"
spot_aws eks describe-cluster --name "$SPOT_CLUSTER" \
  > "$SPOT_RESULT_DIR/cluster.json"
spot_kubectl get node "$SPOT_NODE" -o json \
  > "$SPOT_RESULT_DIR/node-before.json"
spot_kubectl get pods -A --field-selector "spec.nodeName=$SPOT_NODE" -o json \
  > "$SPOT_RESULT_DIR/pods-on-target.json"
spot_aws ec2 describe-instances --instance-ids "$SPOT_INSTANCE_ID" \
  > "$SPOT_RESULT_DIR/instance-before.json"

jq -e --arg id "$SPOT_INSTANCE_ID" \
  '.spec.providerID | endswith("/" + $id)' \
  "$SPOT_RESULT_DIR/node-before.json"
jq -e '[.Reservations[].Instances[]] |
  length == 1 and .[0].InstanceLifecycle == "spot" and .[0].State.Name == "running"' \
  "$SPOT_RESULT_DIR/instance-before.json"
```

Confirme que la cuenta, la región y el clúster de `caller.json` y `cluster.json` coinciden con el entorno de pruebas designado y que el nodo está dedicado al experimento. Guarde el siguiente JSON como `$SPOT_RESULT_DIR/fis-template.example.json`. Los comandos que aparecen a continuación sustituyen los ARN de ejemplo por las entradas verificadas antes de ejecutarse. Conserve **un ARN de recurso explícito y COUNT(1)**.

```json
{
  "description": "E2: interrupt one isolated EKS Spot test node",
  "roleArn": "arn:aws:iam::111122223333:role/eks-spot-test-fis",
  "targets": {
    "oneSpotNode": {
      "resourceType": "aws:ec2:spot-instance",
      "resourceArns": ["arn:aws:ec2:ap-northeast-2:111122223333:instance/i-0123456789abcdef0"],
      "selectionMode": "COUNT(1)"
    }
  },
  "actions": {
    "interrupt": {
      "actionId": "aws:ec2:send-spot-instance-interruptions",
      "parameters": {"durationBeforeInterruption": "PT2M"},
      "targets": {"SpotInstances": "oneSpotNode"}
    }
  },
  "stopConditions": [
    {
      "source": "aws:cloudwatch:alarm",
      "value": "arn:aws:cloudwatch:ap-northeast-2:111122223333:alarm:eks-spot-test-slo"
    }
  ]
}
```

Esta acción de FIS interrumpe realmente la instancia. También emite una recomendación de rebalanceo al inicio, por lo que E2 no aísla de forma independiente el manejo del aviso de interrupción. No interprete `durationBeforeInterruption` como un período de gracia de la aplicación; registre las marcas de tiempo reales del evento. [S7], [S9]

Vuelva a leer la plantilla y verifique su objetivo antes de iniciarla. No suponga que una alarma de detención o `stop-experiment` cancelará una interrupción ya solicitada ni restaurará una instancia terminada. Detener inyecciones futuras y restaurar el servicio son operaciones distintas. [S11]

```bash
SPOT_ACCOUNT_ID=$(jq -r '.Account' "$SPOT_RESULT_DIR/caller.json")
SPOT_PARTITION=$(jq -r '.Arn | split(":")[1]' "$SPOT_RESULT_DIR/caller.json")
SPOT_INSTANCE_ARN="arn:$SPOT_PARTITION:ec2:$SPOT_REGION:$SPOT_ACCOUNT_ID:instance/$SPOT_INSTANCE_ID"
jq --arg instance "$SPOT_INSTANCE_ARN" \
  --arg role "$SPOT_FIS_ROLE_ARN" --arg alarm "$SPOT_STOP_ALARM_ARN" \
  '.roleArn = $role |
   .targets.oneSpotNode.resourceArns = [$instance] |
   .stopConditions[0].value = $alarm' \
  "$SPOT_RESULT_DIR/fis-template.example.json" > "$SPOT_RESULT_DIR/fis-template.json"

SPOT_TEMPLATE_ID=$(spot_aws fis create-experiment-template \
  --cli-input-json "file://$SPOT_RESULT_DIR/fis-template.json" \
  --query experimentTemplate.id --output text)
spot_aws fis get-experiment-template --id "$SPOT_TEMPLATE_ID" \
  > "$SPOT_RESULT_DIR/template-resolved.json"

# Run after target review and telemetry startup: the test instance is reclaimed.
SPOT_EXPERIMENT_ID=$(spot_aws fis start-experiment \
  --experiment-template-id "$SPOT_TEMPLATE_ID" \
  --tags "RunId=$SPOT_RUN_ID" \
  --query experiment.id --output text)
spot_aws fis get-experiment --id "$SPOT_EXPERIMENT_ID" \
  > "$SPOT_RESULT_DIR/experiment-start.json"
spot_aws fis list-experiment-resolved-targets \
  --experiment-id "$SPOT_EXPERIMENT_ID" \
  > "$SPOT_RESULT_DIR/targets.json"
```

Consulte `get-experiment` hasta que el experimento llegue a un estado terminal y confirme que el objetivo resuelto sea exactamente la instancia prevista. `completed` significa que se completó la acción de fallo, **no que el servicio haya cumplido su SLO**. No dé por aprobado un intento con estado `failed`, `stopped` o sin objetivos. [S7]

## 5. Medición y registros de resultados

### Cronología de observación

| Hora | Evidencia |
|---|---|
| T0 | Inicio de la acción de FIS y objetivo realmente resuelto |
| T1 | `time` del evento de EventBridge, horas de recepción/procesamiento del observador. Registre por separado la hora aproximada de interrupción desde IMDS `spot/instance-action` o una fuente identificada del controlador solo cuando esté disponible |
| T2 | Cordon/taint, inicio de expulsiones, registros de SIGTERM/salida de Pods |
| T3 | Cambios de estado de la instancia EC2 objetivo, creación de la instancia de reemplazo, Node Ready |
| T4 | Pod de reemplazo Ready, estado de EndpointSlice y destino del LB en buen estado |
| T5 | Inicio de cinco minutos continuos que cumplan los criterios acordados de errores, latencia y rendimiento |

Informe de la recuperación desde **T0 hasta T5** y, por separado, desde la primera infracción del SLO hasta la recuperación. Si el servicio mantuvo sus criterios durante toda la ejecución, el tiempo de inactividad del servicio es cero; informe por separado del tiempo de reemplazo del nodo/Pod. La falta de instrumentación no equivale a una recuperación en cero segundos.

El evento de EventBridge no tiene un campo independiente para la hora programada de interrupción. IMDS proporciona una hora aproximada; márquela como no disponible si no se puede recopilar. No exija acceso al nodo de Auto Mode solo para completar este campo. Etiquete las horas inferidas como estimaciones y registre los cambios reales de estado de EC2 en T3. [S1]

Conserve los JSON de Node/Pod, eventos, PDB, EndpointSlice y configuración de NodePool/MNG antes, durante y después de la inyección. Una sola consulta tras la finalización no basta, porque los eventos caducan y la telemetría puede llegar tarde. Añada métricas del controlador/SQS para Karpenter autogestionado, actividades de ASG para MNG y eventos administrados disponibles para Auto Mode.

No evalúe el éxito basándose solo en las métricas 5xx del LB. Incluya reinicios de conexión del cliente, tiempos de espera agotados, fallos de DNS y validación de respuestas; identifique los fallos ocultos por los reintentos. Calcule p99 a partir de muestras sin procesar o histogramas fusionados para cada ventana de observación; **no calcule un p99 general promediando varios valores p99**.

### Estado de los experimentos

Consulte la sección 7 y los datos sin procesar para ver las mediciones. NO EJECUTADO o SIN VERIFICAR no significa aprobado. Las mediciones abarcan solicitudes HTTP sintéticas; no se probaron la pérdida de datos empresariales ni los efectos duplicados.

| Experimento | Alcance real | Estado |
|---|---|---|
| E0 | 120 segundos de carga estable en tres rutas de observación | Una ejecución; 2.400 éxitos por ruta |
| E1 | Drenar un nodo Spot dedicado; observar durante 180 segundos | Una ejecución; 8 fallos en rutas mixtas |
| E2 | Recuperar una instancia Spot mediante FIS; observar durante 900 segundos | Una ejecución; 10 fallos en rutas mixtas |
| E3 | Recuperación concurrente | NO EJECUTADO |
| E4 | Cambiar los selectores de Pod a On-Demand; observar durante 240 segundos | Una ejecución. El fallback automático ante errores reales de capacidad sigue SIN VERIFICAR |
| E5 | Pérdida abrupta o fallo de entrega del aviso | NO EJECUTADO |
| E6 | Rechazar la expulsión con PDB `minAvailable: 2` y luego restablecerlo a 1 | Parcial. NO EJECUTADAS las variantes de hook de apagado y restricción de AZ |
| E7 | Carga máxima e interacción con HPA | NO EJECUTADO |
| E8 | Corrección del trabajo empresarial | NO EJECUTADO |
| E9 | Consultar precios por hora de instancia | Solo una instantánea de precios; facturas reales y costo por operación exitosa NO MEDIDOS |
| E10 | Prueba combinada de Spot con aumento de CPU de inicio, reducción y conservación de Guaranteed QoS | NO EJECUTADO. El prototipo de la hoja de ruta y el informe histórico son evidencias independientes de las mediciones de Spot de esta guía |

Vincule cada ejecución mediante `hipótesis → inyección confirmada → observación → veredicto → causa → corrección → ID de repetición`. Conserve las ejecuciones fallidas y excluidas. Informe de las ejecuciones individuales, la mediana y el peor caso; revele los avisos perdidos, los fallos de recopilación y la saturación de los generadores de carga.

### Cálculo de costos

```text
Effective cost =
  actual Spot/On-Demand usage cost
  + additional capacity consumed by replacement overlap and retries
  + allocated EBS, LB, transfer, telemetry, EKS/Auto Mode costs

Cost per successful operation = effective cost / unique successful operations passing correctness checks
Savings = 1 - (B cost per successful operation / A cost per successful operation)
```

**No cuente dos veces** la capacidad de reemplazo o de reintento ya incluida en los cargos reales de EC2. La segunda línea es un recordatorio de atribución para evitar omisiones. Indique cómo se asignan los costos fijos/compartidos de EKS e informe los cargos del experimento de FIS por separado de los costos operativos recurrentes.

Marque como **estimaciones** las extrapolaciones de una ejecución breve a un mes. Un descuento de Spot por sí solo no constituye un ahorro efectivo. Aplique la misma base contable a los descuentos reales de Savings Plans/RI y a los compromisos sin usar de A, y verifique los importes con exportaciones de facturación específicas de la región y el período. [S12]

## 6. Adopción y reversión

### Decisión

| Decisión | Criterios |
|---|---|
| Listo para adoptar | Se aprueban los escenarios obligatorios acordados, existen evidencias de carga representativa y corrección, mejora el costo y se aprueba el simulacro de recuperación a On-Demand |
| Adopción condicional | Limitaciones explícitas, carga de trabajo/proporción de Spot acotadas, período de evaluación y responsable del canary |
| Detener la expansión | Faltan experimentos/evidencias obligatorios, se infringen los SLO, se pierde trabajo/hay efectos duplicados, la capacidad de recuperación es insuficiente o el fallback automático no está verificado |

Empiece con API sin estado que use estado persistente externo y con trabajadores cuyos reintentos/operaciones idempotentes estén verificados. No extienda la misma conclusión a cargas de trabajo que dependan de quórum o estado local, ni a las que requieran un apagado ordenado garantizado, sin pruebas de replicación/recuperación independientes. Conserve capacidad de supervivencia para las funciones de control y observabilidad del clúster.

Un ejemplo de despliegue progresivo es **pruebas → canary de un servicio → expansión dentro del ámbito validado**. Vuelva a comprobar en cada etapa las proporciones reales de vCPU, Pods y tráfico de Spot, así como el impacto en el presupuesto de error. No existe una respuesta predeterminada como «70 % de Spot en todas partes».

### Procedimiento de reversión

1. Detenga las nuevas inyecciones de fallos y la expansión de Spot. Solicite `stop-experiment` para un experimento de FIS en curso y siga observando los efectos de la recuperación ya programada.
2. Aplique la configuración de On-Demand probada al origen de GitOps. Haga explícita la responsabilidad del cambio para que la reconciliación no sobrescriba un parche ad hoc.
3. Compruebe los límites de On-Demand, el margen de IP de la subred y las restricciones de los Pods; amplíe el Deployment de reemplazo. Verifique Pod Ready, el estado del destino del LB y el SLO del servicio.
4. Una vez que exista capacidad de supervivencia, reduzca por etapas el Deployment solo de Spot. Cambiar únicamente los tipos de capacidad permitidos de NodePool no reubica de inmediato los Pods existentes.
5. Vuelva a comprobar errores, latencia y corrección del trabajo; conserve las evidencias. No vuelva a ampliar Spot hasta que se aprueben la corrección y las nuevas pruebas.

### Limpieza

Exporte primero las evidencias a un almacenamiento duradero con control de acceso. Compare los manifiestos anteriores y posteriores y restablezca HPA, PDB, programación y ajustes de manejo de interrupciones. Quite el cordon de los nodos supervivientes de E1 cuando corresponda. Elimine solo las plantillas de FIS, alarmas, cargas de trabajo de prueba y nodos dedicados creados para este experimento. Ajuste primero la capacidad deseada para que los administradores de nodos no vuelvan a crear recursos y compruebe los cargos restantes de EBS/LB. `/tmp` no es un almacén duradero de evidencias.

## 7. Mediciones del 12 de septiembre de 2026

### Entorno e interpretación

Se crearon un espacio de nombres, NodePools y EC2NodeClass dedicados en un clúster de pruebas de EKS existente. FIS se dirigió a una instancia Spot recién creada. La configuración existente del Pod de Karpenter era idéntica antes y después de las pruebas. Los recursos del experimento se eliminaron y se verificó su eliminación después de exportar las evidencias.

| Elemento | Configuración real |
|---|---|
| Plataforma | EKS 1.36 / kubelet `1.36.3-eks-cb19647`, Karpenter `1.4.0` |
| Nodos | arm64 `c6g.large`, ID de AZ observado `apne2-az1`, inicialmente 1 nodo On-Demand + 2 nodos Spot |
| Flexibilidad frente a ubicación | Se permitían cuatro tipos de instancia y dos AZ; todos los nodos iniciales quedaron en un mismo tipo y AZ |
| Aplicación | Fortio `1.69.4`, digest de imagen fijado, solicitudes del Pod `50m` / `64Mi`, período de gracia de terminación de 30 segundos, readiness cada 2 segundos |
| Ubicación | Antiafinidad por hostname para los dos Pods Spot; PDB `minAvailable: 1` |
| Solicitudes | 20 RPS por ruta, HTTP GET `/`, cuerpo de respuesta de cero bytes, conexión nueva por solicitud, sin reintentos |
| Medición | Sonda Python 3.12 en un Pod On-Demand dedicado, JSONL por solicitud, observación de Kubernetes aproximadamente cada 5 segundos, cola independiente de observación de EventBridge |
| Alarma de detención | Observó errores de rutas mixtas superiores al 5 % o datos ausentes, períodos de 10 segundos y 2 de 2 puntos de datos. Separada del criterio de aceptación de ejemplo del 0,1 % |

**Estos datos no validan el redimensionamiento por fases.** Los tres Deployments de la [plantilla de implementación inicial](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/eks/spot-production/results/2026-09-12/resources.template.json) publicada tienen solicitudes de CPU/memoria de `50m`/`64Mi` y límites de `500m`/`256Mi`. Esa configuración no cumple por sí misma los requisitos de Guaranteed. La plantilla no tiene habilitada la opción de redimensionamiento por fases, ni `resizePolicy` ni `startupProbe`; las mediciones publicadas carecen de evidencias anteriores y posteriores de recursos reales, QoS y rendimiento comparativo del calentamiento. No interprete esta plantilla inicial como una observación del estado real del Pod después de la admisión. E10 requiere otra ejecución.

**Esto no valida una configuración de versiones compatibles.** La matriz oficial de compatibilidad consultada exige Karpenter **1.13 o posterior** para Kubernetes 1.36. La versión instalada, 1.4.0, no alcanza ese mínimo. No se midió el efecto de una actualización. [S13]

Karpenter no tenía configurada una cola de interrupciones. La cola recién creada era una **cola de observación** y no estaba conectada a Karpenter. No generalice estos resultados a Karpenter con el manejo de interrupciones configurado.

El control de On-Demand tenía tres Pods; la ruta mixta tenía uno de On-Demand y dos de Spot. La ruta de observación de Spot seleccionaba los mismos dos Pods Spot que la ruta mixta. Los Pods de control, el Pod mixto estable y la sonda compartían un nodo On-Demand, por lo que no son grupos de comparación independientes de costo o rendimiento. El nombre de archivo sin procesar de E4, `spot-only`, identifica el Service que migra; tras la transición, selecciona Pods On-Demand.

### Resultados de las solicitudes

Cada escenario se ejecutó **una vez**. Se enviaron todas las solicitudes previstas, sin solicitudes omitidas por el generador en ninguna ruta. Los fallos incluyen errores de conexión y tiempos de espera de socket, además de errores HTTP. p99 usa el rango más cercano sobre las latencias sin procesar completadas, incluidas las solicitudes fallidas.

| Prueba / ruta | Solicitudes | Fallos | Tasa de errores general | p99 general | Peor tasa de errores en 60 segundos |
|---|---:|---:|---:|---:|---:|
| E0 / control de On-Demand | 2,400 | 0 | 0% | 3.41 ms | 0% |
| E0 / mixta | 2,400 | 0 | 0% | 4.90 ms | 0% |
| E0 / ruta de observación de Spot | 2,400 | 0 | 0% | 3.91 ms | 0% |
| E1 / control de On-Demand | 3,600 | 0 | 0% | 5.93 ms | 0% |
| E1 / mixta | 3,600 | 8 | 0.2222% | 3.30 ms | 0.5833% |
| E1 / ruta de observación de Spot | 3,600 | 1 | 0.0278% | 5.11 ms | 0.0833% |
| E2 / control de On-Demand | 18,000 | 0 | 0% | 5.17 ms | 0% |
| E2 / mixta | 18,000 | 10 | 0.0556% | 5.63 ms | 0.8333% |
| E2 / ruta de observación de Spot | 18,000 | 5 | 0.0278% | 5.09 ms | 0.4167% |
| E4 / control de On-Demand | 4,800 | 0 | 0% | 5.60 ms | 0% |
| E4 / mixta | 4,800 | 9 | 0.1875% | 6.20 ms | 0.5833% |
| E4 / cohorte en migración | 4,800 | 16 | 0.3333% | 6.99 ms | 1.3333% |

La peor tasa de errores en 60 segundos usa **ventanas de 60 segundos observadas completamente que avanzan un segundo**; se excluyen las ventanas parciales al final. La ruta mixta de E2 tuvo una tasa de errores general de 0.0556 % y p99 de 5.63 ms, pero su peor tasa de errores en 60 segundos fue de 0.8333 %, por encima del criterio de 0.1 % del ejemplo de diseño preestablecido. Este era un criterio de diagnóstico, no un SLO acordado para un servicio empresarial.

E1 y E4 también tuvieron solicitudes fallidas. Que el drenaje o el despliegue progresivo se hayan completado no demuestra que la transición estuviera libre de errores. El intervalo desde el inicio del primer fallo de solicitud hasta la finalización del último **no equivale a un tiempo de inactividad continuo ni al tiempo de recuperación del servicio**. Los registros sin procesar conservan todos los fallos, incluidos los ocurridos en otros momentos.

![Fallos de solicitudes medidos, latencia y Pods de backend Ready alrededor de una recuperación de Spot](../../assets/experiments/eks-spot/2026-09-12-interruption.png)

El gráfico abarca toda la ventana de observación de E2. La latencia usa una escala logarítmica, con unas 20 muestras por segundo. No equipare p99 de un segundo con p99 general. El sombreado abarca desde el apagado del nodo informado hasta que el Pod de reemplazo estuvo Ready; no representa el tiempo total de inactividad del servicio.

### Cronología de la recuperación

| Observación | Hora UTC | Evidencia |
|---|---|---|
| Inicio de la acción de FIS | 14:06:40.998 | `startTime` de FIS |
| Aviso de interrupción | 14:06:41 | `time` del evento de EventBridge |
| FIS `completed` | 14:06:41.755 | `endTime` de FIS, distinto de la recuperación del servicio |
| kubelet informa del apagado / se termina el Pod original | 14:08:45 | `KubeletNotReady`, `TerminationByKubelet` |
| Se crea NodeClaim de reemplazo | 14:08:48.212 | Registro del controlador de Karpenter |
| Nodo de reemplazo Ready | 14:09:23 | Condición del nodo |
| Pod de reemplazo Ready | 14:09:29 | Condición del Pod |

Según las observaciones previas a la recuperación, el objetivo siguió pudiéndose programar después de la entrega del aviso. El NodeClaim de reemplazo se creó después del apagado del nodo. **El Pod de reemplazo estuvo Ready 44 segundos después del apagado informado**. Esto no equivale al tiempo de recuperación del servicio ni a 44 segundos de inactividad continua. El estado de kubelet confirmó la terminación del Pod; la recepción de SIGTERM por parte de la aplicación no se instrumentó por separado. Tenga en cuenta los intervalos de muestreo de la API y las marcas de tiempo de eventos con precisión de segundos.

### Transición, precios y decisión

El despliegue progresivo de la transición explícita a On-Demand se completó en **47.05 segundos**. Las etiquetas reales de los nodos confirmaron que ambos Pods en migración estaban en capacidad On-Demand. No se inyectó ningún error de capacidad de EC2, por lo que **el fallback automático sigue sin verificarse**.

Una consulta de precios realizada el 12 de septiembre de 2026 a las 14:08:41 UTC devolvió **$0.077 por instancia-hora** para el precio público de Linux On-Demand `c6g.large` y **$0.0248 por instancia-hora** para Spot en la AZ observada. La diferencia entre precios unitarios es del **67.79 %**; no representa una factura real ni el ahorro de una carga de trabajo. Compare también EBS, EKS, FIS, telemetría, compromisos, reintentos, capacidad de reemplazo y requisitos de disponibilidad equivalentes.

Antes de ampliar el uso en producción:

1. Alinee Karpenter con la matriz de compatibilidad de Kubernetes y valide la CRD, IAM y la ruta de actualización.
2. Configure la cola real de interrupciones de Karpenter, EventBridge y la ruta de IAM; después, repita las pruebas de recuperación. La recepción solo por la cola de observación no basta.
3. Pruebe el apagado de la aplicación, la propagación de readiness, la política de reintentos del cliente y la ruta del LB externo frente a los SLO de solicitudes.
4. Verifique la capacidad de supervivencia de On-Demand, la ubicación en AZ, el fallback real ante errores de capacidad y la recuperación concurrente.
5. Obtenga carga empresarial representativa, comprobaciones de corrección, ejecuciones repetidas a distintas horas y evidencias de costo efectivo.

Se eliminaron el espacio de nombres del experimento, los dos NodePools, EC2NodeClass, el nuevo perfil de instancia, la plantilla/rol de FIS, la alarma, la regla de EventBridge y la cola de SQS. **Se verificó que no quedaban instancias EC2 activas del experimento, volúmenes EBS ni recursos de Kubernetes.** Los registros históricos de ejecuciones de FIS y los datos de métricas se conservan según los períodos de retención de los servicios de AWS.

Están disponibles las [herramientas y pruebas de medición](https://github.com/Atom-oh/kubernetes-docs/tree/main/examples/eks/spot-production) y los [registros de solicitudes sin procesar, resúmenes y cronologías](https://github.com/Atom-oh/kubernetes-docs/tree/main/examples/eks/spot-production/results/2026-09-12). Las evidencias públicas omiten los identificadores de cuenta, nodo y red; los originales detallados de infraestructura se conservan por separado.

## 8. Guías y fuentes relacionadas

- [Estrategias de escalado](./06-scaling-strategies.md)
- [Hoja de ruta de versiones de Kubernetes: MAP y redimensionamiento de CPU por fases](../eks/12-kubernetes-version-roadmap.md#_4-8-kubernetes-1-36-haru-april-2026)
- [Fuente Go de redimensionamiento por fases: correspondencia con cuatro cargas de trabajo y resultados informados del experimento (Notion)][N1]
- [Planificación de capacidad para eventos](./12-event-capacity-planning.md)
- [Gestión de costos FinOps](./13-finops-cost-platform.md)
- [Guía de solución de problemas](./16-troubleshooting-playbook.md)
- [Cuestionario de esta guía](../quizzes/ops/17-spot-production-experiments-quiz.md)

La documentación oficial respalda las afirmaciones sobre el comportamiento del servicio; no demuestra que este repositorio haya ejecutado un experimento. Enlaces S1–S13 existentes comprobados: 12 de septiembre de 2026. Enlaces S14–S17 añadidos y comprobados: 14 de septiembre de 2026.

[N1] es el informe de implementación/experimento proporcionado y leído el 14 de septiembre de 2026; no es una especificación oficial de Kubernetes ni una nueva medición de Spot.

[S1]: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/spot-instance-termination-notices.html
[S2]: https://docs.aws.amazon.com/eks/latest/userguide/managed-node-groups.html
[S3]: https://kubernetes.io/docs/concepts/workloads/pods/disruptions/
[S4]: https://karpenter.sh/docs/concepts/disruption/
[S5]: https://karpenter.sh/docs/concepts/nodepools/
[S6]: https://docs.aws.amazon.com/eks/latest/userguide/automode.html
[S7]: https://docs.aws.amazon.com/fis/latest/userguide/fis-tutorial-spot-interruptions.html
[S8]: https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/
[S9]: https://docs.aws.amazon.com/fis/latest/userguide/fis-actions-reference.html
[S10]: https://docs.aws.amazon.com/fis/latest/userguide/getting-started-iam-service-role.html
[S11]: https://docs.aws.amazon.com/fis/latest/userguide/stop-experiment.html
[S12]: https://docs.aws.amazon.com/cur/latest/userguide/what-is-cur.html

[S13]: https://karpenter.sh/docs/upgrading/compatibility/
[S14]: https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/
[S15]: https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/
[S16]: https://kubernetes.io/docs/reference/access-authn-authz/mutating-admission-policy/
[S17]: https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
[N1]: https://app.notion.com/p/3748907d4b01818cb232f89082536537
