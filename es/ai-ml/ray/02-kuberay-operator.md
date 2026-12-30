# Parte 2: El operador KubeRay

> **Referencia de revisión**: KubeRay 1.8.0 · Ray 2.58.0 · 19 de diciembre de 2026 (actualizado desde 1.7.1: valores del chart y enlaces al código comprobados con v1.8.0; ejemplos no ejecutados de nuevo)

## Configuración del entorno de laboratorio

Prepare una versión compatible de Kubernetes, una versión compatible de kubectl y Helm 3. El hardware GPU y Karpenter no son requisitos previos para revisar una configuración de CPU. La capacidad real de EKS puede provenir de grupos de nodos administrados existentes, Karpenter, Cluster Autoscaler o la configuración de aprovisionamiento elegida para el clúster.

La validación aquí cubre la descarga del chart oficial y el renderizado nativo de Helm, las comprobaciones del esquema de la CRD y el generador de configuración del autoscaler de Ray 2.58.0. **No valida la admisión/CEL del servidor de API, la conciliación del controlador, el escalado automático en vivo ni la ejecución en GPU.**

## Qué hace KubeRay

KubeRay concilia las CR de Ray para crear Pods, Services y recursos relacionados. No dé por sentado que un grupo de workers ordinario de RayCluster necesariamente es un Deployment o un StatefulSet. Un nodo de Ray suele corresponder a un Pod de Ray, distinto del nodo de Kubernetes/EC2 que aloja ese Pod.

Instalar el operador no inicia una carga de trabajo de Ray. Cree recursos como RayCluster, RayJob o RayService por separado. Tampoco se aplica automáticamente cada cambio de spec en el sitio a un Pod existente; inspeccione la ruta de actualización.

## CRD y feature gates

El chart 1.8.0 incluye las CRD **RayCluster, RayJob, RayService y RayCronJob**. Todas ofrecen `ray.io/v1`. Las tres primeras también conservan la versión obsoleta `v1alpha1`; los ejemplos nuevos usan `v1`.

| Recurso | Función y alcance |
|---|---|
| RayCluster | administra un Pod head y grupos de workers; son posibles las configuraciones solo con head |
| RayJob | envío por lotes y ciclo de vida opcional de RayCluster; distinga entre clústeres existentes y políticas de limpieza |
| RayService | administra RayCluster y aplicaciones Serve; inspeccione las condiciones de actualización y transición del tráfico |
| RayCronJob | crea RayJobs según un calendario; su feature gate del controlador está desactivado de forma predeterminada, aunque la CRD esté instalada |

Los valores predeterminados del chart habilitan el feature gate beta `RayServiceIncrementalUpgrade`. Los feature gates alfa para mTLS, NetworkPolicy de RayCluster y la inyección automática del colector de History están desactivados. El estado beta de History Server es distinto de la inyección automática alfa del colector. Que un feature gate esté disponible no significa que el recurso tenga esa función configurada.

### Limpieza de RayJob

`shutdownAfterJobFinishes` tiene el valor predeterminado false. El valor predeterminado `ttlSecondsAfterFinished: 0` no lo habilita. Configure explícitamente la limpieza, los reintentos y los plazos límite previos a la ejecución y de ejecución. La versión 1.7 también tiene `deletionStrategy`, con restricciones como no combinar las políticas heredadas onSuccess/onFailure con deletionRules.

Distinga la selección de un clúster compartido de la limpieza de un clúster creado por el controlador, y preserve primero los resultados, los puntos de control y los registros. Eliminar un RayCluster no limpia automáticamente los artefactos/PVC externos ni todos los costos de EC2.

### Actualizaciones de RayService

`NewCluster` y `NewClusterWithIncrementalUpgrade` crean un clúster nuevo. Este último utiliza la API Gateway de Kubernetes y una implementación adecuada de GatewayClass para cambiar el tráfico progresivamente. Esto es distinto de simplemente actualizar de forma gradual unos pocos Pods en el sitio.

Aunque el feature gate incremental está habilitado de forma predeterminada desde la versión 1.7, siguen siendo importantes la estrategia, la configuración de Gateway, la capacidad adicional, la disponibilidad y los requisitos de drenaje. El tiempo de inactividad cero es un objetivo, no una garantía para todas las aplicaciones. [La parte 4](04-ray-serve.md) trata el comportamiento de Serve con más detalle.

## Capas de escalado automático

Habilite el escalado automático de Ray con `enableInTreeAutoscaling: true`. KubeRay configura un sidecar del autoscaler en el Pod head y los permisos necesarios. El ejemplo establece explícitamente `autoscalerOptions.version: v2` en lugar de depender de valores predeterminados que varían según la versión.

El autoscaler de Ray examina las tareas, los actores, las solicitudes de colocación/recursos y el tamaño deseado del grupo de workers; KubeRay ajusta los Pods. Con `numOfHosts`, una réplica del grupo puede corresponder a varios Pods de Ray, por lo que `replicas == Pod count` no es una regla universal.

Kubernetes coloca los Pods, mientras que un aprovisionador como Karpenter proporciona capacidad de EC2 para los requisitos que no se pueden programar. Un Pod Pending causado por la descarga de imágenes, PVC, permisos o cuotas no necesariamente se resuelve al añadir un nodo. La consolidación y la gestión de desviaciones de Karpenter también son comportamientos de control independientes.

El generador de configuración de Ray 2.58.0 establece de forma predeterminada el tiempo de inactividad global en 60 segundos; los tiempos de inactividad a nivel de grupo pueden modificar el comportamiento. Los límites mínimo y máximo de réplicas, la actividad, la frecuencia de sondeo y las condiciones de drenaje implican que no se garantiza eliminar un Pod exactamente 60 segundos después.

![KubeRay concilia el estado deseado de RayCluster para crear Pods; el autoscaler de Ray solicita capacidad para workers en función de la demanda de la carga de trabajo; y la colocación de Kubernetes y el aprovisionamiento de EC2 funcionan como capas independientes.](../../.gitbook/assets/en-ai-ml-ray-02-kuberay-operator-0.png)

[Diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-ray-02-kuberay-operator-0.html)

## Declaraciones de recursos de CPU/GPU

**El límite de GPU de un Pod no siempre es la única fuente de configuración.** El código revisado aplica precedencia entre `resources` del grupo estructurado, `rayStartParams` y los límites/solicitudes del primer contenedor de Ray. Un `num-gpus` explícito no se sobrescribe incondicionalmente con el límite de GPU del contenedor.

Las comprobaciones de configuración nativa de Ray 2.58.0 produjeron GPU 1 a partir del límite 1, GPU 2 con `rayStartParams.num-gpus=2` y GPU 3 con `resources.GPU=3` en el grupo estructurado. Esto **no crea más GPU físicas**. Haga coincidir los límites de Kubernetes, los complementos de dispositivos, los controladores, los recursos lógicos de Ray y el hardware visible.

Las réplicas mínimas y los requisitos de CPU/colocación también pueden afectar el tamaño del grupo de GPU; los Pods de GPU no necesariamente aparecen solo cuando hay tareas de GPU pendientes. Distinga también la configuración lógica de CPU de Ray de la aplicación de límites en el contenedor.

## Instalar y actualizar el operador

```bash
helm repo add kuberay https://ray-project.github.io/kuberay-helm/
helm repo update kuberay
helm pull kuberay/kuberay-operator --version 1.8.0 --untar --untardir ./vendor
helm template kuberay-operator ./vendor/kuberay-operator \
  --namespace kuberay-system --include-crds > operator.rendered.yaml
```

Inspeccione las CRD, RBAC, el alcance de observación de namespaces y los feature gates. Los valores predeterminados del chart habilitan la elección del líder y la observación de todo el clúster. Para limitar el alcance, revise conjuntamente `singleNamespaceInstall`, `watchNamespace` y la configuración de RBAC relacionada.

Realice la instalación una vez verificados el contexto y los permisos administrativos:

```bash
helm upgrade --install kuberay-operator kuberay/kuberay-operator \
  --version 1.8.0 --namespace kuberay-system --create-namespace
kubectl rollout status deployment/kuberay-operator -n kuberay-system
```

El mecanismo `crds/` de Helm **no actualiza ni elimina automáticamente las CRD existentes**. No dé por sentado que una actualización del chart actualizó el esquema. Compruebe las CR almacenadas y la compatibilidad de las versiones de API y, luego, actualice las CRD por separado según corresponda a la versión. Eliminar una CRD puede eliminar sus recursos personalizados.

## Configuración mínima de CPU

Este ejemplo presupone que existe el namespace `ray-demo`. Se validó el esquema de la CRD; no se probaron la ejecución del controlador, el inicio de la imagen ni el escalado automático.

```yaml
apiVersion: ray.io/v1
kind: RayCluster
metadata:
  name: ray-cpu-demo
  namespace: ray-demo
spec:
  rayVersion: '2.58.0'
  enableInTreeAutoscaling: true
  autoscalerOptions:
    version: v2
    idleTimeoutSeconds: 60
  headGroupSpec:
    serviceType: ClusterIP
    rayStartParams:
      num-cpus: '0'
    template:
      spec:
        containers:
          - name: ray-head
            image: rayproject/ray:2.58.0-py312
            resources:
              requests:
                cpu: '1'
                memory: 2Gi
              limits:
                cpu: '1'
                memory: 2Gi
  workerGroupSpecs:
    - groupName: cpu
      replicas: 0
      minReplicas: 0
      maxReplicas: 2
      rayStartParams: {}
      template:
        spec:
          containers:
            - name: ray-worker
              image: rayproject/ray:2.58.0-py312
              resources:
                requests:
                  cpu: '1'
                  memory: 2Gi
                limits:
                  cpu: '1'
                  memory: 2Gi
```

El fixture completo del esquema usa `rayproject/ray:2.58.0-py312` y solicitudes y límites de CPU 1/memoria 2 GiB para head y workers. Establecer `rayVersion` no actualiza por sí solo las imágenes de los contenedores. Compruebe también la compatibilidad del entorno de ejecución, Python y las imágenes.

Limite los puntos de entrada del dashboard, Ray Client y el envío de trabajos a actores de confianza. La autenticación con tokens es una configuración independiente, no equivale a TLS ni al control de acceso de todos los endpoints de la aplicación. Compruebe que la entrega de secretos cumpla con las políticas de la organización y mantenga los tokens sensibles fuera de los manifiestos públicos y los registros.

## Fuentes principales

- [Versión 1.8.0 de KubeRay](https://github.com/ray-project/kuberay/releases/tag/v1.8.0)
- [Valores del chart 1.8.0](https://github.com/ray-project/kuberay/blob/v1.8.0/helm-chart/kuberay-operator/values.yaml)
- [Construcción de Pods/recursos](https://github.com/ray-project/kuberay/blob/v1.8.0/ray-operator/controllers/ray/common/pod.go)
- [Configuración del autoscaler de Ray 2.58.0](https://github.com/ray-project/ray/blob/ray-2.58.0/python/ray/autoscaler/_private/kuberay/autoscaling_config.py)
- [API de RayJob](https://github.com/ray-project/kuberay/blob/v1.8.0/ray-operator/apis/ray/v1/rayjob_types.go)
- [API de RayService](https://github.com/ray-project/kuberay/blob/v1.8.0/ray-operator/apis/ray/v1/rayservice_types.go)
- [Ciclo de vida de las CRD en Helm](https://helm.sh/docs/chart_best_practices/custom_resource_definitions/)

[Siguiente: Train/Tune](03-ray-train-tune.md) · [Página principal](README.md) · [Cuestionario](../../quizzes/ai-ml/ray/02-kuberay-operator-quiz.md)
