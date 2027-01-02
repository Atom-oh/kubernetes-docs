# Planificación, expulsión preventiva y desalojo en Kubernetes

> **Versiones compatibles**: Kubernetes 1.35 - 1.37 (ejemplo con Descheduler v0.37)
> **Última actualización**: 19 de diciembre de 2026

En Kubernetes, la planificación es el proceso de ubicar Pods en los nodos adecuados. La expulsión preventiva es el proceso de eliminar Pods de menor prioridad para hacer espacio a Pods de mayor prioridad, y el desalojo termina un Pod; su controlador de carga de trabajo puede crear un reemplazo que el planificador ubica por separado. En este capítulo, aprenderemos sobre los mecanismos de planificación de Kubernetes, la selección de nodos, la expulsión preventiva, el desalojo y los métodos de optimización de la planificación en Amazon EKS.

## Configuración del entorno del laboratorio

Para seguir los ejemplos de este documento, necesitas las siguientes herramientas y el siguiente entorno:

### Herramientas necesarias
- kubectl cuya versión secundaria esté como máximo a una versión de la del servidor de API
- Un clúster de Kubernetes funcional (EKS, minikube, kind, etc.)
- Un clúster con varios nodos (para realizar pruebas de planificación)

### Configuración del ejemplo de planificación

```bash
# Create namespace
kubectl create namespace scheduling-demo

# Add labels to nodes (if you have multiple nodes)
kubectl label nodes <node-name> disktype=ssd
kubectl label nodes <node-name> gpu=true

# Create a pod using node affinity
kubectl -n scheduling-demo apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: nginx-ssd
  labels:
    app: nginx
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
        - matchExpressions:
          - key: disktype
            operator: In
            values:
            - ssd
  containers:
  - name: nginx
    image: nginx
EOF

# Create priority class
kubectl apply -f - <<EOF
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: high-priority
value: 1000000
globalDefault: false
description: "This priority class should be used for critical service pods only."
EOF

# Create Pod Disruption Budget (PDB)
kubectl -n scheduling-demo apply -f - <<EOF
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: nginx-pdb
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: nginx
EOF
```

## Arquitectura de la planificación de Kubernetes

![Arquitectura de planificación de Kubernetes: kube-scheduler procesa los Pods mediante las etapas de encolamiento, filtrado, puntuación y vinculación, con restricciones impuestas por las políticas de ubicación, mientras que la expulsión preventiva basada en prioridades y el desalojo se retroalimentan al proceso.](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-0.html)

## Comparación de conceptos de planificación

| Concepto | Propósito | Casos de uso | Versión de Kubernetes |
|---------|---------|-----------|-------------------|
| **Node Selector** | Ubicar Pods en nodos con etiquetas específicas | Selección sencilla de nodos | Todas las versiones |
| **Node Affinity** | Definir reglas complejas de selección de nodos | Selección avanzada de nodos | 1.6+ |
| **Pod Affinity** | Ubicar Pods cerca de otros Pods | Ubicación conjunta de servicios relacionados | 1.6+ |
| **Pod Anti-Affinity** | Ubicar Pods lejos de otros Pods | Garantizar una alta disponibilidad | 1.6+ |
| **Taints and Tolerations** | Permitir que solo ciertos Pods se ejecuten en los nodos | Nodos dedicados, aislamiento de nodos | 1.6+ |
| **Topology Spread Constraints** | Distribuir Pods entre dominios de topología | Distribución entre zonas de disponibilidad | 1.16+ (GA en 1.19) |
| **Priority and Preemption** | Dar prioridad a las cargas de trabajo importantes | Garantías para servicios críticos | 1.8+ (GA en 1.14) |
| **Pod Disruption Budget** | Limitar los Pods que se interrumpen simultáneamente | Garantizar una alta disponibilidad | 1.4+ (GA en 1.21) |

## Conceptos básicos de planificación

> **Concepto clave**: El planificador de Kubernetes es un componente del plano de control que selecciona el nodo óptimo para ejecutar Pods y funciona en dos fases: filtrado y puntuación.

### Proceso de planificación

1. **Fase de filtrado (predicados)**
   - Identifica un conjunto adecuado de nodos en los que se puede ejecutar el Pod
   - Tiene en cuenta los requisitos de recursos, los selectores de nodos, las reglas de afinidad, las taints y tolerations, etc.
   - Excluye un nodo si no se cumple alguna condición

2. **Fase de puntuación (prioridades)**
   - Asigna puntuaciones a los nodos que superaron el filtrado
   - Tiene en cuenta el uso de recursos, la distribución de Pods, las preferencias de afinidad, etc.
   - Selecciona el nodo con la puntuación más alta

3. **Fase de vinculación**
   - Asigna el Pod al nodo seleccionado
   - Actualiza la información de vinculación en el servidor de API

## Tabla de contenido
1. [Descripción general de la planificación](#scheduling-overview)
2. [Cómo funciona el planificador](#how-the-scheduler-works)
3. [Selección de nodos](#node-selection)
4. [Afinidad y antiafinidad de Pods](#pod-affinity-and-anti-affinity)
5. [Taints y tolerations](#taints-and-tolerations)
6. [Afinidad de nodos](#node-affinity)
7. [Prioridad y expulsión preventiva de Pods](#pod-priority-and-preemption)
8. [Desalojo de Pods](#pod-eviction)
9. [Pod Disruption Budget (PDB)](#pod-disruption-budget-pdb)
10. [Desalojo por presión en los nodos](#node-pressure-eviction)
11. [TopologySpreadConstraints](#topologyspreadconstraints)
12. [Costo de eliminación de Pods](#pod-deletion-cost)
13. [Descheduler](#descheduler)
14. [Optimización de la planificación en Amazon EKS](#scheduling-optimization-in-amazon-eks)
15. [Prácticas recomendadas de planificación](#scheduling-best-practices)
16. [Conclusión](#conclusion)

## Descripción general de la planificación

El planificador de Kubernetes es un componente del plano de control que ubica Pods en los nodos adecuados. El planificador tiene en cuenta varios factores para determinar el nodo óptimo donde ubicar los Pods:

1. **Requisitos de recursos**: CPU, memoria y otros recursos que solicita el Pod
2. **Restricciones de hardware/software/políticas**: selectores de nodos, afinidad de nodos, taints, etc.
3. **Especificaciones de afinidad/antiafinidad**: relaciones de ubicación con otros Pods
4. **Localidad de los datos**: ubicar los Pods cerca de los datos
5. **Interferencia entre cargas de trabajo**: minimizar la interferencia entre distintas cargas de trabajo
6. **Objetivos personalizados**: la planificación que tiene en cuenta los plazos o la interferencia entre cargas de trabajo requiere una lógica personalizada adecuada; el planificador predeterminado no deduce los plazos de las aplicaciones

### Proceso de planificación

En términos generales, el proceso de planificación se divide en dos fases:

1. **Filtrado**: identifica un conjunto de nodos en los que se puede ejecutar el Pod
   - Comprueba si se cumplen los requisitos de recursos
   - Comprueba restricciones como los selectores de nodos, la afinidad, las taints

2. **Puntuación**: asigna puntuaciones a los nodos filtrados para seleccionar el nodo óptimo
   - Equilibrio del uso de recursos
   - Afinidad/antiafinidad entre Pods
   - Localidad de los datos
   - Taints/tolerations

## Cómo funciona el planificador

El planificador de Kubernetes funciona mediante el siguiente proceso:

![Diagrama del proceso que muestra un evento de creación de un Pod que pasa por la cola de planificación, kube-scheduler, los complementos de filtrado, los complementos de puntuación, la selección del mejor nodo y una solicitud de vinculación al servidor de API, hasta que el Pod queda ubicado en un nodo.](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-1.html)

1. **Observación de la cola de Pods**: el planificador observa el servidor de API en busca de Pods que aún no se hayan planificado.
2. **Filtrado de nodos**: identifica un conjunto de nodos en los que se puede ejecutar el Pod.
3. **Puntuación de nodos**: asigna puntuaciones a los nodos filtrados.
4. **Selección de nodos**: selecciona el nodo con la puntuación más alta.
5. **Vinculación**: vincula el Pod al nodo seleccionado.

### Complementos de planificación

El planificador de Kubernetes está diseñado para ampliarse mediante una arquitectura de complementos. Varios complementos operan en distintas etapas del proceso de planificación:

1. **Complementos de filtrado**: descartan los nodos donde no se puede ejecutar el Pod
   - NodeResourcesFit: comprueba la capacidad de recursos del nodo
   - NodeName: comprueba el campo nodeName del Pod
   - NodeUnschedulable: comprueba si el nodo admite planificación
   - TaintToleration: comprueba las taints y tolerations

2. **Complementos de puntuación**: asignan puntuaciones a los nodos
   - NodeResourcesBalancedAllocation: tiene en cuenta el equilibrio del uso de recursos
   - ImageLocality: tiene en cuenta la localidad de las imágenes
   - InterPodAffinity: tiene en cuenta la afinidad entre Pods
   - NodeAffinity: tiene en cuenta la afinidad de nodos

### Estrategia de puntuación de NodeResourcesFit: LeastAllocated frente a MostAllocated

`NodeResourcesFit` es tanto un complemento de filtrado (¿tiene el nodo suficiente CPU/memoria asignable para el Pod?) como un complemento de puntuación. El comportamiento del complemento de puntuación se controla mediante `scoringStrategy.type`, que se configura a través de `KubeSchedulerConfiguration`:

- **`LeastAllocated`** (predeterminado): asigna puntuaciones más altas a los nodos cuanto *menos* asignados estén. Los Pods nuevos se dirigen a los nodos más vacíos para distribuir la carga de manera uniforme.
- **`MostAllocated`**: asigna puntuaciones más altas a los nodos cuanto *más* asignados estén (siempre que el Pod todavía quepa). Los Pods nuevos se concentran primero en los nodos más ocupados, dejando los demás intactos o vacíos.
- **`RequestedToCapacityRatio`**: una curva configurable entre las dos opciones, útil para recursos ampliados como las GPU cuando se necesita una forma personalizada, en lugar de un mínimo o máximo estrictos.

```yaml
apiVersion: kubescheduler.config.k8s.io/v1
kind: KubeSchedulerConfiguration
profiles:
- schedulerName: most-allocated-scheduler
  pluginConfig:
  - name: NodeResourcesFit
    args:
      scoringStrategy:
        type: MostAllocated
        resources:
        - name: cpu
          weight: 1
        - name: memory
          weight: 1
```

El plano de control de Amazon EKS está totalmente administrado, por lo que no puedes editar directamente la `KubeSchedulerConfiguration` del kube-scheduler predeterminado. Para usar `MostAllocated`, ejecuta un segundo planificador (un `Deployment` que ejecuta el binario `kube-scheduler` con esta configuración, vinculado a `system:kube-scheduler`/`system:volume-scheduler` mediante una `ServiceAccount` dedicada) y dirige Pods específicos a él con `spec.schedulerName`, como se muestra más abajo en [Varios planificadores](#multiple-schedulers), siguiendo el mismo patrón que se usa en [Crear un planificador personalizado](../scheduling/01-custom-scheduler-part1.md).

**Prueba verificada: comportamiento de distribución frente a empaquetado en nodos.** Para confirmar la diferencia práctica, se preparó un clúster `kind` desechable de 3 nodos de trabajo (`kubectl version` v1.37.0, aislado y eliminado al terminar la prueba; no se modificó ninguna infraestructura compartida) con una carga de referencia desigual mediante Pods de relleno fijados con `nodeName` (16 CPU asignables por nodo): `worker`=12 Pods (75%), `worker2`=6 Pods (37%), `worker3`=0 Pods (0%). Luego se planificaron seis Pods idénticos de 1 CPU dos veces, una con el planificador predeterminado (`LeastAllocated`) y otra con un segundo planificador configurado con `MostAllocated`, partiendo del mismo estado inicial:

| Planificador / estrategia | Dónde quedaron los 6 Pods nuevos | Uso final de CPU (worker / worker2 / worker3) |
|---|---|---|
| Predeterminado (`LeastAllocated`) | Los 6 en `worker3` (el nodo más vacío) | 75% / 37% / 37% (los tres nodos quedaron ocupados) |
| `MostAllocated` | 3 en `worker`, 3 en `worker2` (los dos nodos más ocupados) | 93% / 56% / 0% (`worker3` quedó completamente inactivo) |

`LeastAllocated` elevó el uso de `worker3` hasta igualarlo con `worker2`, así que todos los nodos terminan parcialmente utilizados y ninguno se puede reducir de forma segura. `MostAllocated` siguió concentrando la carga en los nodos que ya estaban ocupados y dejó `worker3` intacto: justamente el nodo que después terminaría un escalador automático de clústeres o un proceso de consolidación de Karpenter.

Por eso suele recomendarse `MostAllocated` para las **cargas de trabajo por lotes o de corta duración** que se ejecutan junto con Karpenter o Cluster Autoscaler: empaquetar los trabajos en menos nodos maximiza la cantidad de nodos que quedan completamente inactivos y pueden consolidarse, lo que reduce directamente los costos de cómputo. `LeastAllocated` sigue siendo la mejor opción predeterminada para los servicios de larga duración y sensibles a la latencia, ya que distribuir la carga deja capacidad libre en cada nodo para absorber picos de tráfico o ejecutar un `kubectl drain` sin concentrar la presión de forma sucesiva en un único nodo abarrotado.

Reproduce esta misma comparación, paso a paso, en el [Laboratorio de estrategias de puntuación del planificador](../labs/core/08-scheduling-preemption-eviction-lab.md).

### Varios planificadores

Kubernetes puede ejecutar varios planificadores al mismo tiempo. Esto permite implementar lógica de planificación personalizada para cargas de trabajo específicas.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: custom-scheduled-pod
spec:
  schedulerName: my-custom-scheduler
  containers:
  - name: container
    image: nginx
```

En el ejemplo anterior, el campo `schedulerName` especifica el planificador que se encargará de planificar el Pod.

## Selección de nodos

Kubernetes proporciona varios mecanismos para ubicar Pods en nodos específicos.

![Diagrama que compara tres mecanismos de ubicación en nodos: nodeSelector, que coincide con una etiqueta del nodo; nodeName, que fija el Pod a un nodo específico; y nodeAffinity, que evalúa una expresión frente a las zonas candidatas.](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-2.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-2.html)

### Node Selector

Un selector de nodos es la manera más sencilla de restringir los Pods a nodos con etiquetas específicas.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-pod
spec:
  nodeSelector:
    gpu: "true"
  containers:
  - name: gpu-container
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    resources:
      limits:
        nvidia.com/gpu: 1
```

En el ejemplo anterior, el Pod solo se ubica en nodos con la etiqueta `gpu=true`.

El ejemplo de GPU solo comprueba la planificación: el nodo debe tener realmente una GPU y un complemento de dispositivo funcional que anuncie `nvidia.com/gpu`. La etiqueta `gpu=true` por sí sola no asigna recursos de GPU.

### nodeName

Puedes usar el campo `nodeName` para ubicar directamente un Pod en un nodo específico. Este método omite el planificador y, por lo general, no se recomienda.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: specific-node-pod
spec:
  nodeName: worker-node-1
  containers:
  - name: container
    image: nginx
```

En el ejemplo anterior, el Pod se ubica directamente en el nodo llamado `worker-node-1`.

## Afinidad y antiafinidad de Pods

La afinidad y la antiafinidad de Pods permiten ubicarlos según las relaciones entre ellos.

![Diagrama que contrasta la afinidad de Pods, que ubica conjuntamente un Pod web y un Pod de caché en el mismo nodo, con la antiafinidad de Pods, que separa dos réplicas de un Pod web en nodos distintos; ambas se pueden configurar como requisitos estrictos o flexibles.](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-3.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-3.html)

### Pod Affinity

La afinidad de Pods hace que los Pods se ubiquen en el mismo nodo o dominio de topología que los Pods con etiquetas específicas.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
spec:
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchExpressions:
          - key: app
            operator: In
            values:
            - cache
        topologyKey: kubernetes.io/hostname
  containers:
  - name: frontend
    image: nginx
```

En el ejemplo anterior, el Pod `frontend` se ubica en el mismo host que los Pods con la etiqueta `app=cache`.

### Pod Anti-Affinity

La antiafinidad de Pods hace que los Pods se ubiquen en un nodo o dominio de topología distinto al de los Pods con etiquetas específicas.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  labels:
    app: frontend
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchExpressions:
          - key: app
            operator: In
            values:
            - frontend
        topologyKey: kubernetes.io/hostname
  containers:
  - name: frontend
    image: nginx
```

En el ejemplo anterior, el Pod `frontend` se ubica en un host distinto al de los demás Pods con la etiqueta `app=frontend`. Esto resulta útil para distribuir instancias de una misma aplicación entre varios nodos y lograr una alta disponibilidad.

### Tipos de afinidad

La afinidad y la antiafinidad de Pods tienen dos tipos:

1. **requiredDuringSchedulingIgnoredDuringExecution**: requisito estricto que debe cumplirse durante la planificación
2. **preferredDuringSchedulingIgnoredDuringExecution**: requisito flexible que se prefiere, pero no es obligatorio

```yaml
# preferredDuringSchedulingIgnoredDuringExecution example
affinity:
  podAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
    - weight: 100
      podAffinityTerm:
        labelSelector:
          matchExpressions:
          - key: app
            operator: In
            values:
            - cache
        topologyKey: kubernetes.io/hostname
```

En el ejemplo anterior, el campo `weight` indica el peso de esta preferencia. Si hay varias preferencias, se consideran más importantes las que tienen mayor peso.

## Taints y tolerations

Las taints y tolerations son mecanismos que permiten a los nodos rechazar Pods específicos.

![Diagrama que muestra una taint de nodo que rechaza Pods, salvo que tengan una toleration coincidente; los tres efectos de taint NoSchedule, PreferNoSchedule y NoExecute; y un ejemplo práctico en el que un nodo GPU con la taint key=gpu:NoSchedule rechaza un Pod normal, pero admite un Pod GPU con una toleration coincidente.](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-4.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-4.html)

### Taints

Las taints se aplican a los nodos para restringir la planificación de Pods en ellos.

```bash
# Add taint to node
kubectl taint nodes node1 key=value:NoSchedule
```

Hay tres efectos de taint:

1. **NoSchedule**: los Pods sin tolerations no se planifican en el nodo
2. **PreferNoSchedule**: se prefiere no planificar en el nodo Pods sin tolerations
3. **NoExecute**: los Pods sin tolerations se desalojan del nodo

### Tolerations

Las tolerations se aplican a los Pods para permitir que se planifiquen en nodos con taints.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nginx
spec:
  tolerations:
  - key: "key"
    operator: "Equal"
    value: "value"
    effect: "NoSchedule"
  containers:
  - name: nginx
    image: nginx
```

En el ejemplo anterior, el Pod se puede planificar en nodos con la taint `key=value:NoSchedule`.

### Casos de uso

Casos de uso habituales de las taints y tolerations:

1. **Nodos dedicados**: designar nodos para que ejecuten únicamente cargas de trabajo específicas
2. **Hardware especial**: administrar nodos con hardware especial, como GPU
3. **Mantenimiento de nodos**: impedir que se planifiquen nuevos Pods en nodos en mantenimiento
4. **Problemas en nodos**: desalojar Pods de nodos con problemas

### Taints predeterminadas

Kubernetes aplica taints predeterminadas a algunos nodos:

- **node.kubernetes.io/not-ready**: el nodo no está listo
- **node.kubernetes.io/unreachable**: no se puede acceder al nodo
- **node.kubernetes.io/memory-pressure**: el nodo está bajo presión de memoria
- **node.kubernetes.io/disk-pressure**: el nodo está bajo presión de disco
- **node.kubernetes.io/pid-pressure**: el nodo está bajo presión de PID
- **node.kubernetes.io/network-unavailable**: la red del nodo no está disponible
- **node.kubernetes.io/unschedulable**: no se puede planificar en el nodo

## Afinidad de nodos

La afinidad de nodos ofrece una forma más expresiva de ubicar Pods en conjuntos específicos de nodos. Permite especificar condiciones más complejas que un selector de nodos.

### Tipos de afinidad de nodos

La afinidad de nodos tiene dos tipos:

1. **requiredDuringSchedulingIgnoredDuringExecution**: requisito estricto que debe cumplirse durante la planificación
2. **preferredDuringSchedulingIgnoredDuringExecution**: requisito flexible que se prefiere, pero no es obligatorio

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: with-node-affinity
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
        - matchExpressions:
          - key: topology.kubernetes.io/zone
            operator: In
            values:
            - us-west-2a
            - us-west-2b
      preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 1
        preference:
          matchExpressions:
          - key: another-node-label-key
            operator: In
            values:
            - another-node-label-value
  containers:
  - name: with-node-affinity
    image: nginx
```

En el ejemplo anterior, el Pod solo se ubica en nodos donde la etiqueta `topology.kubernetes.io/zone` tenga el valor `us-west-2a` o `us-west-2b`. Además, se prefiere ubicarlo en nodos con la etiqueta `another-node-label-key=another-node-label-value`.

### Operadores

La afinidad de nodos admite varios operadores:

- **In**: el valor de la etiqueta coincide con uno de los valores especificados
- **NotIn**: el valor de la etiqueta no coincide con los valores especificados
- **Exists**: existe una etiqueta con la clave especificada
- **DoesNotExist**: no existe una etiqueta con la clave especificada
- **Gt**: el valor de la etiqueta es mayor que el valor especificado
- **Lt**: el valor de la etiqueta es menor que el valor especificado

## Prioridad y expulsión preventiva de Pods

Kubernetes ofrece funciones de prioridad y expulsión preventiva de Pods para garantizar que las cargas de trabajo importantes puedan obtener recursos del clúster.

![Diagrama que muestra una PriorityClass que asigna prioridad a un Pod y activa la expulsión preventiva de Pods de menor prioridad cuando los recursos son insuficientes; también muestra el proceso de expulsión preventiva en cuatro pasos, desde el fallo de planificación hasta la planificación del Pod de mayor prioridad, y ejemplos de clases de prioridad integradas.](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-5.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-5.html)

### PriorityClass

PriorityClass define la importancia relativa de los Pods. Cuanto mayor sea el valor de prioridad, más importante será el Pod.

```yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: high-priority
value: 1000000
globalDefault: false
description: "This priority class should be used for critical workloads."
```

En el ejemplo anterior, el campo `value` indica el valor de prioridad. Cuanto mayor sea el valor, mayor será la prioridad. Si el campo `globalDefault` se establece en `true`, esta clase de prioridad se aplica a los Pods que no tengan especificada una clase de prioridad.

### Aplicar PriorityClass a los Pods

Para aplicar una clase de prioridad a un Pod, usa el campo `priorityClassName`.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: high-priority-pod
spec:
  priorityClassName: high-priority
  containers:
  - name: container
    image: nginx
```

### Expulsión preventiva

La expulsión preventiva consiste en eliminar Pods de menor prioridad para planificar Pods de mayor prioridad. Cuando el planificador no puede encontrar un nodo donde planificar un Pod de mayor prioridad, expulsa preventivamente Pods de menor prioridad para obtener recursos.

Proceso de expulsión preventiva:
1. El planificador no puede encontrar un nodo donde planificar un Pod de mayor prioridad
2. El planificador selecciona un nodo del que eliminar Pods de menor prioridad mediante la expulsión preventiva
3. Solicita la eliminación de los Pods seleccionados de menor prioridad a través de la API; kubelet o el entorno de ejecución realizan su terminación
4. Cuando los Pods terminan de forma ordenada, se planifica el Pod de mayor prioridad en ese nodo

### Aspectos que se deben tener en cuenta sobre la expulsión preventiva

Aspectos que se deben tener en cuenta al usar la expulsión preventiva:

1. **Período de terminación ordenada**: los Pods expulsados preventivamente pasan por el proceso de terminación ordenada durante el tiempo especificado en `terminationGracePeriodSeconds`
2. **PodDisruptionBudget**: el planificador intenta evitar infracciones, pero la expulsión preventiva puede infringir un PDB si no hay víctimas adecuadas que permitan evitarlo
3. **Clases de prioridad del sistema**: Kubernetes ofrece clases de prioridad para los componentes del sistema
   - `system-cluster-critical`: Pods críticos para el funcionamiento del clúster
   - `system-node-critical`: Pods críticos para el funcionamiento del nodo

## Desalojo de Pods

El desalojo termina un Pod; su controlador de carga de trabajo puede crear un reemplazo que el planificador ubica por separado. El desalojo puede ocurrir por distintos motivos.

![Diagrama que agrupa el desalojo de Pods en tres orígenes: el controller manager desalojando Pods de nodos NotReady o Unreachable; kubelet desalojando Pods por escasez de recursos o problemas de hardware mientras supervisa las señales de desalojo memory, nodefs, imagefs y pid; y los usuarios drenando nodos para mantenimiento.](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-6.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-6.html)

### Tipos de desalojo

1. **Desalojo por kube-controller-manager**:
   - El taint-eviction-controller gestiona las taints NoExecute. Normalmente, los Pods reciben tolerations de 300 segundos para los estados not-ready/unreachable; el desalojo sigue la configuración de sus tolerations
   - Cuando un nodo está en estado Unreachable

2. **Desalojo por kubelet**:
   - Escasez de recursos en el nodo (memoria, disco, etc.)
   - Los fallos de hardware pueden provocar que el nodo no esté disponible; no son una señal genérica de kubelet para el desalojo por presión

3. **Desalojo por parte del usuario**:
   - Ejecutar el comando `kubectl drain`
   - Tareas de mantenimiento de nodos

### Señales de desalojo de kubelet

kubelet supervisa las siguientes señales de desalojo:

1. **memory.available**: memoria disponible
2. **nodefs.available**: espacio disponible en el sistema de archivos del nodo
3. **nodefs.inodesFree**: inodos disponibles en el sistema de archivos del nodo
4. **imagefs.available**: espacio disponible en el sistema de archivos de imágenes
5. **imagefs.inodesFree**: inodos disponibles en el sistema de archivos de imágenes
6. **pid.available**: identificadores de proceso disponibles

Se pueden establecer umbrales suaves y estrictos para cada señal:

- **Umbral suave**: desaloja Pods después de `grace-period` cuando se supera el umbral
- **Umbral estricto**: desaloja Pods inmediatamente cuando se supera el umbral

```yaml
# kubelet configuration example
evictionHard:
  memory.available: "100Mi"
  nodefs.available: "10%"
  nodefs.inodesFree: "5%"
  imagefs.available: "15%"
  imagefs.inodesFree: "5%"
evictionSoft:
  memory.available: "200Mi"
  nodefs.available: "15%"
evictionSoftGracePeriod:
  memory.available: "1m"
  nodefs.available: "2m"
evictionMaxPodGracePeriod: 30
evictionPressureTransitionPeriod: "30s"
```

### Prioridad de desalojo

kubelet clasifica los candidatos según si el uso supera las solicitudes, luego según la prioridad del Pod y, por último, según el uso relativo a las solicitudes. No desaloja simplemente primero todos los Pods BestEffort, luego todos los Burstable y después todos los Guaranteed. La presión de disco/PID tiene restricciones contables distintas; QoS no establece un orden universal de desalojo.

## Pod Disruption Budget (PDB)

Un Pod Disruption Budget (PDB) permite mantener la disponibilidad de las aplicaciones durante interrupciones voluntarias. Un PDB limita el número de Pods que pueden interrumpirse simultáneamente.

![Diagrama que muestra cómo la configuración minAvailable, maxUnavailable y selector de un PodDisruptionBudget controla una interrupción voluntaria, como el drenaje de un nodo, permitiendo o denegando el desalojo; también incluye un ejemplo de Deployment en el que configuraciones equivalentes de minAvailable y maxUnavailable producen el mismo efecto.](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-7.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-7.html)

### Definición de PDB

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: frontend-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: frontend
```

o

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: frontend-pdb
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: frontend
```

En los ejemplos anteriores:
- `minAvailable`: número mínimo de Pods que siempre deben estar disponibles
- `maxUnavailable`: número máximo de Pods que pueden estar no disponibles al mismo tiempo
- `selector`: selector de etiquetas que elige los Pods a los que se aplica el PDB

### Funcionamiento del PDB

1. Cuando se producen interrupciones voluntarias, como el drenaje de un nodo, Kubernetes comprueba el PDB
2. Si se cumplen las condiciones del PDB, se procede al desalojo del Pod
3. Si no se cumplen las condiciones del PDB, se deniega el desalojo del Pod

Los PDB controlan las solicitudes a la API de desalojo, como las operaciones normales de drenaje y de Descheduler. La eliminación directa de Pods, los despliegues progresivos de controladores y el desalojo por presión en los nodos omiten este control. `minAvailable: 2` y `maxUnavailable: 1` son equivalentes únicamente para una carga de trabajo con tres réplicas deseadas; ninguna de las dos opciones crea capacidad de reemplazo.

### Prácticas recomendadas para PDB

1. **Configura un PDB para todas las cargas de trabajo críticas**: configura un PDB para todas las cargas de trabajo que requieran una alta disponibilidad
2. **Elige valores apropiados**: selecciona valores de `minAvailable` o `maxUnavailable` adecuados para las características de la carga de trabajo
3. **Ten en cuenta el número de réplicas**: `minAvailable` puede ser igual al número de réplicas para bloquear los desalojos voluntarios, pero el mantenimiento podría quedar detenido; configura deliberadamente el margen de interrupción permitido
4. **Realiza pruebas periódicas**: prueba el funcionamiento del PDB mediante el drenaje de nodos y tareas similares

## Desalojo por presión en los nodos

El desalojo por presión en los nodos es un mecanismo que desaloja Pods debido a la escasez de recursos del nodo.

### Estado de las condiciones del nodo

kubelet informa los siguientes estados de las condiciones del nodo:

1. **MemoryPressure**: el nodo tiene poca memoria
2. **DiskPressure**: al nodo le queda poco espacio en disco
3. **PIDPressure**: al nodo le quedan pocos identificadores de proceso

Cuando se producen estas condiciones, kubelet desaloja Pods para obtener recursos.

### Configuración de la política de desalojo

Las políticas de desalojo se pueden establecer en la configuración de kubelet:

```yaml
# kubelet configuration example
evictionHard:
  memory.available: "100Mi"
  nodefs.available: "10%"
  nodefs.inodesFree: "5%"
  imagefs.available: "15%"
  imagefs.inodesFree: "5%"
evictionSoft:
  memory.available: "200Mi"
  nodefs.available: "15%"
evictionSoftGracePeriod:
  memory.available: "1m"
  nodefs.available: "2m"
evictionMinimumReclaim:
  memory.available: "50Mi"
  nodefs.available: "5%"
evictionMaxPodGracePeriod: 30
evictionPressureTransitionPeriod: "30s"
```

En el ejemplo anterior:
- `evictionMinimumReclaim`: recursos mínimos que deben recuperarse después del desalojo
- `evictionPressureTransitionPeriod`: tiempo de espera entre las transiciones del estado de presión

## TopologySpreadConstraints

TopologySpreadConstraints ofrece un control detallado sobre cómo se distribuyen los Pods entre dominios de topología, como zonas de disponibilidad, nodos o regiones. Esta función ofrece más flexibilidad que Pod anti-affinity para lograr una alta disponibilidad y un uso eficiente de los recursos.

![Diagrama que muestra cómo TopologySpreadConstraints controla la distribución de Pods entre zonas de disponibilidad mediante maxSkew, topologyKey, whenUnsatisfiable y el labelSelector habitual; también muestra las opciones DoNotSchedule y ScheduleAnyway de whenUnsatisfiable, y un ejemplo de EKS en el que un nuevo Pod con maxSkew=1 se ubica en ap-northeast-2b, la zona que tiene menos Pods.](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-8.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-8.html)

### Campos clave

| Campo | Descripción | Obligatorio |
|-------|-------------|----------|
| **maxSkew** | Para DoNotSchedule, diferencia permitida entre un dominio de destino y el mínimo global; ScheduleAnyway usa la desviación como preferencia | Sí |
| **topologyKey** | Clave de etiqueta del nodo que define los dominios de topología | Sí |
| **whenUnsatisfiable** | Acción cuando no se pueden cumplir las restricciones: `DoNotSchedule` o `ScheduleAnyway` | Sí |
| **labelSelector** | Selecciona los Pods que se cuentan; normalmente se especifica junto con las etiquetas de los Pods coincidentes | No (null no coincide con ningún Pod) |
| **minDomains** | Número mínimo de dominios aptos para calcular la desviación (estable desde v1.30) | No |
| **matchLabelKeys** | Claves de etiquetas de Pods que se deben hacer coincidir para calcular la distribución (1.27+) | No |

### Opciones de whenUnsatisfiable

- **DoNotSchedule**: el planificador no planificará el Pod si no se puede cumplir la restricción (restricción estricta)
- **ScheduleAnyway**: el planificador planifica el Pod de todos modos y da mayor prioridad a los nodos que minimizan la desviación (restricción flexible)

### Ejemplo de distribución entre zonas de disponibilidad en EKS

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-app
spec:
  replicas: 6
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: web
      - maxSkew: 1
        topologyKey: kubernetes.io/hostname
        whenUnsatisfiable: ScheduleAnyway
        labelSelector:
          matchLabels:
            app: web
      containers:
      - name: web
        image: nginx:1.30.6
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
```

Esta configuración garantiza que:
1. Los Pods se distribuyan de manera uniforme entre las zonas de disponibilidad (restricción estricta)
2. Se prefiera distribuir los Pods entre los nodos de cada zona (restricción flexible)

### minDomains y matchLabelKeys

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: app-with-min-domains
spec:
  replicas: 4
  selector:
    matchLabels:
      app: distributed-app
  template:
    metadata:
      labels:
        app: distributed-app
        version: v1
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: distributed-app
        minDomains: 3
        matchLabelKeys:
        - version
      containers:
      - name: app
        image: myapp:v1
```

- **minDomains**: si hay menos de 3 dominios aptos, el mínimo global pasa a ser cero. Con maxSkew 1, todavía se puede planificar un Pod coincidente por dominio apto; otros Pods pueden quedar en estado Pending. No bloquea de inmediato todos los Pods.
- **matchLabelKeys**: usa automáticamente en el selector el valor de la etiqueta `version` del Pod, lo que permite distribuir cada revisión por separado sin modificar el selector.

### Ventajas frente a Pod Anti-Affinity

| Aspecto | TopologySpreadConstraints | Pod Anti-Affinity |
|--------|---------------------------|-------------------|
| **Flexibilidad** | Permite una desviación controlada (maxSkew > 1) | Binaria: dominio igual o distinto |
| **Restricciones flexibles** | `ScheduleAnyway` para el mejor esfuerzo | `preferredDuringScheduling`, pero con menos control |
| **Varios niveles** | Varias restricciones con diferentes topologyKeys | Requiere reglas anidadas complejas |
| **Rendimiento** | Mejor rendimiento del planificador a escala | Puede ralentizar la planificación con muchos Pods |
| **Caso de uso** | Distribución uniforme con tolerancia | Separación estricta |

## Costo de eliminación de Pods

El costo de eliminación de Pods es una preferencia de mejor esfuerzo que usa el controlador ReplicaSet al reducir la escala. HPA cambia el número de réplicas deseado; no elige Pods individuales como víctimas. La anotación no protege Jobs ni StatefulSets, no impide el desalojo ni garantiza el orden de eliminación.

### Cómo funciona

Cuando un controlador (como HPA o una reducción manual de escala) necesita reducir las réplicas, tiene en cuenta lo siguiente:
1. Primero se eliminan los Pods con menor costo de eliminación
2. El costo de eliminación predeterminado es 0
3. Intervalo válido: -2147483648 a 2147483647

### Ejemplo básico

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: worker-pod
  annotations:
    controller.kubernetes.io/pod-deletion-cost: "100"
spec:
  containers:
  - name: worker
    image: worker:latest
```

### Control de prioridades al reducir la escala de HPA

Usa el costo de eliminación para proteger Pods importantes durante la reducción de escala de HPA:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-service
spec:
  replicas: 5
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
      # Lower cost pods are deleted first during scale-down
      annotations:
        controller.kubernetes.io/pod-deletion-cost: "0"
    spec:
      containers:
      - name: web
        image: nginx:1.30.6
```

### Patrón de protección de la caché

Ejecuta la caché con solicitudes de CPU explícitas si se va a escalar mediante un HPA basado en el uso de CPU. El siguiente es un ejemplo de planificación, no una configuración de Redis completa para producción:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cache-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: cache
  template:
    metadata:
      labels:
        app: cache
    spec:
      automountServiceAccountToken: false
      containers:
      - name: cache
        image: redis:7
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
```

Después de medir el calentamiento real de la caché, un operador/controlador autorizado puede anotar una vez, antes de reducir la escala, un Pod seleccionado que pertenezca a ReplicaSet:

```bash
kubectl -n default annotate pod "$CACHE_POD" \
  controller.kubernetes.io/pod-deletion-cost="1000" --overwrite
```

Asigna a `CACHE_POD` un Pod de caché real. Escribir anotaciones con frecuencia genera carga en la API. Un actualizador personalizado necesitaría herramientas cliente tanto para Redis como para Kubernetes, además de permisos de actualización de Pods con alcance reducido; el mero tiempo transcurrido no demuestra que la caché esté caliente. Este ejemplo no instala ningún actualizador.

### Casos de uso prácticos

1. **Cachés con estado administradas por un ReplicaSet**: favorecer la conservación de las réplicas calientes
2. **Elección de líder**: mantener los Pods líderes en ejecución durante más tiempo
3. **Drenaje de conexiones**: dar tiempo a las conexiones de larga duración
4. **Calentamiento de la caché**: conservar los Pods con cachés calientes
5. **Limitaciones**: los controladores Job y StatefulSet no usan esta preferencia

## Descheduler

Descheduler es un componente de Kubernetes que desaloja Pods de los nodos para que el planificador pueda volver a planificarlos en nodos más adecuados. A diferencia del planificador, que solo ubica Pods nuevos, Descheduler ayuda a mantener una ubicación óptima de los Pods a lo largo del tiempo.

![Diagrama que muestra cómo Descheduler restablece el equilibrio cuando la incorporación o eliminación de nodos o los cambios en los Pods alteran la distribución uniforme del clúster, desalojando Pods en ejecución para que el planificador vuelva a ubicarlos; también incluye seis estrategias representativas de Descheduler, como RemoveDuplicates, LowNodeUtilization y PodLifeTime.](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-9.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-9.html)

### Por qué se necesita la desplanificación

1. **Cambios en el clúster**: se agregan nodos nuevos o se cambian las etiquetas de los nodos
2. **Deriva de los Pods**: la ubicación inicial se vuelve subóptima con el tiempo
3. **Infracciones de afinidad**: se infringen reglas después de cambios en el clúster
4. **Desequilibrio de recursos**: algunos nodos están sobreutilizados y otros infrautilizados
5. **Pods fallidos**: Pods atascados en bucles de reinicio

### Estrategias clave

| Estrategia | Descripción | Caso de uso |
|----------|-------------|----------|
| **RemoveDuplicates** | Elimina Pods duplicados del mismo nodo | Garantizar la alta disponibilidad después de fallos de nodos |
| **LowNodeUtilization** | Mueve Pods de nodos sobreutilizados a nodos infrautilizados | Equilibrar los recursos del clúster |
| **RemovePodsHavingTooManyRestarts** | Desaloja Pods con demasiados reinicios | Limpiar Pods problemáticos |
| **PodLifeTime** | Desaloja Pods que superan la antigüedad especificada | Forzar una nueva planificación |
| **RemovePodsViolatingInterPodAntiAffinity** | Desaloja Pods que infringen las reglas de antiafinidad | Restablecer el cumplimiento de las reglas de afinidad |
| **RemovePodsViolatingNodeAffinity** | Desaloja Pods que infringen la afinidad de nodos | Restablecer el cumplimiento de las reglas de afinidad |
| **RemovePodsViolatingTopologySpreadConstraint** | Desaloja Pods que infringen las restricciones de distribución | Restablecer una distribución uniforme |

### Instalación con Helm

Descheduler v0.37.0 es la versión de ejemplo verificada; su objetivo es Kubernetes v1.37 y las dos versiones secundarias anteriores dentro de su ventana de pruebas. Consulta la matriz de compatibilidad antes de aplicarla a otra versión. Guarda los valores de Helm revisados en `descheduler-values.yaml` con `schedule` y `deschedulerPolicy.profiles` (los perfiles de políticas que se muestran a continuación); los valores antiguos `strategies.*.enabled` no configuran esta API.

```bash
helm repo add descheduler https://kubernetes-sigs.github.io/descheduler/
helm upgrade --install descheduler descheduler/descheduler \
  --version 0.37.0 --namespace kube-system \
  --values descheduler-values.yaml
```

### Configuración de DeschedulerPolicy

```yaml
apiVersion: descheduler/v1alpha2
kind: DeschedulerPolicy
profiles:
- name: default
  pluginConfig:
  - name: DefaultEvictor
    args:
      nodeFit: true
  - name: RemoveDuplicates
    args:
      excludeOwnerKinds: [StatefulSet]
  - name: LowNodeUtilization
    args:
      thresholds:
        cpu: 20
        memory: 20
        pods: 20
      targetThresholds:
        cpu: 50
        memory: 50
        pods: 50
  - name: RemovePodsHavingTooManyRestarts
    args:
      podRestartThreshold: 100
      includingInitContainers: true
  - name: PodLifeTime
    args:
      maxPodLifeTimeSeconds: 86400
      labelSelector:
        matchLabels:
          app.kubernetes.io/lifecycle: ephemeral
  - name: RemovePodsViolatingNodeAffinity
    args:
      nodeAffinityType: [requiredDuringSchedulingIgnoredDuringExecution]
  - name: RemovePodsViolatingTopologySpreadConstraint
    args:
      constraints: [DoNotSchedule]
  plugins:
    balance:
      enabled:
      - RemoveDuplicates
      - LowNodeUtilization
      - RemovePodsViolatingTopologySpreadConstraint
    deschedule:
      enabled:
      - RemovePodsHavingTooManyRestarts
      - PodLifeTime
      - RemovePodsViolatingNodeAffinity
```

### Respeto de los PDB

Descheduler respeta los Pod Disruption Budgets (PDB). Si desalojar un Pod infringiera un PDB, Descheduler no lo desalojará:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: web
```

Con este PDB, Descheduler garantizará que al menos 2 Pods con la etiqueta `app: web` sigan disponibles durante las operaciones de desplanificación.

La política anterior es un archivo de configuración de Descheduler, no un objeto de API para aplicar con kubectl. Usa complementos Balance para redistribuir grupos y complementos Deschedule para tomar decisiones sobre cada Pod. LowNodeUtilization normalmente evalúa las solicitudes de recursos, no el uso real de CPU, y el desalojo no garantiza que el Pod de reemplazo se ubique en otro lugar. Revisa las medidas de protección y prueba en modo de ejecución de prueba antes de habilitar desalojos recurrentes.

### Ejemplo de CronJob de Descheduler

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: descheduler
  namespace: kube-system
spec:
  schedule: "*/30 * * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          serviceAccountName: descheduler
          containers:
          - name: descheduler
            image: registry.k8s.io/descheduler/descheduler:v0.37.0
            args:
            - --policy-config-file=/policy/policy.yaml
            - --v=3
            volumeMounts:
            - name: policy
              mountPath: /policy
          volumes:
          - name: policy
            configMap:
              name: descheduler-policy
          restartPolicy: OnFailure
```

El CronJob independiente es una alternativa a Helm, no una instalación adicional. Requiere la ServiceAccount/RBAC `descheduler` y un ConfigMap `descheduler-policy` con la clave `policy.yaml`; usa el chart o los manifiestos oficiales para proporcionar estos requisitos previos.

> **Análisis en profundidad**: Para obtener información detallada sobre los planificadores personalizados, consulta:
> - [Planificador personalizado, parte 1: conceptos básicos](../scheduling/01-custom-scheduler-part1.md)
> - [Planificador personalizado, parte 2: implementación](../scheduling/02-custom-scheduler-part2.md)
> - [Planificador personalizado, parte 3: funciones avanzadas](../scheduling/03-custom-scheduler-part3.md)

## Optimización de la planificación en Amazon EKS

En Amazon EKS, puedes optimizar las cargas de trabajo mediante las funciones de planificación de Kubernetes.

![Diagrama que muestra cuatro mecanismos de optimización de la planificación en EKS: elección del grupo de nodos y del tipo de instancia, distribución entre zonas de disponibilidad, escalado automático con Karpenter y ajuste de las solicitudes y límites de recursos; cada uno se vincula al mecanismo o herramienta de automatización que lo implementa: Cluster Autoscaler, implementación en varias zonas de disponibilidad, NodePool de Karpenter y Vertical Pod Autoscaler.](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-11.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-11.html)

### Grupos de nodos y tipos de instancia

En EKS, puedes proporcionar recursos adecuados para las cargas de trabajo mediante distintos grupos de nodos y tipos de instancia:

1. **Varios tipos de instancia**: optimizados para cómputo, memoria, almacenamiento, etc.
2. **Instancias Spot**: instancias Spot para cargas de trabajo de bajo costo
3. **Instancias GPU**: instancias GPU para cargas de trabajo de IA/ML

Puedes usar etiquetas de nodos y taints para ubicar cargas de trabajo específicas en grupos de nodos determinados:

Usa una configuración de eksctl revisada para el clúster existente, con la Región correspondiente, una instancia/AMI de GPU compatible y los permisos de IAM necesarios:

```yaml
# gpu-nodegroup.yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: us-west-2
managedNodeGroups:
- name: gpu-nodes
  instanceType: p3.2xlarge
  desiredCapacity: 1
  privateNetworking: true
  labels:
    workload-type: gpu
  taints:
  - key: gpu
    value: "true"
    effect: NoSchedule
```

```bash
eksctl create nodegroup --config-file=gpu-nodegroup.yaml
```

### Distribución entre zonas de disponibilidad

En EKS, puedes distribuir las cargas de trabajo entre varias zonas de disponibilidad mediante la antiafinidad de Pods y las restricciones de distribución de topología:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-server
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: web
      containers:
      - name: web
        image: nginx
```

En el ejemplo anterior, `topologySpreadConstraints` distribuye los Pods de manera uniforme entre varias zonas de disponibilidad.

### Escalado automático con Karpenter

En Amazon EKS, puedes usar Karpenter para aprovisionar automáticamente nodos adecuados para las cargas de trabajo:

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  template:
    spec:
      requirements:
        - key: karpenter.sh/capacity-type
          operator: In
          values: ["spot", "on-demand"]
        - key: kubernetes.io/arch
          operator: In
          values: ["amd64", "arm64"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default-class
  limits:
    cpu: 1000
    memory: 1000Gi
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default-class
spec:
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
    - alias: al2023@latest
  subnetSelectorTerms:
    - tags:
        karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
    - tags:
        karpenter.sh/discovery: my-cluster
```

Karpenter optimiza los costos al seleccionar el tipo de instancia óptimo para los requisitos de recursos de los Pods.

### Optimización de las solicitudes y los límites de recursos

Es importante optimizar las solicitudes y los límites de recursos de las cargas de trabajo en EKS:

1. **Vertical Pod Autoscaler (VPA)**: optimiza las solicitudes de recursos según el uso real de recursos de la carga de trabajo
2. **Goldilocks**: visualiza las recomendaciones de VPA para ayudar a optimizar las solicitudes de recursos
3. **Cuotas de recursos**: limita el uso de recursos por espacio de nombres

```yaml
# VPA example
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: frontend-vpa
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: frontend
  updatePolicy:
    updateMode: "Recreate"
```

## Prácticas recomendadas de planificación

Prácticas recomendadas para optimizar la planificación en Kubernetes y EKS:

1. **Establece solicitudes y límites de recursos adecuados**:
   - Establece las solicitudes de recursos según el uso real de recursos de la carga de trabajo
   - Establece límites de recursos adecuados para las cargas de trabajo importantes
   - Usa VPA para optimizar automáticamente las solicitudes de recursos

2. **Distribución de cargas de trabajo**:
   - Usa la antiafinidad de Pods para distribuir las cargas de trabajo importantes entre varios nodos
   - Usa restricciones de distribución de topología para distribuir las cargas de trabajo entre varias zonas de disponibilidad
   - Usa la afinidad de nodos para ubicar cargas de trabajo específicas en nodos determinados

3. **Optimización de recursos de los nodos**:
   - Usa varios tipos de instancia para proporcionar recursos adecuados a las cargas de trabajo
   - Usa instancias Spot para optimizar los costos
   - Usa Karpenter para aprovisionar automáticamente nodos adecuados para las cargas de trabajo

4. **Configuración de PDB**:
   - Configura un PDB para las cargas de trabajo importantes
   - Selecciona valores de `minAvailable` o `maxUnavailable` adecuados para las características de la carga de trabajo
   - Prueba periódicamente el funcionamiento del PDB

5. **Configuración de prioridad y expulsión preventiva**:
   - Establece clases de prioridad altas para las cargas de trabajo importantes
   - Usa las clases de prioridad `system-cluster-critical` o `system-node-critical` para los componentes del sistema
   - Comprende y prueba el impacto de la expulsión preventiva

6. **Taints y tolerations de nodos**:
   - Configura nodos dedicados para cargas de trabajo especializadas
   - Aplica taints a los nodos en mantenimiento
   - Establece tolerations adecuadas

## Conclusión

Los mecanismos de planificación, expulsión preventiva y desalojo de Kubernetes desempeñan un papel importante en la administración eficiente de los recursos del clúster y en el mantenimiento de la disponibilidad de las cargas de trabajo. Al comprender y utilizar estas funciones, puedes optimizar y operar de forma fiable las cargas de trabajo en clústeres de Amazon EKS.

La optimización de la planificación es un proceso continuo; los ajustes deben realizarse continuamente según las características de las cargas de trabajo y el estado del clúster. Es importante hacer un seguimiento del uso de los recursos del clúster con herramientas de supervisión y ajustar las políticas de planificación según sea necesario.

## Cuestionario

Para comprobar lo que aprendiste en este capítulo, prueba el [Cuestionario sobre planificación, expulsión preventiva y desalojo](../quizzes/core/08-scheduling-preemption-eviction-quiz.md).
