# Buenas prácticas de ArgoCD

> **Base de revisión**: Argo CD 3.5.2 / Helm Chart 10.8.4 / Kustomize 5.8.1; los ejemplos de manifiestos se actualizaron al parche 3.5.13 (3.5.13 incluye Kustomize 5.8.3; los ejemplos no se volvieron a ejecutar)
> **Última actualización**: 19 de diciembre de 2026

## Tabla de contenido

- [Estructura del repositorio](#repository-structure)
- [Promoción entre entornos](#environment-promotion)
- [Administración de recursos](#resource-management)
- [Ajuste del rendimiento](#performance-tuning)
- [Recuperación ante desastres](#disaster-recovery)
- [Estrategias de actualización](#upgrade-strategies)
- [Solución de problemas](#troubleshooting)
- [Buenas prácticas de EKS](#eks-best-practices)
- [Lista de verificación para producción](#production-checklist)

## Estructura del repositorio

### Patrón de monorepo

Un solo repositorio para todas las aplicaciones y entornos:

```
gitops-repo/
├── apps/
│   ├── app-a/
│   │   ├── base/
│   │   │   ├── deployment.yaml
│   │   │   ├── service.yaml
│   │   │   └── kustomization.yaml
│   │   └── overlays/
│   │       ├── dev/
│   │       │   ├── kustomization.yaml
│   │       │   └── patch.yaml
│   │       ├── staging/
│   │       │   ├── kustomization.yaml
│   │       │   └── patch.yaml
│   │       └── production/
│   │           ├── kustomization.yaml
│   │           └── patch.yaml
│   └── app-b/
│       └── ...
├── platform/
│   ├── argocd/
│   ├── monitoring/
│   └── ingress/
└── clusters/
    ├── dev/
    ├── staging/
    └── production/
```

**Ventajas:**
- Una única fuente de verdad
- Facilidad para realizar cambios en varias aplicaciones
- CI/CD simplificado
- Una sola confirmación atómica de Git puede describir varias aplicaciones; sus implementaciones en los clústeres no constituyen una única transacción atómica

**Desventajas:**
- Puede crecer mucho
- Complejidad del control de acceso
- Punto único de fallo

![Diagrama que compara un monorepo, donde un repositorio Git contiene los directorios app-a, app-b e infra, con un polyrepo, donde los mismos componentes se dividen en tres repositorios Git independientes: app-a-repo, app-b-repo e infra-repo.](../../.gitbook/assets/en-gitops-argocd-09-best-practices-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-09-best-practices-0.html)

### Patrón de polyrepo

Repositorios separados por aplicación o equipo:

```
Organization:
├── gitops-platform/          # Platform team
│   ├── argocd/
│   ├── monitoring/
│   └── ingress/
├── gitops-team-a/            # Team A applications
│   ├── app-a/
│   └── app-b/
├── gitops-team-b/            # Team B applications
│   ├── app-c/
│   └── app-d/
└── gitops-infra/             # Infrastructure
    ├── terraform/
    └── clusters/
```

**Ventajas:**
- Responsabilidades claras
- Implementaciones independientes
- Control de acceso granular
- Repositorios más pequeños

**Desventajas:**
- Es más difícil coordinar los cambios
- Hay más repositorios que administrar
- Posibilidad de divergencias

### Estructura del repositorio de App of Apps

```
gitops-root/
├── argocd-apps/
│   ├── Chart.yaml
│   ├── values.yaml
│   ├── values-dev.yaml
│   ├── values-staging.yaml
│   ├── values-production.yaml
│   └── templates/
│       ├── _helpers.tpl
│       ├── namespace.yaml
│       ├── project.yaml
│       ├── app-a.yaml
│       ├── app-b.yaml
│       └── platform-apps.yaml
└── bootstrap/
    └── root-app.yaml
```

### Convenciones de nomenclatura recomendadas

| Tipo | Patrón | Ejemplo |
|------|---------|---------|
| Aplicación | `{app}-{env}` | `frontend-production` |
| Proyecto | `{team}` o `{env}` | `platform`, `production` |
| Namespace | `{app}` o `{app}-{env}` | `frontend`, `frontend-prod` |
| Repositorio | `gitops-{scope}` | `gitops-platform` |

## Promoción entre entornos

### Estrategia de ramas de Git

Las ramas de entorno de larga duración son una opción; los overlays basados en directorios sobre una rama main compartida suelen reducir la divergencia entre ramas. App of Apps es una capacidad administrativa: restringe el acceso al repositorio raíz y la creación de Applications secundarias. La sincronización manual de producción es una barrera independiente de un cambio de Git revisado.

### Promoción basada en directorios

Promociona el mismo artefacto probado sin volver a compilarlo para cada entorno. Estos ejemplos presuponen bases existentes y etiquetas inmutables impuestas por el registro; prefiere los digests cuando no se garantice la inmutabilidad de las etiquetas. Cambiar el contenido de una etiqueta mutable no actualiza por sí mismo Git ni la plantilla de Pod de un Deployment. El nombre de la imagen base es `my-app`; aplica juntas las transformaciones de nombre y etiqueta en el overlay. Un overlay que coincida con un nombre antiguo no actualizará una imagen cuyo nombre ya haya cambiado la base.

```yaml
# overlays/dev/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
images:
  - name: my-app
    newName: my-registry/my-app
    newTag: v1.2.3

---
# overlays/staging/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
images:
  - name: my-app
    newName: my-registry/my-app
    newTag: v1.2.3

---
# overlays/production/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
images:
  - name: my-app
    newName: my-registry/my-app
    newTag: v1.2.3
```

### Canalización de promoción automatizada

Este flujo de trabajo abre una PR para un **digest ya probado**. Adapta el registro y la ruta del overlay del ejemplo. Proporciona `GITOPS_PR_TOKEN` mediante un token de GitHub App o un token con alcance limitado que tenga acceso de escritura a contents/pull requests en el repositorio de destino. Los cambios realizados con el GITHUB_TOKEN predeterminado tienen restricciones para activar flujos de trabajo posteriores; verifica que puedan ejecutarse las comprobaciones necesarias. Impón las revisiones, pruebas y políticas de artefactos mediante reglas de repositorio/protección de ramas.

```yaml
name: Promote tested image to production
on:
  workflow_dispatch:
    inputs:
      digest:
        description: 'Tested image digest (sha256: followed by 64 hex characters)'
        required: true
        type: string
permissions:
  contents: read
concurrency:
  group: promote-production
  cancel-in-progress: false
jobs:
  promote:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: Install verified Kustomize
        shell: bash
        run: |
          set -euo pipefail
          tool_dir="$RUNNER_TEMP/kustomize-bin"
          mkdir -p "$tool_dir"
          cd "$tool_dir"
          curl -fsSL -o kustomize.tar.gz \
            https://github.com/kubernetes-sigs/kustomize/releases/download/kustomize/v5.8.3/kustomize_v5.8.3_linux_amd64.tar.gz
          echo "cb9e31198d3f63b44848bd0afc4c8efc56e6cfef9c93a4a39a211940e6decd61  kustomize.tar.gz" | sha256sum -c -
          tar -xzf kustomize.tar.gz kustomize
          echo "$tool_dir" >> "$GITHUB_PATH"
      - name: Update production overlay
        env:
          IMAGE_DIGEST: ${{ inputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          [[ "$IMAGE_DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]] || exit 1
          cd overlays/production
          kustomize edit set image "my-app=my-registry/my-app@${IMAGE_DIGEST}"
          kustomize build . > /dev/null
      - name: Create reviewed promotion PR
        uses: peter-evans/create-pull-request@197560e40247a4a511e4a792e6dbcfbcabd37b03 # v8.1.4
        with:
          token: ${{ secrets.GITOPS_PR_TOKEN }}
          branch: promote-production
          title: 'Promote tested image to production'
          commit-message: 'chore: promote tested image digest'
          add-paths: overlays/production/kustomization.yaml
          body: |
            Promote the already tested image digest: ${{ inputs.digest }}
            Require the repository's validation and approval checks before merging.
```

## Administración de recursos

### Recursos de los componentes

Estos valores de Chart 10.8.4 son **puntos de partida para mediciones**, no una tabla de dimensionamiento garantizada. Combínalos con tus valores existentes y conserva un único responsable de la implementación. El chart proporciona los nombres de contenedor y los tipos de carga de trabajo correctos; evita los parches incompletos de Deployment que agregan un contenedor por accidente.

```yaml
fullnameOverride: argocd
controller:
  replicas: 1
  resources:
    requests:
      cpu: 500m
      memory: 1Gi
    limits:
      cpu: '2'
      memory: 4Gi
server:
  replicas: 2
  resources:
    requests:
      cpu: 100m
      memory: 256Mi
    limits:
      cpu: 500m
      memory: 512Mi
repoServer:
  replicas: 2
  resources:
    requests:
      cpu: 200m
      memory: 512Mi
    limits:
      cpu: '1'
      memory: 2Gi
```

| Medición | Orientación para el ajuste |
|---|---|
| Tiempo de generación de manifiestos, solicitudes simultáneas, tamaño del repositorio | CPU/memoria de repo-server, paralelismo, disco |
| Cantidad de recursos por clúster y memoria de watch/caché | Memoria del Controller y distribución entre clústeres |
| Retraso en las colas de reconciliación/sincronización y limitación de la API | Concurrencia de procesadores junto con la capacidad de la API de destino |
| Limitación de CPU, OOM y reinicios | Solicitudes/límites junto con la ejecución simultánea |

La cantidad de aplicaciones por sí sola no establece un umbral de fragmentación de 100/500 aplicaciones. Redis es una caché reconstruible, pero perderla puede provocar carga de recálculo y latencia. Aplica los requisitos previos de nodos/anti-affinity/PDB de la [sección de instalación de HA](01-installation.md#high-availability-setup). No repliques todos los componentes sin evaluar la necesidad.

### HPA opcional de repo-server

Esto requiere Metrics Server y solicitudes de CPU. Cuando HPA está habilitado, controla la cantidad de réplicas. El escalado por CPU no explica todos los cuellos de botella de generación de manifiestos; escalar únicamente según la memoria persistente de la caché puede mantener réplicas innecesarias en ejecución.

```yaml
repoServer:
  autoscaling:
    enabled: true
    minReplicas: 2
    maxReplicas: 5
    targetCPUUtilizationPercentage: 70
    targetMemoryUtilizationPercentage: null
    behavior:
      scaleDown:
        stabilizationWindowSeconds: 300
```

## Ajuste del rendimiento

### Ubicación y significado de la configuración

Combina estos valores con los mismos valores de Helm. `configs.params` genera `argocd-cmd-params-cm`; `configs.cm` genera `argocd-cm`. Los valores que se consumen mediante parámetros de línea de comandos o variables de entorno requieren que se reinicie el controller/repo-server/server afectado; verifica el Pod renderizado y los registros de inicio.

```yaml
configs:
  params:
    controller.status.processors: '20'
    controller.operation.processors: '10'
    controller.repo.server.timeout.seconds: '180'
    server.repo.server.timeout.seconds: '180'
    reposerver.parallelism.limit: '2'
    reposerver.repo.cache.expiration: 24h
    reposerver.git.request.timeout: 30s
    reposerver.git.lsremote.parallelism.limit: '5'
  cm:
    timeout.reconciliation: 300s
    timeout.reconciliation.jitter: 60s
    application.resourceTrackingMethod: annotation
repoServer:
  env:
  - name: ARGOCD_EXEC_TIMEOUT
    value: 2m
```

- Los procesadores de estado/operación controlan la concurrencia, no la frecuencia de sondeo; 20/10 son los valores predeterminados de concurrencia.
- El tiempo de espera RPC de 180 segundos de repo-server, el tiempo de espera de ejecución de herramientas de dos minutos y el tiempo de espera de solicitudes de Git de treinta segundos son límites distintos. Identifica la etapa lenta y el comportamiento de cancelación antes de aumentarlos.
- `reposerver.parallelism.limit` limita la generación simultánea de manifiestos, no el TTL de la caché. Pruébalo con carga frente a los límites de memoria/procesos.
- La reconciliación periódica predeterminada es de 120 segundos más hasta 60 segundos de fluctuación. El ejemplo usa 300 + 60 segundos (de cinco a seis minutos); los webhooks y otras causas de actualización son independientes.
- `application.resourceTrackingMethod` establece el seguimiento de recursos, no la frecuencia de actualización. Revisa los efectos de la migración antes de cambiar un método de seguimiento existente.

### Fragmentación de varios clústeres de destino

La unidad de fragmentación predeterminada es el **clúster** de destino. Aumentar las réplicas no distribuye de manera uniforme todas las Applications que apuntan a un mismo clúster. El chart coordina las réplicas de StatefulSet con `ARGOCD_CONTROLLER_REPLICAS`. En esta versión, la distribución round-robin/hash consistente y la distribución dinámica de clústeres son experimentales; no las presentes como valores predeterminados universales para producción.

```yaml
controller:
  replicas: 3
configs:
  params:
    controller.sharding.algorithm: legacy
```

### Límites de las Applications y HPA

Divide las Applications grandes según los límites de responsabilidad y ciclo de vida. Las divisiones arbitrarias por tipo de recurso complican las dependencias entre Secret/Service/Deployment y el orden de eliminación. Las Applications secundarias de App of Apps no constituyen una única implementación atómica.

Este ejemplo presupone que ya existen el proyecto `workloads`, el namespace de destino y un HPA que controla el Deployment `my-app`. Es preferible omitir las réplicas de Git; si es necesario, limita las exclusiones de diff/apply a ese recurso. Haz que `ignoreDifferences.name` coincida con el nombre final después de cualquier prefijo/sufijo de Kustomize. `ApplyOutOfSyncOnly` optimiza los destinos de apply; no cambia la frecuencia de sincronización.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: large-app
  namespace: argocd
spec:
  project: workloads
  source:
    repoURL: https://github.com/myorg/gitops.git
    targetRevision: main
    path: overlays/production
  destination:
    server: https://kubernetes.default.svc
    namespace: my-app-production
  syncPolicy:
    automated:
      enabled: true
      prune: true
      selfHeal: true
    syncOptions:
    - ApplyOutOfSyncOnly=true
    - RespectIgnoreDifferences=true
  ignoreDifferences:
  - group: apps
    kind: Deployment
    name: my-app
    namespace: my-app-production
    jsonPointers:
    - /spec/replicas
```

## Recuperación ante desastres

### Alcance de las copias de seguridad

`argocd admin export` exporta Applications/AppProjects/ApplicationSets, cuatro ConfigMaps principales y determinados Secrets de Argo CD. **No es una copia de seguridad completa del namespace**. No des por sentado que incluye cmd-params, la configuración de Notifications/CMP y los Secrets de TLS/notificaciones administrados por separado. Comprueba también los namespaces adicionales configurados para Application/ApplicationSet.

Usa una versión de CLI compatible, un kubecontext verificado, la herramienta `age` y un destinatario público aprobado. Guarda las identidades privadas por separado y prueba el descifrado/la recuperación. La instantánea complementaria cifra todos los ConfigMaps/Secrets del namespace, incluidos posiblemente los Secrets de versión de Helm. Selecciona los objetos necesarios durante la recuperación; no apliques sin más toda la instantánea complementaria.

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${ARGO_BACKUP_RECIPIENT:?Set the approved age public recipient}"
ARGO_BACKUP_DIR="./argocd-backup-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -m 700 "$ARGO_BACKUP_DIR"
kubectl config current-context
kubectl get configmap argocd-cm -n argocd -o name

argocd admin export -n argocd |
  age --recipient "$ARGO_BACKUP_RECIPIENT" --output "$ARGO_BACKUP_DIR/data.yaml.age.tmp"
mv "$ARGO_BACKUP_DIR/data.yaml.age.tmp" "$ARGO_BACKUP_DIR/data.yaml.age"

# Supplement: all namespace ConfigMaps/Secrets, including custom configuration.
kubectl get configmaps,secrets -n argocd -o yaml |
  age --recipient "$ARGO_BACKUP_RECIPIENT" --output "$ARGO_BACKUP_DIR/namespace-config.yaml.age.tmp"
mv "$ARGO_BACKUP_DIR/namespace-config.yaml.age.tmp" "$ARGO_BACKUP_DIR/namespace-config.yaml.age"
```

Conserva también los manifiestos de instalación/valores de Helm fijados, los CRD y los controllers de extensiones, así como los procedimientos de recuperación para Secrets/KMS externos, SSO, DNS y certificados. Las bases de datos/PV de las aplicaciones requieren copias de seguridad independientes. Elige la frecuencia y la retención de las copias de seguridad según tu RPO/RTO y tu política de acceso.

### Alternativa de copia de seguridad de configuración con Velero

Este Schedule presupone una instalación de Velero y un BackupStorageLocation `aws-s3` disponible. Verifica la zona horaria de la programación, el cifrado y el control de acceso. Un selector de etiquetas part-of puede omitir Applications creadas por usuarios, por lo que el ejemplo no aplica ese filtro. La recuperación de CRD/instalación/PV sigue siendo una parte independiente de la recuperación ante desastres.

```yaml
apiVersion: velero.io/v1
kind: Schedule
metadata:
  name: argocd-config-backup
  namespace: velero
spec:
  schedule: 0 2 * * *
  template:
    includedNamespaces:
    - argocd
    includedResources:
    - applications.argoproj.io
    - applicationsets.argoproj.io
    - appprojects.argoproj.io
    - secrets
    - configmaps
    includeClusterResources: false
    storageLocation: aws-s3
    ttl: 720h0m0s
```

### Recuperación por etapas

Primero prepara una **instalación de recuperación aislada** con la versión y el método de instalación originales. Establece un único administrador activo para que las instancias principal y de recuperación no modifiquen las mismas cargas de trabajo al mismo tiempo. En el diseño predeterminado de StatefulSet, detén los controllers de Application y ApplicationSet mientras inspeccionas los cambios importados. Adapta el tipo de carga de trabajo si se utiliza distribución dinámica.

```bash
set -euo pipefail
umask 077
: "${ARGO_BACKUP_FILE:?Set the encrypted data.yaml.age path}"
: "${ARGO_BACKUP_IDENTITY:?Set the protected age identity file}"

# Fresh, isolated recovery installation: default StatefulSet controller layout.
kubectl config current-context
kubectl scale statefulset/argocd-application-controller -n argocd --replicas=0
kubectl scale deployment/argocd-applicationset-controller -n argocd --replicas=0

ARGO_RESTORE_DIR="$(mktemp -d)"
trap 'rm -rf "$ARGO_RESTORE_DIR"' EXIT
age --decrypt --identity "$ARGO_BACKUP_IDENTITY" "$ARGO_BACKUP_FILE" \
  > "$ARGO_RESTORE_DIR/data.yaml"
argocd admin import -n argocd --dry-run "$ARGO_RESTORE_DIR/data.yaml"
# Keep controllers stopped while reviewing the recovery copy and destinations.
```

Revisa el archivo de recuperación protegido en el mismo shell: clústeres/namespaces de destino, credenciales de repositorios/clústeres, finalizers de eliminación, políticas de sincronización automatizada y campos `operation` almacenados. Para suspender la sincronización automática, actualiza tanto las Applications como las plantillas de ApplicationSet y elimina las operaciones pendientes de la copia de recuperación. Antes de reiniciar los controllers, comprueba si la fuente de Git/Helm revertiría estas suspensiones.

```bash
argocd admin import -n argocd "$ARGO_RESTORE_DIR/data.yaml"
```

Recupera los ConfigMaps/Secrets complementarios necesarios y las dependencias externas; luego, restaura las réplicas de los controllers a partir de la configuración de instalación revisada. Inspecciona las diferencias/el estado de Applications representativas antes de reanudar las implementaciones individualmente. Sincronizar todas las aplicaciones, importar con `--prune` o eliminar el namespace no son pasos de recuperación predeterminados.

## Estrategias de actualización

### Versión y responsable de la instalación

El ejemplo se dirige a una actualización de parche 3.5.x revisada a 3.5.13, no a un salto incondicional desde 2.x o versiones menores anteriores. Revisa en entornos que no sean de producción todas las notas de migración de versiones menores/mayores intermedias, las combinaciones probadas de Kubernetes y los cambios de CRD/RBAC/SSO/CMP. Conserva el responsable existente de manifiestos/Helm/GitOps. No apliques este procedimiento autoadministrado a la capacidad de Argo CD administrada por EKS.

```bash
# Example: reviewed 3.5.x patch upgrade to 3.5.13, manifest-managed non-HA install.
kubectl config current-context
argocd version
kubectl apply --server-side -n argocd \
  -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.13/manifests/install.yaml
kubectl rollout status deployment/argocd-server -n argocd --timeout=5m
kubectl rollout status deployment/argocd-repo-server -n argocd --timeout=5m
kubectl rollout status statefulset/argocd-application-controller -n argocd --timeout=5m
kubectl rollout status deployment/argocd-applicationset-controller -n argocd --timeout=5m
kubectl rollout status deployment/argocd-notifications-controller -n argocd --timeout=5m
argocd version
argocd app list
```

Para una instalación de manifiestos de HA, usa `manifests/ha/install.yaml`; para overlays personalizados, actualiza y renderiza la base fijada. La aplicación del lado del servidor gestiona los CRD de gran tamaño. Inspecciona primero los conflictos de propiedad de campos; usa `--force-conflicts` de la guía oficial solo cuando se pretenda transferir la propiedad. Que los Pods se implementen correctamente no completa la validación de la migración, SSO, diff y sincronización.

### Alternativa para instalaciones administradas con Helm

El chart 10.8.4 revisado implementa Argo CD v3.5.2, por lo que esta vía con Helm no llega al parche 3.5.13 usado anteriormente. No hay ningún chart argo-cd que incluya 3.5.13: el último chart 3.5.x es 10.11.7 (v3.5.7) y 10.12+ implementa Argo CD 3.6, por lo que la vía con Helm no puede llegar a este parche sin una actualización de versión menor revisada.

```bash
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update argo
helm upgrade argocd argo/argo-cd --version 10.8.4 \
  --namespace argocd -f reviewed-values.yaml --dry-run=server --hide-secret
# After reviewing the dry run and the version-specific migration notes:
helm upgrade argocd argo/argo-cd --version 10.8.4 \
  --namespace argocd -f reviewed-values.yaml --wait --timeout 10m
```

`--hide-secret` suprime los manifiestos de Secret en la salida de la ejecución de prueba; comprueba también si hay valores confidenciales insertados en otros lugares. Los cambios de CRD, datos persistentes e integraciones quizá no se reviertan al restablecer una imagen anterior, así que conserva un plan de copia de seguridad/recuperación probado.

### Límites de la validación en paralelo

Dos namespaces en un mismo clúster siguen compartiendo CRD y otros recursos con alcance de clúster. Cambiar solo el namespace de instalación no modifica los subjects de ClusterRoleBinding. Kubernetes no tiene un comando `kubectl rename namespace`. Es preferible validar en un clúster independiente y planificar explícitamente las credenciales, los identificadores de seguimiento/instancia, los controllers activos y el cambio de tráfico. Eliminar el namespace antiguo puede desencadenar, mediante los finalizers de Application, la eliminación de las cargas de trabajo administradas.

## Solución de problemas

### Inspeccionar la sincronización y las diferencias

```bash
argocd app get my-app
argocd app diff my-app
argocd app history my-app
argocd app resources my-app
kubectl describe application my-app -n argocd
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-application-controller --tail=100

# Re-check desired state after identifying the cause; this does not apply resources.
argocd app get my-app --refresh
# Invalidates the cached target manifests for this Application; use sparingly.
argocd app get my-app --hard-refresh
```

`--force` no es una opción genérica para solucionar problemas y puede volver a crear recursos. La actualización forzada de la caché no aplica ni revierte las cargas de trabajo, pero vuelve a generar manifiestos; evita ejecutarla repetidamente en todas las aplicaciones.

### Repositorios y webhooks

```bash
argocd repo list
argocd repo get https://github.com/myorg/myrepo.git
kubectl logs -n argocd deployment/argocd-repo-server --tail=100
kubectl get secrets -n argocd -l argocd.argoproj.io/secret-type=repository
kubectl logs -n argocd deployment/argocd-server --tail=100 | grep -i webhook
```

Comprueba la confianza de TLS/SSH, el alcance de las credenciales, DNS/egress y las firmas, URL y registros de entrega de los webhooks del proveedor. Enumerar los nombres de Secret no requiere mostrar los valores de las credenciales. `argocd repo update --repo-cache-expiration` no es un comando válido para configurar la caché.

### OOM y procesamiento lento

```bash
kubectl top pods -n argocd
kubectl get pods -n argocd
kubectl describe pods -n argocd -l app.kubernetes.io/name=argocd-repo-server
argocd app get my-app -o json |
  jq '.status.operationState | {phase, startedAt, finishedAt}'
```

Distingue OOMKilled de la limitación de CPU, la presión sobre el disco de clonación, los manifiestos grandes, los tiempos de espera de Git y la limitación de la API. Ajusta los recursos/la concurrencia mediante el responsable de Helm/Git. Eliminar todos los Pods de repo-server no borra la caché de manifiestos de Redis y añade interrupciones/carga de clonación.

### Comprobaciones adicionales

```bash
argocd app manifests my-app
argocd app list -o wide
argocd cluster list
argocd cluster get https://my-target-cluster.example.com
kubectl logs -n argocd statefulset/argocd-application-controller --tail=100
kubectl logs -n argocd deployment/argocd-server --tail=100
kubectl logs -n argocd deployment/argocd-repo-server --tail=100
```

Los manifiestos renderizados pueden incluir Secrets generados; no los incluyas en registros compartidos. El controller predeterminado es un StatefulSet; si está habilitada la distribución dinámica, inspecciona el Deployment real. Limita el registro temporal de depuración al componente afectado y administra su reinicio y eliminación.

## Buenas prácticas de EKS

### Credenciales de AWS

El ARN de rol de una ServiceAccount por sí solo no basta para acceder al EKS de destino. Configura la autenticación EKS del controller/server, los permisos para asumir el rol, las entradas de acceso del EKS de destino o la asignación de autenticación heredada y RBAC de Kubernetes. Asigna a repo-server un rol independiente con los mínimos privilegios solo cuando el acceso a S3/OCI/CMP lo requiera. También se necesita una relación de confianza OIDC de IRSA o una asociación de Pod Identity; esto no equivale a la autorización para extraer imágenes. Sigue la [sección de instalación de EKS](01-installation.md#argocd-on-amazon-eks) para conocer el destino y las ServiceAccounts correspondientes.

### ALB interno con HTTPS

Esto requiere AWS Load Balancer Controller, conectividad administrativa a la VPC, DNS/certificado ACM coincidentes, grupos de seguridad restringidos y SSO. Sustituye el ARN del certificado y el nombre de host. El backend sigue usando HTTPS con `server.insecure=false`; el acceso de CLI a través de este único grupo de destino HTTP usa `--grpc-web`.

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: argocd
  namespace: argocd
  annotations:
    alb.ingress.kubernetes.io/scheme: internal
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/backend-protocol: HTTPS
    alb.ingress.kubernetes.io/healthcheck-protocol: HTTPS
    alb.ingress.kubernetes.io/healthcheck-path: /healthz
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS":443}]'
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:ap-northeast-2:123456789012:certificate/REPLACE_WITH_CERTIFICATE_ID
    alb.ingress.kubernetes.io/ssl-policy: ELBSecurityPolicy-TLS13-1-2-2021-06
spec:
  ingressClassName: alb
  rules:
  - host: argocd.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: argocd-server
            port:
              number: 443
```

Adjunta un AWS WAF Web ACL regional revisado en la misma región mediante su anotación independiente. Verifica la política del bucket de registros de acceso del ALB y la región. No habilites de forma predeterminada opciones sujetas a suscripción o con costo, como Shield Advanced.

### Actualizaciones de versión de EKS

Comprueba las combinaciones probadas de versiones actuales/de destino de EKS y Argo CD, la compatibilidad de add-ons/CRD/nodos/kubelet y las API eliminadas. Actualiza los planos de control de EKS de una versión menor a la siguiente; las actualizaciones de nodos/add-ons son independientes. Una actualización de versión in situ no requiere cambiar el endpoint de API existente. Un clúster de reemplazo sí requiere actualizar el endpoint/CA/acceso.

Si suspendes la sincronización automática, registra la configuración original y cambia el responsable de Git/ApplicationSet. Un cambio de CLI únicamente en una Application secundaria puede ser revertido por su padre. Tras verificar la conectividad, las diferencias y una sincronización de muestra, restaura la política **original** de prune/selfHeal/automatización en vez de habilitar la automatización incondicionalmente.

## Lista de verificación para producción

- [ ] Verificar SSO/RBAC/TLS y el acceso de recuperación antes de deshabilitar el administrador predeterminado
- [ ] Cifrar/externar los Secrets y limitar el alcance de las credenciales de repositorios/clústeres
- [ ] Medir los recursos, la concurrencia y si se necesita fragmentar por clúster
- [ ] Verificar los nodos/anti-affinity/PDB de HA y las réplicas/la elección de líder específicas de cada componente
- [ ] Validar la selección de métricas/ServiceMonitor y la entrega de alertas; recopilar registros JSON y eventos/auditoría de Kubernetes
- [ ] Aplicar las restricciones de origen/destino de AppProject, las ventanas de sincronización y las PR de promoción revisadas
- [ ] Probar el descifrado de copias de seguridad cifradas, la recuperación de configuración complementaria y la recuperación ante desastres con un único administrador
- [ ] Mantener procedimientos operativos para la actualización por versión, la solución de problemas y la restauración de la configuración

## Referencias

- [Buenas prácticas](https://argo-cd.readthedocs.io/en/release-3.5/user-guide/best_practices/)
- [Alta disponibilidad y escalado](https://argo-cd.readthedocs.io/en/release-3.5/operator-manual/high_availability/)
- [Implementación y alcance de las copias de seguridad](https://github.com/argoproj/argo-cd/blob/v3.5.13/cmd/argocd/commands/admin/backup.go)
- [Guía de actualización](https://argo-cd.readthedocs.io/en/release-3.5/operator-manual/upgrading/overview/)
- [Valores de Chart 10.8.4](https://github.com/argoproj/argo-helm/blob/argo-cd-10.8.4/charts/argo-cd/values.yaml)
- [Versión incluida de Kustomize](https://github.com/argoproj/argo-cd/blob/v3.5.13/hack/tool-versions.sh)
- [Programaciones de Velero](https://velero.io/docs/main/backup-reference/#schedule-a-backup)

## Cuestionario

Prueba el [cuestionario sobre buenas prácticas](../../quizzes/gitops/argocd/09-best-practices-quiz.md).
