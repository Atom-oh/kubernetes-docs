# Gestión de políticas con Kyverno

> **Base de validación**: Kyverno/CLI 1.19.1, Helm chart 3.9.1. La guía de la versión actual indica que Kubernetes 1.33–1.35 son las versiones probadas; la restricción de instalación más amplia del chart no garantiza compatibilidad.
> **Última actualización**: 7 de diciembre de 2026

Kyverno evalúa políticas de Kubernetes y realiza las operaciones de mutación, generación y eliminación que se configuren explícitamente. Estos ejemplos se comprobaron localmente con la CLI real y los esquemas/charts publicados. No se ejecutó ninguna instalación en un clúster activo, admisión, aislamiento de red, limpieza ni integración con AWS.

Los ejemplos originales de `ClusterPolicy` se actualizaron a políticas CEL de `policies.kyverno.io/v1`. La guía oficial de migración de la versión 1.19 declara obsoletos ClusterPolicy/Policy, CleanupPolicy y PolicyException heredado de `kyverno.io`, cuya eliminación está prevista para la versión 1.20. No han desaparecido ya en la versión 1.19; migre y haga pruebas antes de actualizar, en lugar de limitarse a reemplazar una cadena apiVersion.

## Configuración del entorno del laboratorio

### Herramientas necesarias

Para estas pruebas locales, use kubectl con una versión compatible con el desfase de versiones admitido por el servidor de API de destino, una versión compatible de Helm con capacidad OCI y la CLI verificada de Kyverno 1.19.1. Obtenga el archivo de la CLI correspondiente al sistema operativo y la arquitectura, y verifique la suma de comprobación o la firma publicada. No reutilice un archivo de la versión 1.10.0 ni canalice una descarga sin verificar a una instalación con privilegios de root.

Empiece con archivos locales. Las políticas siguientes son ejemplos independientes, no un conjunto para aplicar en bloque. Los ejemplos de Pod se dirigen a `policy-lab`; la generación requiere además una etiqueta explícita. Restrinja quién puede modificar estas políticas, las etiquetas de los espacios de nombres, los Roles y los PolicyExceptions. Esos selectores, por sí solos, no constituyen una frontera de seguridad de RBAC.

### Instalación de Kyverno

Prepare un espacio de nombres dedicado llamado `kyverno`. Antes de modificar un clúster compartido, compruebe la versión de EKS/Kubernetes elegida, la conectividad entre el servidor de API y los webhooks, DNS, el comportamiento ante fallos/tiempos de espera de admisión y el procedimiento de actualización de CRD. Las cuentas de servicio y RBAC de Kubernetes autorizan a los controladores; la instalación de Kyverno no requiere por sí misma un rol de administrador de AWS.

## Introducción a Kyverno

### Arquitectura de Kyverno y funcionamiento

| Componente | Responsabilidad |
|---|---|
| Controlador de admisión | Coincidencia de solicitudes de admisión y validación/mutación de políticas/comprobaciones de imágenes; no procesa todas las solicitudes GET/list |
| Controlador en segundo plano | Generación y trabajos de mutación de recursos existentes habilitados explícitamente |
| Controlador de informes | Agregación y generación de informes de resultados de políticas |
| Controlador de limpieza | Políticas de eliminación programada y operaciones de limpieza permitidas |

Una política de validación no elimina ni corrige recursos existentes que no cumplan las reglas. Los informes en segundo plano, la mutación de recursos existentes, la generación de recursos existentes y la eliminación programada son mecanismos distintos, con permisos diferentes. La generación puede ser asíncrona; la creación de un espacio de nombres y la aplicación de NetworkPolicy generadas no son una operación atómica.

### Kyverno frente a OPA Gatekeeper

Las políticas actuales de Kyverno usan CEL en manifiestos YAML/JSON; las políticas heredadas también usan patrones y JMESPath. El empaquetado nativo de Kubernetes no elimina la necesidad de aprender expresiones de políticas. Gatekeeper usa ConstraintTemplates/Constraints y los motores de políticas compatibles con su versión, con capacidades separadas de admisión/auditoría/mutación. Compare las funciones necesarias, los lenguajes de expresiones, las pruebas de políticas, la disponibilidad de los controladores y el impacto medido en la carga de trabajo. Las antiguas calificaciones de «fácil/complejo» y «buen/muy buen rendimiento» eran comparaciones sin fundamento, no pruebas de rendimiento.

### Actualización de octubre de 2026: aplicación de políticas en tiempo de ejecución, más allá de la admisión

En una [publicación de CNCF del 15 de octubre](https://www.cncf.io/blog/2026/10/15/extending-kubernetes-policy-enforcement-to-runtime-security-for-ai-workloads/), Nirmata (creadora de Kyverno) describe los límites del control de admisión —solo responde a «¿esta especificación parece correcta?» y no puede detectar que una carga de trabajo en ejecución se desvíe de su especificación (por ejemplo, una carga útil de segunda etapa descargada después del inicio o tráfico hacia un destino no aprobado)— e introduce **Nirmata Runtime for Kyverno**, una implementación de código abierto que aplica políticas en el nivel del kernel mediante eBPF y Linux Security Modules (LSM). El enfoque está dirigido a la seguridad en tiempo de ejecución de cargas de trabajo no deterministas, como los agentes de IA. Es un componente aparte, con sus propios permisos, distinto de las políticas de admisión y en segundo plano de este capítulo. Además, la publicación es una presentación del proveedor (Nirmata); verifique el alcance de las funciones y los requisitos de kernel/plataforma antes de adoptarlo.

### Actualización de noviembre de 2026: de una alerta en tiempo de ejecución a una solicitud de fusión con Falco y Kyverno

Una [publicación de CNCF del 30 de noviembre](https://www.cncf.io/blog/2026/11/30/from-runtime-alert-to-merge-request-an-ai-agent-that-mitigates-kubernetes-threats-with-falco-and-kyverno/) describe un agente de IA que convierte alertas de Falco en tiempo de ejecución en mitigaciones propuestas: cuando Falco detecta un comportamiento sospechoso en una carga de trabajo en ejecución, el agente redacta una política de Kyverno correspondiente y abre una solicitud de fusión para que la revise una persona, en lugar de aplicar cambios directamente. Es un artículo sobre arquitectura de un autor de la comunidad, no una función de Kyverno; las políticas de admisión y en segundo plano de este capítulo funcionan igual con o sin ella, y cualquier política generada sigue necesitando la misma revisión y las mismas pruebas que una escrita a mano.

## Instalación de Kyverno

### Instalación con Helm

Guarde lo siguiente como `kyverno-values.yaml`. Es un perfil de **laboratorio** con una sola réplica. Las CRD de ServiceMonitor y una instalación de Prometheus que seleccione el espacio de nombres y las etiquetas reales deben existir previamente; reemplace la etiqueta de ejemplo `release: kube-prom` por el selector de esa instalación, o desactive los ServiceMonitor hasta que esté preparada.

```yaml
admissionController:
  replicas: 1
  serviceMonitor:
    enabled: true
    additionalLabels:
      release: kube-prom
backgroundController:
  replicas: 1
  serviceMonitor:
    enabled: true
    additionalLabels:
      release: kube-prom
cleanupController:
  replicas: 1
  serviceMonitor:
    enabled: true
    additionalLabels:
      release: kube-prom
reportsController:
  replicas: 1
  serviceMonitor:
    enabled: true
    additionalLabels:
      release: kube-prom
```

```bash
# Use an approved context; this changes real cluster resources.
: "${KUBE_CONTEXT:?Set the reviewed cluster context}"
helm repo add kyverno https://kyverno.github.io/kyverno/
helm repo update kyverno
helm template kyverno kyverno/kyverno --version 3.9.1 \
  --namespace kyverno --values kyverno-values.yaml > kyverno-rendered.yaml
# Inspect the render, CRD migration and webhook reachability before installation.
helm upgrade --install kyverno kyverno/kyverno --version 3.9.1 \
  --namespace kyverno --create-namespace --kube-context "$KUBE_CONTEXT" \
  --values kyverno-values.yaml
```

El renderizado contiene cuatro Deployments de controladores y cuatro ServiceMonitor de métricas. Para usar más réplicas, hay que planificar la topología, las interrupciones, el dimensionamiento de recursos y la disponibilidad de los webhooks; una réplica por controlador no es un diseño de alta disponibilidad. Inspeccione los valores predeterminados del chart actual y las etiquetas de imagen renderizadas reales, en lugar de interpretar la etiqueta de versión del chart como la versión de la aplicación.

### Instalación con manifiestos YAML

Si GitOps administra YAML, renderice el chart fijado a una versión y revise sus CRD, RBAC, certificados y hooks como un conjunto administrado. Un `kubectl apply` sin más sobre un renderizado no ejecuta la semántica de hooks/actualización de Helm. No aplique el archivo install.yaml antiguo de la versión 1.10.0 sobre una versión más reciente ni mezcle varios propietarios para los mismos controladores.

## Tipos de políticas

### 1. Políticas de validación

Guarde este ejemplo independiente como `require-limits.yaml`. Comprueba que los contenedores **normales y de inicialización** tengan límites no vacíos de CPU/memoria. Los contenedores efímeros no pueden declarar solicitudes/límites de recursos; las comprobaciones de seguridad siguientes los cubren por separado. Esta es una política elegida por contenedor, no una afirmación de que todas las cargas de trabajo de Kubernetes deban usar esta estrategia de recursos.

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: require-container-limits
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: variables.containers.all(c, has(c.resources) && has(c.resources.limits) && ['cpu', 'memory'].all(k, k in c.resources.limits
      && string(c.resources.limits[k]) != ''))
    message: Normal and init containers need nonempty CPU and memory limits.
  variables:
  - name: containers
    expression: object.spec.containers + object.spec.?initContainers.orValue([])
```

`validationActions: [Audit]` registra las infracciones y permite las solicitudes de admisión coincidentes; `[Deny]` las rechaza después de la preparación y la revisión del impacto. `Warn` puede generar advertencias para el cliente. `failurePolicy` del webhook rige los fallos de evaluación/transporte y es una configuración distinta. Los resultados fallidos de la CLI sin conexión no demuestran que una política Audit haya denegado una solicitud activa.

### 2. Políticas de mutación

Guarde el archivo como `add-default-label.yaml`. Se conservan las etiquetas `environment` existentes, incluidos los valores explícitamente vacíos. Este ejemplo usa ApplyConfiguration de CEL, no la sintaxis `if`/`hasKey` de las plantillas Go de Helm dentro de Kyverno.

```yaml
apiVersion: policies.kyverno.io/v1
kind: MutatingPolicy
metadata:
  name: add-default-label
spec:
  evaluation:
    mutateExisting:
      enabled: false
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  mutations:
  - patchType: ApplyConfiguration
    applyConfiguration:
      expression: |-
        has(object.metadata.labels) && 'environment' in object.metadata.labels
        ? Object{}
        : Object{metadata: Object.metadata{labels: {"environment": object.metadata.namespace}}}
```

El ejemplo desactiva mutate-existing. La mutación de admisión aún puede afectar a las solicitudes CREATE/UPDATE coincidentes. Una alternativa con JSONPatch debe crear el mapa de etiquetas si no existe antes de añadir una clave secundaria, y debe escapar `/` como `~1` en las rutas de JSON Pointer. No se garantiza el orden de mutación entre políticas independientes.

### 3. Políticas de generación

Guarde el archivo como `generate-networkpolicy.yaml`. Este ejemplo se activa únicamente para un Namespace llamado `policy-lab` con la etiqueta `training.example.com/managed: "true"`. Para un objeto Namespace, use el **nombre/las etiquetas**, no `metadata.namespace` ni una lista heredada de exclusiones por espacio de nombres.

```yaml
apiVersion: policies.kyverno.io/v1
kind: GeneratingPolicy
metadata:
  name: generate-lab-networkpolicy
spec:
  evaluation:
    synchronize:
      enabled: false
    generateExisting:
      enabled: false
    orphanDownstreamOnPolicyDelete:
      enabled: true
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - namespaces
  matchConditions:
  - name: approved-lab-namespace
    expression: object.metadata.name == 'policy-lab' && object.metadata.?labels['training.example.com/managed'].orValue('')
      == 'true'
  generate:
  - expression: |-
      generator.Apply(object.metadata.name, [{
        "apiVersion": dyn("networking.k8s.io/v1"),
        "kind": dyn("NetworkPolicy"),
        "metadata": dyn({"name": "lab-default-deny", "namespace": object.metadata.name}),
        "spec": dyn({"podSelector": {}, "policyTypes": ["Ingress", "Egress"]})
      }])
```

Prepare las reglas necesarias de autorización para DNS/API/aplicaciones antes de que las cargas de trabajo dependan de este espacio de nombres. El aislamiento de NetworkPolicy de Kubernetes requiere un CNI que lo aplique; las demás políticas de autorización son aditivas y debe tenerse en cuenta el comportamiento de la red del host. Un manifiesto generado localmente no demuestra que se haya bloqueado el tráfico.

La sincronización y generate-existing están desactivados aquí. Si este espacio de nombres ya existe, no se rellenará automáticamente al instalar esta política: use un activador coincidente posterior o revise explícitamente la posibilidad de habilitar generate-existing antes de cambiar esa configuración. Con la sincronización habilitada, el ciclo de vida de los recursos dependientes depende de si los datos proceden de una fuente de clonación, de los cambios en el activador y de `orphanDownstreamOnPolicyDelete`; no es un mecanismo universal de copia de seguridad/reversión. Compartir Secrets requiere una lista explícita de fuentes y destinos permitidos, además de revisar RBAC y el ciclo de vida de las credenciales; no basta con copiarlos a cada espacio de nombres nuevo.

### 4. Eliminación programada

`DeletingPolicy` usa `spec.schedule` y condiciones CEL; es independiente de la validación y no tiene una opción Audit en `validationActions`. Un controlador de limpieza necesita permisos explícitos de eliminación. Prefiera una etiqueta acotada de espacio de nombres/objeto y requisitos claros de retención según antigüedad/estado, inspeccione los candidatos seleccionados y pruebe la recuperación antes de habilitar una programación. El ejemplo opcional del cuestionario selecciona Pods completados y marcados; no significa «con más de 24 horas», y aquí no se ejecutó ninguna eliminación programada.

## Casos de uso de Kyverno en EKS

### Arquitectura de integración de EKS y Kyverno

El servidor de API de EKS invoca los webhooks de admisión coincidentes mediante la ruta configurada de red/RBAC de Kubernetes. La exportación a CloudWatch es un colector/integración configurado por separado, con su propio IAM y período de retención; la instalación de Kyverno no envía automáticamente todos los PolicyReport a CloudWatch. Evite imprimir cargas útiles de admisión sin ocultar los datos sensibles que puedan contener secretos.

### 1. Refuerzo de la seguridad

#### Impedir contenedores con privilegios

Si falta `privileged`, se considera que su valor es false. La comprobación abarca los contenedores normales, de inicialización y efímeros; la coincidencia declarada de `pods/ephemeralcontainers` también requiere pruebas de admisión activa/subrecurso en el entorno de destino.

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: disallow-privileged
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
      - pods/ephemeralcontainers
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: variables.containers.all(c, !c.?securityContext.privileged.orValue(false))
    message: Privileged normal, init and ephemeral containers are not allowed.
  variables:
  - name: containers
    expression: object.spec.containers + object.spec.?initContainers.orValue([]) + object.spec.?ephemeralContainers.orValue([])
```

#### Impedir la ejecución como usuario root

La política usa la configuración específica del contenedor o el valor predeterminado del Pod, exige que el valor efectivo de runAsNonRoot sea true y rechaza un UID efectivo explícito igual a 0. Esto valida la declaración; el comportamiento del kubelet y de la imagen sigue siendo pertinente en tiempo de ejecución.

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: require-non-root
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
      - pods/ephemeralcontainers
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: variables.containers.all(c, c.?securityContext.runAsNonRoot.orValue(object.spec.?securityContext.runAsNonRoot.orValue(false))
      && c.?securityContext.runAsUser.orValue(object.spec.?securityContext.runAsUser.orValue(-1)) != 0)
    message: Use effective runAsNonRoot=true and do not select UID 0.
  variables:
  - name: containers
    expression: object.spec.containers + object.spec.?initContainers.orValue([]) + object.spec.?ephemeralContainers.orValue([])
```

### 2. Optimización de costos

#### Definir límites de recursos

Guarde el archivo como `default-resources.yaml`. Este ejemplo, que solo se aplica a CREATE, evita cambiar los recursos de Pods en ejecución durante una actualización normal y proporciona valores predeterminados solo cuando un contenedor normal **no tiene ni solicitudes ni límites**. Conserva las configuraciones de recursos existentes, completas o parciales, en lugar de sobrescribir el dimensionamiento de la carga de trabajo o producir una solicitud superior a un límite pequeño ya existente. Revise por separado las configuraciones parciales; no completa todos los campos que falten ni asigna valores predeterminados a los recursos de inicialización/efímeros.

```yaml
apiVersion: policies.kyverno.io/v1
kind: MutatingPolicy
metadata:
  name: default-unset-resources
spec:
  evaluation:
    mutateExisting:
      enabled: false
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  mutations:
  - patchType: ApplyConfiguration
    applyConfiguration:
      expression: |-
        Object{spec: Object.spec{containers: object.spec.containers.map(c,
          (!has(c.resources) || ((!has(c.resources.requests) || c.resources.requests.size() == 0) &&
            (!has(c.resources.limits) || c.resources.limits.size() == 0)))
          ? Object.spec.containers{name: c.name, resources: Object.spec.containers.resources{
              requests: {"cpu": "250m", "memory": "256Mi"},
              limits: {"cpu": "500m", "memory": "512Mi"}
            }}
          : Object.spec.containers{name: c.name}
        )}}
```

#### Aplicar tipos de instancia específicos

Los nombres de instancia originales son una lista de permitidos ilustrativa, no una recomendación actual. Un nodeSelector explícito es una restricción de programación obligatoria. Esta política de admisión, que solo se aplica a CREATE, rechaza un nodeName suministrado; el análisis en segundo plano está desactivado porque los Pods programados adquieren nodeName legítimamente. La confianza en las etiquetas de los nodos, los permisos del programador/asociación y la capacidad disponible son cuestiones aparte. Una comprobación de la declaración no puede garantizar la colocación frente a una entidad principal con permiso para asociar Pods o modificar Nodes.

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: approved-node-selector
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: object.spec.?nodeName.orValue('') == '' && object.spec.?nodeSelector['node.kubernetes.io/instance-type'].orValue('')
      in ['m5.large', 'c5.large', 'r5.large']
    message: Use an approved instance-type nodeSelector and do not bypass the scheduler with nodeName.
  evaluation:
    background:
      enabled: false
```

### 3. Cumplimiento

#### Generación automática de PodDisruptionBudget

Este ejemplo opcional de Deployment requiere al menos dos réplicas deseadas y copia **todo el spec.selector**, incluido matchExpressions, en lugar de una etiqueta superior app que quizá no exista. No demuestra que haya dos réplicas Ready. Este presupuesto estático de laboratorio requiere una decisión independiente sobre su propiedad y revisión después de cambios de escala o de selector, especialmente si la sincronización está desactivada. Los PDB limitan las desalojos voluntarios que cumplen los requisitos, no todos los rollouts ni los fallos involuntarios.

```yaml
apiVersion: policies.kyverno.io/v1
kind: GeneratingPolicy
metadata:
  name: generate-lab-pdb
spec:
  evaluation:
    synchronize:
      enabled: false
    generateExisting:
      enabled: false
    orphanDownstreamOnPolicyDelete:
      enabled: true
  matchConstraints:
    resourceRules:
    - apiGroups:
      - apps
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - deployments
  matchConditions:
  - name: approved-deployment
    expression: object.metadata.namespace == 'policy-lab' && object.metadata.?labels['training.example.com/managed'].orValue('')
      == 'true' && object.spec.?replicas.orValue(1) >= 2
  generate:
  - expression: |-
      generator.Apply(object.metadata.namespace, [{
        "apiVersion": dyn("policy/v1"), "kind": dyn("PodDisruptionBudget"),
        "metadata": dyn({"name": object.metadata.name + "-pdb", "namespace": object.metadata.namespace}),
        "spec": dyn({"minAvailable": 1, "selector": object.spec.selector})
      }])
```

El controlador en segundo plano necesita permisos reales para crear el recurso generado. Para la versión `kyverno` renderizada, este Role/Binding adicional en el espacio de nombres ilustra una concesión acotada para PDB. El chart ya contiene otros permisos de controladores; no presente esto como la política RBAC efectiva completa del controlador. Ajuste los nombres de las cuentas de servicio según el renderizado y verifique la autorización en el clúster de destino.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: kyverno-lab-pdb-writer
  namespace: policy-lab
rules:
- apiGroups:
  - policy
  resources:
  - poddisruptionbudgets
  verbs:
  - get
  - list
  - watch
  - create
  - update
  - patch
  - delete
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: kyverno-lab-pdb-writer
  namespace: policy-lab
subjects:
- kind: ServiceAccount
  name: kyverno-background-controller
  namespace: kyverno
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: kyverno-lab-pdb-writer
```

#### Generación automática de ResourceQuota para espacios de nombres

Se aplica la misma habilitación explícita de Namespace. Los valores de cuota son una política de laboratorio, no un presupuesto de AWS ni un límite de costos; tenga en cuenta las solicitudes de las cargas de trabajo, los contenedores de inicialización, los límites y las cuotas existentes antes de habilitarla.

```yaml
apiVersion: policies.kyverno.io/v1
kind: GeneratingPolicy
metadata:
  name: generate-lab-quota
spec:
  evaluation:
    synchronize:
      enabled: false
    generateExisting:
      enabled: false
    orphanDownstreamOnPolicyDelete:
      enabled: true
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - namespaces
  matchConditions:
  - name: approved-lab-namespace
    expression: object.metadata.name == 'policy-lab' && object.metadata.?labels['training.example.com/managed'].orValue('')
      == 'true'
  generate:
  - expression: |-
      generator.Apply(object.metadata.name, [{
        "apiVersion": dyn("v1"), "kind": dyn("ResourceQuota"),
        "metadata": dyn({"name": "lab-resource-quota", "namespace": object.metadata.name}),
        "spec": dyn({"hard": {"requests.cpu": "10", "requests.memory": "10Gi",
          "limits.cpu": "20", "limits.memory": "20Gi", "pods": "50"}})
      }])
```

## Pruebas y validación de políticas

### Flujo de aplicación de políticas

Revise quién es responsable de la política y cuál es su alcance, pruebe localmente los casos positivos/negativos/de omisión, inspeccione los objetos generados/modificados y, después, prepare la admisión activa y los permisos de los controladores. Audit es una acción de validación; no hace que la mutación, la generación ni la eliminación sean inocuas. La autogeneración para controladores de Pod y la generación nativa de ValidatingAdmissionPolicy/MutatingAdmissionPolicy son opciones independientes con límites de compatibilidad; inspeccione el estado de la política generada en lugar de asumir que están cubiertas todas las plantillas de controladores.

### Simulación de políticas

Cree `policy-lab-tests/` y guarde allí los cuatro archivos siguientes. La prueba espera intencionalmente una infracción para `missing-label`; que el conjunto de pruebas pase significa que las expectativas coincidieron, no que todas las entradas cumplieran las reglas.

`require-team.yaml`:

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: require-team
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: object.metadata.?labels.team.orValue('') != ''
    message: A nonempty team label is required.
```

`pod.yaml` (un fixture local; no se descarga su imagen):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: good
  namespace: policy-lab
  labels:
    team: platform
spec:
  containers:
  - name: app
    image: registry.example.com/app:fixture
```

`pod-missing.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: missing-label
  namespace: policy-lab
spec:
  containers:
  - name: app
    image: registry.example.com/app:fixture
```

`kyverno-test.yaml`:

```yaml
apiVersion: cli.kyverno.io/v1alpha1
kind: Test
metadata:
  name: team-label-local-test
policies:
- require-team.yaml
resources:
- pod.yaml
- pod-missing.yaml
results:
- policy: require-team
  kind: Pod
  resources:
  - good
  result: pass
- policy: require-team
  kind: Pod
  resources:
  - missing-label
  result: fail
```

```bash
kyverno version
kyverno test ./policy-lab-tests --require-tests --warnings-as-errors
# Offline evaluation; this does not install a policy or modify cluster resources:
kyverno apply ./policy-lab-tests/require-team.yaml \
  --resource ./policy-lab-tests/pod-missing.yaml \
  --continue-on-error=false --warn-no-pass --warn-exit-code 2
# For mutation/generation, --output takes a file/directory path, not a format name:
kyverno apply add-default-label.yaml --resource ./policy-lab-tests/pod.yaml --output ./mutated/
```

### Validación de políticas

`kyverno test` recibe un directorio que contiene un manifiesto de prueba; `kyverno apply` evalúa una política con los recursos suministrados. `--cluster` lee recursos del clúster seleccionado para evaluarlos; no es un comando para instalar políticas. La instalación de una política revisada se hace con kubectl/GitOps y modifica el clúster. Consulte la ayuda de la CLI fijada a una versión: un flujo genérico de `kyverno validate` o `kyverno create disallow-latest-tag` no es la interfaz probada. `create` sí existe para los recursos auxiliares de Kyverno compatibles.

## Supervisión y generación de informes de políticas

### Informes de políticas

El perfil predeterminado usa las API `PolicyReport`/`ClusterPolicyReport` del Policy WG. Un PolicyReport tiene ámbito de espacio de nombres; ClusterPolicyReport abarca recursos con ámbito de clúster, no simplemente todos los espacios de nombres combinados. La configuración de generación de informes y los tipos de reglas compatibles son importantes. Los análisis en segundo plano generan informes de resultados de validación; no deniegan, modifican ni eliminan retroactivamente los objetos existentes. Los objetos existentes siguen sujetos a las comprobaciones de admisión coincidentes al actualizarlos, aunque el análisis en segundo plano esté desactivado.

Este es un **ejemplo sintético de esquema**, no un informe recopilado de un clúster. Los resultados usan `resources` y `result`, no `resource`/`status`; si se proporciona una marca de tiempo, usa segundos/nanosegundos enteros. Los recuentos del resumen deben coincidir con las entradas.

```yaml
apiVersion: wgpolicyk8s.io/v1alpha2
kind: PolicyReport
metadata:
  name: example-report
  namespace: policy-lab
summary:
  pass: 1
  fail: 1
  warn: 0
  error: 0
  skip: 0
results:
- policy: require-team
  source: kyverno
  resources:
  - apiVersion: v1
    kind: Pod
    name: good
    namespace: policy-lab
  result: pass
- policy: require-team
  source: kyverno
  resources:
  - apiVersion: v1
    kind: Pod
    name: missing-label
    namespace: policy-lab
  result: fail
  message: A nonempty team label is required.
```

Consulte los informes reales con `kubectl get policyreports -n policy-lab` y `kubectl get clusterpolicyreports`. Reports Server/OpenReports son instalaciones/configuraciones opcionales independientes; verifique que la API esté realmente instalada antes de dar por sentado que existe el backend.

### Métricas de Prometheus

Use los Services de métricas creados por el chart y los ServiceMonitor de cada controlador a partir de los valores probados anteriormente. El nombre del puerto del Service es `metrics-port`, en el puerto 8000, y los selectores son de componente/instancia/parte, no `app: kyverno`. El renderizado los ubica en `kyverno` y configura `namespaceSelector.matchNames: [kyverno]`. Prometheus debe seleccionar esos monitores y el espacio de nombres. La existencia de los recursos no demuestra que se estén recopilando métricas ni exportándolas a CloudWatch.

## Prácticas recomendadas

### 1. Despliegue gradual

Prepare la nueva validación con Audit, revise los informes y las excepciones reales y, después, elija Deny cuando corresponda. Compruebe la política de fallos del webhook, el tiempo de espera, la disponibilidad de réplicas y la recuperación de emergencia. Revise por separado la generación, la mutación de recursos existentes y la eliminación destructiva.

### 2. Gestión de excepciones

Las restricciones estrechas de matchConstraints/matchConditions no equivalen a una exención ilimitada. Revise el alcance del espacio de nombres, los nombres, los tipos y la disponibilidad de la información de admisión/usuario. No se puede dar por hecho que las reglas clásicas que dependen de información de usuario/rol puedan evaluarse en análisis en segundo plano. CEL PolicyException usa `policies.kyverno.io/v1`, policyRefs/matchConditions explícitos y, opcionalmente, expiresAt; restrinja quién puede crearla y verifique que la instalación y la configuración la admitan. Una excepción es un objeto sensible desde el punto de vista de la autorización, no una omisión de admisión que deba concederse a todos los equipos de aplicaciones.

### 3. Organización de políticas

Mantenga las políticas de validación, mutación, generación y eliminación bajo control de versiones, con pruebas y responsables. Los patrones/JMESPath de ClusterPolicy heredado difieren de CEL; migre regla por regla y compare los resultados. La verificación de firmas de imágenes es `ImageValidatingPolicy` en la API actual; consulte la [guía de seguridad de imágenes](./07-image-security.md) para conocer los requisitos previos de attestor/registro/confianza. La verificación de firmas no es un análisis de vulnerabilidades ni una lista de permitidos general para registros.

## Conclusión

La validación local abarcó la evaluación real de políticas de Kyverno 1.19.1 y la conservación de los resultados, los esquemas de API publicados y el renderizado del chart. No se ejecutaron el orden de los webhooks activos/la autogeneración, RBAC de los controladores, redes, confianza en imágenes ni acciones destructivas del ciclo de vida. Estos aspectos siguen siendo comprobaciones de aceptación del despliegue.

- [Versiones de Kyverno y versiones probadas de Kubernetes](https://kyverno.io/docs/installation/releases/)
- [Instalación y responsabilidades de los controladores](https://kyverno.io/docs/installation/installation/)
- [Migración a CEL](https://kyverno.io/docs/guides/migration-to-cel/)
- [ValidatingPolicy](https://kyverno.io/docs/policy-types/validating-policy/)
- [MutatingPolicy](https://kyverno.io/docs/policy-types/mutating-policy/)
- [GeneratingPolicy](https://kyverno.io/docs/policy-types/generating-policy/)
- [DeletingPolicy](https://kyverno.io/docs/policy-types/deleting-policy/)
- [CLI de Kyverno](https://kyverno.io/docs/kyverno-cli/reference/kyverno/)

## Cuestionario

Pruebe el [Cuestionario sobre gestión de políticas de Kyverno](../quizzes/security/01-kyverno-policy-management-quiz.md).
