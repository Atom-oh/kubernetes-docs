# Comprender el comportamiento del escalado

> **Versiones compatibles**: EKS Auto Mode GA; versión de referencia del ejemplo: EKS 1.36
> **Última actualización**: 12 de octubre de 2026

Este capítulo distingue el aprovisionamiento, la consolidación, la deriva y la expiración. Use la cuenta y el contexto revisados en [Introducción](./01-getting-started.md). Los manifiestos suponen que hay una NodeClass `default` configurada y usan capacidad bajo demanda para centrarse en el comportamiento del ciclo de vida. Los límites son ilustrativos y aun así pueden permitir costos considerables.

Durante esta auditoría no se ejecutó ningún clúster, carga de trabajo ni prueba comparativa de latencia. Las configuraciones y transformaciones de diagnóstico se revisaron localmente; antes de llevarlas a producción, valide la admisión, IAM, la planificación y el comportamiento ante interrupciones en un entorno controlado.

Probado de primera mano en AWS, por separado de esta auditoría: consulte [escalado hacia fuera, consolidación (Balanced solo en Auto Mode) y deriva medidas en clústeres coincidentes de EKS Auto Mode y Karpenter 1.15](https://blog.atomai.click/eks-automode-karpenter/) (en coreano).

## De un Pod que no se puede planificar a la capacidad

Auto Mode observa los Pods que el planificador no puede ubicar en la capacidad existente. Para que el aprovisionamiento se complete, debe haber una NodePool/NodeClass adecuada, restricciones compatibles, cuota disponible y capacidad de EC2. Importan las solicitudes, la afinidad, los taints, la topología, la ubicación de volúmenes y la arquitectura. HPA/KEDA u otro controlador de aplicaciones es responsable de aumentar las réplicas; la automatización de nodos no es un escalador automático de utilización de CPU de las aplicaciones.

El estado `Pending` por sí solo no demuestra que falten nodos. Es posible que un Pod ya esté asignado a un nodo y siga esperando imágenes o la inicialización. El diagrama muestra una ruta de capacidad satisfactoria y omite las ramas de error; seleccionar una instancia compatible no implica que sea la opción óptima global ni garantiza un tiempo de disponibilidad. `Running` tampoco significa que la aplicación esté lista.

![Ruta conceptual de aprovisionamiento satisfactorio para un Pod que se puede planificar con capacidad nueva; la compatibilidad de NodePool y la capacidad disponible son requisitos previos.](../.gitbook/assets/en-eks-auto-mode-03-scaling-behavior-0.png)

[Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-auto-mode-03-scaling-behavior-0.html)

### Estimaciones históricas con fines didácticos

La guía anterior publicó las siguientes cifras sin observaciones sin procesar ni una prueba comparativa reproducible. Se conservan como **estimaciones históricas sin verificar**, no como tiempos medidos con EKS 1.36 ni como un SLO de AWS. Las definiciones de las etapas pueden solaparse; no las sume como si fueran un seguimiento medido.

| Fase de la ilustración anterior | Duración publicada |
|---------------------------------|--------------------|
| Detección de estado Pending | 1–5 segundos |
| Selección de instancia | 1–3 segundos |
| Lanzamiento de EC2 | 10–30 segundos |
| Arranque de AMI | 20–40 segundos |
| Registro de kubelet | 5–10 segundos |
| Planificación del Pod | 1–5 segundos |
| Total indicado | 40–90 segundos |

## Consolidación: elegibilidad, no garantía de tiempo

La consolidación busca eliminar o reemplazar nodos de forma que se ahorre costo y las cargas de trabajo sigan pudiéndose planificar. No la modele como un umbral fijo de utilización medida de CPU o memoria: importan las solicitudes de recursos y las restricciones de ubicación. Los PDB, los presupuestos de interrupción, las anotaciones, la capacidad de reemplazo y el progreso de la evacuación pueden impedir una acción o retrasarla.

`consolidateAfter` es un retraso de estabilidad/elegibilidad. Las incorporaciones o eliminaciones de Pods reinician el temporizador. Un valor de 30 segundos no promete que se elimine el nodo 30 segundos después ni limita el tiempo que tardará en estar listo el reemplazo.

### WhenEmpty

Esta política considera los nodos vacíos que sean elegibles. «Vacío» no significa necesariamente que haya cero Pods en `kubectl get pods`: los nodos que solo ejecutan DaemonSet pueden cumplir los requisitos. Es una política conservadora para la consolidación, pero no desactiva otros motivos de interrupción, como la deriva, la expiración o la interrupción de Spot.

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: when-empty-example
spec:
  template:
    spec:
      requirements:
      - key: eks.amazonaws.com/instance-category
        operator: In
        values:
        - m
        - c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
    budgets:
    - nodes: 10%
  limits:
    cpu: '100'
    memory: 400Gi
```

### WhenEmptyOrUnderutilized

Esta política permite consolidar nodos que no están vacíos cuando sus cargas de trabajo pueden reubicarse de forma más económica sin incumplir las restricciones pertinentes. Puede eliminar nodos utilizando capacidad sobrante existente o reemplazarlos por capacidad más barata; no siempre hace falta un nodo nuevo.

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: when-underutilized-example
spec:
  template:
    spec:
      requirements:
      - key: eks.amazonaws.com/instance-category
        operator: In
        values:
        - m
        - c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 1m
    budgets:
    - nodes: 10%
  limits:
    cpu: '100'
    memory: 400Gi
```

### Balanced

En EKS 1.37, una NodePool personalizada de nueva creación que no especifica su política de consolidación usa `Balanced` de forma predeterminada. Los grupos integrados `general-purpose` y `system` también usan `Balanced`, y sus políticas no se pueden cambiar. Si se desea otro comportamiento, especifique explícitamente la política de un grupo personalizado. `Balanced` considera el costo de la interrupción además del ahorro, por lo que puede omitir acciones marginales que `WhenEmptyOrUnderutilized` llevaría a cabo; no garantiza que no haya interrupciones. Los ejemplos de este capítulo especifican la política explícitamente.

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: balanced-example
spec:
  template:
    spec:
      requirements:
      - key: eks.amazonaws.com/instance-category
        operator: In
        values:
        - m
        - c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
  disruption:
    consolidationPolicy: Balanced
    consolidateAfter: 1m
    budgets:
    - nodes: 10%
  limits:
    cpu: '100'
    memory: 400Gi
```

### Interpretar un diagrama de empaquetado

![Consolidación ilustrativa de cargas de trabajo de tres nodos con la misma capacidad en uno; los porcentajes no son mediciones ni umbrales de utilización.](../.gitbook/assets/en-eks-auto-mode-03-scaling-behavior-1.png)

[Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-auto-mode-03-scaling-behavior-1.html)

Los valores de CPU de 20/15/10% y los valores de memoria de 30/25/20% de la figura suman 45% y 75%, respectivamente, en nodos con la misma capacidad. Son valores ilustrativos de empaquetado, no datos de entrada medidos para un umbral universal de consolidación. La ubicación real también debe satisfacer los requisitos de solicitudes, topología, almacenamiento y disponibilidad. Los controladores de cargas de trabajo desalojan y vuelven a crear los Pods; no se migran en vivo.

## Detección de deriva y reemplazo

Hay deriva cuando un NodeClaim deja de coincidir con la configuración deseada o resuelta pertinente. Inspeccione su condición `Drifted`; la consulta anterior de la anotación de nodo `karpenter.sh/drift-hash` no era una comprobación pública válida del estado de deriva. Si no se informa una condición, a continuación se indica como `NotReported`; no se inventa un resultado definitivo de falso.

```bash
kubectl --context "$CLUSTER_NAME" --request-timeout=15s get nodeclaims -o json |
  jq '[.items[] | {
    claim: .metadata.name,
    node: .status.nodeName,
    pool: .metadata.labels["karpenter.sh/nodepool"],
    drift: ((.status.conditions // [] | map(select(.type == "Drifted") |
              {status, reason, lastTransitionTime, observedGeneration}) | first)
            // {status: "NotReported"})
  }]'
```

| Cambio | Interpretación |
|--------|----------------|
| Los requisitos excluyen la instancia actual | Puede provocar deriva |
| Los requisitos se amplían, pero siguen permitiendo la instancia | No necesariamente provoca deriva |
| Cambian parámetros pertinentes de NodeClass o las selecciones resueltas de subredes/grupos de seguridad | Puede provocar deriva; inspeccione las condiciones reales |
| AWS selecciona una AMI nueva de Auto Mode administrada | Puede provocar un reemplazo; los usuarios no eligen un `amiFamily` |
| Se modifica una regla en un grupo de seguridad al que ya se hace referencia | No equivale a seleccionar otro grupo; no dé por sentado que siempre provoca deriva del nodo |
| Peso de NodePool, límites o comportamiento ante interrupciones | No provocan deriva de la plantilla del nodo por sí solos; pueden cambiar las acciones permitidas |
| Cambian `expireAfter` o `terminationGracePeriod` | Los campos de NodeClaim existentes no se reescriben; los reemplazos reciben los valores nuevos |

Una ruta gradual típica comprueba los presupuestos y la viabilidad de la planificación, impide nuevas ubicaciones en los nodos seleccionados, prepara capacidad de reemplazo **si hace falta** y, a continuación, desaloja y evacua los nodos antiguos para terminarlos. La capacidad de reemplazo puede coexistir con la anterior y generar costos. Los presupuestos limitan el paralelismo; el reemplazo no tiene por qué ser secuencial. No se debe describir las rutas de interrupción/expiración forzosas como si siempre esperaran primero a que haya un reemplazo en buen estado.

## Expiración y período de gracia de terminación

AWS documenta una duración máxima de 21 días para los nodos de Auto Mode. La expiración predeterminada es de 336 horas, y, si se omite en una NodePool personalizada, Auto Mode establece de forma predeterminada `terminationGracePeriod` en 24 horas para los NodeClaims. No aplique el valor predeterminado genérico de 720 horas de upstream como recomendación para Auto Mode.

La siguiente configuración solicita la expiración tras 168 horas y especifica un período de gracia. La expiración inicia la evacuación; no garantiza que haya un reemplazo en buen estado exactamente siete días después. Los nodos pueden sufrir interrupciones antes por otros motivos.

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: with-expiration
spec:
  template:
    spec:
      requirements:
      - key: eks.amazonaws.com/instance-category
        operator: In
        values:
        - m
        - c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
      expireAfter: 168h
      terminationGracePeriod: 24h
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 1m
    budgets:
    - nodes: 10%
  limits:
    cpu: '100'
    memory: 400Gi
```

| Valor de política mencionado en la guía anterior | Interpretación actual |
|---------------------------------------------|------------------------|
| 24–72 horas | Política opcional de corta duración, con más rotación; no demuestra que haya un parche nuevo en cada ciclo |
| 168 horas | El ejemplo de siete días anterior; evalúe la disponibilidad y los gastos generales del reemplazo |
| 336 horas | Expiración predeterminada documentada de Auto Mode |
| 720 horas / 30 días | Supera el máximo documentado de 21 días de Auto Mode; no lo use como promesa de reutilización del nodo |

Los presupuestos de interrupción de NodePool limitan la frecuencia de los métodos graduales; no protegen de forma universal contra la expiración, las interrupciones o la reparación. Los PDB y `do-not-disrupt` influyen en las decisiones de evacuación/interrupción, pero no garantizan una retención indefinida. Una vez transcurrido el período de gracia de terminación configurado, los Pods restantes se pueden eliminar por la fuerza. Elija políticas que tengan en cuenta las cargas de trabajo con estado, la desconexión del almacenamiento, los períodos de gracia de las aplicaciones y los escenarios de fallo.

## Diagnosticar la latencia sin inventar una prueba comparativa

Los siguientes comandos capturan metadatos y estados seleccionados, no las especificaciones completas de los Pods. Mantenga la evidencia en privado. La última transición de una condición en una instantánea puede reflejar una transición posterior o una oscilación, no el primer hito de inicio.

```bash
umask 077
: "${WORK_DIR:?Use the private evidence directory from the getting-started guide}"
kubectl --context "$CLUSTER_NAME" --request-timeout=15s get nodeclaims -o json |
  jq '[.items[] | {
    claim: .metadata.name, uid: .metadata.uid,
    node: .status.nodeName, createdAt: .metadata.creationTimestamp,
    pool: .metadata.labels["karpenter.sh/nodepool"],
    expireAfter: .spec.expireAfter,
    terminationGracePeriod: .spec.terminationGracePeriod,
    conditions: [.status.conditions[]? |
      select(.type == "Launched" or .type == "Registered" or .type == "Initialized" or .type == "Ready") |
      {type, status, reason, lastTransitionTime}]
  }]' > "$WORK_DIR/nodeclaims-summary.json"
```

```bash
: "${WORKLOAD_NAMESPACE:?Set the controlled test namespace}"
: "${POD_NAME:?Set the controlled test Pod name}"
kubectl --context "$CLUSTER_NAME" --request-timeout=15s -n "$WORKLOAD_NAMESPACE" \
  get pod "$POD_NAME" -o json |
  jq '{name: .metadata.name, uid: .metadata.uid,
       createdAt: .metadata.creationTimestamp, node: .spec.nodeName, phase: .status.phase,
       conditions: [.status.conditions[]? |
         select(.type == "PodScheduled" or .type == "Ready") |
         {type, status, reason, lastTransitionTime}]}' > "$WORK_DIR/pod-summary.json"
```

Para una prueba comparativa real, inicie una observación controlada al crear la carga de trabajo, correlacione los UID de los objetos y las asignaciones de NodeClaim/nodo, y registre por separado la primera planificación, la disponibilidad del nodo y la disponibilidad de la aplicación. Incluya los intentos fallidos, los tiempos de espera y el entorno, las imágenes y la configuración de la carga de trabajo. Los datos de instantáneas y los eventos de Kubernetes conservados, por sí solos, no permiten establecer una distribución de latencia completa.

### Ajuste de almacenamiento compatible

Auto Mode selecciona su variante de Bottlerocket. No establezca `amiFamily` ni `blockDeviceMappings` para buscar una supuesta mejora del tiempo de arranque. Esta plantilla de almacenamiento válida usa `ephemeralStorage`; sustituya el perfil y los selectores por recursos revisados, y haga referencia a esta NodeClass desde el grupo previsto.

```yaml
apiVersion: eks.amazonaws.com/v1
kind: NodeClass
metadata:
  name: image-storage-example
spec:
  instanceProfile: eks-node-instance-profile
  subnetSelectorTerms:
  - tags:
      Name: private-subnet
  securityGroupSelectorTerms:
  - tags:
      Name: eks-cluster-sg
  advancedNetworking:
    associatePublicIPAddress: false
  ephemeralStorage:
    size: 50Gi
    iops: 3000
    throughput: 125
```

Antes de cambiar la configuración, mida las transferencias de imágenes reales, la extracción, la CPU, la red y los cuellos de botella del almacenamiento. Las cifras anteriores de «Bottlerocket ahorra 10–20 segundos», «un EBS más pequeño ahorra 5–10 segundos» y «más IOPS ahorran 5–10 segundos» no tenían mediciones verificadas. No son garantías de ajuste vigentes. Una capacidad menor puede, por el contrario, provocar presión sobre las imágenes o el almacenamiento efímero.

Una mayor variedad de instancias y zonas de disponibilidad compatibles puede mejorar las opciones de capacidad, pero debe respetar las restricciones de las cargas de trabajo y los volúmenes. Los Pods de reserva pueden mantener capacidad a un costo mientras está inactiva; no garantizan que las imágenes se descarguen casi al instante ni que la aplicación esté lista.

## Observar las señales adecuadas

Inspeccione los Pods que se indican explícitamente como no planificables, en lugar de tratar todos los Pods `Pending` como solicitudes de capacidad:

```bash
kubectl --context "$CLUSTER_NAME" --request-timeout=15s \
  get pods -A --field-selector=status.phase=Pending -o json |
  jq '[.items[] | select(any(.status.conditions[]?;
    .type == "PodScheduled" and .status == "False" and .reason == "Unschedulable")) |
    {namespace: .metadata.namespace, name: .metadata.name, uid: .metadata.uid,
     createdAt: .metadata.creationTimestamp}]'
```

Los eventos pueden explicar las decisiones, pero pueden agregarse, repetirse o caducar. Esta consulta usa el recurso explícito `events.k8s.io` y selecciona identificadores de estado en lugar de volcar datos de cargas de trabajo:

```bash
kubectl --context "$CLUSTER_NAME" --request-timeout=15s \
  get events.events.k8s.io -A -o json |
  jq '[.items[] |
    select(.regarding.kind == "NodeClaim" or .regarding.kind == "Node" or .regarding.kind == "Pod") |
    {time: (.eventTime // .deprecatedLastTimestamp // .metadata.creationTimestamp),
     reason, regarding: {kind: .regarding.kind, name: .regarding.name, uid: .regarding.uid},
     count: (.series.count // .deprecatedCount // 1)}] | sort_by(.time)'
```

| Señal | Evidencia y consideración para el diseño de alertas |
|--------|----------------------------------------|
| Pods no planificables de forma sostenida | Condiciones de Kubernetes y un recopilador configurado; el umbral anterior de más de 10 durante 5 minutos era solo un ejemplo |
| Tasa de creación/fallos de NodeClaim | Eventos o registros duraderos, o instrumentación; una instantánea de los objetos actuales omite los intentos eliminados |
| Latencia de aprovisionamiento/aplicación | Observaciones correlacionadas que incluyan fallos; el umbral anterior de p99 >120 segundos no era un SLO de AWS |
| Recursos del grupo cerca de los límites | Estado de NodePool, cuota y comprobaciones de capacidad; distinga los recursos solicitados/reservados de la utilización real |

No dé por sentado que los nombres de tabla `karpenter_*` anteriores son métricas integradas de CloudWatch de Auto Mode. Las métricas de Prometheus de Karpenter autogestionado, las métricas del plano de control de EKS y sus propios recopiladores son interfaces distintas; seleccione los nombres y las dimensiones de las métricas según el publicador que esté realmente configurado.

### Registros de componentes administrados por AWS

Auto Mode ofrece registros de componentes administrados mediante la entrega de Vended Logs de CloudWatch. Esto se configura por separado del registro habitual del plano de control de EKS:

- `AUTO_MODE_COMPUTE_LOGS` para las decisiones de Karpenter administrado
- `AUTO_MODE_BLOCK_STORAGE_LOGS`
- `AUTO_MODE_LOAD_BALANCING_LOGS`
- `AUTO_MODE_IPAM_LOGS`

La configuración documentada utiliza un origen de entrega, un destino de entrega y una entrega. Revise los permisos del destino y los cargos por entrega/almacenamiento antes de habilitarla. Los registros de auditoría existentes del plano de control también pueden mostrar eventos de Kubernetes como `DisruptionBlocked`, `Unconsolidatable`, `FailedScheduling`, `NodeClassNotReady` y fallos de terminación; consulte la referencia de solución de problemas de AWS y limite el intervalo de tiempo. Estos son eventos de diagnóstico, no un histograma de latencia publicado automáticamente.

## Referencias

- [Comportamiento de EKS Auto Mode y duración máxima de los nodos](https://docs.aws.amazon.com/eks/latest/userguide/automode.html)
- [Políticas de NodePool y período de gracia de Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/create-node-pool.html)
- [Interrupción y deriva en Karpenter v1.14](https://karpenter.sh/v1.14/concepts/disruption/)
- [Campos de NodeClass de Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/create-node-class.html)
- [Solución de problemas de Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/auto-troubleshoot.html)
- [Entrega de registros de componentes administrados por AWS](https://docs.aws.amazon.com/eks/latest/userguide/auto-managed-component-logs.html)

< [Anterior: Configuración de NodePool](./02-nodepool-configuration.md) | [Tabla de contenidos](./README.md) | [Siguiente: Estrategias de Spot](./04-spot-strategies.md) >
