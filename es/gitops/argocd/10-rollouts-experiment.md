# Análisis detallado de los Experiments de Argo Rollouts

> **Versiones compatibles**: Argo Rollouts 1.10.2 (el informe histórico de 1.8.3/Kubernetes 1.33 se identifica por separado)
> **Última actualización**: 19 de diciembre de 2026

## Tabla de contenido

- [¿Qué es un Experiment?](#what-is-an-experiment)
- [Jerarquía de recursos y cadena de creación](#resource-hierarchy-and-creation-chain)
- [Reglas de generación de nombres](#name-generation-rules)
- [Comportamiento del enrutamiento del tráfico](#traffic-routing-behavior)
- [Medición y veredicto: AnalysisRun](#measurement-and-verdict-analysisrun)
- [Propagación de resultados y transiciones de estado de Rollout](#result-propagation-and-rollout-state-transitions)
- [Ejemplo práctico](#working-example)
- [Observación con el complemento de kubectl](#observing-with-the-kubectl-plugin)
- [Resultados de verificación](#verification-results)
- [Pasos siguientes](#next-steps)
- [Referencias](#references)
- [Cuestionario](#quiz)

## ¿Qué es un Experiment?

Un Experiment es un CRD de Argo Rollouts que crea ReplicaSets efímeros y ejecuta análisis. Admite comparaciones entre baseline y canary, comprobaciones previas al despliegue y experimentos con tráfico real. **Crear ReplicaSets independientes no aísla por sí solo el tráfico de producción.** Diseñe explícitamente los selectores de Service, los enrutadores y el tráfico de prueba.

| Aspecto | Paso de Canary | Paso de Experiment |
|---|---|---|
| Pods | ReplicaSet de canary de Rollout | ReplicaSets temporales de Experiment |
| Tráfico | Aproximación basada en la proporción de Pods para un canary básico; enrutamiento ponderado cuando está configurado | Tráfico aislado o real, según la configuración de Service/enrutador |
| Finalización | Puede convertirse en la nueva versión estable | Las réplicas se reducen a cero según la política de demora de limpieza |
| Análisis | Métricas de calidad específicas de la versión | Métricas independientes de baseline/canary y tráfico de prueba |

Se admiten tanto los Experiments independientes como los pasos de Experiment de Rollout. `specRef` y `weight` pertenecen a las **plantillas de pasos de Rollout**. Los Experiments independientes definen directamente los selectores y las plantillas de Pod.

## Jerarquía de recursos y cadena de creación

Cuando un Rollout llega a un paso de Experiment, los recursos se crean siguiendo esta cadena:

![Un Rollout crea un Experiment que inicia ReplicaSets baseline y canary a partir de spec.templates, y un AnalysisRun a partir de spec.analyses; un AnalysisTemplate referenciado por templateName proporciona las definiciones de métricas del AnalysisRun.](../../.gitbook/assets/en-gitops-argocd-10-rollouts-experiment-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-10-rollouts-experiment-0.html)

1. Una actualización que llega al paso de Experiment crea un Experiment. La creación inicial establece la versión estable y omite los pasos normales de canary; observe el Experiment después de un **cambio posterior en la plantilla de Pod**.
2. El controlador crea un ReplicaSet por plantilla y espera a que las réplicas solicitadas estén disponibles. La disponibilidad y `minReadySeconds` son importantes; si se supera el plazo de progreso, el Experiment falla.
3. Cuando todos están disponibles, registra `status.availableAt` e inicia el análisis. La duración configurada con `duration` se mide a partir de ese momento.
4. El resultado de la finalización se propaga: Successful avanza, Failed/Error aborta e **Inconclusive pausa**. La limpieza de ReplicaSet/Service es un proceso de reconciliación independiente.

## Reglas de generación de nombres

Los recursos de la familia Experiment reciben nombres sistemáticos para que se puedan identificar el Rollout propietario, la revisión y el paso únicamente a partir del nombre.

| Recurso | Regla | Ejemplo medido |
|----------|------|------------------|
| Experiment | `<rollout-name>-<new-version PodTemplateHash>-<revision>-<step-index>` | `demo-app-74d8d8b4fb-2-0` |
| ReplicaSet | `<experiment-name>-<template-name>` | `demo-app-74d8d8b4fb-2-0-baseline`, `demo-app-74d8d8b4fb-2-0-canary` |
| AnalysisRun | `<experiment-name>-<analysis-name>` | `demo-app-74d8d8b4fb-2-0-success-rate` |

Los ejemplos anteriores proceden del Experiment del paso con índice 0 de la actualización de la revisión 2 del Rollout `demo-app`. La salida del árbol en [Resultados de verificación](#verification-results) muestra la jerarquía real.

Estos son nombres base. Las colisiones de nombres de Experiment/AnalysisRun pueden dar lugar a sufijos numéricos; consulte `ownerReferences` y el estado para encontrar los recursos reales.

## Comportamiento del enrutamiento del tráfico

Un Service de producción que solo seleccione `app: demo-app` también puede seleccionar los Pods del Experiment. Inspeccione también los selectores reales específicos del hash; no dé por sentado que un hash independiente siempre garantiza un aislamiento suficiente. El ejemplo requiere `traffic-class: production` en el Service de producción y lo reemplaza por `experiment` en las plantillas de Experiment. Compruebe también los demás Services y las rutas de la malla.

Estas son **dos alternativas** para una entrada en `spec.strategy.canary.steps` de Rollout. Crear un Service no conecta automáticamente el tráfico externo con él.

```yaml
- experiment:
    duration: 1m
    templates:
    - name: baseline
      specRef: stable
      service: {}
    - name: canary
      specRef: canary
      service: {}
```

```yaml
- experiment:
    duration: 1m
    templates:
    - name: baseline
      specRef: stable
      weight: 5
    - name: canary
      specRef: canary
      weight: 5
```

- `service: {}` crea un Service para esa plantilla. De forma predeterminada, su nombre coincide con el del ReplicaSet; `service.name` puede reemplazarlo. Los puertos de contenedor declarados deben coincidir con los listeners reales de la aplicación.
- `weight` se aplica por plantilla. Cinco significa 5 % con el peso total predeterminado de 100; compruebe las unidades si usa un `maxTrafficWeight` personalizado. Un peso también crea un Service.
- Los Experiments ponderados requieren un enrutador compatible. La documentación de la versión 1.10 enumera ALB/Istio/SMI. La ponderación normal de canary no implica que NGINX ni todos los complementos admitan la división del tráfico de Experiment.

## Medición y veredicto: AnalysisRun

Los AnalysisRuns evalúan los resultados de los proveedores mediante condiciones. Este es un **fragmento de `spec` de AnalysisTemplate**; el proveedor completo aparece en el ejemplo siguiente. Si la tasa de éxito falta o está fuera del rango, ambas condiciones son falsas y el resultado es Inconclusive. Los tipos no válidos, los errores HTTP o de recopilación y los errores en las expresiones siguen la ruta Error.

```yaml
metrics:
- name: success-rate
  interval: 15s
  count: 3
  successCondition: let payload = default(result, {}); payload?.status == 'ok' && payload?.success_rate != nil &&
    asFloat(payload.success_rate) >= 0.95 && asFloat(payload.success_rate) <= 1
  failureCondition: let payload = default(result, {}); payload?.status == 'ok' && payload?.success_rate != nil &&
    asFloat(payload.success_rate) >= 0 && asFloat(payload.success_rate) < 0.95
  failureLimit: 1
  inconclusiveLimit: 1
  consecutiveErrorLimit: 2
```

| Condición | Resultado de la medición |
|---|---|
| failureCondition=true | Failed, tiene prioridad sobre el éxito |
| successCondition=true, failureCondition=false | Successful |
| Ambas son falsas | Inconclusive |
| Error del proveedor o de la expresión | Error |

Si solo se especifica una condición de éxito, el valor false significa Failed. Si solo se especifica una condición de fallo, el valor false significa Successful. Si no se especifica ninguna condición, una medición sin errores de recopilación es Successful.

| Campo | Significado | Resultado al superar el límite |
|---|---|---|
| failureLimit | Número de mediciones Failed permitidas | Failed |
| inconclusiveLimit | Número de mediciones Inconclusive permitidas | Inconclusive |
| consecutiveErrorLimit | Número de errores consecutivos permitidos; el valor predeterminado es 4 | Error |

El límite `failureLimit: 1` se supera con la segunda medición fallida. `count` cuenta mediciones, no solicitudes HTTP. Si se especifica `interval` sin `count`, las mediciones se repiten indefinidamente; si se omiten ambos, se realiza una sola medición. Tres ventanas de métricas superpuestas no equivalen a tres muestras independientes.

## Propagación de resultados y transiciones de estado de Rollout

![Si Experiment es Successful, avanza; si es Failed/Error, aborta, y si es Inconclusive, pausa; la limpieza se realiza según la política de demora.](../../.gitbook/assets/en-gitops-argocd-10-rollouts-experiment-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-10-rollouts-experiment-1.html)

| Resultado de Experiment | Comportamiento de Rollout |
|---|---|
| Successful | Avanza al paso siguiente |
| Failed / Error | Aborta/queda en estado Degraded; restaura la versión estable según las políticas de enrutamiento/réplicas configuradas |
| Inconclusive | Pausa con `InconclusiveExperiment`; investigue y tome una decisión como operador |

La versión 1.10 no espera incondicionalmente a que transcurran la duración Y el análisis. Si todos los análisis obligatorios tienen éxito, el Experiment puede finalizar antes de que transcurra la duración. Los análisis obligatorios pendientes pueden mantenerlo en ejecución una vez transcurrida la duración; los análisis no obligatorios pueden finalizarse cuando termina la duración. Si no hay ni duración ni análisis obligatorio, se ejecuta hasta que se termina explícitamente. El ejemplo omite la duración y utiliza un análisis obligatorio con un número finito de mediciones para completar el proceso.

`scaleDownDelaySeconds` tiene un valor predeterminado de treinta segundos. El estado terminal, la existencia de cero Pods y la eliminación del Service no están garantizados al mismo tiempo. El controlador reduce la escala una vez transcurrida la demora y elimina los Services generados cuando las réplicas disponibles llegan a cero. Los objetos ReplicaSet/AnalysisRun pueden permanecer sujetos a las políticas de historial o recolección de basura. Un aborto no revierte los cambios en la base de datos ni los efectos secundarios externos.

## Ejemplo práctico

Este es un **ejemplo didáctico de flujo de control**. Instale Rollouts 1.10.2/CRD y el complemento, y proporcione por separado un Service HTTP llamado `metrics-mock` en el namespace `demo` que devuelva el siguiente JSON. No se incluye la implementación del servidor, por lo que aplicar únicamente estos manifiestos no garantiza el éxito. Los valores fijos de la simulación no miden la calidad de baseline/canary ni las proporciones del tráfico real.

```json
{"status":"ok","success_rate":0.99}
```

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo
---
apiVersion: v1
kind: Service
metadata:
  name: demo-production
  namespace: demo
spec:
  selector:
    app: demo-app
    traffic-class: production
  ports:
  - name: http
    port: 9898
    targetPort: http
---
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: success-rate-check
  namespace: demo
spec:
  metrics:
  - name: success-rate
    interval: 15s
    count: 3
    successCondition: let payload = default(result, {}); payload?.status == 'ok' && payload?.success_rate != nil
      && asFloat(payload.success_rate) >= 0.95 && asFloat(payload.success_rate) <= 1
    failureCondition: let payload = default(result, {}); payload?.status == 'ok' && payload?.success_rate != nil
      && asFloat(payload.success_rate) >= 0 && asFloat(payload.success_rate) < 0.95
    failureLimit: 1
    inconclusiveLimit: 1
    consecutiveErrorLimit: 2
    provider:
      web:
        url: http://metrics-mock.demo.svc.cluster.local/metrics.json
        jsonPath: '{$}'
---
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: demo-app
  namespace: demo
spec:
  replicas: 3
  revisionHistoryLimit: 3
  progressDeadlineSeconds: 180
  selector:
    matchLabels:
      app: demo-app
  strategy:
    canary:
      steps:
      - experiment:
          scaleDownDelaySeconds: 30
          templates:
          - name: baseline
            specRef: stable
            replicas: 1
            metadata:
              labels:
                traffic-class: experiment
                experiment-role: baseline
            service: {}
          - name: canary
            specRef: canary
            replicas: 1
            metadata:
              labels:
                traffic-class: experiment
                experiment-role: canary
            service: {}
          analyses:
          - name: success-rate
            templateName: success-rate-check
            requiredForCompletion: true
      - setWeight: 20
      - pause:
          duration: 10s
  template:
    metadata:
      labels:
        app: demo-app
        traffic-class: production
      annotations:
        demo-revision: v1
    spec:
      containers:
      - name: app
        image: ghcr.io/stefanprodan/podinfo:6.15.0
        ports:
        - name: http
          containerPort: 9898
        readinessProbe:
          httpGet:
            path: /readyz
            port: http
        resources:
          requests:
            cpu: 50m
            memory: 64Mi
          limits:
            cpu: 500m
            memory: 128Mi
```

Después de aplicar el archivo y establecer la primera revisión estable en un clúster de laboratorio dedicado, cambie la anotación de la plantilla de Pod para probar el paso de Experiment. Esto demuestra el flujo del controlador, no la calidad de una imagen nueva. Para los recursos gestionados por Argo CD, realice el cambio en Git en lugar de aplicar un parche al estado activo. Una tasa simulada de 0.99 prueba la ruta de éxito; 0.50 supera `failureLimit` y provoca un aborto; y la ausencia de la tasa provoca una pausa Inconclusive. Revise después el alcance de la limpieza de recursos del laboratorio.

```bash
kubectl argo rollouts status demo-app -n demo --timeout=180s
# A second Pod-template revision exercises the steps; the image stays unchanged in this demo.
kubectl patch rollout demo-app -n demo --type merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"demo-revision":"v2"}}}}}'
kubectl argo rollouts get rollout demo-app -n demo --watch
```

`setWeight: 20` es una aproximación basada en la proporción de Pods cuando no se configura `trafficRouting`. Tres réplicas no pueden garantizar que exactamente el 20 % de las solicitudes de usuario se dirija a una versión. Para realizar comparaciones reales hacen falta tráfico de prueba, instrumentación o extracción de métricas, muestras suficientes y los siguientes argumentos de hash del **ReplicaSet de Experiment**. Estos no son campos `podTemplateHashValue: Baseline/Canary`.

```yaml
args:
- name: baseline-hash
  value: '{{templates.baseline.podTemplateHash}}'
- name: canary-hash
  value: '{{templates.canary.podTemplateHash}}'
```

Consulte el [ejemplo de comparación de métricas](05-traffic-management.md#experiments).

## Observación con el complemento de kubectl

`kubectl argo rollouts get rollout <name> --watch` muestra en directo toda la jerarquía de Experiment (Experiment → ReplicaSets → Pods, además de AnalysisRun). La salida siguiente es el registro histórico del documento original para la versión 1.8.3, no una nueva ejecución del ejemplo actual. No interprete sus nombres, tiempos ni tiempos de limpieza como resultados nuevos de la versión 1.10.2.

```
$ kubectl argo rollouts get rollout demo-app -n demo
Name:            demo-app
Namespace:       demo
Status:          ◌ Progressing
Strategy:        Canary
  Step:          0/3
  SetWeight:     0
  ActualWeight:  0

NAME                                                  KIND         STATUS         AGE  INFO
⟳ demo-app                                            Rollout      ◌ Progressing  51s
├──# revision:2
│  ├──⧉ demo-app-74d8d8b4fb                           ReplicaSet   • ScaledDown   29s  canary
│  └──Σ demo-app-74d8d8b4fb-2-0                       Experiment   ◌ Running      29s
│     ├──⧉ demo-app-74d8d8b4fb-2-0-baseline           ReplicaSet   ✔ Healthy      29s
│     │  └──□ demo-app-74d8d8b4fb-2-0-baseline-gvgnq  Pod          ✔ Running      29s  ready:1/1
│     ├──⧉ demo-app-74d8d8b4fb-2-0-canary             ReplicaSet   ✔ Healthy      29s
│     │  └──□ demo-app-74d8d8b4fb-2-0-canary-jq6lb    Pod          ✔ Running      29s  ready:1/1
│     └──α demo-app-74d8d8b4fb-2-0-success-rate       AnalysisRun  ◌ Running      29s  ✔ 2
└──# revision:1
   └──⧉ demo-app-779c8779bf                           ReplicaSet   ✔ Healthy      51s  stable
```

El registro histórico muestra que el ReplicaSet principal de la revisión 2 se redujo a cero. Eso no demuestra que no haya exposición a producción con otras secuencias de pasos o configuraciones de Service/enrutador. AnalysisRun conserva el historial de mediciones en su estado para el análisis posterior:

```
$ kubectl get analysisrun demo-app-74d8d8b4fb-2-0-success-rate -n demo \
    -o jsonpath='{.status.metricResults[0]}' | python3 -m json.tool
{
    "consecutiveSuccess": 2,
    "count": 2,
    "measurements": [
        {
            "finishedAt": "2026-07-17T01:24:09Z",
            "phase": "Successful",
            "value": "{\"error_rate\":0.004,\"status\":\"ok\",\"success_rate\":0.99}"
        },
        ...
    ],
    "name": "success-rate",
    "phase": "Running",
    "successful": 2
}
```

## Resultados de verificación

El documento original informó de estos resultados a partir de una compilación del código fuente de la versión 1.8.3 y Kubernetes 1.33/kwok (binarios reales del plano de control, ciclos de vida simulados de nodos/Pods). No se adjuntan los manifiestos ejecutados completos, los volcados sin procesar de la API ni los registros, por lo que esta revisión no pudo reproducir el informe. Son observaciones históricas, no resultados nuevos de la versión 1.10.2 ni pruebas de tráfico real, disponibilidad de Pods o calidad de la aplicación.

| Elemento histórico | Informe original |
|---------------|--------|
| Experiment creado automáticamente en el paso de Experiment; nombre = `<rollout>-<PodHash>-<revision>-<step>` | Informado: `demo-app-74d8d8b4fb-2-0` (revisión 2, paso 0) |
| ReplicaSets creados a partir de las plantillas; nombre = `<experiment>-<template>` | Informados: `...-2-0-baseline`, `...-2-0-canary`, 1 réplica cada uno |
| Service asociado al Experiment creado para la plantilla con `service: {}` y eliminado en la limpieza | Informado: Service `...-2-0-canary` creado; se confirmó su eliminación después del Experiment |
| AnalysisRun creado después de que todas las plantillas estuvieran en buen estado; mediciones repetidas con `interval: 15s`/`count: 3` | Informado: 3 mediciones registradas con intervalos de 15 s; `successCondition` se evaluó como Successful |
| Ruta de éxito: transcurren 60 s de duración → Experiment Successful → los RS del Experiment se reducen a 0 → paso siguiente (`setWeight 20`) → Rollout Healthy | Informado: Funciona |
| Ruta de fallo: las métricas se degradan → AnalysisRun Failed con `failed (2) > failureLimit (1)` → Experiment Failed → Rollout abortado (Degraded), se conserva la versión estable | Informado: Funciona (el mensaje de aborto nombra textualmente la métrica causante) |

## Pasos siguientes

1. **[Gestión del tráfico](05-traffic-management.md)**: combine pasos de Experiment con estrategias de canary/blue-green e integraciones de ingress.

2. **[Prácticas recomendadas](09-best-practices.md)**: aprenda las prácticas operativas recomendadas para la entrega progresiva.

## Referencias

- [Documentación oficial de Experiment](https://argoproj.github.io/argo-rollouts/features/experiment/)
- [Documentación oficial de Analysis](https://argoproj.github.io/argo-rollouts/features/analysis/)
- [Especificación del CRD de Experiment](https://argoproj.github.io/argo-rollouts/features/specification/)


- [Máquina de estados de Experiment de la versión 1.10.2](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/experiments/experiment.go)
- [Gestión de pausas/abortos de Rollout en la versión 1.10.2](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/rollout/experiment.go)
- [Limpieza de ReplicaSet en la versión 1.10.2](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/experiments/replicaset.go)

## Cuestionario

Compruebe lo que ha aprendido en este capítulo con el [cuestionario sobre Experiments de Rollouts](../../quizzes/gitops/argocd/10-rollouts-experiment-quiz.md).
