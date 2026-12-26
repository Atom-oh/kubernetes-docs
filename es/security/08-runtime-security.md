# Seguridad en tiempo de ejecución

> **Última actualización**: 16 de octubre de 2026
> **Base de validación**: Falco 0.45.0 / chart 9.2.0, Falcosidekick 2.35.0 / chart 0.14.0, Tetragon 1.7.1. Verifique la compatibilidad con el kernel, el sistema operativo y el tipo de nodo reales.

La seguridad en tiempo de ejecución observa la actividad de procesos, archivos y redes, y restringe operaciones seleccionadas mediante políticas probadas. **Una alerta no demuestra que haya habido una intrusión; la detección y la prevención requieren pruebas independientes.** Esta guía se verificó con CLI locales, esquemas, Helm y eventos sintéticos. No se utilizó ningún clúster real, programa BPF del kernel ni canal de notificaciones.

<span id="container-runtime-threats"></span>
<span id="detection-technologies"></span>

## Panorama de amenazas en tiempo de ejecución

| Punto de observación | Qué puede mostrar | Limitaciones |
|---|---|---|
| Llamada al sistema/hook del kernel | Ejecución de procesos, acceso a archivos, intentos de conexión | Compruebe los eventos descartados, los privilegios, la compatibilidad con el kernel y los filtros |
| Auditoría de Kubernetes | Solicitante de la API, verbo, objeto, estado de respuesta | No muestra todas las operaciones de procesos/archivos dentro de un Pod |
| Flujo de red | Conexiones, descartes, veredictos de políticas | Un puerto o una conexión cifrada por sí solos no demuestran una intención maliciosa |
| Política de imágenes/admisión | Vulnerabilidades, firmas, configuración del Pod | No detecta todos los comportamientos posteriores al despliegue |

eBPF por sí solo no garantiza una baja sobrecarga ni seguridad. Mida los hooks, el volumen de eventos, el filtrado, el costo de salida, la CPU y la memoria en los nodos reales. No termine automáticamente un proceso de producción solo porque su nombre de comando coincida con un indicador.

Las herramientas de ejecución observan el comportamiento mientras ocurre. Para saber qué está configurado para iniciarse automáticamente en un nodo y quién colocó esos archivos allí, se necesita un inventario independiente. Consulte [Principios del inicio automático de systemd y el origen de los archivos](../basics/07-systemd-autostart-file-origin.md).

<span id="default-rule-examples"></span>

## Falco

### Descripción general de Falco

Falco evalúa eventos según reglas. Una ruta típica de llamadas al sistema es `Linux event → modern eBPF/kmod capture → Falco filter/rule → JSON output → Falcosidekick → notification/storage`. Slack y PagerDuty son integraciones posteriores, no clientes nativos de Slack dentro del motor de reglas de Falco.

La distribución 0.45.0 incluye el plugin de contenedores 0.7.4. Este proporciona campos como container.id, por lo que deshabilitar todos los plugins impide compilar o ejecutar reglas que usan esos campos. Verifique los sockets de tiempo de ejecución, la recopilación de metadatos de Kubernetes y los permisos de acceso.

### Instalación de Falco (EKS)

Este ejemplo está dirigido a nodos EC2 Linux cuyo acceso al host usted administra. No dé por sentado que un DaemonSet puede ejecutarse en Fargate u otros hosts restringidos. Verifique los requisitos de kernel/BTF/capacidades de eBPF moderno. Chart 9.2.0 admite los tipos de controlador explícitos `modern_ebpf` y `kmod`; no conserve la configuración antigua `ebpf`.

Descargue el [directorio del ejemplo](https://github.com/Atom-oh/kubernetes-docs/tree/main/examples/security/runtime-security) y ejecute estos comandos desde `examples/security/runtime-security`. El [README del ejemplo](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/runtime-security/README.md) describe los tres archivos de valores y las reglas.

```bash
helm repo add falcosecurity https://falcosecurity.github.io/charts
helm repo update falcosecurity
helm upgrade --install falcosidekick falcosecurity/falcosidekick \
  --version 0.14.0 --namespace falco --create-namespace \
  --values falcosidekick-values.yaml
helm upgrade --install falco falcosecurity/falco \
  --version 9.2.0 --namespace falco \
  --values falco-values.yaml
```

La appVersion del chart de Sidekick difiere de la etiqueta de imagen predeterminada, por lo que el ejemplo fija explícitamente image.tag en 2.35.0. Prepare primero el Secret con las credenciales de salida y las CRD de Prometheus Operator. Si falta el Secret, puede impedirse el inicio del Pod. En un laboratorio mínimo, deshabilite las opciones de notificaciones/métricas que no se utilicen.

```yaml
driver:
  kind: modern_ebpf
metrics:
  enabled: true
serviceMonitor:
  create: true
falcosidekick:
  enabled: false
falco:
  json_output: true
  json_include_output_property: true
  http_output:
    enabled: true
    url: http://falcosidekick.falco.svc:2801
customRules:
  documentation-rules.yaml: |-
    - macro: doc_spawned
      condition: evt.type in (execve, execveat) and evt.res = SUCCESS
    - macro: doc_container
      condition: container.id != host
    - rule: Documentation shell execution
      desc: Observe successful shell process execution in a container; not proof of compromise.
      condition: doc_spawned and doc_container and proc.name in (bash, sh, dash, zsh)
      output: Shell process observed (proc=%proc.name command=%proc.cmdline container=%container.id)
      priority: NOTICE
      tags:
      - documentation
      - process
    - rule: Documentation service account token read
      desc: Observe read access to the default projected service account token path; legitimate
        clients also read it.
      condition: evt.type in (open, openat, openat2) and evt.is_open_read
        = true and fd.num >= 0 and doc_container and fd.name startswith /var/run/secrets/kubernetes.io/serviceaccount/
      output: Service account path read (proc=%proc.name file=%fd.name container=%container.id)
      priority: NOTICE
      tags:
      - documentation
      - credential_access
```


La configuración envía tráfico HTTP al Service ClusterIP de falcosidekick, que se instala por separado. Compartir un espacio de nombres no autentica ni cifra el tráfico. Configure la política de acceso y TLS/mTLS de acuerdo con el límite de confianza real, y verifique la conectividad entre el nodo y Falco. Falco usa campos en snake_case, como json_output y http_output. Los antiguos jsonOutput/httpOutput y las opciones grpc eliminadas no superan la validación del esquema 0.45.0.

### Estructura de las reglas de Falco

Estas reglas definen sus propias macros necesarias y evitan reemplazar nombres de reglas predeterminados. Si desea cambiar una regla existente, use la sintaxis de sobrescritura del conjunto de reglas fijado.

```yaml
- macro: doc_spawned
  condition: evt.type in (execve, execveat) and evt.res = SUCCESS
- macro: doc_container
  condition: container.id != host
- rule: Documentation shell execution
  desc: Observe successful shell process execution in a container; not proof of compromise.
  condition: doc_spawned and doc_container and proc.name in (bash, sh, dash, zsh)
  output: Shell process observed (proc=%proc.name command=%proc.cmdline container=%container.id)
  priority: NOTICE
  tags:
  - documentation
  - process
- rule: Documentation service account token read
  desc: Observe read access to the default projected service account token path; legitimate
    clients also read it.
  condition: evt.type in (open, openat, openat2) and evt.is_open_read
    = true and fd.num >= 0 and doc_container and fd.name startswith /var/run/secrets/kubernetes.io/serviceaccount/
  output: Service account path read (proc=%proc.name file=%fd.name container=%container.id)
  priority: NOTICE
  tags:
  - documentation
  - credential_access
```


Tras eliminar los eventos enter, Falco 0.45.0 advierte que evt.dir está obsoleto. Estos ejemplos seleccionan directamente los eventos de ejecución y lectura que se completaron correctamente. Los clientes legítimos de Kubernetes leen tokens de cuentas de servicio, por lo que la señal de lectura por sí sola no constituye «acceso no autorizado». Combínela con líneas base de cargas de trabajo, binarios aprobados e identidad del Pod.

### Escritura de reglas personalizadas

| Patrón | Posible señal | Matiz necesario |
|---|---|---|
| Sospecha de minería | Nombres de procesos, cadenas de pool/stratum, uso inusual de recursos | Cambiar el nombre y la computación legítima pueden evadir o activar heurísticas |
| Sospecha de shell inversa | Cadenas de conexión en los argumentos de shell y flujos salientes inusuales | El fd.name de un evento exec no demuestra que haya una conexión de red |
| Escalada de privilegios | Cambios en credenciales, configuración SUID, capacidades | Compruebe el significado de user.uid/proc.uid/proc.suid y que la operación se haya completado correctamente |
| Sospecha de escape | Acceso a espacios de nombres/rutas del host y montajes inusuales | Las cadenas nsenter o /.dockerenv no demuestran que se haya producido un escape |

La compilación de reglas no mide la eficacia de la detección. Pruebe eventos sintéticos/autorizados de laboratorio, cargas de trabajo normales, metadatos faltantes y contadores de eventos descartados antes de un despliegue por etapas. Los argumentos, las rutas y los registros pueden contener secretos; restrinja los campos de eventos, la retención y el acceso.

### Configuración de alertas de Falco

```yaml
config:
  existingSecret: falcosidekick-output-credentials
  slack:
    minimumpriority: warning
  pagerduty:
    minimumpriority: critical
  aws:
    region: ap-northeast-2
    cloudwatchlogs:
      loggroup: /falco/alerts
      logstream: documentation
      minimumpriority: warning
  elasticsearch:
    minimumpriority: warning
    checkcert: true
webui:
  enabled: false
serviceMonitor:
  enabled: true
image:
  tag: 2.35.0
```


falcosidekick-output-credentials es un Secret existente del mismo espacio de nombres que se lee mediante envFrom. Proporcione solo las variables de las salidas aprobadas, como SLACK_WEBHOOKURL, PAGERDUTY_ROUTINGKEY y ELASTICSEARCH_HOSTPORT/USERNAME/PASSWORD, mediante su proceso de gestión de secretos. Escribir `${ELASTIC_PASSWORD}` dentro de los valores de Helm no realiza sustitución de shell. No exponga credenciales en Git, líneas de comandos ni registros de revisión.

La configuración de AWS debe estar bajo config.aws. Verifique la identidad de la carga de trabajo y limite las acciones/recursos de IAM a los grupos/flujos de registros previstos. minimumpriority usa emergency/alert/critical/error/warning/notice/informational/debug, no `high`. Compruebe las condiciones de activación, los reintentos y las métricas de error de cada salida. El ejemplo deshabilita la interfaz web.

<span id="tetragon-installation"></span>
<span id="tracingpolicy-basic-structure"></span>
<span id="process-monitoring"></span>

## Tetragon

### Descripción general de Tetragon

Tetragon puede ejecutarse independientemente de Cilium CNI. Distinga los eventos integrados process_exec/exit de los hooks adicionales de TracingPolicy. El flujo es `kernel hook → selector → Post/supported action → JSON/gRPC/metrics`; la CRD de Kubernetes no se ejecuta dentro del kernel.

```bash
helm repo add cilium https://helm.cilium.io
helm repo update cilium
helm upgrade --install tetragon cilium/tetragon \
  --version 1.7.1 --namespace kube-system --values tetragon-values.yaml
```

```yaml
tetragon:
  enableProcessCred: true
  enableProcessNs: true
```


Compruebe que el operador y las CRD estén listos, así como el kernel, BTF y las capacidades de cada nodo. La representación de Helm no demuestra que los hooks estén asociados. Los ejemplos con espacio de nombres se dirigen a las cargas de trabajo de demo-app; confirme el alcance efectivo del tipo de política y del hook elegidos.

### Supervisión del acceso a archivos

```yaml
apiVersion: cilium.io/v1alpha1
kind: TracingPolicyNamespaced
metadata:
  name: documentation-file-observe
  namespace: demo-app
spec:
  kprobes:
  - call: security_file_permission
    syscall: false
    args:
    - index: 0
      type: file
    - index: 1
      type: int
    selectors:
    - matchArgs:
      - index: 0
        operator: Prefix
        values:
        - /etc/shadow
        - /root/.ssh/
      - index: 1
        operator: Mask
        values:
        - '4'
      matchActions:
      - action: Post
```


El segundo argumento de `security_file_permission(struct file *, int mask)` es una máscara de permisos: MAY_READ=4, MAY_WRITE=2. Asignar «index 1 = open flags» a la función security_file_open, que tiene un único argumento, es incorrecto. Las marcas de apertura O_WRONLY=1/O_RDWR=2 también difieren de esta máscara de permisos. Este hook por sí solo no cubre todas las operaciones mmap/truncate/modificación de archivos.

### Supervisión de red

```yaml
apiVersion: cilium.io/v1alpha1
kind: TracingPolicyNamespaced
metadata:
  name: documentation-outbound-observe
  namespace: demo-app
spec:
  kprobes:
  - call: tcp_connect
    syscall: false
    args:
    - index: 0
      type: sock
    selectors:
    - matchArgs:
      - index: 0
        operator: DPort
        values:
        - '22'
        - '4444'
        - '5555'
      matchActions:
      - action: Post
```


tcp_connect observa intentos de conexión TCP. El puerto de destino por sí solo no implica tráfico malicioso ni rechazo por una política. La actividad en el puerto 53 de UDP no proporciona un análisis completo de preguntas/respuestas DNS; use la ruta de telemetría DNS adecuada.

### Aplicación de controles en tiempo de ejecución

Empiece con el comportamiento Post/de supervisión y compruebe las operaciones normales y los falsos positivos. Sigkill envía una señal; según el hook y el comportamiento del kernel, no puede deshacer los efectos que ya se hayan producido. La sobrescritura del valor de retorno requiere una llamada al sistema/función de seguridad compatible, ajustes del kernel y un resultado de error apropiado. No todos los kprobes arbitrarios la admiten.

No afirme que se previenen universalmente la minería o las shells inversas a partir de nombres de archivo o cadenas argv. Los argumentos de execve son una matriz de punteros, no un único argumento de cadena. Leerlos como una sola cadena no inspecciona la línea de comandos completa tal como se pretende. Distinga el filtrado de argumentos de eventos de procesos de las acciones del kernel, y valide la aplicación de controles en un laboratorio aprobado y de alcance limitado.

### Uso de la CLI de Tetragon

```bash
kubectl exec -n kube-system ds/tetragon -c tetragon -- tetra getevents -o json
kubectl exec -n kube-system ds/tetragon -c tetragon -- \
  tetra getevents -o compact --namespace production --process curl
# Filter stored synthetic events locally:
tetra getevents -o json --namespace demo-app < events.jsonl
```

La ejecución contra un DaemonSet selecciona el agente de un Pod/nodo; no es una agregación de todo el clúster. Aquí solo se probó la ruta de filtrado por stdin. La implementación de tetra tracingpolicy modify en 1.7.1 también crea un cliente gRPC, por lo que no se usó como validador sin conexión.

<span id="feature-comparison-table"></span>
<span id="use-case-recommendations"></span>

## Comparación entre Falco y Tetragon

| Criterio | Falco | Tetragon |
|---|---|---|
| Política | Condiciones de eventos y conjuntos de reglas | Hooks del kernel, selectores, acciones |
| Uso habitual | Detección con integración de notificaciones/almacenamiento | Visibilidad de procesos y aplicación explícita de controles en hooks |
| Comprobaciones operativas | Controlador/plugin/metadatos de tiempo de ejecución y eventos descartados | Compatibilidad con BTF/hooks, alcance de la política, efectos secundarios |
| Rendimiento | Mida CPU/memoria/pérdida de eventos con la carga real | Use la misma carga de trabajo; eBPF por sí solo no demuestra superioridad |

Desplegar ambos no es automáticamente la mejor opción. Considere la recopilación duplicada, los privilegios de los nodos, el costo, la complejidad operativa y la aplicación de controles requerida.

## Registro de auditoría de Kubernetes

### Configuración de la política de auditoría

Esta política es para un **servidor de API de Kubernetes autoadministrado**. La política de auditoría administrada de EKS no se reemplaza al aplicar este YAML. Habilite los registros del plano de control de EKS y configure el acceso a CloudWatch, la retención y el cifrado.

```yaml
apiVersion: audit.k8s.io/v1
kind: Policy
omitStages:
- RequestReceived
rules:
- level: Metadata
  resources:
  - group: ''
    resources:
    - secrets
    - serviceaccounts/token
- level: Metadata
  resources:
  - group: ''
    resources:
    - pods/exec
    - pods/attach
    - pods/portforward
- level: Request
  resources:
  - group: rbac.authorization.k8s.io
    resources:
    - roles
    - rolebindings
    - clusterroles
    - clusterrolebindings
  verbs:
  - create
  - update
  - patch
  - delete
- level: Metadata
```


El registro Request/RequestResponse de Secrets y serviceaccounts/token puede conservar los cuerpos de credenciales, así que use Metadata. Las reglas de auditoría se aplican en orden, y gana la primera coincidencia; coloque primero las reglas para recursos sensibles. system:anonymous por sí solo no captura todos los fallos de autenticación. Examine las etapas de auditoría, responseStatus y los registros de autenticación. Un registro de auditoría exec no es una grabación de todos los comandos dentro de la sesión de terminal.

### Análisis de registros de auditoría de EKS

```text
fields @timestamp, user.username, verb, objectRef.resource, objectRef.name, responseStatus.code
| filter objectRef.resource = "secrets"
| sort @timestamp desc
| limit 100
```

Esta es una consulta de CloudWatch Logs Insights, no de Bash. Un 403 es una respuesta rechazada; clasifique por separado las lecturas correctas. Verifique la recopilación después de habilitar el registro y configure la retención.

<span id="cryptocurrency-mining-detection"></span>
<span id="reverse-shell-detection"></span>
<span id="privilege-escalation-detection"></span>

## Patrones de detección de amenazas en tiempo de ejecución

Seccomp restringe las llamadas al sistema, pero un rechazo no siempre termina un proceso. Las acciones pueden devolver ERRNO, terminar el proceso o notificar. RuntimeDefault significa el perfil del entorno de ejecución; establézcalo explícitamente o verifique kubelet seccompDefault. Kubernetes 1.27+ por sí solo no lo aplica automáticamente a todos los Pods.

AppArmor requiere compatibilidad en el nodo y perfiles cargados. El modo Complain registra las infracciones normales, mientras que las reglas deny explícitas aún pueden bloquear. readOnlyRootFilesystem es un campo de container securityContext; no impide el uso malicioso de volúmenes con permisos de escritura, el acceso a la red ni a la memoria.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: runtime-security-demo
  namespace: demo-app
  labels:
    app: runtime-security-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: app
    image: registry.example.com/team/app:REPLACE_WITH_APPROVED_VERSION
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop:
        - ALL
    resources:
      requests:
        cpu: 100m
        memory: 64Mi
      limits:
        cpu: 500m
        memory: 128Mi
    volumeMounts:
    - name: tmp
      mountPath: /tmp
  volumes:
  - name: tmp
    emptyDir:
      sizeLimit: 64Mi
```


La supervisión de tiempo de ejecución actual de GuardDuty admite nodos EC2 de EKS y EKS Auto Mode, pero no EKS Hybrid Nodes ni EKS Fargate. Compruebe la matriz oficial de sistema operativo/kernel/arquitectura/versión del agente y el estado de cobertura. Habilitar la función no garantiza una cobertura en buen estado para todos los nodos.

Hubble `--verdict DROPPED` muestra descartes; no todos los descartes se deben a una denegación de NetworkPolicy. Examine conjuntamente el motivo del descarte y el veredicto de la política.

<span id="forensics-container"></span>

## Respuesta a incidentes

### Procedimiento de aislamiento de un Pod

Las reglas de autorización de NetworkPolicy se combinan como una unión. Agregar una política con listas ingress/egress vacías no anula las conexiones permitidas por otra política. Una etiqueta de aplicación puede seleccionar varios Pods pertenecientes a la aplicación.

1. Identifique el espacio de nombres, el UID del Pod, el nodo, el propietario y las políticas de red existentes.
2. Elija un mecanismo de aislamiento aprobado. Si se trata de una denegación explícita específica de CNI o de cambios en las reglas de autorización existentes, revise los objetivos exactos, el impacto y la recuperación.
3. Pruebe las conexiones establecidas y las nuevas; tenga en cuenta hostNetwork, el tráfico de nodos y las limitaciones de CNI.
4. Proteja las pruebas y registre las decisiones sobre aislamiento, interrupción y recuperación.

### Recopilación de pruebas y análisis forense

```bash
#!/usr/bin/env bash
# Authorized read-only Kubernetes API collection. Sensitive output stays in a private directory.
set -euo pipefail
if [[ $# -ne 3 ]]; then
  printf 'Usage: %s NAMESPACE POD OUTPUT_DIRECTORY\n' "$0" >&2
  exit 2
fi
namespace=$1
pod_name=$2
evidence_dir=$3
if [[ ! $namespace =~ ^[a-z0-9]([-a-z0-9]*[a-z0-9])?$ ]] || [[ ! $pod_name =~ ^[a-z0-9]([-a-z0-9.]*[a-z0-9])?$ ]]; then
  printf 'Invalid namespace or pod name\n' >&2
  exit 2
fi
umask 077
mkdir -- "$evidence_dir"
kubectl get pod "$pod_name" -n "$namespace" -o json > "$evidence_dir/pod.json"
kubectl describe pod "$pod_name" -n "$namespace" > "$evidence_dir/describe.txt"
kubectl logs "$pod_name" -n "$namespace" --all-containers=true --timestamps=true > "$evidence_dir/logs.txt"
# Previous logs may not exist. Record this separately instead of calling collection complete silently.
if ! kubectl logs "$pod_name" -n "$namespace" --all-containers=true --previous=true --timestamps=true > "$evidence_dir/previous-logs.txt" 2> "$evidence_dir/previous-logs-error.txt"; then
  printf 'Previous logs unavailable; inspect previous-logs-error.txt\n' >&2
fi
(
  cd -- "$evidence_dir"
  sha256sum -- pod.json describe.txt logs.txt previous-logs.txt previous-logs-error.txt > SHA256SUMS
)
printf 'API evidence written to %s. This is not a memory or filesystem snapshot.\n' "$evidence_dir"
```


Este script recopila metadatos/registros del Pod mediante la API y registra sumas de comprobación. Se probó con un doble de subproceso, incluidos fallos y directorios de salida privados con permisos 0700, no con un clúster real. Las especificaciones y los registros del Pod pueden contener secretos o información personal; use almacenamiento y controles de acceso aprobados.

Un Pod forense nuevo no se ejecuta automáticamente en el nodo de destino ni comparte el espacio de nombres de procesos del objetivo. hostPath /proc, SYS_PTRACE y NET_ADMIN conceden acceso considerable; siga un procedimiento aprobado cuando sea necesario. emptyDir no es almacenamiento de pruebas duradero. Archivar `/` de un contenedor efímero no equivale automáticamente a una instantánea del sistema de archivos del contenedor objetivo.

<span id="falco-to-elasticsearch"></span>
<span id="prometheus-grafana-dashboard"></span>

<span id="siemsoar-integration"></span>

## Integración con SIEM/SOAR

Compare los espacios de nombres, selectores y puertos de ServiceMonitor con los Services reales. El chart de Falco incluye un Service de métricas; Falcosidekick expone métricas en su puerto HTTP. El chart de Sidekick representa un ServiceMonitor solo cuando monitoring.coreos.com/v1 está disponible.

```promql
sum by (priority) (rate(falcosecurity_falcosidekick_falco_events_total[5m]))
```

Este es el contador de eventos recibidos de Falcosidekick 2.35.0. No considere que el nombre de métrica original falco_events_total sea universal. Distinga los recuentos acumulados de las tasas por intervalo; compruebe las etiquetas reales, los reinicios, los fallos de salida y la falta de sondeos. Coordine las pruebas de notificaciones sintéticas de Slack/PagerDuty/SIEM con sus destinatarios y el proceso operativo, incluso cuando sean sintéticas.

<span id="table-of-contents"></span>
<span id="recommendations"></span>

## Resumen

Las comprobaciones locales abarcaron dos reglas de Falco, cuatro casos de esquema de configuración, tres filtros JSON y dos CRD de Tetragon, tres charts de Helm y cuatro casos de éxito/fallo del script de pruebas. No se ejecutaron la asociación al kernel, la eficacia de detección, la aplicación real de controles, la cobertura de GuardDuty, la recopilación de auditoría/CloudWatch ni las notificaciones externas.

## Referencias

- [Instalación de Falco en Kubernetes](https://falco.org/docs/setup/kubernetes/)
- [Configuración de Falco 0.45.0](https://github.com/falcosecurity/falco/blob/0.45.0/falco.yaml)
- [Configuración de Falcosidekick 2.35.0](https://github.com/falcosecurity/falcosidekick/blob/2.35.0/config_example.yaml)
- [Políticas de seguimiento de Tetragon](https://tetragon.io/docs/concepts/tracing-policy/)
- [Aplicación de controles de Tetragon](https://tetragon.io/docs/concepts/enforcement/)
- [Supervisión de archivos de Tetragon 1.7.1](https://github.com/cilium/tetragon/blob/v1.7.1/examples/quickstart/file_monitoring.yaml)
- [Auditoría de Kubernetes](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)
- [Semántica de NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/)
- [AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/)
- [Registros del plano de control de EKS](https://docs.aws.amazon.com/eks/latest/userguide/control-plane-logs.html)
- [Requisitos de supervisión de tiempo de ejecución de GuardDuty para EKS](https://docs.aws.amazon.com/guardduty/latest/ug/prereq-runtime-monitoring-eks-support.html)
- [Contenedores de MITRE ATT&CK](https://attack.mitre.org/matrices/enterprise/containers/)
