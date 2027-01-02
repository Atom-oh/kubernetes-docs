# Funciones y hoja de ruta de versiones de Kubernetes

> **Cobertura histórica**: Kubernetes 1.29–1.36; la compatibilidad actual de EKS se indica por separado
> **Última actualización**: 19 de diciembre de 2026

Kubernetes evoluciona rápidamente: publica tres versiones al año que incorporan funciones nuevas, promueven las existentes y dejan obsoletas las API antiguas. Para los equipos empresariales que ejecutan Amazon EKS, comprender el panorama de versiones es esencial para planificar las actualizaciones, adoptar nuevas capacidades en el momento oportuno y evitar interrupciones causadas por funciones obsoletas. Este documento ofrece una referencia completa, versión por versión, que abarca Kubernetes 1.29 a 1.36, con orientación específica para EKS en cada versión.

## Tabla de contenido

1. [Descripción general y objetivos de aprendizaje](#1-overview-and-learning-objectives)
2. [Ciclo de versiones de Kubernetes](#2-kubernetes-release-cycle)
3. [Matriz de compatibilidad de versiones de EKS](#3-eks-version-support-matrix)
4. [Guía de funciones, versión por versión](#4-version-by-version-feature-guide)
5. [Cronología de promoción de funciones clave](#5-key-feature-graduation-timeline)
6. [Funciones obsoletas y eliminaciones](#6-deprecations-and-removals)
7. [Consideraciones específicas de EKS](#7-eks-specific-considerations)
8. [Planificación de actualizaciones de versión](#8-version-upgrade-planning)
9. [Perspectivas futuras](#9-future-outlook)
10. [Referencias](#10-references)

---

<span id="1-overview-and-learning-objectives"></span>

## 1. Descripción general y objetivos de aprendizaje

### Propósito de este documento

Este documento sirve como referencia centralizada para:

- **Funciones nuevas específicas de cada versión** introducidas en Kubernetes 1.29 a 1.36
- **Cronologías de promoción de funciones** que siguen su progresión de alfa a beta y luego a GA
- **Calendarios de obsolescencia** y acciones de migración necesarias
- **Ventanas de compatibilidad de EKS**, incluidas las fechas de compatibilidad estándar y extendida
- **Orientación para planificar actualizaciones** dirigida a equipos empresariales

### Objetivos de aprendizaje

Después de leer este documento, podrá:

1. Explicar el ciclo de versiones de Kubernetes y el modelo de madurez de las funciones
2. Identificar qué funciones están disponibles en cada versión de Kubernetes
3. Relacionar las puertas de funciones con versiones específicas y comprender su ciclo de vida
4. Planificar actualizaciones de versión según la disponibilidad de funciones y los calendarios de obsolescencia
5. Comprender las políticas de compatibilidad de versiones específicas de EKS, incluida la diferencia entre compatibilidad estándar y extendida
6. Evaluar los compromisos entre costos y riesgos de permanecer en versiones antiguas
7. Distinguir los hitos publicados de las cronologías propuestas al seguir funciones futuras

### Quién debería leerlo

| Público | Secciones clave |
|----------|-------------|
| **Ingenieros de plataformas** | Guía de funciones por versión, planificación de actualizaciones, funciones obsoletas |
| **Administradores de clústeres** | Matriz de compatibilidad de EKS, planificación de actualizaciones, consideraciones específicas de EKS |
| **Desarrolladores de aplicaciones** | Guía de funciones (contenedores sidecar, cambio de tamaño en el lugar, DRA), cronología de promoción de funciones |
| **Equipos de seguridad** | Funciones obsoletas, funciones relacionadas con la seguridad por versión, StructuredAuthz, espacios de nombres de usuario |
| **Gerentes de ingeniería** | Descripción general, matriz de compatibilidad, implicaciones de costos de la compatibilidad extendida |

---

<span id="2-kubernetes-release-cycle"></span>

## 2. Ciclo de versiones de Kubernetes

### Cadencia y fases de lanzamiento

Kubernetes suele publicar unas tres versiones **menores** al año, aproximadamente cada cuatro meses. Las versiones de parche siguen una cadencia aparte, normalmente mensual. Las ramas de parche upstream reciben soporte durante unos 14 meses: aproximadamente 12 meses de mantenimiento normal, seguidos de un período de mantenimiento de dos meses para CVE y correcciones críticas. Esto es distinto de la ventana de compatibilidad estándar de 14 meses de EKS, que comienza en la fecha de lanzamiento de EKS.

El equipo de versiones publica fechas límite para la inclusión de mejoras, la congelación del código, la estabilización y las versiones candidatas. El diagrama original de «semana 15» es un ciclo esquemático, no un calendario garantizado ni una tabla universal de números de semana. Consulte el calendario y el proceso de excepción de la versión de destino.

![Flujo que muestra el ciclo anual de versiones de Kubernetes: tres versiones al año, cada una pasa por la congelación de mejoras, la congelación del código y las pruebas y estabilización antes del lanzamiento oficial, aproximadamente cada cuatro meses.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-1.html)

### Madurez de las funciones, estabilidad de las API y puertas de funciones

| Etapa | Interpretación |
|---|---|
| Alfa | Normalmente deshabilitada de forma predeterminada; el comportamiento o la API pueden cambiar o desaparecer. Compruebe la puerta exacta y los requisitos previos. |
| Beta | Se prueba más ampliamente, pero los valores predeterminados y la compatibilidad siguen dependiendo de la función y la versión. Algunas puertas beta permanecen deshabilitadas. |
| Estable / GA | Se aplican compromisos de estabilidad de la API; esto no certifica que una carga de trabajo, controlador, sistema operativo o implementación específicos sean seguros. |

Desde la versión 1.24, las **API beta nuevas** están deshabilitadas de forma predeterminada; las API beta habilitadas previamente y las nuevas versiones de API beta existentes reciben un tratamiento distinto. La configuración del servicio de API y las puertas de funciones están relacionadas, pero son distintas. No deduzca que todas las funciones beta requieren activación explícita ni que las funciones estables no requieren configuración de la carga de trabajo.

Una versión de API GA no puede eliminarse dentro de la misma versión principal de Kubernetes. Esa regla es distinta de la eliminación de puertas de funciones: una puerta que pasa de beta a GA tiene un período mínimo de obsolescencia de seis meses o dos versiones, lo que sea más largo. Debe comprobarse cuál es la versión de eliminación real. Una puerta bloqueada o eliminada no puede considerarse un interruptor de desactivación compatible. Por ejemplo, el código fuente publicado de la versión 1.36.2 todavía contiene la puerta bloqueada `SidecarContainers`; que haya llegado a GA en 1.33 no demuestra por sí solo que se haya eliminado en 1.35.

Lo siguiente es un **fragmento de configuración histórico**, no un KubeletConfiguration completo ni una modificación del plano de control de EKS. En un nodo actual, use la configuración compatible exacta de su versión; no copie puertas retiradas en un archivo de arranque nuevo.

```yaml
# Historical fragment for a self-managed Kubernetes 1.33 test node.
# Merge through the supported node bootstrap/configuration mechanism.
featureGates:
  InPlacePodVerticalScaling: true
  UserNamespacesSupport: true
```

AWS administra la configuración del plano de control de EKS; los clientes no pueden editar un Pod estático de kube-apiserver de EKS ni pasar marcas arbitrarias al servidor. Las preguntas frecuentes de EKS sobre versiones indican que las funciones alfa no son compatibles. Cambiar una puerta en un nodo autoadministrado no puede habilitar una API del plano de control que no esté disponible. Consulte la orientación específica de AWS para cada función y los requisitos del sistema operativo y del entorno de ejecución del nodo.

El punto de conexión `configz` del nodo muestra la configuración del kubelet seleccionado; los valores predeterminados omitidos y el comportamiento del plano de control no quedan establecidos por ese resultado. `/metrics` requiere la autorización adecuada para URL que no sean recursos, y es posible que las métricas de funciones no estén disponibles o tengan etiquetas adicionales. Ni la ausencia de resultados ni un error de acceso significan «deshabilitada».

```bash
# Authorized, read-only diagnostics; these endpoints may be restricted.
: "${KUBE_CONTEXT:?}"; : "${NODE_NAME:?Choose the actual node}"
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s \
  get --raw="/api/v1/nodes/$NODE_NAME/proxy/configz" | jq '.kubeletconfig.featureGates'
```

```bash
# Run separately; absence of a metric is not proof that a feature is disabled.
: "${KUBE_CONTEXT:?}"
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s get --raw='/metrics' \
  | awk '/^kubernetes_feature_enabled/ { print }'
```

### SIG y propuestas de mejora

Los SIG son responsables de áreas relacionadas: Node (entorno de ejecución/ciclo de vida), Auth (autenticación/autorización), Network (enrutamiento de Service), Storage (CSI/volúmenes), Scheduling, Apps, API Machinery, Instrumentation y Autoscaling. Las mejoras importantes utilizan un KEP que incluye motivación, diseño, criterios de promoción, pruebas y revisión de preparación para producción. Un hito planificado no es un compromiso de publicación; confirme la API publicada y el historial de puertas de funciones.

[Política de parches upstream](https://kubernetes.io/releases/patch-releases/) · [Puertas de funciones](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/) · [Política de obsolescencia](https://kubernetes.io/docs/reference/deprecation-policy/) · [Implementación de puertas de Kubernetes 1.36.2](https://github.com/kubernetes/kubernetes/blob/v1.36.2/pkg/features/kube_features.go)

---

<span id="3-eks-version-support-matrix"></span>

## 3. Matriz de compatibilidad de versiones de EKS

### Períodos de compatibilidad y base de precios

| Nivel | Período desde la disponibilidad de EKS | Tarifa de compatibilidad de versión |
|---|---|---|
| Estándar | Primeros 14 meses | $0.10 por hora de clúster |
| Extendida | Los 12 meses siguientes | $0.60 en total por hora de clúster ($0.10 + $0.50) |

Estas son las tarifas publicadas por compatibilidad de versión, no los costos totales de operación del clúster. Los niveles de plano de control aprovisionado, el cómputo, Auto Mode/Hybrid Nodes, otras capacidades, el almacenamiento y la red pueden generar cargos adicionales. A una tarifa constante durante 365 días, las tarifas correspondientes son $876 y $5,256 por clúster: una diferencia adicional de $4,380. Una ilustración mensual de 730 horas da $73 y $438. Son ejemplos aritméticos, no facturas medidas.

### Calendario de compatibilidad verificado: 19 de diciembre de 2026 (UTC)

| Versión | Lanzamiento upstream | Lanzamiento de EKS | Fin de la compatibilidad estándar | Fin de la compatibilidad extendida | Estado en la fecha de revisión |
|---|---|---|---|---|---|
| 1.31 | 2024-08-13 | 2024-09-26 | 2025-11-26 | 2026-11-26 | Finalizada |
| 1.32 | 2024-12-11 | 2025-01-23 | 2026-03-23 | 2027-03-23 | Extendida |
| 1.33 | 2025-04-23 | 2025-05-29 | 2026-07-29 | 2027-07-29 | Extendida |
| 1.34 | 2025-08-27 | 2025-10-02 | 2026-12-02 | 2027-12-02 | Extendida |
| 1.35 | 2025-12-17 | 2026-01-27 | 2027-03-27 | 2028-03-27 | Estándar |
| 1.36 | 2026-04-22 | 2026-06-02 | 2027-08-02 | 2028-08-02 | Estándar |
| 1.37 | 2026-08-26 | 2026-10-01 | 2027-12-01 | 2028-12-01 | Estándar |

El calendario actual de AWS ofrece EKS 1.32–1.37. Las versiones 1.29, 1.30 y 1.31 aparecen aquí como cobertura histórica de funciones, no como destinos de implementación compatibles.

La facturación de la compatibilidad extendida comienza a las 00:00 UTC en la fecha indicada de finalización de la compatibilidad estándar. Vuelva a consultar el calendario o la API activa antes de un cambio programado; las fechas futuras que AWS indique solo por mes son estimaciones.

EKS 1.35 estuvo disponible el **27 de enero de 2026**, 1.36 el **2 de junio de 2026** y 1.37 el **1 de octubre de 2026**. Los anuncios de EKS Distro son eventos de lanzamiento independientes; la etiqueta combinada anterior del 28 de enero no sustituye el calendario de EKS.

Las secciones de versiones que siguen conservan los requisitos previos del entorno de ejecución y de admisión. Los temas de reversión de EKS y de escalado/SLA del plano de control se tratan en [Actualizaciones de EKS](08-eks-upgrades.md).

```bash
# Read-only when executed with your normal authorized AWS identity.
: "${AWS_REGION:?Choose the intended Region}"
aws eks describe-cluster-versions --region "$AWS_REGION" --no-cli-pager \
  --query clusterVersions --output json
```

Esto imprime los registros de versiones del servicio, en lugar de asumir que el primer elemento de la matriz es la versión más reciente o reutilizar el estado de un ejemplo antiguo. No se ejecutó ninguna consulta a AWS durante esta auditoría.

### Política de actualización y actualizaciones automáticas

`EXTENDED` es la política de actualización predeterminada del clúster. Un clúster que usa `STANDARD` puede actualizarse automáticamente una vez finalizada la compatibilidad estándar; permanecer en una versión durante la compatibilidad extendida es una decisión deliberada de costo y ciclo de vida. Una vez finalizada la compatibilidad extendida, EKS actualiza gradualmente los planos de control restantes a una versión compatible. AWS no promete una hora exacta para la actualización y afirma que no envía una notificación inmediatamente antes de esa actualización automática. El aviso de al menos 60 días se refiere al **fin anunciado de la compatibilidad estándar**, no a un nuevo período de gracia de 60 días tras finalizar la compatibilidad extendida ni a una secuencia garantizada de notificaciones a 60/30/7 días.

Los grupos de nodos administrados, los nodos autoadministrados, los Pods de Fargate y los Hybrid Nodes requieren sus respectivos flujos de actualización o sustitución. Los nodos de Auto Mode pueden actualizarse automáticamente; los complementos instalados normales siguen requiriendo revisiones de compatibilidad y propiedad. Cuando sea práctico, mantenga versiones coincidentes entre nodos y plano de control, en lugar de tratar la desviación máxima admitida como un objetivo. Compruebe la preparación de las cargas de trabajo y el estado real de la actualización, no solo la cadena de versión del plano de control. Una actualización automática al terminar la compatibilidad extendida no puede revertirse mediante la función nativa de siete días de EKS; consulte el capítulo de actualizaciones para conocer los requisitos y el orden de reversión, empezando por los nodos.

[Calendario de compatibilidad y preguntas frecuentes de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html) · [Precios de EKS](https://aws.amazon.com/eks/pricing/)

<!-- Parent diagram repair pending: stage/default guarantees and support status/notification timing are stale.
![Lifecycle diagram of the three-stage Kubernetes feature maturity model, Alpha graduating to Beta and then to GA, with the stability and production-readiness guarantees of each stage.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-2.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-2.html)

![Diagram of the Amazon EKS version lifecycle: 14 months of standard support then 12 months of extended support at six times the price, with versions 1.29 to 1.36 grouped by release year and their release and support end dates.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-3.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-3.html)

![Flowchart showing what happens when an EKS Kubernetes version approaches end of life: clusters may continue on paid extended support, but once a 60-day deprecation notice expires without a user upgrade, AWS force-upgrades the cluster.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-5.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-5.html)

-->

---

<span id="4-version-by-version-feature-guide"></span>

## 4. Guía de funciones, versión por versión

Esta sección ofrece un análisis detallado de las funciones introducidas, promovidas y obsoletas en cada versión de Kubernetes, desde la 1.29 hasta la 1.36.

### 4.1 Kubernetes 1.29 «Mandala» (diciembre de 2023)

El anuncio de lanzamiento del 13 de diciembre de 2023 enumera **49 mejoras: 11 estables, 19 beta y 19 alfa**. Estas son cifras históricas de lanzamiento, no una afirmación de que EKS siga ofreciendo compatibilidad con 1.29. Las etiquetas de valor predeterminado y producción del diagrama son generalizaciones; consulte el historial de puertas y los requisitos del entorno de ejecución de cada función, descritos anteriormente.

![Diagrama que muestra las 49 mejoras de Kubernetes 1.29 «Mandala» divididas por etapa de madurez: 11 estables (GA), 19 beta y 19 alfa, con funciones representativas de cada etapa.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-6.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-6.html)

#### Cifrado KMS v2 en reposo: GA

KMS v2 mejora el rendimiento del cifrado de sobre al derivar claves de cifrado de datos de un solo uso a partir de una semilla secreta y usar el complemento KMS al proteger/rotar esa semilla, en vez de requerir una nueva operación remota de cifrado para cada escritura de objeto. Ambos diseños de cifrado de sobre usan capas de cifrado de datos y de claves; KMS v1 no era un diseño de «una sola capa». La mejora no garantiza una latencia constante.

KMS v1 quedó obsoleto en 1.28 y se deshabilitó de forma predeterminada en 1.29. La guía upstream actual de KMS aún documenta su implementación heredada; la antigua afirmación de que se eliminó en 1.31 era incorrecta. Se recomienda la ruta de migración compatible a v2.

Esta configuración es para un servidor de API upstream administrado por el administrador, con un complemento v2 revisado e instalado en el socket indicado. **No es un manifiesto del plano de control de EKS**. KMS v2 no acepta `cachesize`. El proveedor `identity` final permite leer texto sin cifrar existente durante la migración; no es una alternativa de texto sin cifrar cuando el primer proveedor no logra cifrar una escritura. Revise la migración de cifrado y elimine la compatibilidad con lectura de texto sin cifrar solo después de validarla.

```yaml
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
- resources:
  - secrets
  providers:
  - kms:
      apiVersion: v2
      name: reviewed-kms-provider
      endpoint: unix:///var/run/kmsplugin/socket.sock
      timeout: 3s
  - identity: {}
```

**Distinción de EKS:** La orientación actual de AWS ofrece cifrado de sobre KMS v2 predeterminado para todos los datos de la API de Kubernetes en EKS 1.28 y versiones posteriores, mediante una clave propiedad de AWS, salvo que se configure una clave administrada por el cliente. Esto cubre datos de la API, como Secrets y ConfigMaps, pero no datos arbitrarios de nodos o volúmenes EBS. No deduzca que solo comienza con EKS 1.29 ni aplique este archivo a EKS.

#### ReadWriteOncePod: GA

`ReadWriteOncePod` restringe un PVC a un solo Pod en todo el clúster. En cambio, `ReadWriteOnce` permite varios Pods en un mismo nodo. RWOP requiere un volumen/controlador CSI compatible; las versiones mínimas upstream de los sidecars son csi-provisioner 3.0.0, csi-attacher 3.3.0 y csi-resizer 1.3.0. Son mínimos para la función, no versiones actuales recomendadas. Seleccione versiones compatibles con el clúster y el provisionador concretos.

El ejemplo requiere el espacio de nombres existente `version-lab` y una `reviewed-csi-class` adecuada. La coordinación del modo de acceso no es una barrera de seguridad del kernel frente al acceso privilegiado al host, un protocolo de elección de líder de base de datos ni un sustituto de la protección de la aplicación y las copias de seguridad.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: database-pvc
  namespace: version-lab
spec:
  accessModes:
  - ReadWriteOncePod
  storageClassName: reviewed-csi-class
  resources:
    requests:
      storage: 100Gi
```

#### Funciones beta y alfa seleccionadas

| Función | Estado en 1.29 | Significado |
|---|---|---|
| SidecarContainers | Beta, habilitada de forma predeterminada | Contenedores init reiniciables; alfa en 1.28 y GA en 1.33 |
| NFTablesProxyMode | Alfa, deshabilitada de forma predeterminada | Backend de proxy de Service para Linux; deben comprobarse el kernel, CNI y el comportamiento de NodePort |
| LoadBalancerIPMode | Alfa | Modo de estado de ingreso de LoadBalancer informado por un controlador, no un campo arbitrario de Pod |
| PodSchedulingReadiness | Beta | Las puertas de programación retrasan la consideración por parte del scheduler |
| NodeLogQuery | Alfa | La consulta de registros del nodo requiere la configuración/el acceso aplicable del kubelet |
| KubeletTracing | Beta | No llegó a GA en 1.29; llegó a GA en 1.34 |
| MinDomainsInPodTopologySpread | Beta | Llegó a GA en 1.30 |

Un sidecar nativo usa el siguiente **fragmento de especificación de Pod**. Sustituya la imagen ilustrativa por una implementación revisada y configure su canalización de registros real. Esto no es una implementación instalada de Fluent Bit. El inicio continúa una vez iniciado el sidecar (y superada su startup probe, si la hay); la preparación y el cierre gradual siguen requiriendo probes correctas, comportamiento adecuado de la aplicación y un presupuesto de terminación suficiente.

```yaml
initContainers:
- name: log-helper
  image: example.invalid/version-lab/log-helper:reviewed
  restartPolicy: Always
```

La versión también promovió CSI `NodeExpandSecret`, que permite que la solicitud de expansión del lado del nodo de un controlador incluya las credenciales adecuadas. El punto de conexión obsoleto `flowcontrol.apiserver.k8s.io/v1beta2` dejó de servirse en 1.29; use la API estable `v1` y revise los cambios en sus campos. `SecurityContextDeny` ya había quedado obsoleto y se eliminó en 1.30; no se declaró obsoleto por primera vez en 1.29. Aquí no se establece ningún umbral universal de rendimiento de «5.000 Services» ni ninguna medición comparativa del proxy.

[Kubernetes 1.29](https://kubernetes.io/blog/2023/12/13/kubernetes-v1-29-release/) · [Proveedor KMS](https://kubernetes.io/docs/tasks/administer-cluster/kms-provider/) · [Cifrado de sobre de EKS](https://docs.aws.amazon.com/eks/latest/userguide/envelope-encryption.html) · [Volúmenes persistentes y RWOP](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) · [Guía de migración de API](https://kubernetes.io/docs/reference/using-api/deprecation-guide/)

---

### 4.2 Kubernetes 1.30 «Uwubernetes» (abril de 2024)

La versión del 17 de abril contiene **45 mejoras: 17 estables, 18 beta y 10 alfa**. Las etiquetas de madurez no sustituyen las comprobaciones de configuración y entorno de ejecución de cada función.

![Kubernetes 1.30 «Uwubernetes» divide sus 45 mejoras en 17 estables, 18 beta y 10 alfa, con funciones GA clave, como ValidatingAdmissionPolicy, agrupadas bajo Estable.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-7.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-7.html)

#### ValidatingAdmissionPolicy: GA

ValidatingAdmissionPolicy evalúa CEL dentro del servidor de API. Puede reemplazar muchos webhooks de validación y sus dependencias de red, certificados y servidor, pero una política incorrecta, un error de evaluación o una configuración de cierre ante fallos aún pueden rechazar solicitudes. La política, su binding y los objetos de parámetros opcionales cumplen funciones distintas; los parámetros pueden ser recursos integrados o recursos personalizados, no necesariamente un tercer tipo de CRD obligatorio.

Los ejemplos siguientes usan las API estables actuales `v1`. Su binding está configurado en modo **Audit** y selecciona espacios de nombres etiquetados como `version-lab-policy=enabled`; las infracciones agregan anotaciones de auditoría sin denegar solicitudes. Configure la recopilación de registros de auditoría para observarlas. Controle quién puede establecer esa etiqueta de espacio de nombres. Primero evalúe casos de prueba positivos y negativos; luego seleccione deliberadamente `Deny` si pretende aplicar la política. Estos ejemplos no prueban el comportamiento de admisión en producción.

La política de recursos comprueba que los contenedores normales y de inicialización declaren las claves de límites de CPU y memoria. No valida que el dimensionamiento positivo sea apropiado: un valor cero presente no constituye un límite estricto útil. Use políticas de recursos o LimitRange adecuadas para los requisitos de capacidad. Los contenedores efímeros no pueden declarar esos límites y quedan excluidos. Se incluye `pods/resize` para clústeres actuales; ese subrecurso se introdujo después de la promoción original de VAP en 1.30.

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: version-lab-resource-limits
spec:
  failurePolicy: Fail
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
      - pods/resize
  validations:
  - expression: "object.spec.containers.all(c,\n  has(c.resources) && has(c.resources.limits)\
      \ &&\n  has(c.resources.limits.cpu) && has(c.resources.limits.memory)\n) &&\n\
      (!has(object.spec.initContainers) || object.spec.initContainers.all(c,\n  has(c.resources)\
      \ && has(c.resources.limits) &&\n  has(c.resources.limits.cpu) && has(c.resources.limits.memory)\n\
      ))"
    message: Regular and init containers must declare CPU and memory limits.
    reason: Invalid
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: version-lab-resource-limits
spec:
  policyName: version-lab-resource-limits
  validationActions:
  - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        version-lab-policy: enabled
```

La política de imágenes usa prefijos completos de registro/repositorio, incluido el límite `/`. El prefijo antiguo `123456789012.dkr.ecr.` también aceptaba dominios parecidos. Sustituya la cuenta, la Región y el alias público de ejemplo por fuentes aprobadas. Esto comprueba las referencias de imagen, no las firmas, el estado de vulnerabilidad ni la inmutabilidad del digest. Las listas opcionales de init/efímeros están protegidas con comprobaciones, y el subrecurso de contenedores efímeros se incluye explícitamente en las coincidencias.

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: version-lab-image-registries
spec:
  failurePolicy: Fail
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
  validations:
  - expression: object.spec.containers.all(c, c.image.startsWith('123456789012.dkr.ecr.us-west-2.amazonaws.com/')
      || c.image.startsWith('public.ecr.aws/approved-alias/'))
    message: Regular container images must use an approved registry/repository prefix.
  - expression: '!has(object.spec.initContainers) || object.spec.initContainers.all(c,
      c.image.startsWith(''123456789012.dkr.ecr.us-west-2.amazonaws.com/'') || c.image.startsWith(''public.ecr.aws/approved-alias/''))'
    message: Init container images must use an approved registry/repository prefix.
  - expression: '!has(object.spec.ephemeralContainers) || object.spec.ephemeralContainers.all(c,
      c.image.startsWith(''123456789012.dkr.ecr.us-west-2.amazonaws.com/'') || c.image.startsWith(''public.ecr.aws/approved-alias/''))'
    message: Ephemeral container images must use an approved registry/repository prefix.
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: version-lab-image-registries
spec:
  policyName: version-lab-image-registries
  validationActions:
  - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        version-lab-policy: enabled
```

Los siguientes **fragmentos de listas de validación** ilustran la herencia efectiva de `runAsNonRoot` para los contenedores normales y las etiquetas de aplicación no vacías. La configuración del contenedor prevalece sobre la del Pod. Estos fragmentos necesitan una política y un binding; no validan todos los estándares de seguridad de Pod, contenedores init/efímeros ni el usuario de la imagen. Para las claves de mapas que contienen `/`, se usan pruebas de pertenencia; `has(map["key"])` no es una sintaxis válida de macro CEL.

```yaml
- expression: "object.spec.containers.all(c,\n  has(c.securityContext) && has(c.securityContext.runAsNonRoot)\n\
    \    ? c.securityContext.runAsNonRoot\n    : (has(object.spec.securityContext)\
    \ &&\n       has(object.spec.securityContext.runAsNonRoot) &&\n       object.spec.securityContext.runAsNonRoot)\n\
    )"
  message: Regular containers must effectively set runAsNonRoot.
- expression: 'has(object.metadata.labels) &&

    ''app.kubernetes.io/name'' in object.metadata.labels &&

    ''app.kubernetes.io/version'' in object.metadata.labels &&

    object.metadata.labels[''app.kubernetes.io/name''] != '''' &&

    object.metadata.labels[''app.kubernetes.io/version''] != '''' '
  message: Nonempty application name and version labels are required.
```

#### Preparación para la programación de Pods: GA

Las puertas de programación mantienen un Pod fuera de la consideración del scheduler. Pueden establecerse durante la creación/admisión y eliminarse después, pero no se pueden agregar puertas nuevas una vez creado el Pod. Un Pod con puertas no activa por sí solo el aprovisionamiento de nodos habitual para Pods no programables; un flujo de trabajo externo de aprobación/aprovisionamiento debe satisfacer la condición. Las puertas por sí solas no constituyen una programación de grupo atómica.

Este ejemplo requiere un espacio de nombres del que se tenga la propiedad, una imagen revisada en lugar de la ilustrativa y capacidad/controlador de GPU adecuados. Los dos nombres de puerta representan la aprobación externa de cuota y un análisis de seguridad; Kubernetes no realiza esas acciones porque una puerta tenga ese nombre.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gated-training
  namespace: version-lab
spec:
  schedulingGates:
  - name: example.com/gpu-quota-approved
  - name: example.com/security-scan-passed
  containers:
  - name: trainer
    image: example.invalid/version-lab/training:reviewed
    resources:
      limits:
        nvidia.com/gpu: 4
```

Después de verificar independientemente la condición indicada, esta modificación elimina solo esa puerta. Las pruebas de JSON Patch protegen el UID, la versión del recurso y el nombre de la puerta seleccionada; una actualización o sustitución concurrente provoca un fallo. Si falla una condición previa, vuelva a leer y evaluar la situación en lugar de eliminar un índice supuesto. El Pod solo pasa a ser apto cuando se eliminan todas las puertas, y siguen aplicándose las restricciones habituales de ubicación y capacidad.

```bash
# MUTATION: remove only the named gate after independently verifying its condition.
set -euo pipefail
: "${KUBE_CONTEXT:?}"; : "${NAMESPACE:?}"; : "${POD_NAME:?}"; : "${GATE_NAME:?}"
gate_patch=$(kubectl --context "$KUBE_CONTEXT" --request-timeout=15s -n "$NAMESPACE" \
  get pod "$POD_NAME" -o json | jq -ce --arg gate "$GATE_NAME" '
    .metadata as $m |
    [(.spec.schedulingGates // []) | to_entries[] | select(.value.name == $gate)] as $matches |
    if ($matches | length) != 1 then error("Expected exactly one matching gate")
    else ($matches[0].key | tostring) as $i | [
      {op:"test", path:"/metadata/uid", value:$m.uid},
      {op:"test", path:"/metadata/resourceVersion", value:$m.resourceVersion},
      {op:"test", path:("/spec/schedulingGates/" + $i + "/name"), value:$gate},
      {op:"remove", path:("/spec/schedulingGates/" + $i)}
    ] end')
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s -n "$NAMESPACE" \
  patch pod "$POD_NAME" --type=json --patch "$gate_patch"
```

#### Métricas ContainerResource de HPA: GA (KEP-2702)

ContainerResource se dirige a un contenedor con nombre, por lo que un sidecar de registro/proxy no tiene por qué distorsionar la señal de utilización de la aplicación. El Deployment de destino debe existir en `version-lab` y tener un contenedor `app` con solicitudes adecuadas. Se requiere un proveedor de métricas de recursos operativo. La utilización es relativa a las solicitudes, no a los límites. Con varias métricas, HPA usa la recomendación de réplicas más alta; las métricas ausentes, la preparación y la estabilización pueden afectar el escalado. Los límites de 2–50 réplicas son valores ilustrativos de capacidad, no ajustes óptimos medidos.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-app-hpa
  namespace: version-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web-app
  minReplicas: 2
  maxReplicas: 50
  metrics:
  - type: ContainerResource
    containerResource:
      name: cpu
      container: app
      target:
        type: Utilization
        averageUtilization: 70
  - type: ContainerResource
    containerResource:
      name: memory
      container: app
      target:
        type: Utilization
        averageUtilization: 80
```

#### Otros cambios seleccionados

| Función | Estado en 1.30 |
|---|---|
| MinDomainsInPodTopologySpread | GA |
| StableLoadBalancerNodeSet | GA |
| PodDisruptionConditions | Beta; llegó a GA en 1.31 |
| NodeLogQuery | Beta, deshabilitada de forma predeterminada; llegó a GA en 1.36 |
| UserNamespacesSupport | Beta, deshabilitada de forma predeterminada |
| ContextualLogging | Beta; los puntos de llamada deben proporcionar/usar registradores contextuales; no todos los mensajes reciben automáticamente campos de Pod/nodo |
| RecursiveReadOnlyMounts | Alfa; requiere compatibilidad adecuada del kernel/entorno de ejecución |
| RelaxedEnvironmentVariableValidation | Alfa; cambia los **nombres** de variables de entorno permitidos, no sus valores |
| ServiceAccountTokenJTI | Beta; el token incluye un identificador de seguimiento |

`SecurityContextDeny` se eliminó en 1.30; evalúe Pod Security Admission y las políticas necesarias para su entorno. La madurez de una función por sí sola no constituye una prueba de migración.

[Versión de Kubernetes 1.30](https://kubernetes.io/blog/2024/04/17/kubernetes-v1-30-release/) · [ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) · [Preparación para la programación](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-scheduling-readiness/) · [Métricas de contenedor de HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/#container-resource-metrics)

---

### 4.3 Kubernetes 1.31 «Elli» (agosto de 2024)

La versión del 13 de agosto enumera **45 mejoras: 11 estables, 22 beta y 12 alfa**.

<!-- Parent repair: DRA structured parameters remained alpha in 1.31, not beta as drawn.
![Diagram showing the 45 enhancements in Kubernetes 1.31 "Elli" split into 11 Stable (GA), 22 Beta, and 12 Alpha, with the representative features covered on this page grouped under each maturity stage.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-8.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-8.html)
-->

#### Campos nativos de AppArmor: GA

Los perfiles de AppArmor se pudieron configurar mediante campos nativos en 1.30 y llegaron a GA en 1.31. Esto sustituye las antiguas anotaciones beta por contenedor. El host debe tener AppArmor habilitado, el entorno de ejecución debe ser compatible y debe cargarse un perfil `Localhost` en cada nodo apto. Una etiqueta de nodo personalizada solo registra un requisito previo verificado por un operador; no instala ni aplica el perfil.

El primer ejemplo usa un perfil preinstalado; el segundo proporciona el selector y las etiquetas de Pod que faltaban en el ejemplo anterior de Deployment. Sustituya la imagen ilustrativa y prepare el espacio de nombres. `RuntimeDefault` significa el perfil del entorno de ejecución, mientras que `Unconfined` deshabilita el confinamiento de AppArmor. Un perfil configurado no es compatible universalmente con todos los sistemas operativos/tipos de cómputo de EKS. AppArmor, seccomp y SELinux son controles distintos, no nombres intercambiables de la misma protección.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: apparmor-local-profile
  namespace: version-lab
spec:
  nodeSelector:
    version-lab.example.com/apparmor-profile: reviewed
  containers:
  - name: app
    image: example.invalid/version-lab/app:reviewed
    securityContext:
      appArmorProfile:
        type: Localhost
        localhostProfile: reviewed-app-profile
```

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: apparmor-runtime-default
  namespace: version-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: apparmor-runtime-default
  template:
    metadata:
      labels:
        app: apparmor-runtime-default
    spec:
      containers:
      - name: app
        image: example.invalid/version-lab/app:reviewed
        securityContext:
          appArmorProfile:
            type: RuntimeDefault
```

#### Hora de la última transición de fase de PersistentVolume: GA

El campo de estado del PV `.status.lastPhaseTransitionTime` registra la transición de fase más reciente. Úselo junto con los eventos y la evidencia del backend para diagnosticar el ciclo de vida; no es un historial completo de transiciones ni reconstruye eventos anteriores que falten. El siguiente comando no modifica ni elimina el volumen.

```bash
# Read-only, for one owned cluster-scoped PV.
: "${KUBE_CONTEXT:?}"; : "${PV_NAME:?}"
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s get pv "$PV_NAME" -o json | jq '{
  name:.metadata.name,phase:.status.phase,lastPhaseTransitionTime:.status.lastPhaseTransitionTime
}'
```

#### Parámetros estructurados de DRA: todavía alfa en 1.31

El rediseño de DRA hizo visibles para Kubernetes la información y las solicitudes de dispositivos mediante API estructuradas y ResourceSlices, lo que habilita la asignación del lado del scheduler. **DRA clásico todavía estaba disponible en 1.31**, detrás de la puerta independiente `DRAControlPlaneController`, deshabilitada de forma predeterminada. El código fuente publicado de 1.31 contiene esa puerta; el código de 1.32 la elimina. Por tanto, la afirmación del cuestionario anterior de que DRA clásico ya se había eliminado en 1.31 es incorrecta.

DRA siguió en alfa en 1.31 y pasó a beta en 1.32; después, su API principal se estabilizó en 1.34. El ejemplo anterior de `resource.k8s.io/v1beta1` no representaba correctamente la generación de API de 1.31. Para la sintaxis actual, use el ejemplo estable de DRA en la sección 1.34 y verifique las DeviceClasses, ResourceSlices, los atributos y las capacidades del controlador instalado. Una API de Kubernetes no instala por sí sola un controlador de GPU ni implementa time-slicing/MIG.

#### Distribución del tráfico de Service: beta

El campo `trafficDistribution: PreferClose` del Service `v1` principal solicita preferencia por los puntos de conexión de la misma zona. Es una preferencia de enrutamiento, no una regla estricta de localidad, un cálculo de distancia geográfica ni una garantía de eliminar los cargos entre zonas de disponibilidad. Importan la disponibilidad de puntos de conexión, el proxy que implementa la función y la precedencia de las políticas de tráfico. El selector debe coincidir con Pods de carga de trabajo reales; el ejemplo no crea esos puntos de conexión.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: zone-preference
  namespace: version-lab
spec:
  trafficDistribution: PreferClose
  selector:
    app: web-app
  ports:
  - port: 80
    targetPort: 8080
```

#### Otros cambios seleccionados

| Función | Estado en 1.31 |
|---|---|
| NFTablesProxyMode | Beta, habilitada de forma predeterminada; elegir el modo de proxy y comprobar la compatibilidad de Linux/kernel/CNI son pasos distintos |
| MultiCIDRServiceAllocator | Beta, deshabilitada de forma predeterminada |
| VolumeAttributesClass | Beta, deshabilitada de forma predeterminada; requiere compatibilidad del controlador/controlador de gestión/API |
| ImageVolume | Alfa, deshabilitada de forma predeterminada |
| PodDisruptionConditions | GA |
| JobPodReplacementPolicy | Beta; GA en 1.34 |
| SidecarContainers | Ya era beta desde 1.29; no pasó a beta por primera vez en 1.31 |

El backend nftables no constituye una migración automática de red. El comportamiento de NodePort y del firewall puede diferir del de iptables; evalúe la implementación real antes de cambiar el modo de proxy en producción.

[Versión de Kubernetes 1.31](https://kubernetes.io/blog/2024/08/13/kubernetes-v1-31-release/) · [Requisitos previos de AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/) · [Código fuente de funciones de 1.31](https://github.com/kubernetes/kubernetes/blob/v1.31.0/pkg/features/kube_features.go) · [Código fuente de funciones de 1.32](https://github.com/kubernetes/kubernetes/blob/v1.32.0/pkg/features/kube_features.go)

---

### 4.4 Kubernetes 1.32 «Penelope» (diciembre de 2024)

La versión del 11 de diciembre enumera **44 mejoras: 13 estables, 12 beta y 19 alfa**. Las etiquetas de habilitación predeterminada del diagrama son una leyenda simplificada de madurez; algunas funciones beta de la lista siguiente pueden permanecer deshabilitadas.

![Diagrama que muestra las 44 mejoras de Kubernetes 1.32 «Penelope» divididas por etapa de madurez: 13 estables (GA), 12 beta y 19 alfa, con la ruta Estable resaltada.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-9.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-9.html)

#### Configuración de autorización estructurada: GA

`AuthorizationConfiguration` usa `apiserver.config.k8s.io/v1` para una configuración estable. Es una alternativa a las marcas de modo de autorización, no una prueba de que se haya eliminado `--authorization-mode`. No combine la marca y los mecanismos de archivo de configuración. EKS administra esta configuración del plano de control; el archivo siguiente es para un servidor de API administrado por un administrador, no un recurso que se aplique con kubectl ni una interfaz de personalización de EKS.

Los autorizadores se ejecutan en orden, y una decisión definitiva de permitir/denegar termina la cadena. En este ejemplo, el webhook solo recibe solicitudes de recursos coincidentes del espacio de nombres `version-lab` que Node y RBAC no hayan decidido ya. Por tanto, **no impone un filtro de denegación a solicitudes que RBAC ya haya permitido**. Las condiciones de coincidencia CEL seleccionan las llamadas al webhook; CEL no es otro tipo de autorizador independiente. La solicitud es una especificación SubjectAccessReview, por lo que el espacio de nombres se encuentra en `request.resourceAttributes`, con una comprobación de presencia para solicitudes que no sean de recursos.

```yaml
apiVersion: apiserver.config.k8s.io/v1
kind: AuthorizationConfiguration
authorizers:
- type: Node
  name: node
- type: RBAC
  name: rbac
- type: Webhook
  name: reviewed-webhook
  webhook:
    authorizedTTL: 5m
    unauthorizedTTL: 30s
    timeout: 3s
    subjectAccessReviewVersion: v1
    matchConditionSubjectAccessReviewVersion: v1
    failurePolicy: Deny
    connectionInfo:
      type: KubeConfigFile
      kubeConfigFile: /etc/kubernetes/reviewed-authz-webhook.kubeconfig
    matchConditions:
    - expression: has(request.resourceAttributes) && request.resourceAttributes.namespace
        == 'version-lab'
```

Prepare el webhook real, la confianza TLS y el kubeconfig protegido antes de usarlo. `failurePolicy: Deny` se aplica a los fallos pertinentes del webhook/de las condiciones, y las decisiones almacenadas en caché pueden retrasar el efecto de un cambio de política del backend. Use una configuración coherente en todos los servidores de API. Se admite la recarga de la configuración, pero no puede agregar ni eliminar autorizadores Node/RBAC; valide la política completa y el procedimiento de recuperación en un entorno que no sea de producción.

#### Política de retención de PVC de StatefulSet: GA

La promoción pertinente en 1.32 es la **eliminación/retención automática de los PVC creados a partir de plantillas de reclamación de volumen de StatefulSet**, no una nueva garantía de que todos los finalizadores de protección de PVC sin uso desaparezcan inmediatamente. `whenDeleted` controla la eliminación del StatefulSet y `whenScaled` controla el comportamiento al reducir la escala; ambos admiten `Retain` o `Delete`. Los valores predeterminados conservan los datos. Este es un fragmento que se debe revisar en un StatefulSet existente:

```yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
```

Elegir `Delete` cambia el ciclo de vida de los datos: la eliminación del PVC también puede eliminar el almacenamiento del backend, según la política de recuperación del PV. La propiedad del Pod, la recolección de basura, las operaciones de CSI y los finalizadores siguen afectando la finalización. La protección contra el uso de PVC existe desde mucho antes de 1.32; una reclamación atascada requiere investigar el consumidor, el UID, los adjuntos y el controlador, no eliminar finalizadores de forma generalizada ni suponer que la actualización lo arreglará.

#### VolumeAttributesClass: todavía beta en 1.32

VAC pasó a beta en 1.31 y a GA en 1.34. Su API beta es `storage.k8s.io/v1beta1`; los ejemplos actuales deben usar la API estable de la sección 1.34 cuando el clúster y el controlador CSI la admitan. Los parámetros de una clase son inmutables; un PVC cambia las referencias a la clase para solicitar distintos atributos compatibles con el controlador, como IOPS o rendimiento de EBS.

Se trata de una modificación de almacenamiento asíncrona, no de una garantía universal de cero tiempo de inactividad. Confirme la versión del controlador/controlador de gestión, la disponibilidad de la API, los permisos de IAM/KMS, los límites del tipo de volumen, los períodos de espera de modificación y el estado. No aplique un objeto PVC incompleto como si fuera un manifiesto de creación completo. La siguiente lectura compara la clase deseada con el progreso informado:

```bash
# Read-only: inspect one existing owned PVC and the CSI modification state.
: "${KUBE_CONTEXT:?}"; : "${NAMESPACE:?}"; : "${PVC_NAME:?}"
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s -n "$NAMESPACE" \
  get pvc "$PVC_NAME" -o json | jq '{
    requestedClass:.spec.volumeAttributesClassName,
    currentClass:.status.currentVolumeAttributesClassName,
    modification:.status.modifyVolumeStatus,
    conditions:.status.conditions
  }'
```

Las notas de AWS sobre 1.34 distinguen la API VAC estable de la compatibilidad anterior de sidecars beta. La versión del plano de control de EKS por sí sola no demuestra que cualquier versión arbitraria de EBS CSI siga siendo compatible con su API VAC.

#### Espacios de nombres de usuario: beta, deshabilitados de forma predeterminada en 1.32

Los espacios de nombres de usuario pasaron a beta en 1.30 y se habilitaron de forma predeterminada en 1.33; llegaron a GA en 1.36. Un Pod se suscribe mediante `hostUsers: false`. El UID 0 dentro del contenedor se asigna a un UID no root del host elegido por la implementación, no mediante una fórmula universal `65534 + offset`. Esto requiere un kernel, sistema de archivos y CRI/entorno de ejecución compatibles, y no hace que todas las cargas de trabajo o patrones de acceso al host sean compatibles.

El ejemplo muestra deliberadamente el UID 0 del contenedor para explicar la asignación; sustituya la imagen ilustrativa y utilice un entorno de pruebas compatible. Es una defensa en profundidad, no una garantía contra todas las vulnerabilidades de escape del kernel/contenedor ni un sustituto de otros controles de seguridad.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: userns-example
  namespace: version-lab
spec:
  hostUsers: false
  containers:
  - name: app
    image: example.invalid/version-lab/app:reviewed
    securityContext:
      runAsUser: 0
```

#### Otros cambios seleccionados

| Función | Estado en 1.32 |
|---|---|
| CustomResourceFieldSelectors | GA; los autores de CRD deben declarar los campos seleccionables admitidos |
| RetryGenerateName | GA; reintenta colisiones de nombres, no garantiza que la creación siempre se complete |
| SizeMemoryBackedVolumes | GA; los límites de emptyDir respaldado por memoria siguen interactuando con la memoria del Pod/nodo |
| ServiceAccountTokenJTI | GA; identificador del token, no un nuevo permiso de autorización |
| JobManagedBy | Beta; GA en 1.35 |
| DynamicResourceAllocation | Beta, deshabilitada de forma predeterminada; la API principal estable llegó en 1.34 |
| MultiCIDRServiceAllocator | Sigue en beta, deshabilitada de forma predeterminada |
| NFTablesProxyMode | Sigue en beta; llegó a GA en 1.33 |
| MutatingAdmissionPolicy | Alfa; pasó a beta en 1.34 y a GA en 1.36 |

`StableLoadBalancerNodeSet` ya era GA en 1.30. Mantenga estas etapas históricas separadas de las funciones que están habilitadas actualmente en un clúster EKS concreto.

[Versión de Kubernetes 1.32](https://kubernetes.io/blog/2024/12/11/kubernetes-v1-32-release/) · [Configuración de autorización](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) · [Retención de PVC de StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/#persistentvolumeclaim-retention) · [Notas de versión de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions-standard.html)

---

### 4.5 Kubernetes 1.33 «Octarine» (abril de 2025)

La versión del 23 de abril enumera **64 mejoras: 18 estables, 20 beta, 24 alfa y 2 obsoletas o retiradas**. El diagrama muestra los tres grupos de madurez (62 elementos) como proporciones del total de 64; los otros dos elementos no aparecen. Fue una versión importante de 2025, no una prueba de mayor rendimiento ni de preparación para todas las cargas de trabajo.

![Lanzamiento de Kubernetes 1.33 «Octarine» con sus 64 mejoras divididas por etapa de madurez: 18 estables (GA), 20 beta y 24 alfa, con la ruta Estable resaltada.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-10.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-10.html)

#### Sidecars nativos: GA

La función pasó de alfa en 1.28 a beta en 1.29 y a GA en 1.33. Un contenedor init reiniciable tiene `restartPolicy: Always`. El kubelet avanza al siguiente contenedor init cuando el estado `started` de ese sidecar pasa a ser verdadero: cuando el proceso se está ejecutando sin startup probe, o cuando la startup probe ha tenido éxito. La preparación es una señal independiente. El contenedor init normal siguiente se ejecuta **después de que hayan iniciado ambos sidecars**; luego se inicia la aplicación.

Este es un ejemplo estructural. Todas las imágenes `example.invalid` deben sustituirse por implementaciones revisadas; el proxy debe servir el punto de conexión de preparación declarado y el agente de registros necesita su configuración real de canalización. Elegir una imagen de Envoy/Istio/Fluent Bit no configura por sí solo una malla de servicios ni un destino de registros. Una migración real de base de datos también necesita coordinación e idempotencia; no debe suponerse que es seguro ejecutarla una vez por réplica.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sidecar-lifecycle
  namespace: version-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: sidecar-lifecycle
  template:
    metadata:
      labels:
        app: sidecar-lifecycle
    spec:
      terminationGracePeriodSeconds: 60
      initContainers:
      - name: proxy-helper
        image: example.invalid/version-lab/reviewed-proxy:reviewed
        restartPolicy: Always
        startupProbe:
          httpGet:
            path: /ready
            port: 15021
          periodSeconds: 2
          failureThreshold: 30
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 256Mi
      - name: log-helper
        image: example.invalid/version-lab/reviewed-log-agent:reviewed
        restartPolicy: Always
        volumeMounts:
        - name: app-logs
          mountPath: /var/log/app
        resources:
          requests:
            cpu: 50m
            memory: 64Mi
          limits:
            cpu: 200m
            memory: 128Mi
      - name: initialize-app
        image: example.invalid/version-lab/reviewed-init:reviewed
        volumeMounts:
        - name: app-logs
          mountPath: /var/log/app
      containers:
      - name: app
        image: example.invalid/version-lab/reviewed-app:reviewed
        volumeMounts:
        - name: app-logs
          mountPath: /var/log/app
      volumes:
      - name: app-logs
        emptyDir: {}
```

Durante una terminación normal y gradual, los contenedores principales se detienen antes que los sidecars, y los sidecars se detienen en orden inverso. Sigue aplicándose el presupuesto compartido de período de gracia del Pod: un cierre prolongado del contenedor principal puede dejar poco o ningún tiempo de salida gradual para los sidecars. Los sidecars nativos no mantienen incompleto un Job cuando termina su contenedor principal; este comportamiento no apareció por primera vez con la llegada a GA. Al dimensionar, tenga en cuenta la superposición de recursos de init/sidecars/aplicación y la sobrecarga del Pod. Aquí no se midió el tiempo del ciclo de vida ni la disponibilidad de la aplicación.

![Diagrama de secuencia que muestra al kubelet iniciando dos contenedores sidecar, luego un contenedor init que debe completarse y después el contenedor principal; al apagarse el Pod, el kubelet termina primero el contenedor principal y finalmente los sidecars, en orden inverso al de inicio.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-11.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-11.html)

#### Cambio de tamaño de recursos de contenedor en el lugar: beta en 1.33

El cambio de tamaño en el lugar modifica las asignaciones deseadas de CPU/memoria sin recrear el Pod, aunque `resizePolicy` puede requerir reiniciar un contenedor. La función se estabilizó en 1.35. El siguiente ejemplo de esquema actual conserva la clase de calidad de servicio `Burstable` y establece CPU en `NotRequired` y memoria en `RestartContainer`. Por tanto, el cambio de memoria solicita reiniciar el contenedor según la política; no es una regla intrínseca que todos los cambios de memoria siempre provoquen un reinicio.

Use un entorno de ejecución Linux compatible y una política de nodo adecuada, una versión de kubectl con compatibilidad de desfase admitida, un espacio de nombres propio y una imagen revisada. La guía 1.36 excluye Windows y los casos predeterminados de CPUManager/MemoryManager estáticos; las capacidades con puertas independientes deben evaluarse según la versión. Esta API no reescribe automáticamente las plantillas de Deployment/StatefulSet ni se coordina con los propietarios de recursos HPA/VPA/GitOps.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: resizable-app
  namespace: version-lab
spec:
  containers:
  - name: app
    image: example.invalid/version-lab/app:reviewed
    resources:
      requests:
        cpu: 500m
        memory: 256Mi
      limits:
        cpu: '1'
        memory: 512Mi
    resizePolicy:
    - resourceName: cpu
      restartPolicy: NotRequired
    - resourceName: memory
      restartPolicy: RestartContainer
```

Después de revisar la capacidad y la propiedad, este ejemplo solo de CPU solicita 1 núcleo con un límite de 2 núcleos. Selecciona el contenedor por nombre, conserva una clase Burstable existente, rechaza una política de CPU que requiera reinicio y verifica el UID/`resourceVersion` del Pod antes de aplicar el parche. No cambia la memoria. Ante un conflicto, vuelva a leer y evaluar el objetivo; no fuerce la actualización.

```bash
# MUTATION: reviewed CPU-only resize; desired request=1 core and limit=2 cores.
set -euo pipefail
: "${KUBE_CONTEXT:?}"; : "${NAMESPACE:?}"; : "${POD_NAME:?}"; : "${CONTAINER_NAME:?}"
resize_patch=$(kubectl --context "$KUBE_CONTEXT" --request-timeout=15s -n "$NAMESPACE" \
  get pod "$POD_NAME" -o json | jq -ce --arg container "$CONTAINER_NAME" '
    . as $pod |
    [(.spec.containers | to_entries[]) | select(.value.name == $container)] as $matches |
    if .status.phase != "Running" or .metadata.deletionTimestamp != null
       or ($matches | length) != 1
    then error("Expected one target container in a non-deleting Running Pod")
    elif .status.qosClass != "Burstable"
    then error("This example preserves an existing Burstable QoS class")
    elif $matches[0].value.resources.requests.cpu == null
         or $matches[0].value.resources.limits.cpu == null
    then error("This example requires existing CPU request and limit keys")
    elif any($matches[0].value.resizePolicy[]?; .resourceName == "cpu" and .restartPolicy == "RestartContainer")
    then error("This example requires CPU resize policy NotRequired")
    elif ([.status.containerStatuses[]? | select(.name == $container and .state.running != null)] | length) != 1
    then error("Target container is not reported running")
    else ($matches[0].key | tostring) as $i | [
      {op:"test",path:"/metadata/uid",value:$pod.metadata.uid},
      {op:"test",path:"/metadata/resourceVersion",value:$pod.metadata.resourceVersion},
      {op:"test",path:("/spec/containers/" + $i + "/name"),value:$container},
      {op:"replace",path:("/spec/containers/" + $i + "/resources/requests/cpu"),value:"1"},
      {op:"replace",path:("/spec/containers/" + $i + "/resources/limits/cpu"),value:"2"}
    ] end')
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s -n "$NAMESPACE" \
  patch pod "$POD_NAME" --subresource=resize --type=json --patch "$resize_patch"
```

Use los campos de estado actuales, no la antigua cadena `.status.resize`. `PodResizePending=True` puede informar `Deferred` o `Infeasible`; `PodResizeInProgress=True` significa que la aplicación del cambio sigue pendiente. Compare la especificación deseada, la generación reconocida y `status.containerStatuses[].resources` del contenedor identificado por nombre. `allocatedResources` es un campo avanzado de asignación, no la única prueba de que se hayan aplicado los límites en el entorno de ejecución. La ausencia de una condición o la aceptación del parche no demuestra que la carga de trabajo esté en buen estado.

```bash
# Read-only observation; an accepted patch is not proof of completed actuation.
set -euo pipefail
: "${KUBE_CONTEXT:?}"; : "${NAMESPACE:?}"; : "${POD_NAME:?}"; : "${CONTAINER_NAME:?}"
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s -n "$NAMESPACE" \
  get pod "$POD_NAME" -o json | jq --arg container "$CONTAINER_NAME" '{
    uid:.metadata.uid,generation:.metadata.generation,
    observedGeneration:.status.observedGeneration,qosClass:.status.qosClass,
    resizeConditions:[.status.conditions[]? | select(.type == "PodResizePending" or .type == "PodResizeInProgress")],
    desired:[.spec.containers[] | select(.name == $container) | .resources],
    reported:[.status.containerStatuses[]? | select(.name == $container) |
      {name,resources,allocatedResources,containerID,restartCount,ready}]
  }'
```

Un cambio de tamaño no puede cambiar la clase QoS del Pod. Los Pods Guaranteed deben conservar solicitudes y límites iguales de CPU y memoria; el ejemplo anterior es deliberadamente Burstable. La reducción de memoria con `NotRequired` es un intento de mejor esfuerzo y puede permanecer en curso si el uso supera el nuevo límite; una condición de carrera aún puede causar una terminación OOM. No se puede cambiar el tamaño de contenedores init no reiniciables ni de contenedores efímeros. La madurez de la función no garantiza cero tiempo de inactividad, latencia ni que el cambio de tamaño tenga éxito.

#### La integración actual de VPA es una decisión de versión independiente

Este es un ejemplo de **componente complementario de 2026**, no una afirmación de que VPA 1.8 existiera cuando se lanzó Kubernetes 1.33. La API publicada de VPA **1.8.0** admite `InPlace`, introducido como alfa en 1.7.0 y todavía alfa en 1.8.0. Requiere la puerta `InPlace` de VPA tanto en admission-controller como en updater, además de compatibilidad con el cambio de tamaño en el lugar de Kubernetes 1.33 o posterior; VPA 1.8.x documenta compatibilidad con Kubernetes 1.36–1.38. Evita la alternativa de desalojo de Pods de VPA; no garantiza que se complete el cambio de tamaño ni que todas las políticas de contenedor eviten reinicios. Empiece con `Off` si solo pretende observar recomendaciones.

La política solo de CPU siguiente usa límites ilustrativos para un Deployment/contenedor existente. Revise las marcas de implementación del controlador y la capacidad antes de habilitar cambios. `InPlaceOrRecreate` es un modo distinto: puede recurrir a la recreación, llegó a GA en VPA 1.6 y su antigua puerta se eliminó en 1.7. No habilite una puerta eliminada ni deduzca el comportamiento de VPA únicamente a partir de que Kubernetes haya llegado a GA.

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: current-in-place-example
  namespace: version-lab
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web-app
  updatePolicy:
    updateMode: InPlace
  resourcePolicy:
    containerPolicies:
    - containerName: app
      minAllowed:
        cpu: 100m
      maxAllowed:
        cpu: '4'
      controlledResources:
      - cpu
      controlledValues: RequestsAndLimits
```

#### ServiceCIDR e IPAddress: GA

Kubernetes upstream puede ampliar las direcciones de Service disponibles mediante objetos ServiceCIDR adicionales de `networking.k8s.io/v1` cuando están habilitados el asignador/la API. El objeto predeterminado llamado `kubernetes` representa el rango inicial del servidor de API. Revise IPAM, la familia de direcciones y los solapamientos de enrutamiento antes de agregar rangos; los finalizadores impiden eliminar rangos que dejarían huérfanas las direcciones IP de Service asignadas. Un ServiceCIDR no es una subred de VPC ni un CIDR de direcciones de Pod.

Este manifiesto IPv4 es un ejemplo upstream, no una ampliación de rango de EKS ejecutada. El parámetro de creación `serviceIpv4Cidr` de EKS es inmutable después de crear el clúster. Crear otro ServiceCIDR de Kubernetes es una operación distinta; las fuentes de AWS revisadas aquí no establecen un procedimiento probado de EKS para ello. Confirme la compatibilidad del proveedor, la política de admisión y la red prevista antes de usarlo en EKS. El descubrimiento de la API por sí solo no constituye esa validación.

```yaml
apiVersion: networking.k8s.io/v1
kind: ServiceCIDR
metadata:
  name: reviewed-extra-service-range
spec:
  cidrs:
  - 10.200.0.0/16
```

```bash
# Read-only discovery; do not interpret availability alone as an approved EKS change.
set -euo pipefail
: "${KUBE_CONTEXT:?}"
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s api-resources --api-group=networking.k8s.io
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s get servicecidrs
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s get ipaddresses
```

#### Enrutamiento compatible con la topología y distribución del tráfico: GA

Las sugerencias de puntos de conexión compatibles con la topología y la preferencia `trafficDistribution` de Service son mecanismos relacionados, pero distintos. Lo siguiente usa `PreferClose` para preferir la misma zona; no es una garantía estricta de permanecer en la misma zona, un cálculo de distancia regional ni una declaración de que una anotación esté obsoleta universalmente. La distribución de puntos de conexión listos, la implementación del proxy y `internalTrafficPolicy`/`externalTrafficPolicy` pueden afectar la ruta.

El tráfico entre zonas puede generar cargos, pero la antigua cifra fija de `$0.01/GB` no era un modelo de precios completo. Los cargos dependen del servicio, la ruta y los lados de entrada/salida medidos; hay excepciones para parte del tráfico dentro de una Región. Compare el tráfico y los datos de facturación reales en lugar de prometer un ahorro fijo.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: same-zone-preference
  namespace: version-lab
spec:
  trafficDistribution: PreferClose
  selector:
    app: web-app
  ports:
  - port: 80
    targetPort: 8080
```

#### Política de éxito de Job: GA

La política de éxito se aplica a Jobs indexados. Aquí, el índice 0 debe tener éxito; solo representa un líder si la aplicación implementa el protocolo correspondiente. Kubernetes no deduce que el resultado distribuido esté completo o sea duradero. Las políticas de fallo y la terminación de los Pods restantes siguen siendo pertinentes. La plantilla del Job establece explícitamente `restartPolicy: Never`, que faltaba en los ejemplos originales.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: indexed-success-example
  namespace: version-lab
spec:
  completionMode: Indexed
  completions: 8
  parallelism: 8
  backoffLimit: 2
  successPolicy:
    rules:
    - succeededIndexes: '0'
      succeededCount: 1
  template:
    spec:
      restartPolicy: Never
      containers:
      - name: trainer
        image: example.invalid/version-lab/training:reviewed
        env:
        - name: JOB_COMPLETION_INDEX
          valueFrom:
            fieldRef:
              fieldPath: metadata.annotations['batch.kubernetes.io/job-completion-index']
```

#### Volúmenes de imágenes OCI: beta, deshabilitados de forma predeterminada en 1.33

Un volumen de imagen expone el contenido de una imagen OCI a un Pod, por ejemplo datos de modelos, sin incluirlos en la imagen de la aplicación. Requiere un entorno de ejecución compatible, una configuración adecuada de la función y credenciales para extraer imágenes del registro. El montaje es de solo lectura; no es un PVC de escritura. Revise y fije tanto las imágenes de aplicación como las de datos. ImageVolume se habilitó de forma predeterminada en 1.35 y se estabilizó en 1.36; no llegó a GA en 1.34.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-volume-example
  namespace: version-lab
spec:
  containers:
  - name: inference
    image: example.invalid/version-lab/inference:reviewed
    volumeMounts:
    - name: model
      mountPath: /models
      readOnly: true
  volumes:
  - name: model
    image:
      reference: example.invalid/version-lab/model:reviewed
      pullPolicy: IfNotPresent
```

#### Otras etapas seleccionadas en 1.33

| Función | Estado |
|---|---|
| NFTablesProxyMode, RecursiveReadOnlyMounts | GA |
| CRDValidationRatcheting | GA; no permite omitir la validación de campos inválidos modificados |
| MatchLabelKeysInPodAffinity, NodeInclusionPolicyInPodTopologySpread | GA |
| Protección de eliminación de la política de recuperación de PersistentVolume | GA; distinta de la protección frente al uso del PVC |
| UserNamespacesSupport | Beta, ahora habilitada de forma predeterminada |
| PodLevelResources | Sigue en alfa; pasó a beta en 1.34 |
| StructuredAuthenticationConfiguration | Beta; pasó a GA en 1.34 |
| MutatingAdmissionPolicy | Sigue en alfa; pasó a beta en 1.34 |
| PodLifecycleSleepAction | Beta; pasó a GA en 1.34 |
| JobManagedBy | Beta; pasó a GA en 1.35 |

LoadBalancerIPMode y RetryGenerateName ya habían llegado a GA en 1.32. KYAML se introdujo en 1.34, no en 1.33.

[Versión de Kubernetes 1.33](https://kubernetes.io/blog/2025/04/23/kubernetes-v1-33-release/) · [Guía de cambio de tamaño de 1.36 con versión](https://github.com/kubernetes/website/blob/release-1.36/content/en/docs/tasks/configure-pod-container/resize-container-resources.md) · [Funciones de VPA 1.8.0](https://github.com/kubernetes/autoscaler/blob/vertical-pod-autoscaler-1.8.0/vertical-pod-autoscaler/docs/features.md) · [Compatibilidad de VPA 1.8.0](https://github.com/kubernetes/autoscaler/blob/vertical-pod-autoscaler-1.8.0/vertical-pod-autoscaler/docs/installation.md#compatibility) · [Ampliación de rangos de Service](https://kubernetes.io/docs/tasks/network/extend-service-ip-ranges/) · [API de configuración de red de EKS](https://docs.aws.amazon.com/eks/latest/APIReference/API_KubernetesNetworkConfigRequest.html) · [Interpretación de cargos por transferencia de datos](https://docs.aws.amazon.com/cur/latest/userguide/cur-data-transfers-charges.html)

---

### 4.6 Kubernetes 1.34 «Of Wind & Will» (agosto de 2025)

La versión del 27 de agosto enumera **58 mejoras: 23 estables, 22 beta y 13 alfa**. Los valores predeterminados de las funciones beta varían; la flecha genérica de habilitación predeterminada del diagrama no es una matriz de habilitación.

![Diagrama que muestra las 58 mejoras de Kubernetes 1.34 «Of Wind & Will» divididas por etapa de madurez: 23 estables (GA), 22 beta y 13 alfa, con énfasis en la ruta de promoción a GA, beta habilitada de forma predeterminada y alfa que requiere una puerta de función.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-12.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-12.html)

#### API principales de DRA: GA

DeviceClass, ResourceClaim, ResourceClaimTemplate y ResourceSlice son API integradas de `resource.k8s.io/v1`. No son CRD principales de DRA que haya que instalar. Los controladores publican el inventario de dispositivos mediante ResourceSlices; el scheduler asigna los recursos aptos y el kubelet coordina con el controlador la preparación del dispositivo. El diagrama de arquitectura muestra un flujo lógico y omite el transporte API-server/ResourceSlice.

DRA no elimina el modelo existente de complementos de dispositivos ni ofrece automáticamente todas las funciones de time-slicing, MPS, MIG, NUMA o red de cada proveedor. Las funciones avanzadas de DRA tienen puertas y etapas independientes. No configure dos asignadores independientes para los mismos dispositivos sin un modelo de coordinación compatible.

![Diagrama de arquitectura de Dynamic Resource Allocation, GA en Kubernetes 1.34: DeviceClass alimenta ResourceClaims y ResourceClaimTemplates en el scheduler con capacidad para reconocer dispositivos, que también recibe información de dispositivos del controlador DRA antes de que el kubelet los prepare.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-13.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-13.html)

Lo siguiente usa un **contrato explícito de controlador sintético**: `gpu.example.com` publica un atributo de cadena `model` y un atributo `numa`. No afirma cuáles son los nombres o la configuración de atributos del controlador real de NVIDIA. Sustituya el controlador/los atributos después de inspeccionar los ResourceSlices del controlador instalado. En las solicitudes estables, `deviceClassName`, `allocationMode` y `count` van dentro de `exactly`; la estructura anterior en el nivel raíz era incorrecta. `matchAttribute` es una restricción estricta de igualdad entre los dispositivos solicitados, no una preferencia NUMA.

```yaml
apiVersion: resource.k8s.io/v1
kind: DeviceClass
metadata:
  name: example-a100
spec:
  selectors:
  - cel:
      expression: 'device.driver == "gpu.example.com" &&

        "gpu.example.com" in device.attributes &&

        "model" in device.attributes["gpu.example.com"] &&

        device.attributes["gpu.example.com"].model == "A100"'
---
apiVersion: resource.k8s.io/v1
kind: ResourceClaim
metadata:
  name: training-gpus
  namespace: version-lab
spec:
  devices:
    requests:
    - name: gpu
      exactly:
        deviceClassName: example-a100
        allocationMode: ExactCount
        count: 4
    constraints:
    - requests:
      - gpu
      matchAttribute: gpu.example.com/numa
---
apiVersion: resource.k8s.io/v1
kind: ResourceClaimTemplate
metadata:
  name: four-gpu-template
  namespace: version-lab
spec:
  spec:
    devices:
      requests:
      - name: gpu
        exactly:
          deviceClassName: example-a100
          allocationMode: ExactCount
          count: 4
      constraints:
      - requests:
        - gpu
        matchAttribute: gpu.example.com/numa
```

Elija una reclamación administrada explícitamente o reclamaciones por Pod basadas en una plantilla, según el ciclo de vida deseado. Los ejemplos siguientes ilustran esas alternativas. La plantilla solicita cuatro dispositivos para coincidir con `--tensor-parallel-size 4`; la plantilla anterior de un solo dispositivo no coincidía. La imagen de inferencia debe implementar ese argumento y todas las imágenes son marcadores de posición. Una réplica requiere cuatro dispositivos aptos; tres réplicas de ese tipo requerirían doce. No se ejecutó ninguna asignación de GPU ni evaluación comparativa de servicio de modelos.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: direct-gpu-claim
  namespace: version-lab
spec:
  resourceClaims:
  - name: accelerators
    resourceClaimName: training-gpus
  containers:
  - name: trainer
    image: example.invalid/version-lab/trainer:reviewed
    resources:
      claims:
      - name: accelerators
        request: gpu
```

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: four-gpu-serving
  namespace: version-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: four-gpu-serving
  template:
    metadata:
      labels:
        app: four-gpu-serving
    spec:
      resourceClaims:
      - name: accelerators
        resourceClaimTemplateName: four-gpu-template
      containers:
      - name: inference
        image: example.invalid/version-lab/inference:reviewed
        args:
        - --tensor-parallel-size
        - '4'
        resources:
          claims:
          - name: accelerators
            request: gpu
```

#### VolumeAttributesClass: GA

VAC usa `storage.k8s.io/v1` desde 1.34. Estas clases se dirigen al controlador estándar `ebs.csi.aws.com` y a un volumen gp3 regional compatible existente; no son una receta de almacenamiento automática para Auto Mode. Verifique la compatibilidad del controlador/sidecar, las versiones de API, los permisos, el tamaño/tipo del volumen, los períodos de espera de modificación y los límites EBS de la instancia antes de cambiar la clase de un PVC.

Los límites regionales actuales de gp3 son de hasta **80.000 IOPS y 2.000 MiB/s**, con 500 IOPS/GiB por encima de la base de 3.000 IOPS y 0,25 MiB/s por cada IOPS aprovisionada. Por tanto, el valor original de 64.000 IOPS puede ser válido (con al menos 128 GiB), mientras que 4.000 MiB/s no era un valor de rendimiento gp3 válido. El ejemplo corrige ese valor a 2.000 y supone un volumen verificado de 500 GiB. Outposts tiene límites inferiores (16.000 IOPS / 1.000 MiB/s). Los límites del volumen aprovisionado no garantizan que la aplicación o la instancia puedan sostenerlos.

```yaml
apiVersion: storage.k8s.io/v1
kind: VolumeAttributesClass
metadata:
  name: high-iops
driverName: ebs.csi.aws.com
parameters:
  iops: '16000'
  throughput: '1000'
---
apiVersion: storage.k8s.io/v1
kind: VolumeAttributesClass
metadata:
  name: standard
driverName: ebs.csi.aws.com
parameters:
  iops: '3000'
  throughput: '125'
---
apiVersion: storage.k8s.io/v1
kind: VolumeAttributesClass
metadata:
  name: io-intensive
driverName: ebs.csi.aws.com
parameters:
  iops: '64000'
  throughput: '2000'
---
apiVersion: storage.k8s.io/v1
kind: VolumeAttributesClass
metadata:
  name: throughput-optimized
driverName: ebs.csi.aws.com
parameters:
  iops: '3000'
  throughput: '750'
```

Los parámetros de una clase son inmutables; seleccione otra clase mediante el PVC existente en vez de editar una clase existente o crear un PVC incompleto. Confirme `.status.currentVolumeAttributesClassName`, `.status.modifyVolumeStatus`, los eventos y el estado real de EBS. Que se acepte una solicitud no significa que el cambio de rendimiento se haya completado.

Los CronJobs anteriores para horario laboral carecían de identidad/RBAC y de gestión de zona horaria/solapamientos. El siguiente **esqueleto completo suspendido** sigue siendo un ejemplo operativo no ejecutado: prepare `version-lab`, el `database-pvc` propio, las clases compatibles y una imagen revisada que incluya kubectl/jq y configuración de cliente de confianza. Su ServiceAccount solo puede obtener/aplicar parches a ese PVC con nombre en el espacio de nombres; RBAC no restringe qué campos del PVC puede cambiar un parche.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: vac-scheduler
  namespace: version-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: vac-scheduler
  namespace: version-lab
rules:
- apiGroups:
  - ''
  resources:
  - persistentvolumeclaims
  resourceNames:
  - database-pvc
  verbs:
  - get
  - patch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: vac-scheduler
  namespace: version-lab
subjects:
- kind: ServiceAccount
  name: vac-scheduler
  namespace: version-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: vac-scheduler
```

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: vac-business-hours
  namespace: version-lab
spec:
  schedule: 0 8 * * 1-5
  timeZone: Asia/Seoul
  suspend: true
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  successfulJobsHistoryLimit: 1
  failedJobsHistoryLimit: 3
  jobTemplate:
    spec:
      backoffLimit: 0
      activeDeadlineSeconds: 120
      template:
        spec:
          serviceAccountName: vac-scheduler
          restartPolicy: Never
          containers:
          - name: request-class
            image: example.invalid/version-lab/kubectl-jq:reviewed
            command:
            - /bin/sh
            - -c
            - "set -eu\n: \"${POD_NAMESPACE:?}\"; : \"${TARGET_CLASS:?}\"\ncase \"\
              $TARGET_CLASS\" in high-iops|standard|io-intensive|throughput-optimized)\
              \ ;; *) exit 2 ;; esac\nstate=$(kubectl --request-timeout=15s -n \"\
              $POD_NAMESPACE\" get pvc database-pvc -o json)\npatch=$(printf '%s\\\
              n' \"$state\" | jq -ce --arg class \"$TARGET_CLASS\" '\n  if .metadata.deletionTimestamp\
              \ != null or .status.phase != \"Bound\"\n  then error(\"Expected an\
              \ existing non-deleting Bound PVC\")\n  elif .status.modifyVolumeStatus\
              \ != null\n  then error(\"Existing modification needs review before\
              \ another request\")\n  elif .spec.volumeAttributesClassName == $class\n\
              \  then []\n  else [\n    {op:\"test\",path:\"/metadata/uid\",value:.metadata.uid},\n\
              \    {op:\"test\",path:\"/metadata/resourceVersion\",value:.metadata.resourceVersion},\n\
              \    {op:\"add\",path:\"/spec/volumeAttributesClassName\",value:$class}\n\
              \  ] end')\nif [ \"$patch\" = '[]' ]; then\n  printf '%s\\n' 'Class\
              \ already requested; verify actual modification status separately.'\n\
              else\n  kubectl --request-timeout=15s -n \"$POD_NAMESPACE\" patch pvc\
              \ database-pvc --type=json --patch \"$patch\"\n  printf '%s\\n' 'Class\
              \ change requested; this is not proof of completed EBS modification.'\n\
              fi\n"
            env:
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: TARGET_CLASS
              value: io-intensive
            resources:
              requests:
                cpu: 50m
                memory: 64Mi
              limits:
                cpu: 200m
                memory: 128Mi
---
apiVersion: batch/v1
kind: CronJob
metadata:
  name: vac-off-hours
  namespace: version-lab
spec:
  schedule: 0 22 * * 1-5
  timeZone: Asia/Seoul
  suspend: true
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  successfulJobsHistoryLimit: 1
  failedJobsHistoryLimit: 3
  jobTemplate:
    spec:
      backoffLimit: 0
      activeDeadlineSeconds: 120
      template:
        spec:
          serviceAccountName: vac-scheduler
          restartPolicy: Never
          containers:
          - name: request-class
            image: example.invalid/version-lab/kubectl-jq:reviewed
            command:
            - /bin/sh
            - -c
            - "set -eu\n: \"${POD_NAMESPACE:?}\"; : \"${TARGET_CLASS:?}\"\ncase \"\
              $TARGET_CLASS\" in high-iops|standard|io-intensive|throughput-optimized)\
              \ ;; *) exit 2 ;; esac\nstate=$(kubectl --request-timeout=15s -n \"\
              $POD_NAMESPACE\" get pvc database-pvc -o json)\npatch=$(printf '%s\\\
              n' \"$state\" | jq -ce --arg class \"$TARGET_CLASS\" '\n  if .metadata.deletionTimestamp\
              \ != null or .status.phase != \"Bound\"\n  then error(\"Expected an\
              \ existing non-deleting Bound PVC\")\n  elif .status.modifyVolumeStatus\
              \ != null\n  then error(\"Existing modification needs review before\
              \ another request\")\n  elif .spec.volumeAttributesClassName == $class\n\
              \  then []\n  else [\n    {op:\"test\",path:\"/metadata/uid\",value:.metadata.uid},\n\
              \    {op:\"test\",path:\"/metadata/resourceVersion\",value:.metadata.resourceVersion},\n\
              \    {op:\"add\",path:\"/spec/volumeAttributesClassName\",value:$class}\n\
              \  ] end')\nif [ \"$patch\" = '[]' ]; then\n  printf '%s\\n' 'Class\
              \ already requested; verify actual modification status separately.'\n\
              else\n  kubectl --request-timeout=15s -n \"$POD_NAMESPACE\" patch pvc\
              \ database-pvc --type=json --patch \"$patch\"\n  printf '%s\\n' 'Class\
              \ change requested; this is not proof of completed EBS modification.'\n\
              fi\n"
            env:
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: TARGET_CLASS
              value: throughput-optimized
            resources:
              requests:
                cpu: 50m
                memory: 64Mi
              limits:
                cpu: 200m
                memory: 128Mi
```

Los horarios especifican explícitamente Asia/Seúl. `Forbid` se aplica por separado a cada CronJob; no es un bloqueo compartido entre ambos horarios ni con otros operadores. Las pruebas de UID/`resourceVersion` protegen el parche de la API, no toda la operación EBS asíncrona. El comando rechaza una modificación existente e informa únicamente que se solicitó una clase. Mantenga la programación suspendida hasta definir el impacto en la carga de trabajo, las comprobaciones de estado del backend, la coordinación y la recuperación; no se afirma que esté listo para producción.

#### Eliminación ordenada de espacios de nombres: GA

El cambio elimina los Pods antes que otros recursos del espacio de nombres, lo que ayuda a evitar situaciones en las que desaparecen controles de seguridad como NetworkPolicies mientras los Pods siguen ejecutándose. No calcula un grafo arbitrario de dependencias ni garantiza que toda eliminación de espacio de nombres finalice: las API no disponibles, los controladores y los finalizadores aún pueden bloquearla. Inspeccione las condiciones reales en vez de forzar la eliminación de finalizadores o tratar una transcripción de ejemplo como una solución medida.

#### KYAML: formato de salida del cliente, alfa en 1.34

KYAML corresponde a **KEP-5295**, no a KEP-4222. Es un formato compatible con YAML menos ambiguo, con delimitadores explícitos y valores de cadena entre comillas. No es un validador de admisión del servidor de API, una migración global a YAML 1.2 ni un motivo para eliminar los anclajes de todos los manifiestos. Pasó a beta/habilitado de forma predeterminada en kubectl 1.35, siguió en beta en 1.36 y se promovió a estable en 1.37.

Guarde el siguiente YAML normal como `format-example.yaml`. El ejemplo local se comprobó realmente con kubectl 1.36.2: se acepta su anclaje y el resultado conserva ambas cadenas `"no"`. No se conecta con un clúster.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: kyaml-local-example
data:
  first: &string_value "no"
  norway: *string_value
```

```bash
# Local formatting example, checked with kubectl 1.36.2; no cluster request.
kubectl --kubeconfig=/dev/null --server=https://127.0.0.1:1 --request-timeout=1s \
  label --local --dry-run=client -f format-example.yaml \
  audit.example.com/checked=true -o kyaml
```

En kubectl 1.36.2, `KUBECTL_KYAML=false` deshabilita el formateador `-o kyaml`, pero la entrada con formato KYAML sigue analizándose como YAML con otros formatos de salida. No cambia la configuración del plano de control de EKS. La validación de esquema/admisión y el formato siguen siendo comprobaciones distintas. Las transcripciones anteriores de advertencias/rechazos de KYAML no eran demostraciones válidas de una función del servidor.

#### MutatingAdmissionPolicy: beta en 1.34

MAP pasó a alfa en 1.32, a beta en 1.34 (deshabilitada de forma predeterminada) y a GA en 1.36. Lo siguiente es la **forma estable actual de 1.36+**, no un manifiesto que pueda aplicarse sin cambios a 1.34; la API beta histórica era `v1beta1` y requería la configuración de servicio/puerta correspondiente. AWS administra las puertas del plano de control de EKS.

Esta política agrega etiquetas predeterminadas de Deployment y conserva los valores explícitos existentes. La etiqueta de costos derivada del espacio de nombres es ilustrativa, no una regla de asignación financiera validada. Un binding selecciona solo los espacios de nombres que aceptan participar. `failurePolicy: Fail` aún puede bloquear solicitudes coincidentes si hay errores de evaluación. Esta expresión se probó con el compilador/parcheador de mutaciones nativo de Kubernetes 1.36.2 en Deployments sintéticos; no se ejercitó toda la cadena de admisión ni un entorno de producción. Que CEL sea determinista no hace que toda composición de políticas sea idempotente ni elimina las consideraciones de orden o reinvocación.

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingAdmissionPolicy
metadata:
  name: version-lab-default-labels
spec:
  failurePolicy: Fail
  reinvocationPolicy: IfNeeded
  matchConstraints:
    resourceRules:
    - apiGroups:
      - apps
      apiVersions:
      - v1
      operations:
      - CREATE
      resources:
      - deployments
  mutations:
  - patchType: ApplyConfiguration
    applyConfiguration:
      expression: "Object{\n  metadata: Object.metadata{\n    labels: {\n      \"\
        app.kubernetes.io/managed-by\":\n        has(object.metadata.labels) && \"\
        app.kubernetes.io/managed-by\" in object.metadata.labels\n        ? object.metadata.labels[\"\
        app.kubernetes.io/managed-by\"] : \"platform-team\",\n      \"cost-center\"\
        :\n        has(object.metadata.labels) && \"cost-center\" in object.metadata.labels\n\
        \        ? object.metadata.labels[\"cost-center\"] : request.namespace\n \
        \   }\n  }\n}"
---
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingAdmissionPolicyBinding
metadata:
  name: version-lab-default-labels
spec:
  policyName: version-lab-default-labels
  matchResources:
    namespaceSelector:
      matchLabels:
        version-lab-policy: enabled
```

#### Otras etapas seleccionadas en 1.34

| Función | Estado |
|---|---|
| PodLevelResources | Beta, habilitada de forma predeterminada; no es GA |
| ImageVolume | Beta, deshabilitada de forma predeterminada hasta 1.35 |
| UserNamespacesSupport | Beta, habilitada de forma predeterminada; llegó a GA en 1.36 |
| NFTablesProxyMode, MatchLabelKeysInPodAffinity, CRDValidationRatcheting | Ya eran GA en 1.33 |
| KubeletTracing, PodLifecycleSleepAction | GA; la segunda abarca la acción de pausa PreStop |
| JobPodReplacementPolicy, RecoverVolumeExpansionFailure | GA |
| StructuredAuthenticationConfiguration, AnonymousAuthConfigurableEndpoints | GA |
| NodeLogQuery | Sigue en beta; llegó a GA en 1.36 |

En estos ejemplos no hay una política de extracción de imágenes estándar `IfNotPresentOrNewer`; use la semántica compatible de `Always`, `IfNotPresent` o `Never` y revise por separado la inmutabilidad de las imágenes.

[Versión de Kubernetes 1.34](https://kubernetes.io/blog/2025/08/27/kubernetes-v1-34-release/) · [DRA](https://kubernetes.io/docs/concepts/scheduling-eviction/dynamic-resource-allocation/) · [Límites gp3 de EBS](https://docs.aws.amazon.com/ebs/latest/userguide/general-purpose.html) · [KYAML KEP-5295](https://github.com/kubernetes/enhancements/tree/master/keps/sig-cli/5295-kyaml) · [Registro de cambios de Kubernetes 1.37](https://github.com/kubernetes/kubernetes/blob/v1.37.0/CHANGELOG/CHANGELOG-1.37.md) · [MutatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/mutating-admission-policy/)

---

### 4.7 Kubernetes 1.35 «Timbernetes» (diciembre de 2025)

El anuncio del 17 de diciembre informa de **60 mejoras**, con **17 estables, 19 beta y 22 alfa** en el desglose del titular. Esas tres cifras suman 58; el desglose no detalla los otros dos elementos. Aquí se conservan los totales originales publicados, sin inventar otra categoría ni interpretarlos como mediciones de rendimiento.

![Diagrama del ciclo de vida de las mejoras de Kubernetes 1.35 «Timbernetes» por etapa de madurez, a lo largo de la ruta de promoción de alfa a beta y estable: 22 alfa, 19 beta y 17 estables (GA), de un total de 60, con Estable resaltado y funciones clave enumeradas por etapa.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-15.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-15.html)

#### Cambio de tamaño de recursos de contenedor en el lugar: GA

La trayectoria de la función es alfa en 1.27, beta en 1.33 y estable en 1.35. La versión alfa original no era simplemente «solo CPU hasta 1.33». GA estabiliza la API; no garantiza que todo cambio de tamaño de memoria, entorno de ejecución, política de nodo o aplicación evite interrupciones. Use las comprobaciones de UID/`resourceVersion` y los campos de estado actuales del ejemplo anterior de cambio de tamaño, y revise las limitaciones según la versión.

Una actualización normal de la plantilla de Deployment sigue activando su comportamiento de despliegue progresivo. No existe un «cambio de tamaño en el lugar mediante despliegue progresivo de Deployment» automático solo porque esta API de Pod haya llegado a GA. Cambiar el tamaño de un Pod administrado y modificar la plantilla de su controlador son acciones distintas. Los Pods de reemplazo usan la ruta de plantilla/admisión, así que coordine HPA, VPA, GitOps y cualquier redimensionador personalizado en vez de permitir que distintos propietarios de recursos compitan.

Este Deployment proporciona el destino `web-app`/`app` que usa el ejemplo anterior de VPA. Las imágenes y los valores de recursos siguen siendo datos que se deben revisar; la aplicación debe implementar realmente cualquier punto de conexión de Service, como el puerto 8080. No se probó ningún despliegue progresivo, cambio de tamaño ni disponibilidad del servicio en EKS.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-app
  namespace: version-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-app
  template:
    metadata:
      labels:
        app: web-app
    spec:
      containers:
      - name: app
        image: example.invalid/version-lab/app:reviewed
        resources:
          requests:
            cpu: 500m
            memory: 256Mi
          limits:
            cpu: '1'
            memory: 512Mi
        resizePolicy:
        - resourceName: cpu
          restartPolicy: NotRequired
        - resourceName: memory
          restartPolicy: RestartContainer
```

VPA tiene versiones independientes. `InPlaceOrRecreate` llegó a GA en VPA 1.6 y puede recrear Pods cuando fallan las actualizaciones en el lugar; `InPlace` es un modo alfa de VPA 1.7 que requiere su propia puerta. Que no haya desalojos no promete que las políticas de cambio de tamaño de todos los contenedores eviten reinicios ni que se puedan aplicar todas las recomendaciones. El ejemplo anterior sobre VPA actual documenta esos requisitos. Kubernetes 1.35 por sí solo no habilita el modo de VPA.

#### PreferSameNode trafficDistribution: GA

La función `PreferSameTrafficDistribution` se estabilizó en 1.35. `PreferSameNode` expresa una preferencia por puntos de conexión del nodo local cuando estén disponibles, con alternativa si no lo están; es distinto de la regla estricta `internalTrafficPolicy: Local`. Verifique la implementación real de Service, los puntos de conexión listos y la precedencia de las políticas de tráfico. No es un control universal del enrutamiento de ALB/NLB ni una garantía de cero tráfico entre zonas.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: prefer-same-node
  namespace: version-lab
spec:
  trafficDistribution: PreferSameNode
  selector:
    app: web-app
  ports:
  - port: 80
    targetPort: 8080
```

#### KYAML: beta, habilitado de forma predeterminada en kubectl

La habilitación beta/predeterminada de KYAML en 1.35 se refiere al formato de salida `-o kyaml`. No convierte todas las entradas del servidor de API en un nuevo analizador estricto, no advierte sobre todos los anclajes YAML ni requiere un caso de soporte de EKS para cambiar una puerta de funciones del servidor. El ejemplo de formato local anterior y las comprobaciones nativas de 1.36.2 muestran el comportamiento real. KYAML se estabiliza en 1.37, no en 1.36.

#### Programación nativa de grupos: alfa, KEP-4671

Kubernetes 1.35 introdujo conceptos de programación nativa con reconocimiento de cargas de trabajo/grupos. Siguen en alfa en 1.36 y requieren la habilitación apropiada de la API y del scheduler con `GenericWorkload`/`GangScheduling`. Las preguntas frecuentes de EKS sobre versiones indican que las funciones alfa no son compatibles; una puerta en un nodo autoadministrado no puede habilitar una API del plano de control de EKS que no esté disponible.

Lo siguiente es un **ejemplo de esquema `v1alpha2` de 1.36 para un entorno experimental upstream**, no el esquema anterior de 1.35 ni una receta GA para EKS. Usa `spec.schedulingPolicy.gang.minCount` y `spec.schedulingGroup.podGroupName` del Pod. Los campos anteriores `minMember`/`scheduleTimeoutSeconds` y una etiqueta/`schedulingGate` de Pod por sí solos no definen esta API nativa. Los CRD PodGroup de terceros tienen sus propios contratos.

```yaml
apiVersion: scheduling.k8s.io/v1alpha2
kind: PodGroup
metadata:
  name: experimental-training
  namespace: version-lab
spec:
  schedulingPolicy:
    gang:
      minCount: 8
```

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: experimental-training
  namespace: version-lab
spec:
  completionMode: Indexed
  completions: 8
  parallelism: 8
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      schedulingGroup:
        podGroupName: experimental-training
      containers:
      - name: worker
        image: example.invalid/version-lab/worker:reviewed
        resources:
          requests:
            cpu: 100m
            memory: 64Mi
          limits:
            cpu: '1'
            memory: 256Mi
```

El tamaño mínimo del grupo y el paralelismo/finalización del Job son todos ocho. Es una ilustración de grupo independiente: un propietario/controlador debe administrar el ciclo de vida del grupo y mantener estable su asociación mientras se programan los Pods. Una decisión de programación no garantiza el inicio simultáneo de los procesos, la preparación, el éxito del cálculo distribuido ni la ausencia de todos los interbloqueos. La aplicación sigue necesitando barreras, lógica de tiempo de espera/recuperación y capacidad compatible. Estos objetos solo se validaron contra el esquema; no se ejecutó ningún experimento de ubicación de grupo.

#### Consideraciones seleccionadas de versión y actualización

| Tema | Interpretación correcta |
|---|---|
| JobManagedBy | GA en 1.35 |
| ImageVolume | Beta, ahora habilitada de forma predeterminada; llegó a GA en 1.36 |
| PodLevelResources | Sigue en beta tras su promoción a beta en 1.34 |
| UserNamespacesSupport | Sigue en beta; llegó a GA en 1.36 |
| ContextualLogging | Sigue en beta; no llegó a GA en 1.35 |
| CRDValidationRatcheting | Ya era GA en 1.33 |
| NodeInclusionPolicyInPodTopologySpread | Ya era GA en 1.33 |
| RecoverVolumeExpansionFailure / puntos de conexión anónimos configurables | Ya eran GA en 1.34 |

Para las actualizaciones de nodos, compruebe los requisitos de cgroup/entorno de ejecución en vez de suponer que «GA significa seguro para producción». Las notas de EKS 1.35 describen la negativa predeterminada del kubelet a usar cgroup v1 y casos específicos del proveedor, como Fargate; no edite la configuración de hosts de Fargate administrados. Kubernetes 1.35 es la última versión que admite containerd 1.x según esa orientación, y se eliminó la marca del kubelet `--pod-infra-container-image`. Use los procedimientos actuales de nodos/AMI de EKS y el capítulo de actualizaciones; no invalide a ciegas las marcas de arranque.

[Versión de Kubernetes 1.35](https://kubernetes.io/blog/2025/12/17/kubernetes-v1-35-release/) · [Puertas de funciones de 1.36 con versión](https://github.com/kubernetes/kubernetes/blob/v1.36.2/pkg/features/kube_features.go) · [Esquema de API de Kubernetes 1.36.2](https://github.com/kubernetes/kubernetes/blob/v1.36.2/api/openapi-spec/swagger.json) · [Notas de versión de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions-standard.html)

---

### 4.8 Kubernetes 1.36 «Haru» (abril de 2026)

El anuncio del 22 de abril informa de **70 mejoras**, incluidas **18 estables, 25 beta y 25 alfa** en el desglose por madurez. Los tres grupos suman 68; el capítulo original usaba incorrectamente ese subtotal como total de la versión. La disponibilidad en EKS se registra por separado en el calendario de compatibilidad.

<!-- Parent repair: release total is70, not68; verify stage/default/provider labels before restoring.
![Kubernetes 1.36 "Haru" enhancement breakdown: 68 enhancements split by maturity stage into 25 Alpha, 25 Beta, and 18 Stable (GA), with Stable highlighted and EKS 1.36 availability across all regions including GovCloud (US).](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-17.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-17.html)
-->

#### MutatingAdmissionPolicy: GA

Los recursos estables de MAP son `MutatingAdmissionPolicy` y `MutatingAdmissionPolicyBinding` en `admissionregistration.k8s.io/v1`. CEL dentro del proceso evita un webhook independiente para las mutaciones compatibles, pero no elimina los fallos de políticas, los límites de costo, el orden ni las consideraciones de reinvocación. El determinismo no garantiza idempotencia universal.

El ejemplo de política de cambio de tamaño siguiente es explícitamente optativo. Agrega valores predeterminados solo a los contenedores que no tienen un `resizePolicy` poblado y conserva las políticas explícitas existentes. CEL de Kubernetes admite `indexOf()`; la expresión original era válida, pero sobrescribía las políticas existentes. Una prueba con compilador/parcheador nativo de Kubernetes 1.36.2 verificó tanto el comportamiento original como esta corrección. `resizePolicy` es una lista atómica, por lo que el parcheador ApplyConfiguration rechaza la modificación de ese campo; JSONPatch es adecuado en este caso. En esta implementación, un fallo de `test` de JSONPatch dentro de MAP se trata como operación sin efecto, no como una denegación automática de admisión.

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingAdmissionPolicy
metadata:
  name: inject-resizepolicy
spec:
  failurePolicy: Fail
  reinvocationPolicy: Never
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
  - name: only-resize-enabled
    expression: has(object.metadata.annotations) && ("resize.example.com/enabled"
      in object.metadata.annotations) && object.metadata.annotations["resize.example.com/enabled"]
      == "true"
  mutations:
  - patchType: JSONPatch
    jsonPatch:
      expression: "object.spec.containers.filter(c, !has(c.resizePolicy)).map(c, JSONPatch{\n\
        \  op: \"add\",\n  path: \"/spec/containers/\" + string(object.spec.containers.indexOf(c))\
        \ + \"/resizePolicy\",\n  value: [\n    {\"resourceName\": \"cpu\",    \"\
        restartPolicy\": \"NotRequired\"},\n    {\"resourceName\": \"memory\", \"\
        restartPolicy\": \"RestartContainer\"}\n  ]\n})"
---
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingAdmissionPolicyBinding
metadata:
  name: inject-resizepolicy-binding
spec:
  policyName: inject-resizepolicy
  matchResources:
    namespaceSelector:
      matchLabels:
        map-demo: 'true'
```

Etiquete con este binding solo espacios de nombres de prueba propios. `failurePolicy: Fail` aún puede rechazar la creación de Pods coincidentes si falla la evaluación. Verifique que la política esté lista, pruebe casos negativos y valide toda la cadena de admisión antes de habilitarla para cargas de trabajo; una espera fija tras crear la política no garantiza que esté lista. Observar un campo inyectado por sí solo no permite identificar qué componente de admisión lo produjo.

#### Cambio de tamaño en el lugar y presupuestos del Pod

El cambio de tamaño por contenedor ya llegó a GA en 1.35. La función independiente `InPlacePodLevelResourcesVerticalScaling` pasa a beta/habilitada de forma predeterminada en 1.36, junto con la función todavía beta PodLevelResources. Los presupuestos de nivel de Pod y los límites de contenedor requieren comprobaciones de contabilidad y política distintas. El redimensionador prototipo de reducción de CPU que aparece abajo no administra este ejemplo, que rechaza deliberadamente los presupuestos de nivel de Pod.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-budget-example
  namespace: version-lab
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  resources:
    requests:
      cpu: '2'
      memory: 4Gi
    limits:
      cpu: '4'
      memory: 8Gi
  containers:
  - name: app
    image: example.invalid/version-lab/app:reviewed
    resources:
      requests:
        cpu: '1'
        memory: 2Gi
  - name: helper
    image: example.invalid/version-lab/helper:reviewed
    resources:
      requests:
        cpu: 500m
        memory: 512Mi
```

Las mejoras de los checkpoints de CPUManager no demuestran que todas las cargas de trabajo con CPUManager/MemoryManager estáticos puedan cambiar de tamaño o conservar una ubicación NUMA específica. Esas rutas tienen requisitos de función/compatibilidad independientes. `NotRequired` evita un reinicio exigido por la política, no todas las interrupciones posibles. Con `RestartContainer`, un cambio de recursos solicita un reinicio; con `NotRequired`, la reducción de memoria es de mejor esfuerzo y puede bloquearse o competir con un OOM. Supervise los recursos reales del contenedor y el comportamiento de la aplicación.

#### Espacios de nombres de usuario, autorización del kubelet y estado de dispositivos

UserNamespacesSupport llega a GA en **1.36**; su puerta sigue presente y bloqueada en el código fuente publicado de 1.36.2. Los Pods se suscriben mediante `hostUsers: false`, con requisitos de compatibilidad del kernel/sistema de archivos/entorno de ejecución. La reasignación de UID es una defensa en profundidad, no una prueba de que toda vulnerabilidad de escape sea inocua ni de que las aplicaciones no necesiten cambios.

KubeletFineGrainedAuthz también llega a GA. Agrega comprobaciones más detalladas para `/pods`, `/runningPods`, `/configz` y `/healthz` antes de la alternativa general `nodes/proxy`. `/metrics`, `/stats` y `/logs` ya tienen distinciones propias de subrecursos. No lo confunda con las reglas del autorizador Node que rigen el acceso del kubelet al servidor de API; revise los permisos reales de quien llama y evite el acceso amplio a `proxy` cuando baste un acceso más acotado.

ResourceHealthStatus pasa a beta en 1.36 y puede informar del estado de salud por dispositivo para complementos de dispositivos y DRA. Inspeccione `status.containerStatuses[].allocatedResourcesStatus`; en cambio, `status.resourceClaimStatuses` establece correspondencias entre referencias de reclamación y nombres generados. Un estado ausente, Unknown o Unhealthy necesita correlación con el controlador/nodo/aplicación y por sí solo no demuestra la causa raíz ni autoriza el reinicio del dispositivo.

```bash
# Read-only per-container resource health; no device reset or Pod deletion.
set -euo pipefail
: "${KUBE_CONTEXT:?}"; : "${NAMESPACE:?}"; : "${POD_NAME:?}"
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s -n "$NAMESPACE" get pod "$POD_NAME" -o json |
  jq '{uid:.metadata.uid,containers:[.status.containerStatuses[]? |
       {name,allocatedResourcesStatus}]}'
```

LegacyServiceAccountTokenCleanUp ya llegó a GA en **1.30**; no es una nueva promoción a GA de 1.36. La limpieza distingue los Secrets de token heredados generados automáticamente mediante las referencias de ServiceAccount y otras condiciones de uso/montaje. El intervalo predeterminado de inactividad es de un año antes de invalidarlos, con más tiempo de inactividad antes de su eliminación. No significa que se eliminen todos los tokens antiguos o creados manualmente. Prefiera los tokens TokenRequest de duración limitada; nunca imprima valores de tokens como atajo de auditoría.

#### SELinux, red y otros cambios de compatibilidad

Las definiciones de puertas de la versión 1.36.2 publicada distinguen **SELinuxMountReadWriteOncePod** y **SELinuxChangePolicy** (GA) de **SELinuxMount** (que sigue en beta y deshabilitada de forma predeterminada). Parte de la documentación resumida lo describe de forma más amplia. Compruebe la configuración real del nodo y del proveedor, la compatibilidad de CSI y los patrones de uso compartido de volúmenes, en lugar de afirmar que ahora todos los volúmenes usan el mismo comportamiento de etiqueta de montaje. Los volúmenes compartidos con diferentes etiquetas SELinux pueden requerir una revisión explícita.

`StrictIPCIDRValidation` pasa a beta/habilitada de forma predeterminada en 1.36. Use valores IP/CIDR canónicos al crear o cambiar campos integrados sometidos a comprobación; los valores existentes almacenados pueden usar la compatibilidad de validación ratcheting, y esto no normaliza automáticamente todos los CRD. El controlador de volumen `gitRepo` queda deshabilitado permanentemente en 1.36 aunque el esquema de API aún acepte el campo: el kubelet se niega a ejecutar esos volúmenes. Migre el patrón de carga de trabajo antes de actualizar.

`externalIPs` de Service queda obsoleto en 1.36; el objetivo de eliminación publicado es un plan futuro, no una eliminación en esta versión. El código upstream 1.36.2 aún contiene y crea el proxy IPVS. La redacción del resumen de versiones de AWS sobre la eliminación entra en conflicto con ese código upstream; no la convierta en una afirmación de eliminación upstream universal ni suponga que una imagen de complemento EKS específica sigue siendo compatible. Compruebe por separado el complemento EKS seleccionado y la ruta de migración. Aquí no se probó ningún entorno de ejecución IPVS de EKS.

ImageVolume y NodeLogQuery son GA en 1.36. Los dispositivos particionables DRA, la capacidad consumible y las condiciones de vinculación de dispositivos tienen sus propias puertas beta. KYAML sigue siendo una función beta de kubectl en 1.36 (se estabiliza en 1.37), mientras que GenericWorkload/GangScheduling siguen en alfa en 1.36. No vuelva a etiquetar como nuevas promociones de 1.36 las funciones que ya habían llegado a GA.

#### Prototipo de reducción de CPU sensible a fases

Una aplicación con mucha carga de inicio puede beneficiarse de una asignación de CPU distinta en estado estable, pero el límite mínimo correcto debe medirse para esa aplicación. `Running` de Kubernetes no indica que el calentamiento haya finalizado. El siguiente **controlador experimental que no se ha ejecutado en un clúster** usa por defecto una señal real de startupProbe y un contrato acotado solo a CPU. No es un controlador listo para producción ni una garantía de disponibilidad.

Sus entradas obligatorias son un `WATCH_NAMESPACE` y un `MIN_STEADY_CPU` positivo revisado. Vigila solo los Pods etiquetados con `resize.example.com/managed=true` en ese espacio de nombres y también requiere la anotación optativa. La selección por etiqueta/anotación no es un límite de autorización; se debe confiar en quienes escriben cargas de trabajo en ese espacio de nombres. El ejemplo solo acepta Pods Linux seleccionados explícitamente, de nivel de contenedor y Guaranteed, cuyas solicitudes de CPU y memoria sean iguales a sus límites para contenedores app/init. Rechaza cambios de memoria, aumentos de tamaño, objetivos no válidos, políticas de reinicio de CPU no compatibles, cambios de tamaño pendientes y recursos observados no reconocidos/desiguales.

StartupProbePassed requiere una startupProbe real y `started=true` para todos los objetivos. Ready y Delay son alternativas explícitas; Ready requiere una señal significativa de preparación, mientras que Delay es solo un temporizador y no demuestra que el calentamiento haya terminado. El intervalo de resincronización de 30 segundos y la latencia de API/reconciliación implican que ninguna de estas opciones garantiza una hora exacta.

Use dependencias compatibles (en la auditoría se usaron Go 1.27.1 y las bibliotecas Kubernetes v0.36.2):

```text
module example.com/pod-resizer

go 1.26.0

require (
    k8s.io/api v0.36.2
    k8s.io/apimachinery v0.36.2
    k8s.io/client-go v0.36.2
)
```

```go
// Experimental CPU-downscale controller for Kubernetes 1.36.
// Not a production-readiness or zero-downtime guarantee.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"

	corev1 "k8s.io/api/core/v1"
	apierrors "k8s.io/apimachinery/pkg/api/errors"
	"k8s.io/apimachinery/pkg/api/resource"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/types"
	"k8s.io/apimachinery/pkg/util/validation"
	"k8s.io/client-go/informers"
	"k8s.io/client-go/kubernetes"
	"k8s.io/client-go/rest"
	"k8s.io/client-go/tools/cache"
	"k8s.io/client-go/util/workqueue"
)

const (
	managedLabel = "resize.example.com/managed"
	annEnabled   = "resize.example.com/enabled"
	annTrigger   = "resize.example.com/trigger"
	annDelay     = "resize.example.com/delay-seconds"
	annSteady    = "resize.example.com/steady-resources"
)

type config struct {
	namespace string
	minCPU    resource.Quantity
}

type resourceValues struct {
	Requests map[string]string `json:"requests"`
	Limits   map[string]string `json:"limits"`
}

type patchOperation struct {
	Op    string `json:"op"`
	Path  string `json:"path"`
	Value any    `json:"value"`
}

func main() {
	namespace := os.Getenv("WATCH_NAMESPACE")
	minCPU, err := resource.ParseQuantity(os.Getenv("MIN_STEADY_CPU"))
	if len(validation.IsDNS1123Label(namespace)) != 0 || err != nil || minCPU.Sign() <= 0 {
		log.Fatal("Set one valid WATCH_NAMESPACE and a reviewed positive MIN_STEADY_CPU")
	}
	cfg := config{namespace: namespace, minCPU: minCPU}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	clientConfig, err := rest.InClusterConfig()
	if err != nil {
		log.Fatal("In-cluster client configuration unavailable")
	}
	clientConfig.QPS, clientConfig.Burst = 5, 10
	client, err := kubernetes.NewForConfig(clientConfig)
	if err != nil {
		log.Fatal("Client initialization failed")
	}
	factory := informers.NewSharedInformerFactoryWithOptions(client, 30*time.Second,
		informers.WithNamespace(namespace),
		informers.WithTweakListOptions(func(options *metav1.ListOptions) {
			options.LabelSelector = managedLabel + "=true"
		}))
	informer := factory.Core().V1().Pods().Informer()
	queue := workqueue.NewTypedRateLimitingQueue(workqueue.DefaultTypedControllerRateLimiter[string]())
	enqueue := func(obj any) {
		key, err := cache.MetaNamespaceKeyFunc(obj)
		if err == nil {
			queue.Add(key)
		}
	}
	_, err = informer.AddEventHandler(cache.ResourceEventHandlerFuncs{
		AddFunc: enqueue, UpdateFunc: func(_, current any) { enqueue(current) },
	})
	if err != nil {
		log.Fatal("Informer handler registration failed")
	}
	factory.Start(ctx.Done())
	if !cache.WaitForCacheSync(ctx.Done(), informer.HasSynced) {
		queue.ShutDown()
		return
	}
	log.Printf("Cache synchronized; watching one namespace: %s", namespace)
	var workers sync.WaitGroup
	workers.Add(1)
	go func() {
		defer workers.Done()
		for {
			key, shutdown := queue.Get()
			if shutdown {
				return
			}
			obj, exists, err := informer.GetIndexer().GetByKey(key)
			if err == nil && exists {
				pod, ok := obj.(*corev1.Pod)
				if ok {
					err = requestResize(ctx, client, pod, cfg, time.Now())
				}
			}
			if err != nil && ctx.Err() == nil && queue.NumRequeues(key) < 5 {
				queue.AddRateLimited(key)
			} else {
				queue.Forget(key)
				if err != nil {
					log.Printf("Request failed for %s (%s); later events/resync may retry", key, apierrors.ReasonForError(err))
				}
			}
			queue.Done(key)
		}
	}()
	<-ctx.Done()
	queue.ShutDown()
	workers.Wait()
}

func requestResize(ctx context.Context, client kubernetes.Interface, pod *corev1.Pod, cfg config, now time.Time) error {
	patch, err := buildResizePatch(pod, cfg, now)
	if err != nil {
		// Do not log annotation values, credentials or entire Pod objects.
		log.Printf("Configuration needs review for %s/%s: %v", pod.Namespace, pod.Name, err)
		return nil // Retry only on a later event/resync, not a tight error loop.
	}
	if len(patch) == 0 {
		return nil
	}
	requestCtx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()
	_, err = client.CoreV1().Pods(pod.Namespace).Patch(requestCtx, pod.Name,
		types.JSONPatchType, patch, metav1.PatchOptions{}, "resize")
	if err == nil {
		log.Printf("RESIZE_REQUESTED %s/%s uid=%s; verify kubelet status separately",
			pod.Namespace, pod.Name, pod.UID)
	}
	return err
}

func buildResizePatch(pod *corev1.Pod, cfg config, now time.Time) ([]byte, error) {
	if pod == nil || pod.Namespace != cfg.namespace || pod.Labels[managedLabel] != "true" ||
		pod.Annotations[annEnabled] != "true" || pod.DeletionTimestamp != nil ||
		pod.Status.Phase != corev1.PodRunning {
		return nil, nil
	}
	if pod.UID == "" || pod.ResourceVersion == "" {
		return nil, errors.New("missing Pod identity/version")
	}
	// This prototype deliberately handles only container-level Guaranteed Linux Pods.
	if pod.Spec.OS == nil || pod.Spec.OS.Name != corev1.Linux ||
		pod.Spec.NodeSelector[corev1.LabelOSStable] != "linux" ||
		pod.Spec.Resources != nil || pod.Status.QOSClass != corev1.PodQOSGuaranteed {
		return nil, errors.New("prototype requires declared Linux, container-level Guaranteed resources")
	}
	for _, c := range append(append([]corev1.Container{}, pod.Spec.Containers...), pod.Spec.InitContainers...) {
		for _, name := range []corev1.ResourceName{corev1.ResourceCPU, corev1.ResourceMemory} {
			request, hasRequest := c.Resources.Requests[name]
			limit, hasLimit := c.Resources.Limits[name]
			if !hasRequest || !hasLimit || request.Sign() <= 0 || request.Cmp(limit) != 0 {
				return nil, errors.New("all app/init resources must satisfy the Guaranteed contract")
			}
		}
	}
	if pod.Status.ObservedGeneration < pod.Generation {
		return nil, nil
	}
	for _, condition := range pod.Status.Conditions {
		if condition.Status == corev1.ConditionTrue &&
			(condition.Type == corev1.PodResizePending || condition.Type == corev1.PodResizeInProgress) {
			return nil, nil
		}
	}
	raw := pod.Annotations[annSteady]
	if len(raw) == 0 || len(raw) > 4096 {
		return nil, errors.New("missing or oversized steady-resources annotation")
	}
	var desired map[string]resourceValues
	decoder := json.NewDecoder(strings.NewReader(raw))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&desired); err != nil {
		return nil, errors.New("invalid steady-resources JSON shape")
	}
	if err := decoder.Decode(new(any)); err != io.EOF || len(desired) == 0 {
		return nil, errors.New("expected one nonempty steady-resources object")
	}
	trigger := pod.Annotations[annTrigger]
	if trigger == "" {
		trigger = "StartupProbePassed"
	}
	delay := 0
	switch trigger {
	case "StartupProbePassed", "Ready":
	case "Delay":
		var err error
		delay, err = strconv.Atoi(pod.Annotations[annDelay])
		if err != nil || delay < 1 || delay > 3600 {
			return nil, errors.New("Delay requires an integer from1 to3600 seconds")
		}
	default:
		return nil, errors.New("unknown trigger")
	}
	podReady := false
	for _, condition := range pod.Status.Conditions {
		if condition.Type == corev1.PodReady && condition.Status == corev1.ConditionTrue {
			podReady = true
		}
	}
	statuses := make(map[string]corev1.ContainerStatus, len(pod.Status.ContainerStatuses))
	for _, status := range pod.Status.ContainerStatuses {
		statuses[status.Name] = status
	}
	ops := []patchOperation{
		{Op: "test", Path: "/metadata/uid", Value: string(pod.UID)},
		{Op: "test", Path: "/metadata/resourceVersion", Value: pod.ResourceVersion},
	}
	matched := 0
	for i, container := range pod.Spec.Containers {
		values, selected := desired[container.Name]
		if !selected {
			continue
		}
		matched++
		if len(values.Requests) != 1 || len(values.Limits) != 1 ||
			values.Requests["cpu"] == "" || values.Limits["cpu"] == "" {
			return nil, errors.New("only explicit CPU request and limit are supported")
		}
		request, errRequest := resource.ParseQuantity(values.Requests["cpu"])
		limit, errLimit := resource.ParseQuantity(values.Limits["cpu"])
		current := container.Resources.Requests[corev1.ResourceCPU]
		if errRequest != nil || errLimit != nil || request.Sign() <= 0 ||
			request.Cmp(limit) != 0 || request.Cmp(cfg.minCPU) < 0 || request.Cmp(current) > 0 {
			return nil, errors.New("CPU target must be equal, positive, above the floor and no larger than current")
		}
		for _, policy := range container.ResizePolicy {
			if policy.ResourceName == corev1.ResourceCPU && policy.RestartPolicy == corev1.RestartContainer {
				return nil, errors.New("CPU restart policy is incompatible with this prototype")
			}
		}
		status, exists := statuses[container.Name]
		if !exists || status.State.Running == nil || status.Resources == nil {
			return nil, nil
		}
		observedRequest, rqOK := status.Resources.Requests[corev1.ResourceCPU]
		observedLimit, lmOK := status.Resources.Limits[corev1.ResourceCPU]
		if !rqOK || !lmOK || observedRequest.Cmp(current) != 0 || observedLimit.Cmp(current) != 0 {
			return nil, nil
		}
		switch trigger {
		case "StartupProbePassed":
			if container.StartupProbe == nil {
				return nil, errors.New("StartupProbePassed requires a real startupProbe on every target")
			}
			if status.Started == nil || !*status.Started {
				return nil, nil
			}
		case "Ready":
			if !podReady {
				return nil, nil
			}
		case "Delay":
			if status.State.Running.StartedAt.IsZero() ||
				now.Sub(status.State.Running.StartedAt.Time) < time.Duration(delay)*time.Second {
				return nil, nil
			}
		}
		if request.Cmp(current) == 0 {
			continue
		}
		base := fmt.Sprintf("/spec/containers/%d", i)
		ops = append(ops,
			patchOperation{Op: "test", Path: base + "/name", Value: container.Name},
			patchOperation{Op: "replace", Path: base + "/resources/requests/cpu", Value: request.String()},
			patchOperation{Op: "replace", Path: base + "/resources/limits/cpu", Value: request.String()})
	}
	if matched != len(desired) {
		return nil, errors.New("steady-resources contains an unknown regular container")
	}
	if len(ops) == 2 {
		return nil, nil
	}
	return json.Marshal(ops)
}
```

Una solicitud PATCH correcta se registra como `RESIZE_REQUESTED`; no se marca como completada. Las pruebas de UID/`resourceVersion` rechazan un nombre obsoleto o un objeto modificado. Una cola de trabajo limita los reintentos, gestiona la cancelación y evita el antiguo mapa de UID procesados que crecía sin límite. El prototipo no restaura la CPU de inicio para un reinicio del contenedor dentro de un Pod existente, no coordina con otro escritor HPA/VPA/GitOps, no implementa empaquetado del despliegue/política de disponibilidad/alta disponibilidad ni demuestra los SLO de la aplicación. Distintos controladores de carga de trabajo pueden crear Pods aptos, pero su comportamiento de actualización progresiva/sustitución/almacenamiento sigue requiriendo pruebas de integración.

El ServiceAccount tiene permisos de lectura de Pods con ámbito de espacio de nombres y solo acceso de escritura al subrecurso `resize`; no tiene permiso general para aplicar parches a Pods ni para leer Secrets. Prepare el espacio de nombres/las etiquetas existentes, cree y revise la imagen del controlador, ejecútelo con este ServiceAccount y establezca las dos variables de entorno requeridas. El límite de demostración `50m` es ilustrativo, no una recomendación genérica para producción.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: version-lab
  labels:
    map-demo: 'true'
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-resizer
  namespace: version-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-resizer
  namespace: version-lab
rules:
- apiGroups:
  - ''
  resources:
  - pods
  verbs:
  - get
  - list
  - watch
- apiGroups:
  - ''
  resources:
  - pods/resize
  verbs:
  - patch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-resizer
  namespace: version-lab
subjects:
- kind: ServiceAccount
  name: pod-resizer
  namespace: version-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-resizer
```

La carga de trabajo siguiente se ajusta al contrato del controlador. Simula el calentamiento mediante `sleep`, no mediante trabajo de CPU real, y conserva las entradas históricas de demostración 200m→50m/64Mi. Revise y fije la imagen antes de usarla. El proceso de inicio crea el archivo de preparación; la probe solo lo comprueba. Esto corrige la probe original, que dormía ocho segundos pese a tener un tiempo de espera predeterminado de un segundo y dependía de un archivo que el proceso principal nunca creaba.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: phase-aware-demo
  namespace: version-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: phase-aware-demo
  template:
    metadata:
      labels:
        app: phase-aware-demo
        resize.example.com/managed: 'true'
      annotations:
        resize.example.com/enabled: 'true'
        resize.example.com/trigger: StartupProbePassed
        resize.example.com/steady-resources: '{"app":{"requests":{"cpu":"50m"},"limits":{"cpu":"50m"}}}'
    spec:
      os:
        name: linux
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      containers:
      - name: app
        image: busybox:1.36
        command:
        - sh
        - -ec
        - 'echo ''starting illustrative warmup''

          sleep 10

          touch "$READY_FILE"

          echo ''readiness file created''

          exec sleep 86400'
        env:
        - name: READY_FILE
          value: /tmp/ready
        resizePolicy:
        - resourceName: cpu
          restartPolicy: NotRequired
        - resourceName: memory
          restartPolicy: RestartContainer
        resources:
          requests:
            cpu: 200m
            memory: 64Mi
          limits:
            cpu: 200m
            memory: 64Mi
        startupProbe:
          exec:
            command:
            - sh
            - -ec
            - test -f "$READY_FILE"
          initialDelaySeconds: 1
          periodSeconds: 2
          timeoutSeconds: 1
          failureThreshold: 30
```

```bash
# Read-only observation for the owned example.
set -euo pipefail
: "${KUBE_CONTEXT:?}"
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s -n version-lab \
  get pods -l app=phase-aware-demo -o json | jq '.items[] | {
    name:.metadata.name,uid:.metadata.uid,generation:.metadata.generation,
    observedGeneration:.status.observedGeneration,qosClass:.status.qosClass,
    desired:[.spec.containers[] | {name,resources}],
    reported:[.status.containerStatuses[]? | {name,started,ready,resources,restartCount,containerID}],
    conditions:.status.conditions
  }'
```

La auditoría local ejecutó 50 pruebas unitarias simples con el comportamiento simulado de Kubernetes/RFC6902, además de pruebas de esquema y de la probe en el shell del host. No ejecutó el bucle del informer contra EKS, no lanzó BusyBox, no midió el tiempo de calentamiento ni validó el rendimiento del cgroup/la aplicación. VPA 1.7 también ofrece la función alfa CPUStartupBoost, pero su activador es Pod Ready más una duración opcional, no este contrato StartupProbePassed; tiene sus propias marcas y compromisos operativos.

#### Instantáneas de EKS notificadas originalmente: procedencia no verificada

El capítulo anterior afirmaba que se había usado EKS 1.36.1, containerd 2.2.3, AL2023, cgroup v2 y arm64/Graviton. No se proporcionaron artefactos de ejecución sin procesar ni fuentes. Las tablas y líneas de registro originales que siguen se conservan como **resultados informados no verificados**, no como nuevas ejecuciones, resultados del controlador actual ni pruebas independientes de cero tiempo de inactividad. Las dos tablas de MAP repiten la afirmación original y no constituyen dos mediciones independientes.

| Caso | Anotación | resizePolicy inyectada | Resultado |
|------|-----------|------------------------|--------|
| with-annotation | presente | `[{cpu:NotRequired},{memory:RestartContainer}]` | ✅ inyectada (sin webhook) |
| without-annotation | ausente | `[]` (ninguna) | ✅ no inyectada (matchCondition funcionó) |

```text
2026/06/28 09:12:03 pod-resizer starting; watching pods annotated resize.example.com/enabled=true
2026/06/28 09:12:03 informer cache synced; ready
2026/06/28 09:12:41 RESIZED resize-demo/busybox-resize-demo-7f8b9c6d4-k2xnm [ReplicaSet] trigger=StartupProbePassed patch={"spec":{"containers":[{"name":"busybox","resources":{"limits":{"cpu":"50m"},"requests":{"cpu":"50m"}}}]}}
2026/06/28 09:12:41 RESIZED resize-demo/busybox-resize-demo-7f8b9c6d4-p9wvj [ReplicaSet] trigger=StartupProbePassed patch={"spec":{"containers":[{"name":"busybox","resources":{"limits":{"cpu":"50m"},"requests":{"cpu":"50m"}}}]}}
2026/06/28 09:13:05 RESIZED resize-demo/busybox-resize-ds-xq7zt [DaemonSet] trigger=StartupProbePassed patch={"spec":{"containers":[{"name":"busybox","resources":{"limits":{"cpu":"50m"},"requests":{"cpu":"50m"}}}]}}
2026/06/28 09:13:22 RESIZED resize-demo/busybox-resize-sts-0 [StatefulSet] trigger=StartupProbePassed patch={"spec":{"containers":[{"name":"busybox","resources":{"limits":{"cpu":"50m"},"requests":{"cpu":"50m"}}}]}}
```

| Carga de trabajo | QoS | CPU (solicitud/límite) | restartCount | containerID |
|----------|-----|---------------|--------------|-------------|
| Deployment (x2) | Guaranteed -> **Guaranteed** | 200m -> **50m** | 0 -> **0** | **Idéntico** |
| DaemonSet | Guaranteed -> **Guaranteed** | 200m -> **50m** | 0 -> **0** | **Idéntico** |
| StatefulSet | Guaranteed -> **Guaranteed** | 200m -> **50m** | 0 -> **0** | **Idéntico** |

| Caso | Anotación presente | resizePolicy inyectada | Veredicto |
|------|-------------------|----------------------|---------|
| with-annotation | Sí | `[{cpu:NotRequired},{memory:RestartContainer}]` | Inyectada (no se necesitó webhook) |
| without-annotation | No | `[]` (ninguna) | No inyectada (matchCondition funciona) |

El antiguo registro `RESIZED` se emitía después de que el PATCH de la API tuviera éxito. Un `containerID`/`restartCount` estable y un cambio de especificación deseada no demuestran por sí solos la aplicación en el cgroup, la latencia de la aplicación ni la ausencia de solicitudes descartadas. La verificación requiere UID y ventanas de tiempo de Pod coincidentes, los recursos/generación reales informados por el kubelet y observaciones adecuadas del entorno de ejecución/la aplicación. Ningún valor numérico histórico se elevó a una versión nueva de Kubernetes ni se presentó como una medición nueva.

[Versión de Kubernetes 1.36](https://kubernetes.io/blog/2026/04/22/kubernetes-v1-36-release/) · [Definiciones de funciones de 1.36.2](https://github.com/kubernetes/kubernetes/blob/v1.36.2/pkg/features/kube_features.go) · [Autorización del kubelet](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-authn-authz/) · [Administración de ServiceAccount](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/) · [Contexto de seguridad SELinux](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) · [Ruta de selección IPVS publicada](https://github.com/kubernetes/kubernetes/blob/v1.36.2/cmd/kube-proxy/app/server_linux.go) · [Funciones de VPA 1.7.1](https://github.com/kubernetes/autoscaler/blob/vertical-pod-autoscaler-1.7.1/vertical-pod-autoscaler/docs/features.md)

---

<span id="5-key-feature-graduation-timeline"></span>

## 5. Cronología de promoción de funciones clave

Esta tabla resume el historial upstream seleccionado **hasta Kubernetes 1.36**, principalmente a partir de las definiciones de puertas publicadas de 1.36.2 y el historial oficial de puertas eliminadas. «Beta» significa la primera versión beta, no necesariamente que se habilitara de forma predeterminada. Un guion no promete un hito futuro. La disponibilidad de la API y los requisitos previos del entorno de ejecución/controlador y la compatibilidad de EKS siguen requiriendo comprobaciones independientes.

| Función | Primera versión alfa | Primera versión beta | Estable en 1.36 |
|---|---|---|---|
| Sidecar containers | 1.28 | 1.29 | 1.33 |
| Container in-place resize | 1.27 | 1.33 | 1.35 |
| Pod scheduling readiness | 1.26 | 1.27 | 1.30 |
| Job success policy | 1.30 | 1.31 | 1.33 |
| Pod-level resources | 1.32 | 1.34 | - |
| ValidatingAdmissionPolicy | 1.26 | 1.28 | 1.30 |
| MutatingAdmissionPolicy | 1.32 | 1.34 | 1.36 |
| Structured authorization | 1.29 | 1.30 | 1.32 |
| AppArmor native fields | - | 1.30 | 1.31 |
| User namespaces | 1.25 | 1.30 | 1.36 |
| ServiceCIDR/IPAddress | 1.27 | 1.31 | 1.33 |
| Topology-aware hints | 1.21 | 1.23 | 1.33 |
| nftables proxy | 1.29 | 1.31 | 1.33 |
| Service traffic distribution | 1.30 | 1.31 | 1.33 |
| Same-node/zone preferences | 1.33 | 1.34 | 1.35 |
| ReadWriteOncePod | 1.22 | 1.27 | 1.29 |
| VolumeAttributesClass | 1.29 | 1.31 | 1.34 |
| PV last phase transition | 1.28 | 1.29 | 1.31 |
| Volume expansion recovery | 1.23 | 1.32 | 1.34 |
| Gang scheduling | 1.35 | - | - |
| Minimum topology domains | 1.24 | 1.25 | 1.30 |
| DRA core | 1.26 | 1.32 | 1.34 |
| HPA container metrics | 1.20 | 1.27 | 1.30 |
| Image volumes | 1.31 | 1.33 | 1.36 |
| Node log query | 1.27 | 1.30 | 1.36 |
| KMS v2 | 1.25 | 1.27 | 1.29 |
| Kubelet tracing | 1.25 | 1.27 | 1.34 |
| KYAML | 1.34 | 1.35 | - |

Detalles importantes de trayectoria:

- Las anotaciones de AppArmor existían como beta desde 1.4; la fila sigue los campos nativos más recientes (beta en 1.30, GA en 1.31).
- El trabajo de los espacios de nombres de usuario comenzó con una compatibilidad limitada/anterior sin estado; el historial de puertas publicado registra alfa en 1.25, beta en 1.30, habilitación predeterminada en 1.33 y GA en 1.36. No deduzca la eliminación de una puerta a partir de la fecha de GA.
- La alfa de DRA en 1.26 corresponde a su diseño original. El rediseño posterior de parámetros estructurados (KEP-4381) no es una continuación inalterada de la API; DRA clásico siguió detrás de una puerta en 1.31 y se eliminó en 1.32. La sintaxis de solicitud estable actual usa `exactly`.
- La programación nativa de grupos es KEP-4671 y sigue en alfa hasta 1.36. KYAML es KEP-5295 y se vuelve estable en Kubernetes upstream 1.37, fuera del alcance de la tabla; ninguna de las dos llegó a GA en 1.36.
- Los valores predeterminados de beta cambiaron de forma independiente: UserNamespacesSupport pasó a estar habilitada de forma predeterminada en 1.33, ImageVolume en 1.35 y PodLevelResources pasó a beta por primera vez en 1.34.

Gateway API es un proyecto de API/CRD que se publica por separado. No asigne sus canales, versiones de tipo ni conformidad de funciones a Kubernetes como «alfa 1.18 / GA 1.26». Del mismo modo, los modos de actualización de VPA, Karpenter y los controladores CSI tienen sus propias matrices de versiones/compatibilidad. La promoción de una API principal no certifica esos componentes ni hace que todos los ejemplos estén listos para producción.

<!-- Parent repair: graduation diagram has stale DRA/Gang and other milestone assertions.
![Six major Kubernetes features, from ValidatingAdmissionPolicy to Gang Scheduling, laid out in GA graduation order with the release in which each reached Alpha, Beta, and GA between 1.30 and 1.36.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-14.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-14.html)
-->

[Historial de funciones publicado de Kubernetes 1.36.2](https://github.com/kubernetes/kubernetes/blob/v1.36.2/pkg/features/kube_features.go) · [Puertas de funciones](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/) · [Puertas eliminadas](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates-removed/) · [Historial de KYAML](https://github.com/kubernetes/enhancements/tree/master/keps/sig-cli/5295-kyaml)

---

<span id="6-deprecations-and-removals"></span>

## 6. Funciones obsoletas y eliminaciones

### Diferenciar versiones de API, campos, implementaciones y puertas

Una **versión de API** GA no puede eliminarse dentro de la misma versión principal de Kubernetes. No es lo mismo que una marca de CLI, una puerta de función, un campo individual o una implementación de volumen. La retirada de API beta tiene su propio plazo mínimo: nueve meses o tres versiones menores después de la obsolescencia, lo que sea más largo. Las API alfa pueden cambiar o desaparecer sin esa garantía. La regla anterior de «las API GA se pueden eliminar después de 12 meses/3 versiones» era incorrecta.

La obsolescencia/eliminación de puertas sigue reglas distintas, y se debe comprobar la versión real. No elimine ni deshabilite una puerta simplemente sumando dos a la versión en la que la función llegó a GA. Las secciones anteriores por versión y el código publicado distinguen la habilitación predeterminada, el bloqueo y la eliminación real.

### Hitos seleccionados de retirada de API

| API y tipos | Dejó de servirse a partir de | Reemplazo actual / aspecto de la migración que debe revisarse |
|---|---|---|
| `autoscaling/v2beta1` HPA | 1.25 | `autoscaling/v2`; inspeccione el esquema de métricas |
| `autoscaling/v2beta2` HPA | 1.26 | `autoscaling/v2` |
| `batch/v1beta1` CronJob | 1.25 | `batch/v1` |
| `policy/v1beta1` PDB | 1.25 | `policy/v1`; difiere la semántica del selector vacío |
| `flowcontrol.apiserver.k8s.io/v1beta2` FlowSchema/PriorityLevelConfiguration | 1.29 | `v1`; revise los cambios en los campos/valores predeterminados de las cuotas de concurrencia |
| `flowcontrol.apiserver.k8s.io/v1beta3` FlowSchema/PriorityLevelConfiguration | 1.32 | `v1` |
| `admissionregistration.k8s.io/v1beta1` ValidatingAdmissionPolicy/Binding | 1.34 | `v1`; no lo confunda con MutatingAdmissionPolicy del mismo grupo/versión |
| `resource.k8s.io/v1alpha3` ResourceClaim/Template, DeviceClass, ResourceSlice | 1.34 | `v1` estable para uso actual; las representaciones antiguas almacenadas requieren el plan de migración específico de la versión |
| `storage.k8s.io/v1beta1` CSIDriver, CSINode, StorageClass, VolumeAttachment | 1.22 | `storage.k8s.io/v1` |
| `storage.k8s.io/v1beta1` CSIStorageCapacity | 1.27 | `storage.k8s.io/v1` |
| API beta de Ingress / CRD / configuración de webhook de admisión | 1.22 | `v1` estable; la conversión incluye cambios de esquema/campos |

El grupo de recursos sigue teniendo otros tipos `v1alpha3`; no declare que se eliminó todo el grupo/versión basándose en los cuatro tipos principales de DRA retirados. El registro de cambios de 1.34 también advierte sobre representaciones DRA antiguas almacenadas. Coordine las copias de seguridad, la propiedad de cargas de trabajo/reclamaciones y la ruta de migración/recreación prescrita; no elimine a ciegas todas las reclamaciones ni cambie solo una cadena `apiVersion`.

### API beta que siguen representadas en la implementación de 1.36

Los metadatos del ciclo de vida y el almacenamiento REST de 1.36.2 publicado aún distinguen estas versiones. Los valores de eliminación futura registrados son objetivos, no una promesa de que una versión futura no pueda cambiarlos ni de que un servicio administrado habilite todas las API de forma predeterminada.

| API y tipos | Obsoleta en metadatos | Objetivo de eliminación registrado |
|---|---|---|
| API principal DRA `resource.k8s.io/v1beta1` | 1.35 | 1.38 |
| API principal DRA `resource.k8s.io/v1beta2` | 1.36 | 1.39 |
| VAC `storage.k8s.io/v1beta1` | 1.34 | 1.37 |
| MutatingAdmissionPolicy/Binding `admissionregistration.k8s.io/v1beta1` | 1.37 | 1.40 |

La promoción a GA no eliminó inmediatamente esas API beta. A la inversa, una previsión antigua de eliminación alfa no es autoritativa cuando un registro de cambios publicado posterior modifica la implementación.

Otras correcciones importantes: KMS v1 está obsoleto y deshabilitado de forma predeterminada, no eliminado en 1.31; `--authorization-mode` sigue siendo una alternativa a la configuración estructurada de autorización; el modo de proxy iptables no se eliminó en 1.34; IPVS está obsoleto, pero aún se implementa upstream en 1.36.2. La generación automática de Secrets de ServiceAccount heredados cambió en 1.24, no en 1.33. No presente la antigua eliminación de `kubectl --export` como un cambio nuevo de 1.35. En cuanto a los complementos de almacenamiento integrados en el código, verifique el complemento y la versión específicos, el estado de migración a CSI, los identificadores de volumen y la preparación del controlador, en vez de usar una cronología universal.

### Auditar por separado los manifiestos almacenados y el uso real del cliente

Una respuesta GET usa la representación de API solicitada/preferida y puede ocultar la versión de API que utilizó originalmente un cliente. `kubectl get flowschemas -o json`, el descubrimiento de API o una lista de webhooks de conversión de CRD no prueban el uso de una API obsoleta. Tampoco toda API `v1beta1` está obsoleta. Combine los manifiestos renderizados de Git/Helm, la configuración aplicada original cuando esté disponible, las métricas de uso de API/registros de auditoría, EKS Insights y pruebas de la versión de destino. Compruebe por separado las versiones servidas/almacenadas de los CRD y el comportamiento de conversión.

Esta métrica puede mostrar solicitudes obsoletas observadas por el proceso de servicio de API; no es un recuento histórico completo ni garantiza cobertura en todas las réplicas de servidor de API. La falta de métricas o los errores de acceso no son un resultado limpio.

```bash
# Read-only, explicitly selected cluster; metrics access may be restricted.
set -euo pipefail
: "${KUBE_CONTEXT:?}"; : "${EVIDENCE_PARENT:?Existing private directory}"
umask 077
evidence_dir=$(mktemp -d "$EVIDENCE_PARENT/api-usage.XXXXXXXX")
kubectl --context "$KUBE_CONTEXT" --request-timeout=20s get --raw='/metrics' > "$evidence_dir/metrics.prom"
awk '/^apiserver_requested_deprecated_apis/ {print}' "$evidence_dir/metrics.prom"
```

### Comprobador de ciclo de vida sin conexión y de alcance limitado

El siguiente ejemplo requiere Python/PyYAML y un directorio propio de manifiestos YAML/JSON renderizados. Su catálogo finito está fijado a la revisión 1.36.2 y acepta versiones de destino 1.29–1.36. Distingue los tipos dentro de una misma versión de API, rechaza errores de análisis/directorios vacíos y nunca imprime cuerpos de recursos. **No es una auditoría completa de esquemas, uso de clientes ni compatibilidad de entornos de ejecución**. No detecta todas las API obsoletas, los cambios semánticos ni todos los problemas YAML/esquema; use también un validador de esquemas con versión y los CRD reales. `notInCatalog` debe revisarse.

El código de salida 1 indica hallazgos de ciclo de vida; el código 2 indica un problema de entrada/análisis y el código 0 solo significa que no hay hallazgos conocidos del catálogo en la entrada analizada. No suprima esos errores ni etiquete un análisis parcial como «compatible».

```python
"""Limited offline GVK lifecycle audit, snapshot: Kubernetes 1.36.2.
Requires PyYAML. This is not a schema, runtime or complete client-usage audit.
"""
import argparse
import json
import re
from pathlib import Path

import yaml


CATALOG = {}


def add(api, kinds, deprecated, removed, replacement):
    for kind in kinds.split(","):
        CATALOG[(api, kind)] = (deprecated, removed, replacement)


add("autoscaling/v2beta1", "HorizontalPodAutoscaler", 22, 25, "autoscaling/v2")
add("autoscaling/v2beta2", "HorizontalPodAutoscaler", 23, 26, "autoscaling/v2")
add("batch/v1beta1", "CronJob", 21, 25, "batch/v1")
add("policy/v1beta1", "PodDisruptionBudget", 21, 25, "policy/v1")
add("networking.k8s.io/v1beta1", "Ingress", 19, 22, "networking.k8s.io/v1")
add("extensions/v1beta1", "Ingress", 14, 22, "networking.k8s.io/v1")
add("apiextensions.k8s.io/v1beta1", "CustomResourceDefinition", 16, 22, "apiextensions.k8s.io/v1")
add("admissionregistration.k8s.io/v1beta1", "MutatingWebhookConfiguration,ValidatingWebhookConfiguration", 16, 22, "admissionregistration.k8s.io/v1")
add("admissionregistration.k8s.io/v1beta1", "ValidatingAdmissionPolicy,ValidatingAdmissionPolicyBinding", 31, 34, "admissionregistration.k8s.io/v1")
add("admissionregistration.k8s.io/v1beta1", "MutatingAdmissionPolicy,MutatingAdmissionPolicyBinding", 37, 40, "admissionregistration.k8s.io/v1")
add("flowcontrol.apiserver.k8s.io/v1beta1", "FlowSchema,PriorityLevelConfiguration", 23, 26, "flowcontrol.apiserver.k8s.io/v1")
add("flowcontrol.apiserver.k8s.io/v1beta2", "FlowSchema,PriorityLevelConfiguration", 26, 29, "flowcontrol.apiserver.k8s.io/v1")
add("flowcontrol.apiserver.k8s.io/v1beta3", "FlowSchema,PriorityLevelConfiguration", 29, 32, "flowcontrol.apiserver.k8s.io/v1")
add("storage.k8s.io/v1beta1", "CSIDriver", 19, 22, "storage.k8s.io/v1")
add("storage.k8s.io/v1beta1", "CSINode", 17, 22, "storage.k8s.io/v1")
add("storage.k8s.io/v1beta1", "StorageClass", 19, 22, "storage.k8s.io/v1")
add("storage.k8s.io/v1beta1", "VolumeAttachment", 19, 22, "storage.k8s.io/v1")
add("storage.k8s.io/v1beta1", "CSIStorageCapacity", 24, 27, "storage.k8s.io/v1")
add("storage.k8s.io/v1beta1", "VolumeAttributesClass", 34, 37, "storage.k8s.io/v1")
# Alpha core DRA kinds were actually removed in 1.34, overriding older plans.
add("resource.k8s.io/v1alpha3", "ResourceClaim,ResourceClaimTemplate,DeviceClass,ResourceSlice", 34, 34, "resource.k8s.io/v1")
add("resource.k8s.io/v1beta1", "ResourceClaim,ResourceClaimTemplate,DeviceClass,ResourceSlice", 35, 38, "resource.k8s.io/v1")
add("resource.k8s.io/v1beta2", "ResourceClaim,ResourceClaimTemplate,DeviceClass,ResourceSlice", 36, 39, "resource.k8s.io/v1")


def resources(obj, seen=None):
    seen = set() if seen is None else seen
    if obj is None:
        return
    if not isinstance(obj, dict):
        raise ValueError("expected a resource mapping")
    if id(obj) in seen:
        raise ValueError("recursive resource List")
    if len(seen) >= 32:
        raise ValueError("resource List nesting exceeds32")
    seen.add(id(obj))
    try:
        if obj.get("kind") == "List":
            for item in obj.get("items", []):
                yield from resources(item, seen)
        else:
            yield obj
    finally:
        seen.remove(id(obj))


def audit(directory, target_minor):
    findings, errors, skipped = [], [], 0
    files = sorted(p for p in directory.rglob("*") if p.is_file() and p.suffix.lower() in {".yaml", ".yml", ".json"})
    if len(files) > 5000:
        raise ValueError("limit exceeded: 5000 rendered files")
    if not files:
        errors.append({"path": str(directory), "errorType": "NoManifestFiles", "line": None})
    for path in files:
        try:
            if path.is_symlink() or path.stat().st_size > 16 * 1024 * 1024:
                raise ValueError("symlink or file exceeds16MiB")
            for document in yaml.safe_load_all(path.read_text(encoding="utf-8")):
                for obj in resources(document):
                    key = (obj.get("apiVersion"), obj.get("kind"))
                    entry = CATALOG.get(key)
                    if entry is None:
                        skipped += 1
                        continue
                    deprecated, removed, replacement = entry
                    if target_minor < deprecated:
                        continue
                    metadata = obj.get("metadata") or {}
                    if not isinstance(metadata, dict) or any(
                        metadata.get(k) is not None and not isinstance(metadata[k], str)
                        for k in ("name", "namespace")
                    ):
                        raise ValueError("invalid metadata identity fields")
                    findings.append({
                        "path": str(path), "apiVersion": key[0], "kind": key[1],
                        "namespace": metadata.get("namespace"), "name": metadata.get("name"),
                        "state": "removed" if target_minor >= removed else "deprecated",
                        "replacement": replacement,
                    })
        except (OSError, UnicodeError, ValueError, TypeError, yaml.YAMLError) as exc:
            # Do not print parser snippets or resource/Secret bodies.
            mark = getattr(exc, "problem_mark", None)
            errors.append({"path": str(path), "errorType": type(exc).__name__,
                           "line": mark.line + 1 if mark is not None else None})
    return {"snapshot": "Kubernetes1.36.2", "files": len(files), "findings": findings,
            "errors": errors, "notInCatalog": skipped,
            "limit": "Selected GVK lifecycle checks only; no matches do not certify compatibility."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--target-version", required=True)
    args = parser.parse_args()
    match = re.fullmatch(r"1\.(\d+)(?:\.\d+)?", args.target_version)
    if not match or not 29 <= int(match[1]) <= 36 or not args.directory.is_dir():
        parser.error("provide a rendered directory and a reviewed target from1.29 through1.36")
    try:
        result = audit(args.directory, int(match[1]))
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    raise SystemExit(2 if result["errors"] else 1 if result["findings"] else 0)
```

```bash
# Save the Python example as api-version-audit.py; requires PyYAML.
: "${MANIFEST_DIR:?Directory containing owned rendered manifests}"
python3 api-version-audit.py --directory "$MANIFEST_DIR" --target-version 1.36.0
```

### Pluto, kubent y límites de Helm

Pluto es útil como detector adicional, pero la actualidad de la herramienta y sus reglas no prueba que sus resultados sean correctos. En esta auditoría, los casos de prueba de Pluto **5.24.3** no detectaron la API beta obsoleta de VAP, devolvieron el código de salida 0 ante YAML mal formado y marcaron DRA beta1 como eliminada en 1.36 pese a la evidencia de ciclo de vida/almacenamiento de 1.36.2 publicada anteriormente. Trate los resultados como indicios que se deben cotejar con fuentes primarias. Los códigos de salida predeterminados 2/3/4 significan hallazgos de obsolescencia/eliminación/reemplazo no disponible; otros fallos también requieren investigación. `--components k8s` evita usar en silencio valores predeterminados de versiones de otros componentes incluidos en la herramienta.

```bash
# Advisory only: record the reviewed Pluto version and its rule coverage.
: "${MANIFEST_DIR:?Directory containing owned rendered manifests}"
pluto detect-files --directory "$MANIFEST_DIR" \
  --target-versions k8s=v1.36.0 --components k8s --output json
```

```bash
# Read-only cluster/Helm inspection can require access to release Secrets.
: "${KUBE_CONTEXT:?}"; : "${NAMESPACE:?Owned namespace}"
pluto detect-all-in-cluster --kube-context "$KUBE_CONTEXT" --namespace "$NAMESPACE" \
  --target-versions k8s=v1.36.0 --components k8s --output json
```

```bash
# Inspect names with their namespaces; a Helm release name is not globally unique.
: "${KUBE_CONTEXT:?}"; : "${NAMESPACE:?}"; : "${RELEASE_NAME:?}"
helm list --kube-context "$KUBE_CONTEXT" --namespace "$NAMESPACE" --output json
# If exporting manifests, use a private file: they can contain Secret values.
: "${PRIVATE_MANIFEST_FILE:?Choose a private destination}"
umask 077
helm get manifest --kube-context "$KUBE_CONTEXT" --namespace "$NAMESPACE" \
  "$RELEASE_NAME" > "$PRIVATE_MANIFEST_FILE"
```

Kubent es otro detector de manifiestos originales, no un oráculo del servidor de API. La versión etiquetada más reciente observada aquí fue 0.7.3 (agosto de 2024); verifique la cobertura de reglas para API de destino más recientes. Sus marcas documentadas `--context`, `--target-version` y `--exit-error` son pertinentes, y la recopilación de Helm requiere permisos para los Secrets/ConfigMaps de las versiones. `kubectl convert` convierte representaciones de objetos compatibles; no detecta el uso de clientes de API obsoletas. Un webhook de conversión de CRD configurado no es obsoleto por naturaleza.

[Política de obsolescencia de Kubernetes](https://kubernetes.io/docs/reference/deprecation-policy/) · [Guía de migración de API](https://kubernetes.io/docs/reference/using-api/deprecation-guide/) · [Registro de cambios de 1.34](https://github.com/kubernetes/kubernetes/blob/v1.34.0/CHANGELOG/CHANGELOG-1.34.md) · [Almacenamiento REST de DRA en 1.36.2](https://github.com/kubernetes/kubernetes/blob/v1.36.2/pkg/registry/resource/rest/storage_resource.go) · [Pluto](https://github.com/FairwindsOps/pluto) · [Kubent](https://github.com/doitintl/kube-no-trouble)

---

<span id="7-eks-specific-considerations"></span>

## 7. Consideraciones específicas de EKS

### Disponibilidad de versiones y funciones

EKS sigue su propio calendario de calificación y compatibilidad. Las fechas de la sección 3 son registros de versiones verificados, no una promesa de que toda versión futura llegue después de un retraso fijo. La madurez de una API upstream, la disponibilidad de la API en EKS y la capacidad del nodo/entorno de ejecución son cuestiones independientes. AWS administra las marcas del plano de control de EKS; editar un Pod de kube-apiserver, aplicar una configuración de kubeadm o cambiar una puerta de un nodo no es un mecanismo de configuración del plano de control de EKS.

Las preguntas frecuentes de EKS admiten las API de Kubernetes disponibles con carácter general, indican que las nuevas API beta no se habilitan de forma predeterminada y no admiten funciones alfa. Las API beta existentes y las nuevas versiones de API beta existentes reciben un tratamiento distinto. Consulte las notas de la versión específica de EKS y la implementación de cómputo en vez de suponer que todos los campos beta están disponibles o que todas las funciones GA pueden usarse sin controladores, configuración o nodos compatibles.

![Cronología de dos carriles que empareja los meses de lanzamiento de Kubernetes upstream de 1.33 a 1.36 con su disponibilidad en Amazon EKS y muestra un desfase constante de unos dos meses, con 1.36 resaltada como la versión más reciente de EKS.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-20.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-20.html)

### Consultar registros de compatibilidad en lugar de una tabla de versiones mínimas supuesta

La antigua matriz de complementos `v1.x+` no establecía compatibilidad con versiones de compilación de EKS, plataforma, arquitectura o cómputo, y mezclaba versiones de recopiladores, charts y complementos. Primero registre la cuenta, la Región, la versión del clúster y los componentes instalados propios. Un campo nulo de rol IRSA no demuestra que el complemento carezca de acceso a AWS; puede utilizar Pod Identity o una identidad administrada por el proveedor. Es posible que los componentes integrados de Auto Mode no aparezcan como complementos instalados normales.

```bash
# Read-only inventory in the explicitly selected account/Region/cluster.
set -euo pipefail
: "${AWS_REGION:?}"; : "${CLUSTER_NAME:?}"; : "${EXPECTED_ACCOUNT_ID:?}"
actual_account=$(aws sts get-caller-identity --region "$AWS_REGION" --query Account --output text)
test "$actual_account" = "$EXPECTED_ACCOUNT_ID" || { printf '%s\n' 'Account mismatch' >&2; exit 1; }
aws eks describe-cluster --region "$AWS_REGION" --name "$CLUSTER_NAME" --no-cli-pager \
  --query 'cluster.{version:version,platform:platformVersion,compute:computeConfig,upgradePolicy:upgradePolicy}' --output json
aws eks list-addons --region "$AWS_REGION" --cluster-name "$CLUSTER_NAME" --no-cli-pager --output json
```

```bash
# Inspect one addon, not a guessed first element or a bare component version.
: "${AWS_REGION:?}"; : "${CLUSTER_NAME:?}"; : "${ADDON_NAME:?}"
aws eks describe-addon --region "$AWS_REGION" --cluster-name "$CLUSTER_NAME" \
  --addon-name "$ADDON_NAME" --no-cli-pager \
  --query 'addon.{name:addonName,version:addonVersion,status:status,issues:health.issues,role:serviceAccountRoleArn,podIdentityAssociations:podIdentityAssociations}' --output json
```

La siguiente consulta de candidatos busca la **versión solicitada de Kubernetes** dentro de cada registro de compatibilidad. Conserva arquitectura, tipos de cómputo, versiones de plataforma, selección predeterminada y requisitos de configuración/IAM. El primer elemento de la matriz y la versión lexicográficamente mayor no son «la versión más reciente compatible». La marca predeterminada de AWS es específica de un registro de compatibilidad, no una clasificación global.

```bash
# Read-only candidates; no addon is installed or changed.
set -euo pipefail
: "${AWS_REGION:?}"; : "${TARGET_K8S_VERSION:?For example1.36}"; : "${ADDON_NAME:?}"
aws eks describe-addon-versions --region "$AWS_REGION" --no-cli-pager \
  --kubernetes-version "$TARGET_K8S_VERSION" --addon-name "$ADDON_NAME" --output json |
  jq -e --arg target "$TARGET_K8S_VERSION" --arg name "$ADDON_NAME" '
    [.addons[]? | select(.addonName == $name) | . as $addon |
      .addonVersions[]? as $release | $release.compatibilities[]? |
      select(.clusterVersion == $target) |
      {addon:$addon.addonName,version:$release.addonVersion,
       architecture:$release.architecture,computeTypes:$release.computeTypes,
       requiresConfiguration:$release.requiresConfiguration,requiresIamPermissions:$release.requiresIamPermissions,
       platformVersions:.platformVersions,defaultForThisCompatibility:.defaultVersion}] |
    if length == 0 then error("No matching compatibility record; do not infer support")
    else . end'
```

Estos son candidatos, no una decisión de implementación. Compruebe la plataforma de destino, las arquitecturas/mezcla de cómputo de los nodos, las notas de versión, la configuración requerida y los permisos de AWS. Un resultado vacío o un fallo de CLI debe detener la selección. Lea el esquema de configuración exacto del complemento y conserve los valores existentes deliberados antes de realizar una actualización revisada por separado. No use OVERWRITE a ciegas, no retroceda a una versión anterior arbitraria ni suponga que una actualización del plano de control actualiza todos los complementos. La auditoría probó estos comandos con respuestas simuladas/modelos de CLI actuales, no con un catálogo AWS activo.

### Auto Mode y clústeres mixtos

Auto Mode administra sus componentes integrados de cómputo/red/almacenamiento; no implica una regla permanente de versión de nodo `n−1` ni el mantenimiento automático de todos los complementos de terceros. La sustitución puede retrasarse por las restricciones de las cargas de trabajo y los controles de interrupción. Compruebe el estado real de la actualización y las versiones de los nodos, y revise la compatibilidad de los NodePools personalizados. Los grupos de nodos administrados, los nodos autoadministrados/Hybrid y los Pods de Fargate tienen sus propios flujos de actualización/sustitución.

Los nodos actuales de Auto Mode ejecutan CoreDNS como **servicio del sistema del nodo**. Cuando todas las cargas de trabajo aplicables se hayan trasladado a nodos de Auto Mode, un clúster formado solo por Auto Mode puede eliminar el Deployment tradicional de CoreDNS. Un clúster mixto Auto/no Auto debe conservar el Deployment para los nodos que no sean Auto. La ausencia de Pods normales de CoreDNS/VPC CNI/kube-proxy no indica automáticamente un fallo en Auto Mode, y su presencia no demuestra que el modo previsto funcione correctamente.

```bash
# Read-only node inventory; the label is evidence, not an availability check.
set -euo pipefail
: "${KUBE_CONTEXT:?}"
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s get nodes -o json | jq '[
  .items[] | {name:.metadata.name,kubelet:.status.nodeInfo.kubeletVersion,
             computeType:.metadata.labels["eks.amazonaws.com/compute-type"]}]'
```

Un ClusterConfig de eksctl con un `metadata.version` nuevo no ejecuta por sí solo una actualización. Use el flujo de actualización revisado y siga el ID de actualización que devuelve. Los PDB no garantizan la disponibilidad; comprenda qué operación de sustitución los respeta y en qué rutas de escalado/eliminación hay diferencias. Incluya en el plan la preparación de la aplicación, el almacenamiento y las medidas de reversión.

### Contexto de costos de la compatibilidad extendida

La diferencia verificada en la tarifa de compatibilidad de versión es de $0.50 por hora de clúster. Para un año ilustrativo de 365 días, las tarifas adicionales son $4,380 para 1 clúster, $21,900 para 5, $43,800 para 10, $109,500 para 25 y $219,000 para 50. No incluyen cómputo, niveles de plano de control aprovisionado, red ni otros cargos. Un mes de 730 horas es una suposición de planificación, no la duración de todos los meses calendario.

El tamaño de la flota es solo una dimensión de planificación: un clúster crítico puede conllevar más riesgo operativo que muchos clústeres sencillos. Acercarse al fin de la compatibilidad estándar debe aumentar la prioridad de planificación, no justificar omitir la validación en entornos de prueba ni actualizar directamente producción con comprobaciones mínimas. Compare una actualización controlada con el costo de la compatibilidad extendida aceptado expresamente, cuando corresponda.

![Matriz de prioridad de actualizaciones que ubica cinco perfiles de flota EKS según la complejidad de la flota y la urgencia del costo de compatibilidad extendida, desde un clúster sencillo en el cuadrante Supervisar hasta una flota empresarial de más de 50 clústeres en Planificar y programar, con el mayor riesgo de costos.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-19.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-19.html)

<!-- Parent repair: imminent-support-end path must not recommend direct production upgrade with minimal validation.
![Decision flow that branches on the time left in Standard Support into a planned upgrade, an immediate upgrade, or an Extended Support cost review, ending in either a production upgrade or staying on Extended Support.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-16.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-16.html)
-->

[Política de compatibilidad de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html) · [DescribeAddonVersions](https://docs.aws.amazon.com/eks/latest/APIReference/API_DescribeAddonVersions.html) · [Red y DNS de Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/auto-networking.html) · [Precios de EKS](https://aws.amazon.com/eks/pricing/) · [Guía revisada de actualizaciones de EKS](08-eks-upgrades.md)

---

<span id="8-version-upgrade-planning"></span>

## 8. Planificación de actualizaciones de versión

### Crear un plan ejecutable para un solo paso de versión menor

Las actualizaciones de EKS avanzan una versión menor a la vez. Use el calendario verificado de lanzamientos/compatibilidad, los registros de compatibilidad específicos del destino y la guía de actualizaciones actual de EKS; no deduzca la elegibilidad de la etiqueta upstream más reciente. Las estimaciones anteriores de una o dos semanas de preparación y uno o dos días de ejecución son ejemplos de planificación, no duraciones medidas ni plazos.

1. Registre la cuenta/Región/clúster propios, las versiones del plano de control y los nodos, los modos de cómputo, las compilaciones de complementos, el uso de API, los operadores y los responsables de las cargas de trabajo. Lleve los nodos a una versión actual segura antes de la siguiente actualización del plano de control. El desfase admitido es un límite de compatibilidad, no una recomendación de mantener los nodos tres versiones menores por detrás ni una afirmación universal sobre todas las rutas de aplicación de API.
2. Revise los cambios de la versión de destino, las API obsoletas/eliminadas y los requisitos de migración de versiones almacenadas, la compatibilidad del entorno de ejecución/SO/AMI, los CRD y las políticas de admisión. El código de salida 0 de una herramienta, una respuesta GET convertida o una etiqueta GA no constituyen una prueba completa de compatibilidad.
3. Haga copias de seguridad del estado de la aplicación y de la configuración de Kubernetes según corresponda, y pruebe la restauración. EKS administra etcd; los clientes no pueden inspeccionar el calendario de copias de seguridad de etcd administrado ni ejecutar comandos de instantánea de etcd como si fueran propietarios del plano de control. Git no sustituye las copias de seguridad de bases de datos/PVC.
4. Ensaye el paso de versión real y la secuencia de componentes en un entorno no productivo representativo. Valide la preparación de la aplicación, la red/DNS, el almacenamiento, el escalado automático, la identidad y la observabilidad. Defina los criterios de reversión/recuperación de datos antes de producción.
5. Ejecute la actualización aprobada del plano de control y siga el ID de actualización devuelto hasta que termine correctamente. Actualice los nodos y componentes aplicables en el orden documentado. Parte del trabajo de compatibilidad/migración debe realizarse antes de la actualización del plano de control; no existe una secuencia universal «kube-proxy → CoreDNS → VPC CNI → CSI» que sirva para toda versión y modo de cómputo.
6. Verifique el comportamiento visible para el cliente, la preparación de réplicas, el estado de API/actualización y el estado de los componentes tras cada fase. Que haya Pods ejecutándose no demuestra que estén preparados. Conserve la evidencia y actualice el manual operativo.

En la fecha de esta revisión, la guía de actualizaciones de EKS indica que se ha revertido temporalmente la aplicación que requería `--force` para ciertos problemas de EKS Upgrade Insights. Esto es distinto de las comprobaciones de preparación para la reversión. Insights sigue siendo importante para la planificación; la nota de aplicación no autoriza a ignorar problemas de compatibilidad.

### Pruebas de funciones y propiedad del cómputo

No pegue nombres de puertas obsoletos ni una estructura no compatible `managedNodeGroups[].kubelet.featureGates` en eksctl. Use el mecanismo de arranque compatible del sistema operativo/provisionador del nodo y el esquema actual de la [guía de creación de clústeres](02-eks-cluster-creation.md). Las marcas del plano de control administrado de EKS siguen siendo propiedad de AWS. Use clientes compatibles y distinga las comprobaciones de esquema sin conexión, la simulación en el servidor y las pruebas reales del entorno de ejecución.

Auto Mode administra la sustitución de nodos, pero la preparación de cargas de trabajo y las restricciones de interrupción pueden retrasarla. Los clústeres mixtos conservan los requisitos de DNS/complementos de los nodos que no sean Auto. Las actualizaciones graduales de grupos de nodos administrados y el escalado de valores deseados/mínimos/máximos son operaciones distintas; un PDB no es una protección universal para el escalado, la eliminación directa ni todas las rutas de recuperación. Fargate y Hybrid Nodes requieren sus propios procedimientos de ciclo de vida.

### Alternativas de reversión y recuperación nativas de EKS

La reversión de versión es una función real de EKS. Debe iniciarse en un plazo de siete días desde una **actualización in situ completada**, solo puede dirigirse a la versión menor anterior y requiere un clúster/versión compatible que cumpla los requisitos. Un clúster creado en su versión actual, una actualización posterior, la expiración de la elegibilidad o una función de EKS incompatible pueden impedir la reversión. Las actualizaciones automáticas al finalizar la compatibilidad extendida no cumplen los requisitos. Elegir un destino con compatibilidad extendida también tiene implicaciones de política de actualización/facturación.

Auto Mode revierte sus nodos antes que el plano de control una vez que un operador inicia la reversión. Los grupos de nodos administrados requieren primero una reversión independiente de UpdateNodegroupVersion; los nodos autoadministrados/Hybrid requieren su propia preparación. Las versiones de nodos de trabajo de Fargate no se pueden revertir in situ: el procedimiento oficial exige coordinar su eliminación y nueva implementación planificadas antes/después de la reversión del plano de control. No trate un desfase de kubelet omitido mediante `force` como configuración compatible ni elimine a ciegas cargas de trabajo Fargate activas.

`--force` puede omitir las comprobaciones de EKS Insights de reversión con estado ERROR/WARNING/UNKNOWN, pero no la validación de elegibilidad/requisitos previos ni los controles de interrupción de Auto Mode. No es un valor predeterminado seguro. Siga el procedimiento detallado de [Actualizaciones de EKS](08-eks-upgrades.md), incluido el seguimiento exacto del estado de actualización y los límites de fase/tiempo de espera/cancelación de Auto Mode. Una reversión del plano de control no es una reversión de la aplicación/base de datos; EKS conserva etcd y los datos del cliente en vez de restaurar todas las aplicaciones a un estado anterior.

| Capa | Planificación de recuperación |
|---|---|
| Plano de control | Reversión nativa si cumple los requisitos o una ruta de recuperación preparada en un clúster paralelo cuando no esté disponible |
| Nodos | Versiones compatibles y sustitución/vaciado controlados; agregar un taint no mueve por sí solo los Pods ni el tráfico existentes |
| Cargas de trabajo | Reversión de una revisión de GitOps/Helm revisada, junto con comprobaciones de compatibilidad de la aplicación y los datos |
| Complementos | Compilaciones compatibles exactas, revisión de configuración/IAM y comportamiento de degradación admitido; no usar OVERWRITE a ciegas |
| Datos persistentes | Copias de seguridad/restauración probadas y recuperación coherente con la aplicación, independiente de la versión del clúster |

### Cambios de actualización de Terraform en un proyecto existente

Estos son **fragmentos de atributos para recursos existentes administrados por el estado**, no una implementación Terraform independiente. Conserve el resto de la configuración del proyecto relativa a IAM, redes, acceso, cifrado, plantillas de lanzamiento y escalado. Defina las variables revisadas a partir del inventario real e inspeccione el plan; copiar un recurso de reemplazo mínimo puede restablecer ajustes o crear otro clúster.

Para el recurso de clúster existente, elija deliberadamente el paso de versión menor de destino y la política de compatibilidad. STANDARD puede activar una actualización automática después del fin de la compatibilidad estándar; EXTENDED acepta el período posterior de compatibilidad de pago.

```hcl
# Edit these arguments inside the existing aws_eks_cluster.main resource.
version = var.reviewed_target_version

upgrade_policy {
  support_type = var.reviewed_support_type
}
```

Un recurso completo de grupo de nodos administrado requiere `node_role_arn`, `subnet_ids` y `scaling_config`; el ejemplo anterior omitía los dos primeros. Conserve los valores existentes. El objetivo 3, mínimo 2/máximo 10 y el presupuesto de actualización del 33 % son entradas ilustrativas, no valores predeterminados de actualización ni garantías de disponibilidad.

```hcl
# Relevant arguments inside the existing aws_eks_node_group.main resource.
# Retain the rest of the existing resource, including its scaling_config.
node_role_arn = var.existing_node_role_arn
subnet_ids    = var.existing_node_subnet_ids
version       = aws_eks_cluster.main.version

update_config {
  max_unavailable_percentage = 33
}
```

Para cada complemento existente, use la compilación EKS revisada y una política explícita de conflictos de actualización. PRESERVE es una opción de actualización, no una opción de conflicto de CreateAddon. No elimina las comprobaciones de esquema de configuración, identidad ni reversión.

```hcl
# Edit one already-managed aws_eks_addon resource after compatibility review.
addon_version               = var.reviewed_addon_version
resolve_conflicts_on_update = "PRESERVE"
```

<!-- Parent repair: execution graphic needs operation-specific ordering and validation gates beyond API-server health.
![Workflow diagram of the five-phase EKS cluster upgrade -- assessment, staging test, preparation, execution, and validation -- with staging and validation retried on failure, and API server health as the one hard gate during execution that routes to contacting AWS Support on failure.](../.gitbook/assets/en-eks-12-kubernetes-version-roadmap-18.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-12-kubernetes-version-roadmap-18.html)
-->

[Procedimiento de actualización de EKS](https://docs.aws.amazon.com/eks/latest/userguide/update-cluster.html) · [Requisitos previos y secuencia de reversión de EKS](https://docs.aws.amazon.com/eks/latest/userguide/rollback-cluster.html) · [Referencia Terraform de grupos de nodos EKS](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/eks_node_group) · [Referencia Terraform de complementos EKS](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/eks_addon)

---

<span id="9-future-outlook"></span>

## 9. Perspectivas futuras

### Diferenciar los cambios upstream publicados de la disponibilidad en EKS

Al 19 de diciembre de 2026, Kubernetes **1.37 está disponible en EKS**. AWS la puso a disposición el 1 de octubre, después del lanzamiento upstream del 26 de agosto. Kubernetes upstream **1.38.0** se publicó el 16 de diciembre de 2026 (versión v1.38.0 del repositorio `kubernetes/kubernetes`) y todavía no está disponible en Amazon EKS: la página de versiones de Kubernetes de AWS enumera compatibilidad estándar para 1.35–1.37 y extendida para 1.32–1.34.

La cobertura detallada de versiones de este capítulo termina en 1.36. Los ejemplos se comprobaron principalmente con 1.36.2 y no se han actualizado silenciosamente a 1.37.

Antes de actualizar, lea las notas de la versión de EKS y verifique la compatibilidad de los complementos, la imagen de nodo, el controlador CSI y las cargas de trabajo.

| Cambio de EKS 1.37 | Comportamiento actual | Implicación para la actualización |
|---|---|---|
| Consolidación de NodePool de Auto Mode | Los nuevos NodePools personalizados que omiten `spec.disruption.consolidationPolicy` usan `Balanced` de forma predeterminada. Los grupos integrados `general-purpose` y `system` usan `Balanced`, que no se puede cambiar. | Defina una política explícita en los grupos personalizados si pretende otro comportamiento. |
| Montajes de volúmenes SELinux | Estables y habilitados de forma predeterminada para las configuraciones de CSI y Pod compatibles. | Compruebe la compatibilidad del controlador y las cargas de trabajo que comparten volúmenes entre etiquetas SELinux distintas antes de actualizar los nodos. |

| Elemento upstream 1.37 verificado | Interpretación |
|---|---|
| KYAML | Formato de salida estable de kubectl; no es un nuevo validador YAML del servidor de API |
| GenericWorkload | Beta, deshabilitada de forma predeterminada; la programación de grupos nativa no es GA solo porque cambie la puerta independiente GangScheduling |
| DRADeviceTaints / DRAResourceClaimDeviceStatus | Promovidas a estables; siguen aplicándose los requisitos de controlador/información |
| PodLevelResources / cambio de tamaño en el lugar a nivel de Pod | Sigue en beta según el historial de puertas publicado; no llegó a GA como se había previsto anteriormente |
| DRAPartitionableDevices | Sigue en beta; no se garantiza una implementación universal de uso compartido de GPU |

Use el código/registros de cambios publicados y el KEP específico, no una fecha «prevista para la próxima versión» sin verificar. Los valores predeterminados/bloqueo de puertas y la disponibilidad de API/controladores pueden variar incluso si una función es estable.

### Las tendencias del ecosistema no son compromisos de versiones de Kubernetes

Los controladores DRA, el uso compartido de dispositivos, la ubicación compatible con la topología y la coordinación por lotes siguen evolucionando. El comportamiento de time-slicing/MIG/RDMA de GPU depende del hardware y el controlador reales, no solo de la versión de una API principal. La firma/verificación de la cadena de suministro, los contenedores confidenciales, GitOps, la ingeniería de plataformas, OpenTelemetry y Wasm son temas de integración del ecosistema que tienen sus propios proyectos y políticas de lanzamiento. No todos están integrados automáticamente en Kubernetes ni garantizados para un año futuro determinado.

Mantenga una cadencia recurrente de actualizaciones/ensayos que se ajuste a los plazos de compatibilidad, la compatibilidad técnica y el riesgo empresarial. «Trimestral» y la cadencia upstream de aproximadamente cuatro meses son calendarios distintos. Permanecer en una versión de EKS adecuada con compatibilidad estándar puede evitar la tarifa adicional por versión, pero no hay una regla universal `latest−1` que sustituya la validación de las aplicaciones, ni obligación de riesgo cero de adoptar inmediatamente todas las funciones GA.

### Plantilla de planificación histórica: no es una recomendación de implementación actual

El capítulo coreano anterior incluía el siguiente inventario de ejemplo y meses planificados. Los valores de versión/cantidad/mes se conservan como entradas ilustrativas históricas, no como una flota detectada, una actualización ejecutada ni una combinación de componentes verificada. En particular, las versiones anteriores de Istio/Argo CD/chart no deben tratarse como compatibles con versiones más nuevas de Kubernetes. Al preparar un nuevo plan, sustitúyalas usando el inventario real y evidencia de compatibilidad actual. Las acciones de revisión siguientes corrigen las suposiciones antiguas sobre nftables automático/CRD de DRA/KYAML sin inventar una nueva ejecución.

```yaml
historical_planning_example:
  provenance: Illustrative prior chapter inputs; no executed upgrade or verified component
    compatibility.
  starting_state:
    cluster_version: '1.33'
    node_count: 50
    workload_count: 200
    component_versions:
    - name: istio
      version: '1.22'
    - name: argocd
      version: '2.11'
    - name: prometheus-stack
      version: '60.0'
  target_version: '1.36'
  upgrade_path:
  - '1.33'
  - '1.34'
  - '1.35'
  - '1.36'
  phases:
  - target: '1.34'
    historical_planned_month: 2025-11
    review:
    - DRA API/driver and VAC compatibility
    - Proxy backend migration only if deliberately selected; not automatic
  - target: '1.35'
    historical_planned_month: 2026-03
    review:
    - In-place resize and the actual VPA release/mode
    - KYAML is a client output format, not a server parsing migration
  - target: '1.36'
    historical_planned_month: 2026-07
    review:
    - Pod-level resource policies and supported compute/runtime
    - Gang scheduling is still alpha in1.36; not a GA EKS prerequisite
```

---

<span id="10-references"></span>

## 10. Referencias

Las fuentes específicas de cada versión y la documentación de API del proveedor prevalecen sobre las tablas resumen antiguas o las suposiciones incluidas en una herramienta. Antes de un cambio real, vuelva a comprobar la versión de destino, el proveedor, la versión del componente y la configuración de la función.

- [Versiones de Kubernetes](https://kubernetes.io/releases/)
- [Política de compatibilidad de parches](https://kubernetes.io/releases/patch-releases/)
- [Puertas de funciones](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/)
- [Puertas de funciones eliminadas](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates-removed/)
- [Política de obsolescencia de API](https://kubernetes.io/docs/reference/deprecation-policy/)
- [Guía de migración de API](https://kubernetes.io/docs/reference/using-api/deprecation-guide/)
- [Código fuente de Kubernetes 1.36.2](https://github.com/kubernetes/kubernetes/tree/v1.36.2)
- [Registro de cambios de Kubernetes 1.37](https://github.com/kubernetes/kubernetes/blob/v1.37.0/CHANGELOG/CHANGELOG-1.37.md)
- [Calendario de compatibilidad de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)
- [Notas de versión de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions-standard.html)
- [Actualizaciones de EKS](https://docs.aws.amazon.com/eks/latest/userguide/update-cluster.html)
- [Reversión de EKS](https://docs.aws.amazon.com/eks/latest/userguide/rollback-cluster.html)
- [API de compatibilidad de complementos de EKS](https://docs.aws.amazon.com/eks/latest/APIReference/API_DescribeAddonVersions.html)
- [Red de Auto Mode de EKS](https://docs.aws.amazon.com/eks/latest/userguide/auto-networking.html)
- [Prácticas recomendadas de EKS](https://docs.aws.amazon.com/eks/latest/best-practices/introduction.html)
- [Precios de EKS](https://aws.amazon.com/eks/pricing/)
- [Funciones de VPA 1.8.0](https://github.com/kubernetes/autoscaler/blob/vertical-pod-autoscaler-1.8.0/vertical-pod-autoscaler/docs/features.md)
- [Pluto](https://github.com/FairwindsOps/pluto)
- [Kubent](https://github.com/doitintl/kube-no-trouble)

### Anuncios oficiales de versiones

- [Kubernetes 1.29](https://kubernetes.io/blog/2023/12/13/kubernetes-v1-29-release/)
- [Kubernetes 1.30](https://kubernetes.io/blog/2024/04/17/kubernetes-v1-30-release/)
- [Kubernetes 1.31](https://kubernetes.io/blog/2024/08/13/kubernetes-v1-31-release/)
- [Kubernetes 1.32](https://kubernetes.io/blog/2024/12/11/kubernetes-v1-32-release/)
- [Kubernetes 1.33](https://kubernetes.io/blog/2025/04/23/kubernetes-v1-33-release/)
- [Kubernetes 1.34](https://kubernetes.io/blog/2025/08/27/kubernetes-v1-34-release/)
- [Kubernetes 1.35](https://kubernetes.io/blog/2025/12/17/kubernetes-v1-35-release/)
- [Kubernetes 1.36](https://kubernetes.io/blog/2026/04/22/kubernetes-v1-36-release/)

## Cuestionario y próximos pasos

- [Cuestionario sobre funciones y hoja de ruta de versiones](../quizzes/eks/12-kubernetes-version-roadmap-quiz.md)
- [Actualizaciones de EKS](08-eks-upgrades.md)
- [Depuración avanzada de EKS](11-eks-advanced-debugging.md)
- [Laboratorio de creación de clústeres EKS](../labs/eks/01-eks-cluster-creation-lab.md)
- [EKS Auto Mode](../eks-auto-mode/README.md)

< [Anterior: Depuración avanzada de EKS](11-eks-advanced-debugging.md) | [Tabla de contenido](../README.md) >
