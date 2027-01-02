# Análisis en profundidad de Calico: redes y políticas de Kubernetes

> **Versión de referencia del ejemplo**: Calico Open Source 3.32.2
>
> **Última revisión**: 19 de diciembre de 2026
>
> **Última versión**: Calico 3.33.1, publicada el 16 de noviembre de 2026, es la versión más reciente de Open Source y se ha probado con Kubernetes 1.35–1.37.
>
> Los comandos de esta serie siguen fijados en la versión 3.32.2, cuyo rango probado es 1.34–1.36. Estos ejemplos no se han validado con la versión 3.33.1. Consulta las [notas de la versión 3.33.1](https://github.com/projectcalico/calico/releases/tag/v3.33.1) y los [requisitos actuales](https://docs.tigera.io/calico/latest/getting-started/kubernetes/requirements) antes de elegir una versión. Esto no constituye una garantía de compatibilidad abierta del tipo `3.29+ / Kubernetes 1.28+`.

## Descripción general

Calico proporciona redes y políticas de red para Kubernetes, además de capacidades para hosts y máquinas virtuales que dependen de la implementación y de la edición del producto. Esta serie abarca la arquitectura, la encapsulación y el enrutamiento, BGP, las políticas, eBPF, la integración con EKS y las operaciones. Elige una configuración según los [requisitos actuales](https://docs.tigera.io/calico/latest/getting-started/kubernetes/requirements), no según una clasificación de madurez o uso de recursos sin fecha.

### Julio de 2026: Calico para máquinas virtuales en Kubernetes

El [anuncio oficial](https://www.tigera.io/news/tigera-launches-ebpf-powered-calico-for-vms-on-kubernetes-vm-migration-that-doesnt-require-rebuilding-the-network/) de Tigera está fechado el **23 de julio de 2026**. Describe redes para máquinas virtuales y contenedores, continuidad de IP, extensión de puentes L2, políticas y observabilidad para migraciones desde VMware. Se trata de un anuncio de producto, no de una promesa de que todas las capacidades anunciadas estén incluidas en Calico Open Source. Comprueba la edición exacta, la topología y el estado de las funciones: las [notas de la versión 3.23 de Enterprise](https://docs.tigera.io/calico-enterprise/latest/release-notes/) todavía marcan la migración en vivo de KubeVirt como versión preliminar técnica. La disponibilidad comercial no elimina esa limitación específica de la función.

## Compatibilidad y límites de las funciones

- Calico 3.32.2 se publicó el 30 de agosto de 2026 y se ha probado con Kubernetes 1.34–1.36. La versión más reciente 3.33.1 se ha probado con Kubernetes 1.35–1.37; la disponibilidad de Kubernetes 1.37 por sí sola no demuestra la compatibilidad de los ejemplos fijados en la versión 3.32.2.
- El requisito general para Linux es el kernel 5.10 o posterior, con los módulos necesarios. Consulta la guía de eBPF para ver las arquitecturas compatibles, los backports de los proveedores y los requisitos más estrictos de cada función.
- Los planos de datos de Linux incluyen iptables, nftables y eBPF. Los valores predeterminados dependen del instalador o la plataforma; las instalaciones actuales del operador autogestionadas con kubeadm pueden usar eBPF de forma predeterminada. No existe una garantía general de paridad de funciones.
- [Calico para Windows](https://docs.tigera.io/calico/latest/getting-started/kubernetes/windows-calico/limitations) admite configuraciones IPv4 VXLAN y BGP específicas, pero no eBPF de Linux, IPIP, IPv6 o doble pila, WireGuard ni todas las funciones de políticas de Linux.
- Open Source incluye políticas por niveles, la agregación de flujos de Goldmane y la interfaz de usuario de Whisker. Las políticas DNS/FQDN, las políticas de capa de aplicación y otras capacidades avanzadas tienen límites según la edición, como se indica en la [comparación de productos](https://docs.tigera.io/calico/latest/about/calico-product-editions).

## Calico y Cilium

| Requisito | Calico | Cilium |
|---|---|---|
| Plano de datos de Linux | iptables / nftables / eBPF, según la configuración | eBPF, con Envoy para las funciones L7 aplicables |
| NetworkPolicy de Kubernetes | Compatible, además de las políticas y los niveles de Calico | Compatible, además de las políticas de Cilium |
| Políticas L7 / DNS | Comprueba las licencias de Enterprise/Cloud y el estado de las funciones | Hay políticas HTTP y DNS; se aplican límites específicos de cada protocolo |
| BGP | Enrutamiento basado en BIRD en el modo de red aplicable | Anuncio desde el plano de control de BGP; evalúa las rutas y la topología necesarias |
| Observabilidad | Goldmane/Whisker y métricas de Open Source; las funciones de pago añaden capacidades | Hubble y métricas |
| Windows | Configuraciones compatibles con limitaciones importantes | Los agentes de Cilium 1.20 requieren Linux; no es un plano de datos beta para Windows |
| Sustitución de kube-proxy | Disponible con el plano de datos eBPF | Disponible cuando se configura |
| Multiclúster / malla | Funciones e integraciones independientes; depende de la edición | Cluster Mesh y funciones opcionales de malla de servicios; no se habilitan todas al instalar |

Ambos pueden ser opciones para producción. El uso de recursos y la complejidad operativa dependen de las reglas, el tráfico, la plataforma y los ajustes. Valida las funciones necesarias en el entorno de destino. No instales dos CNI principales en un mismo clúster solo porque funcionen en entornos separados. Los [requisitos por versión](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/operations/system_requirements.rst) de Cilium y la [guía de malla de servicios de Cilium](../../service-mesh/cilium-service-mesh/README.md) de este sitio describen los límites de la plataforma y de la malla.

## Arquitectura

![Esquema de una implementación de Calico con BGP, almacén de datos de Kubernetes, Typha opcional, Felix, confd y BIRD.](../../.gitbook/assets/en-networking-calico-readme-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-calico-readme-0.html)

La figura es un esquema de una implementación con BGP, no una disposición obligatoria de los componentes. El ejemplo de EKS que solo aplica políticas que aparece a continuación usa el almacén de datos de Kubernetes y omite BIRD/confd. «Plano de control» describe una función lógica, no una ubicación en las máquinas del plano de control administrado de EKS. Typha es un Deployment independiente, no un proceso por nodo.

| Componente | Función y ámbito |
|---|---|
| Felix | Programa las políticas y las rutas aplicables en los nodos que ejecutan cargas de trabajo |
| BIRD / confd | BGP y su configuración cuando se habilita ese backend; no están presentes en el modo que solo aplica políticas |
| Typha | Caché/distribución opcional de actualizaciones del almacén de datos; el operador escala las réplicas según la instalación, no necesariamente a tres |
| kube-controllers | Conciliación, sincronización y limpieza de recursos de Kubernetes |
| Calico CNI / IPAM | Administración de interfaces y direcciones de Pod cuando Calico controla las redes; en el ejemplo de EKS, Amazon VPC CNI/IPAM conserva estas funciones |
| Servidor de API de Calico | API agregada `projectcalico.org/v3` sobre CRD internas en el modelo predeterminado; las CRD nativas v3 son una versión preliminar técnica independiente |

Usa la [referencia de arquitectura](https://docs.tigera.io/calico/latest/reference/architecture/overview) y las cargas de trabajo renderizadas reales para identificar los componentes habilitados. Esta guía usa el almacén de datos de la API de Kubernetes; un diseño basado en etcd tiene restricciones de instalación y funciones independientes.

## Modos de red y MTU

| Modo | Encapsulación y enrutamiento | MTU de ejemplo para Pod con una red subyacente IPv4 de 1500 bytes |
|---|---|---|
| IPIP | IPv4 dentro de IPv4, normalmente con distribución de rutas mediante BGP | 1480 |
| VXLAN | UDP 4789 de forma predeterminada; el enrutamiento de Pod con VXLAN no requiere BGP | 1450 |
| Sin encapsulación | La red subyacente debe enrutar las direcciones de Pod; BGP es una forma de distribuir las rutas | 1500 |
| CrossSubnet | Configuración de IPIP o VXLAN que encapsula solo entre subredes de nodos | Aun así, reserva la sobrecarga de túnel necesaria para las rutas que la requieran |

Estos valores de MTU son ejemplos, no constantes universales. La sobrecarga de IPv6 VXLAN, las redes subyacentes con jumbo frames, WireGuard y los límites de la ruta en la nube modifican el cálculo. IPIP solo admite IPv4, y IPv4 VXLAN también puede utilizarse cuando IPIP no es adecuado. Consulta la [configuración de MTU](https://docs.tigera.io/calico/latest/networking/configuring/mtu) y los [requisitos de las redes superpuestas](https://docs.tigera.io/calico/latest/networking/configuring/vxlan-ipip). La disponibilidad de BGP por sí sola no demuestra que todos los saltos de la red subyacente puedan enrutar los CIDR de Pod; la adyacencia en la misma L2 no es un requisito universal para una red enrutada sin encapsulación. Planifica la red subyacente, los puertos, la familia de direcciones y la plataforma antes de elegir un modo.

## EKS: conservar Amazon VPC CNI y añadir políticas de Calico

Este ejemplo es para nodos Linux EC2 con una instalación existente y compatible de Amazon VPC CNI. No sustituye las redes de Pod. No es una receta de instalación para Auto Mode o Fargate. La [guía oficial de EKS](https://docs.tigera.io/calico/latest/getting-started/kubernetes/managed-public-cloud/eks) requiere:

1. Deshabilita la aplicación nativa de políticas de red de Amazon VPC CNI antes de seleccionar Calico como motor de políticas; ejecutar ambos provoca conflictos. Si se trata de un clúster existente protegido, planifica y valida el traspaso de las políticas en lugar de crear un periodo de transición sin protección.
2. Establece `ANNOTATE_POD_IP=true` en VPC CNI y concede acceso `patch` a los Pods a su ServiceAccount `aws-node`. Administra estos ajustes mediante el propietario de la configuración o del complemento instalado para que la conciliación no los revierta. Comprueba el nombre real de la ServiceAccount antes de aplicar el ejemplo aditivo de RBAC que aparece a continuación.
3. No afirmes que hay cobertura para Pods IPv6 con `ENABLE_V4_EGRESS=true`: la guía de Calico para EKS excluye explícitamente la aplicación de políticas para esa combinación.
4. Elige **un solo** método de instalación de los que aparecen a continuación. Son ejemplos para instalaciones nuevas, no comandos para asumir el control de un operador existente ni para migrar un CNI activo.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: calico-vpc-cni-pod-ip-patch
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: calico-vpc-cni-pod-ip-patch
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: calico-vpc-cni-pod-ip-patch
subjects:
  - kind: ServiceAccount
    name: aws-node
    namespace: kube-system
```

### Método A: manifiestos del operador con versión fijada

```bash
set -euo pipefail
CALICO_VERSION=v3.32.2
kubectl create -f "https://raw.githubusercontent.com/projectcalico/calico/$CALICO_VERSION/manifests/v1_crd_projectcalico_org.yaml"
kubectl create -f "https://raw.githubusercontent.com/projectcalico/calico/$CALICO_VERSION/manifests/tigera-operator.yaml"
kubectl -n tigera-operator rollout status deployment/tigera-operator --timeout=300s
kubectl apply -f - <<'YAML'
apiVersion: operator.tigera.io/v1
kind: Installation
metadata:
  name: default
spec:
  kubernetesProvider: EKS
  cni:
    type: AmazonVPC
  calicoNetwork:
    bgp: Disabled
    linuxDataplane: Iptables
---
apiVersion: operator.tigera.io/v1
kind: APIServer
metadata:
  name: default
spec: {}
YAML
```

### Método B: instalación de Helm con versión fijada

Completa los mismos requisitos previos de VPC CNI. Calico 3.32 separa la instalación de las CRD del chart del operador; instalar únicamente el pequeño chart del operador no basta para un clúster nuevo. Guarda estos valores como `calico-eks-values.yaml`:

```yaml
installation:
  kubernetesProvider: EKS
  cni:
    type: AmazonVPC
  calicoNetwork:
    bgp: Disabled
    linuxDataplane: Iptables
apiServer:
  enabled: true
```

```bash
set -euo pipefail
helm repo add projectcalico https://docs.tigera.io/calico/charts
helm repo update projectcalico
helm template calico-crds projectcalico/crd.projectcalico.org.v1 --version v3.32.2   | kubectl apply --server-side -f -
helm install calico projectcalico/tigera-operator --version v3.32.2   --namespace tigera-operator --create-namespace -f calico-eks-values.yaml
```

El chart con versión fijada también habilita Goldmane y Whisker de forma predeterminada. Revisa esos componentes y los controles de acceso en los manifiestos renderizados. Las CRD nativas `projectcalico.org/v3` son una versión preliminar técnica independiente; estos ejemplos usan las CRD internas convencionales y el servidor de API agregado.

### Verifica y luego prueba el comportamiento de las políticas

```bash
kubectl get tigerastatus
kubectl -n calico-system get pods -o wide
kubectl -n calico-system rollout status daemonset/calico-node --timeout=300s
kubectl wait --for=condition=Available apiservice/v3.projectcalico.org --timeout=300s
kubectl get felixconfigurations.projectcalico.org
```

Inspecciona los estados degradado y en curso, y prueba los flujos permitidos y denegados con cargas de trabajo desechables antes de confiar en la aplicación de las políticas. Que un DaemonSet esté listo no demuestra que las políticas funcionen. En el modo de AmazonVPC que solo aplica políticas, los IPPools de Calico vacíos o la ausencia de sesiones BIRD no son necesariamente fallos: AWS sigue proporcionando la asignación de direcciones IP y las redes de Pod.

### Redes completas de Calico y otros métodos de instalación

Las redes completas de Calico en EKS constituyen un diseño independiente para clústeres nuevos. El procedimiento oficial comienza sin nodos que ejecuten cargas de trabajo y cambia el CNI antes de añadirlos; no apliques un fragmento `cni.type: Calico` sobre un clúster de VPC CNI en ejecución. Consulta la [integración con EKS](08-eks-integration.md) y el procedimiento oficial para EKS. Para clústeres autogestionados sin un CNI existente, usa la [guía para instalaciones locales](https://docs.tigera.io/calico/latest/getting-started/kubernetes/self-managed-onprem/onpremises). Los manifiestos directos siguen siendo una alternativa, pero su espacio de nombres, la configuración de Typha y el ciclo de vida difieren de los de las instalaciones con operador. Elige un único responsable de la instalación, en lugar de superponer instalaciones de Helm, el operador y `calico.yaml`.

## Ejemplos de políticas con un ámbito explícito

Usa un espacio de nombres dedicado `calico-demo`. Los siguientes ejemplos de entrada y salida seleccionan únicamente ese espacio de nombres; no son una implementación de confianza cero para todo el clúster. Los niveles existentes de Calico y las políticas anteriores aún pueden modificar el resultado.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: calico-demo
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
  namespace: calico-demo
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

El `podSelector` del par selecciona los Pods frontend del **mismo espacio de nombres**. No autentica usuarios, no permite todo el tráfico dentro del mismo espacio de nombres ni establece una política de salida. El siguiente ejemplo independiente restringe el tráfico de salida del espacio de nombres de demostración a los Pods de CoreDNS seleccionados por UDP/TCP 53 y deniega el resto del tráfico de salida:

```yaml
apiVersion: projectcalico.org/v3
kind: GlobalNetworkPolicy
metadata:
  name: calico-demo-dns-only
spec:
  namespaceSelector: kubernetes.io/metadata.name == 'calico-demo'
  selector: all()
  order: 100
  types: [Egress]
  egress:
    - action: Allow
      protocol: UDP
      destination:
        namespaceSelector: kubernetes.io/metadata.name == 'kube-system'
        selector: k8s-app == 'kube-dns'
        ports: [53]
    - action: Allow
      protocol: TCP
      destination:
        namespaceSelector: kubernetes.io/metadata.name == 'kube-system'
        selector: k8s-app == 'kube-dns'
        ports: [53]
    - action: Deny
```

Confirma primero los endpoints DNS reales y sus etiquetas. Este ejemplo basado en selectores apunta a Pods ordinarios de CoreDNS; no es una política para NodeLocal DNSCache ni para el resolvedor del sistema de Auto Mode. El puerto 53 por sí solo no identifica un servidor DNS autorizado. Si también necesitas tráfico de salida para aplicaciones, diseña y prueba esas autorizaciones explícitas antes de habilitar la denegación final. Una autorización independiente posterior no puede anular una denegación de Calico coincidente anterior.

### Las políticas FQDN dependen de la edición

El campo `destination.domains` que se utiliza en las políticas DNS de Calico Enterprise/Cloud **no forma parte del esquema de NetworkPolicy de Open Source 3.32.2**. No lo apliques a esta instalación de Open Source. Para una implementación con la licencia adecuada, usa la [guía de políticas basadas en dominios](https://docs.tigera.io/calico-enterprise/latest/network-policy/domain-based-policy), configura servidores DNS de confianza y permite la ruta DNS. Restringe deliberadamente los dominios: `*.amazonaws.com` sería una autorización amplia, no una autorización para una cuenta o un servicio de AWS concreto. La autorización de DNS a IP no equivale a validar la identidad HTTP Host o TLS.

## Supervisión y estado

```yaml
apiVersion: projectcalico.org/v3
kind: FelixConfiguration
metadata:
  name: default
spec:
  prometheusMetricsEnabled: true
  prometheusMetricsPort: 9091
```

Las métricas están deshabilitadas de forma predeterminada en Felix. Habilitar este listener no crea un trabajo de scraping de Prometheus ni hace que sea seguro exponerlo públicamente; configura el descubrimiento privado y los controles de acceso mediante la [guía de métricas](https://docs.tigera.io/calico/latest/operations/monitor/monitor-component-metrics). `flowLogsFileEnabled` no es un campo de FelixConfiguration de Open Source. Usa la [ruta de registros de flujo compatible con Goldmane/Whisker](https://docs.tigera.io/calico/latest/observability/view-flow-logs) en lugar de copiar la configuración de registros en archivos de Enterprise.

| Métrica | Significado |
|---|---|
| `felix_active_local_endpoints` | Endpoints locales activos de cargas de trabajo y hosts |
| `felix_active_local_policies` | Políticas activas para los endpoints de este nodo |
| `felix_iptables_rules` | Reglas activas de iptables; depende del plano de datos |
| `felix_int_dataplane_failures` | Actualizaciones fallidas del plano de datos que se volverán a intentar |
| `felix_cluster_num_hosts` | Recuento de hosts del clúster completo de Felix; no lo sumes entre todas las instancias de Felix |
| `typha_connections_accepted` | Conexiones aceptadas acumuladas, no el número de conexiones actual |
| `typha_connections_active` | Conexiones de cliente abiertas en ese momento |

Consulta las referencias de métricas de [Felix](https://docs.tigera.io/calico/latest/reference/felix/prometheus) y [Typha](https://docs.tigera.io/calico/latest/reference/typha/prometheus). Son métricas de estado y configuración de componentes, no un contador universal de paquetes denegados. El estado de Felix usa localhost:9099 de forma predeterminada; Typha suele usar 9098 para el estado cuando está habilitado. Consulta las sondas implementadas antes de comprobarlas: `curl localhost` en tu portátil no inspecciona el servidor de estado de un nodo.

## Solución de problemas

```bash
kubectl -n calico-system get pods -o wide
kubectl -n calico-system logs -l k8s-app=calico-node -c calico-node --tail=100
kubectl get installations.operator.tigera.io default -o yaml
kubectl get networkpolicies.networking.k8s.io -A
kubectl get networkpolicies.projectcalico.org -A
kubectl get globalnetworkpolicies.projectcalico.org
kubectl get ippools.projectcalico.org -o wide
```

Las instalaciones con operador suelen usar `calico-system`; los manifiestos directos pueden usar `kube-system`. Usa los nombres completos de los recursos de API para distinguir las NetworkPolicy de Kubernetes de las de Calico. `kubectl get nodes ...status.conditions` no es un comando para comprobar el estado del enrutamiento de Calico. Los comandos de estado de BIRD solo se aplican cuando BGP está habilitado, y `calicoctl node status` necesita el entorno adecuado del nodo de Calico, no el portátil de un administrador cualquiera.

| Síntoma | Qué investigar antes de cambiar la configuración |
|---|---|
| El Pod no tiene IP | Identifica primero quién administra IPAM: registros/capacidad de VPC CNI en EKS con modo de solo políticas; Calico IPAM en los demás casos |
| Fallo entre nodos | Rutas, permisos de firewall/red subyacente, MTU y encapsulación elegida; habilitar un túnel a ciegas puede empeorar la interrupción |
| La política no coincide | Etiquetas de endpoints, espacios de nombres, dirección, niveles/orden, políticas existentes y plano de datos real |
| CPU alta | Escala del tráfico/reglas y pruebas obtenidas de métricas/perfiles; migrar a eBPF es un cambio planificado, no una solución genérica inmediata |

Usa una versión de [calicoctl](https://docs.tigera.io/calico/latest/reference/calicoctl/) que coincida, solo cuando sea necesario; selecciona el sistema operativo y la arquitectura de CPU reales, y verifica el artefacto de la versión. Nunca deduzcas que hay un fallo en el modo que solo aplica políticas basándote únicamente en la falta de BGP o del estado de IPAM de Calico.

## Contenido del análisis en profundidad

| Parte | Tema |
|---|---|
| [1](01-introduction.md) | Introducción, historia del proyecto y configuración del laboratorio |
| [2](02-architecture.md) | Componentes, almacén de datos y flujo de paquetes |
| [3](03-networking-modes.md) | Encapsulación, enrutamiento directo y MTU |
| [4](04-bgp-deep-dive.md) | BGP, reflectores de rutas e integración externa |
| [5](05-network-policy.md) | NetworkPolicy, niveles y diseño de políticas |
| [6](06-ebpf-dataplane.md) | Configuración, limitaciones y solución de problemas de eBPF |
| [7](07-advanced-topics.md) | Temas avanzados de redes y seguridad |
| [8](08-eks-integration.md) | Integración de EKS y VPC CNI |
| [9](09-operations.md) | Operaciones y diagnóstico |
| [Glosario](glossary.md) | Terminología |

[Cuestionario de introducción a Calico](../../quizzes/networking/calico/01-introduction-quiz.md) · [Documentación oficial](https://docs.tigera.io/calico/latest/about/) · [Última versión, 3.33.1](https://github.com/projectcalico/calico/releases/tag/v3.33.1) · [Versión de referencia del ejemplo, 3.32.2](https://github.com/projectcalico/calico/releases/tag/v3.32.2)
