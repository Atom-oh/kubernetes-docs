# Arquitectura del clúster

> **Versiones compatibles**: Kubernetes 1.35, 1.36, 1.37
> **Última actualización**: 14 de diciembre de 2026

El encabezado de versiones se refiere a Kubernetes upstream. El proyecto mantiene ramas de lanzamiento para las tres versiones menores más recientes (1.35–1.37). Kubernetes upstream 1.34 está en modo de mantenimiento y sigue recibiendo versiones de parches hasta su fin de vida el **27 de octubre de 2026**, una fecha distinta de la del fin de su soporte de AWS en EKS.

Al 12 de octubre de 2026, el soporte estándar de EKS abarca las versiones 1.34–1.37; EKS 1.37 estuvo disponible a partir del 1 de octubre de 2026. Consulta el [estado de las versiones de Kubernetes](https://kubernetes.io/releases/) y el [ciclo de vida de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html) antes de elegir una versión.

Los comandos de los componentes que aparecen a continuación ilustran clústeres autogestionados; EKS administra su plano de control. Las etiquetas de imágenes y los ID de infraestructura son ejemplos: selecciona imágenes compatibles y mantenidas, y sustituye los marcadores de posición antes de usarlos.

## Configuración del entorno de laboratorio

Para practicar los conceptos de este documento, necesitas las siguientes herramientas y el siguiente entorno:

### Herramientas necesarias
- kubectl dentro de una versión menor de la del servidor de API
- Un clúster de Kubernetes operativo (EKS, minikube, kind, etc.)

### Configuración del entorno de desarrollo local

```bash
# Install minikube (for local development)
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube

# Start cluster
minikube start

# Check cluster status
kubectl cluster-info

# Check control plane components
kubectl get pods -n kube-system
```

## Descripción general de la arquitectura del clúster

> **Concepto principal**: Un clúster de Kubernetes consta del plano de control y de nodos de trabajo, cada uno compuesto por varios componentes que cumplen funciones específicas.

Un clúster de Kubernetes consta de un conjunto de nodos (máquinas virtuales o físicas) que ejecutan aplicaciones en contenedores. El clúster se divide, en términos generales, en el plano de control y los nodos de trabajo.

### Diagrama de la arquitectura del clúster

![Diagrama de arquitectura que muestra cómo kube-apiserver, en el plano de control, coordina etcd, el scheduler y los controller managers, y se comunica con kubelet y kube-proxy de un nodo de trabajo; kubelet controla el runtime de contenedores y kube-proxy configura la red de Service.](../.gitbook/assets/en-core-01-cluster-architecture-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-0.html)

**Componentes del plano de control**:
- **kube-apiserver**: Frontend que expone la API de Kubernetes
- **etcd**: Almacén de clave-valor que guarda el estado de la API de Kubernetes
- **kube-scheduler**: Selecciona los nodos donde se ejecutarán los Pods recién creados
- **kube-controller-manager**: Ejecuta controladores que administran el estado del clúster
- **cloud-controller-manager**: Interactúa con las API de los proveedores de nube

**Componentes de los nodos de trabajo**:
- **kubelet**: Agente que se ejecuta en cada nodo y administra la ejecución de contenedores
- **kube-proxy**: Mantiene reglas de red y reenvía conexiones
- **Runtime de contenedores**: Ejecuta contenedores (containerd, CRI-O, etc.)

## Componentes del plano de control

El plano de control actúa como el «cerebro» del clúster de Kubernetes: administra y controla su estado general. Normalmente, los componentes del plano de control se ejecutan en máquinas dedicadas y pueden replicarse en varias instancias para proporcionar alta disponibilidad.

### Detalles de los componentes del plano de control

| Componente | Funciones principales | Destinos de comunicación | Configuración de alta disponibilidad |
|-----------|---------------|----------------------|--------------------------------|
| **kube-apiserver** | - Proporciona la API de Kubernetes<br>- Autenticación y autorización<br>- Procesamiento de solicitudes a la API | - Todos los componentes<br>- etcd | Escalado horizontal con varias instancias |
| **etcd** | - Almacena los datos del clúster<br>- Almacén distribuido de clave-valor<br>- Garantiza la coherencia | - kube-apiserver | Clúster de varios nodos |
| **kube-scheduler** | - Decide dónde colocar los Pods<br>- Evalúa los recursos de los nodos<br>- Aplica afinidad y anti-afinidad | - kube-apiserver | Configuración activo-en espera |
| **kube-controller-manager** | - Controlador de nodos<br>- Controlador de replicación<br>- Controlador de Endpoint<br>- Controlador de ServiceAccount | - kube-apiserver | Configuración activo-en espera |
| **cloud-controller-manager** | - Integración con el proveedor de nube<br>- Ciclo de vida de los nodos<br>- Enrutamiento y balanceo de carga | - kube-apiserver<br>- API de la nube | Configuración activo-en espera |

### Flujo de comunicación del plano de control

1. Un usuario o controlador envía una solicitud a kube-apiserver
2. kube-apiserver realiza la autenticación, la autorización y la admisión
3. kube-apiserver lee o escribe datos en etcd
4. Los controladores y el scheduler observan el estado del clúster a través de kube-apiserver
5. kubelet informa del estado del nodo a kube-apiserver

### kube-apiserver

kube-apiserver es el frontend del plano de control que expone la API de Kubernetes. Todas las solicitudes internas y externas se procesan a través de este servidor de API.

**Funciones principales**:
- Proporciona una API REST
- Autenticación y autorización
- Validación y procesamiento de solicitudes
- Comunicación con etcd
- Escalabilidad horizontal (puede escalarse a varias instancias)

**Indicadores y opciones de configuración principales**:
```bash
# Basic configuration example
kube-apiserver \
  --advertise-address=192.168.1.10 \
  --allow-privileged=true \
  --authorization-mode=Node,RBAC \
  --client-ca-file=/etc/kubernetes/pki/ca.crt \
  --enable-admission-plugins=NodeRestriction \
  --enable-bootstrap-token-auth=true \
  --etcd-servers=https://127.0.0.1:2379 \
  --etcd-cafile=/etc/kubernetes/pki/etcd/ca.crt \
  --etcd-certfile=/etc/kubernetes/pki/apiserver-etcd-client.crt \
  --etcd-keyfile=/etc/kubernetes/pki/apiserver-etcd-client.key \
  --kubelet-client-certificate=/etc/kubernetes/pki/apiserver-kubelet-client.crt \
  --kubelet-client-key=/etc/kubernetes/pki/apiserver-kubelet-client.key \
  --service-account-key-file=/etc/kubernetes/pki/sa.pub \
  --service-account-signing-key-file=/etc/kubernetes/pki/sa.key \
  --service-account-issuer=https://kubernetes.default.svc.cluster.local \
  --service-cluster-ip-range=10.96.0.0/12 \
  --tls-cert-file=/etc/kubernetes/pki/apiserver.crt \
  --tls-private-key-file=/etc/kubernetes/pki/apiserver.key
```

**Seguridad del servidor de API**:
- Comunicación segura mediante certificados TLS
- Admite varios métodos de autenticación (certificados X.509, tokens de ServiceAccount, OIDC, webhooks, etc.)
- Administración de permisos mediante RBAC (control de acceso basado en roles)
- Validación y modificación de solicitudes mediante controladores de admisión

### etcd

etcd es un almacén de clave-valor coherente y de alta disponibilidad que guarda el estado de la API de Kubernetes. Actúa como la «fuente de verdad» de Kubernetes.

**Características principales**:
- Sistema distribuido
- Coherencia fuerte (usa el algoritmo de consenso Raft)
- Alta disponibilidad (se puede configurar con varios nodos)
- Almacenamiento seguro de datos
- Funcionalidad de observación para supervisar cambios

**Configuración del clúster de etcd**:
```bash
# etcd cluster configuration example (3 nodes)
etcd \
  --name etcd-1 \
  --initial-advertise-peer-urls https://192.168.1.11:2380 \
  --listen-peer-urls https://192.168.1.11:2380 \
  --listen-client-urls https://192.168.1.11:2379,https://127.0.0.1:2379 \
  --advertise-client-urls https://192.168.1.11:2379 \
  --initial-cluster-token etcd-cluster \
  --initial-cluster etcd-1=https://192.168.1.11:2380,etcd-2=https://192.168.1.12:2380,etcd-3=https://192.168.1.13:2380 \
  --initial-cluster-state new \
  --data-dir=/var/lib/etcd \
  --cert-file=/etc/kubernetes/pki/etcd/server.crt \
  --key-file=/etc/kubernetes/pki/etcd/server.key \
  --trusted-ca-file=/etc/kubernetes/pki/etcd/ca.crt \
  --client-cert-auth=true \
  --peer-cert-file=/etc/kubernetes/pki/etcd/peer.crt \
  --peer-key-file=/etc/kubernetes/pki/etcd/peer.key \
  --peer-trusted-ca-file=/etc/kubernetes/pki/etcd/ca.crt \
  --peer-client-cert-auth=true
```

**Copia de seguridad y recuperación de etcd**:
```bash
# etcd backup
ETCDCTL_API=3 etcdctl snapshot save snapshot.db \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/server.crt \
  --key=/etc/kubernetes/pki/etcd/server.key

# etcd recovery
etcdutl snapshot restore snapshot.db \
  --bump-revision=1000000000 --mark-compacted \
  --data-dir=/var/lib/etcd-restore \
  --name=etcd-1 \
  --initial-cluster=etcd-1=https://192.168.1.11:2380 \
  --initial-cluster-token=etcd-cluster \
  --initial-advertise-peer-urls=https://192.168.1.11:2380
```

**Optimización del rendimiento de etcd**:
- Optimización de la E/S de disco (se recomienda SSD)
- Asignación adecuada de memoria
- Compactación y desfragmentación periódicas
- Número adecuado de nodos etcd según el tamaño del clúster (normalmente 3 o 5)

#### Actualización de julio de 2026: lanzamiento de etcd v3.7.0

El 8 de julio de 2026, SIG etcd lanzó etcd v3.7.0. Aspectos destacados:

- **RangeStream**: transmite los resultados de rangos grandes en fragmentos en lugar de almacenar en búfer toda la respuesta en memoria (una función solicitada desde hace mucho tiempo)
- **Mejoras de rendimiento**: solicitudes de rangos optimizadas que solo devuelven claves, y concesiones más rápidas y fiables
- Elimina los últimos vestigios de v2store heredado y completa una importante renovación de protobuf
- Incluye dependencias principales actualizadas: bbolt v1.5.0 y raft v3.7.0

Consulta el [anuncio oficial](https://kubernetes.io/blog/2026/07/08/announcing-etcd-3.7/) y el [registro de cambios de etcd v3.7](https://github.com/etcd-io/etcd/blob/main/CHANGELOG/CHANGELOG-3.7.md) para obtener más información.

#### Actualización de noviembre de 2026: etcd de 24 GB en el plano de control aprovisionado de Amazon EKS

En los servicios administrados, la capacidad de etcd también depende del nivel de servicio. El 11 de noviembre de 2026, AWS anunció que los niveles 4XL y 8XL de Amazon EKS Provisioned Control Plane ahora ofrecen una **base de datos etcd de 24 GB**, en lugar de 16 GB. Cuando la base de datos etcd se llena, ya no es posible añadir ni cambiar objetos en el clúster, por lo que esta capacidad adicional beneficia a las cargas de trabajo que crean y actualizan muchos objetos, como el entrenamiento y la inferencia de IA/ML a gran escala, el procesamiento por lotes y las canalizaciones de CI/CD. La base de datos de mayor tamaño se aplica al elegir el nivel 4XL u 8XL en EKS 1.34 o posterior; los clústeres existentes de esos niveles la reciben automáticamente, sin que se requiera ninguna acción, y está disponible en todas las regiones comerciales de AWS donde se ofrece Provisioned Control Plane. Consulta el [anuncio](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-provisioned-control-plane-larger-etcd-database/) para obtener más información.

### kube-scheduler

kube-scheduler es el componente del plano de control que selecciona los nodos donde se ejecutarán los Pods recién creados.

**Proceso de planificación**:
1. **Filtrado**: Identificar los nodos donde se puede ejecutar el Pod
   - Requisitos de recursos (CPU, memoria)
   - Selectores y afinidad de nodos
   - Taints y tolerations
   - Restricciones de volúmenes

2. **Puntuación**: Asignar puntuaciones a los nodos aptos
   - Utilización de recursos
   - Afinidad y anti-afinidad entre Pods
   - Proximidad de los datos
   - Balanceo de carga entre nodos

3. **Vinculación**: Asignar el Pod al nodo óptimo

**Configuración del scheduler**:
```bash
# Basic configuration example
kube-scheduler \
  --kubeconfig=/etc/kubernetes/scheduler.conf \
  --leader-elect=true \
  --v=2
```

**Perfiles y plugins del scheduler**:
- Perfiles predeterminados del scheduler
- Perfiles personalizados del scheduler
- Puntos de extensión del scheduler (filter, score, bind, etc.)
- Compatibilidad con varios schedulers

**Política de planificación**:
```yaml
# Scheduling policy example
apiVersion: kubescheduler.config.k8s.io/v1
kind: KubeSchedulerConfiguration
profiles:
- schedulerName: default-scheduler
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

### kube-controller-manager

kube-controller-manager es el componente del plano de control que ejecuta varios procesos de controlador. Cada controlador administra un aspecto específico del clúster.

**Controladores principales**:
- **Controlador de nodos**: Supervisa el estado de los nodos y responde a sus cambios
- **Controlador de replicación**: Mantiene el número de réplicas de Pods
- **Controlador de EndpointSlice**: Hace seguimiento de los backends de Service en EndpointSlices
- **Controladores de ServiceAccount y tokens**: Crean ServiceAccounts predeterminadas y mantienen los Secrets de tokens heredados solicitados explícitamente; los Pods actuales usan tokens de TokenRequest de corta duración
- **Controlador de Job**: Administra tareas de una sola ejecución
- **Controlador de CronJob**: Administra tareas programadas
- **Controlador de DaemonSet**: Garantiza que determinados Pods se ejecuten en todos los nodos
- **Controlador de StatefulSet**: Administra aplicaciones con estado
- **Controlador de PV**: Administra volúmenes persistentes
- **Controlador de Namespace**: Administra el ciclo de vida de los namespaces
- **Recolector de basura**: Elimina los objetos huérfanos

**Configuración del controller manager**:
```bash
# Basic configuration example
kube-controller-manager \
  --kubeconfig=/etc/kubernetes/controller-manager.conf \
  --leader-elect=true \
  --use-service-account-credentials=true \
  --root-ca-file=/etc/kubernetes/pki/ca.crt \
  --service-account-private-key-file=/etc/kubernetes/pki/sa.key \
  --cluster-signing-cert-file=/etc/kubernetes/pki/ca.crt \
  --cluster-signing-key-file=/etc/kubernetes/pki/ca.key \
  --controllers=*,bootstrapsigner,tokencleaner
```

**Funcionamiento de los controladores**:
1. Los controladores observan continuamente el estado del clúster a través del servidor de API
2. Detectan las diferencias entre el estado actual y el deseado
3. Realizan operaciones para conciliar esas diferencias
4. Informan al servidor de API de los cambios de estado

### cloud-controller-manager

cloud-controller-manager es el componente del plano de control que contiene la lógica de control específica de la nube. Esto permite separar el núcleo de Kubernetes de las API de los proveedores de nube.

**Controladores principales**:
- **Controlador de nodos**: Comprueba el estado de los nodos mediante la API del proveedor de nube
- **Controlador de rutas**: Configura rutas en entornos de nube
- **Controlador de Service**: Crea, actualiza y elimina balanceadores de carga de la nube

El aprovisionamiento y la conexión del almacenamiento en la nube usan controladores CSI; kubelet y los plugins CSI de nodo se encargan de los montajes. Estas tareas no son responsabilidad de cloud-controller-manager.

**Implementaciones para proveedores de nube**:
- AWS Cloud Controller Manager
- Azure Cloud Controller Manager
- GCP Cloud Controller Manager
- OpenStack Cloud Controller Manager
- vSphere Cloud Controller Manager

**Configuración de Cloud Controller Manager**:
```bash
# AWS Cloud Controller Manager example
cloud-controller-manager \
  --cloud-provider=aws \
  --cloud-config=/etc/kubernetes/cloud-config \
  --kubeconfig=/etc/kubernetes/cloud-controller-manager.conf \
  --leader-elect=true
```

**Ventajas de Cloud Controller Manager**:
- Separa el código específico de los proveedores de nube del núcleo de Kubernetes
- Los proveedores de nube pueden desarrollar sus propias funciones de forma independiente
- Permite añadir funciones de nube sin cambiar el núcleo de Kubernetes

## Componentes de los nodos

Los nodos son máquinas de trabajo del clúster de Kubernetes donde se ejecutan aplicaciones en contenedores. Cada nodo está administrado por el plano de control y consta de varios componentes.

### kubelet

kubelet es un agente que se ejecuta en cada nodo y administra los contenedores dentro de los Pods. kubelet recibe PodSpecs mediante diversos mecanismos y garantiza que los contenedores se ejecuten correctamente según esas especificaciones.

**Funciones principales**:
- Ejecuta contenedores según PodSpec
- Supervisa e informa del estado de los contenedores
- Administra el ciclo de vida de los contenedores
- Administra los montajes de volúmenes
- Informa del estado del nodo
- Realiza comprobaciones de estado de los contenedores

**Configuración de kubelet**:
```bash
# Basic configuration example
kubelet \
  --kubeconfig=/etc/kubernetes/kubelet.conf \
  --config=/var/lib/kubelet/config.yaml \
  --container-runtime-endpoint=unix:///run/containerd/containerd.sock
```

**Ejemplo de archivo de configuración de kubelet**:
```yaml
# /var/lib/kubelet/config.yaml
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
address: 0.0.0.0
authentication:
  anonymous:
    enabled: false
  webhook:
    cacheTTL: 2m0s
    enabled: true
  x509:
    clientCAFile: /etc/kubernetes/pki/ca.crt
authorization:
  mode: Webhook
  webhook:
    cacheAuthorizedTTL: 5m0s
    cacheUnauthorizedTTL: 30s
cgroupDriver: systemd
clusterDomain: cluster.local
cpuManagerPolicy: none
evictionHard:
  memory.available: 100Mi
  nodefs.available: 10%
  nodefs.inodesFree: 5%
failSwapOn: true
healthzBindAddress: 127.0.0.1
healthzPort: 10248
```

**Pods estáticos**: El manifiesto siguiente es un fragmento, no una instalación completa del plano de control; también requiere redes del host, certificados, montajes y la configuración completa del servidor de API.
kubelet puede ejecutar Pods estáticos que administra directamente, sin pasar por el servidor de API. Esto se usa principalmente para ejecutar componentes del plano de control.

```yaml
# /etc/kubernetes/manifests/kube-apiserver.yaml
apiVersion: v1
kind: Pod
metadata:
  name: kube-apiserver
  namespace: kube-system
spec:
  containers:
  - name: kube-apiserver
    image: registry.k8s.io/kube-apiserver:v1.37.1
    command:
    - kube-apiserver
    - --advertise-address=192.168.1.10
    # ... additional flags
```

### kube-proxy

kube-proxy es un proxy de red que se ejecuta en cada nodo e implementa el concepto de Service de Kubernetes. Mantiene reglas de red en los nodos y reenvía conexiones.

**Funciones principales**:
- Mantiene reglas de red para las IP y los puertos de Service
- Reenvía conexiones
- Implementa el balanceo de carga
- Admite el descubrimiento de servicios

**Modos de operación**:
1. **iptables**: Modo predeterminado en Linux; instala reglas de procesamiento de paquetes en el kernel
2. **nftables**: Estable desde v1.33; comprueba la compatibilidad del kernel y de CNI
3. **IPVS**: Modo heredado de Linux, obsoleto desde v1.35; migra a una alternativa compatible
4. **kernelspace**: Modo de Windows

El antiguo modo `userspace` se eliminó. Algunas implementaciones de red sustituyen por completo a kube-proxy.

**Configuración de kube-proxy**:
```bash
# Basic configuration example
kube-proxy \
  --config=/var/lib/kube-proxy/config.conf \
  --hostname-override=node1
```

**Ejemplo de archivo de configuración de kube-proxy**:
```yaml
# /var/lib/kube-proxy/config.conf
apiVersion: kubeproxy.config.k8s.io/v1alpha1
kind: KubeProxyConfiguration
bindAddress: 0.0.0.0
clientConnection:
  acceptContentTypes: ""
  burst: 10
  contentType: application/vnd.kubernetes.protobuf
  kubeconfig: /var/lib/kube-proxy/kubeconfig.conf
  qps: 5
clusterCIDR: 10.244.0.0/16
configSyncPeriod: 15m0s
conntrack:
  maxPerCore: 32768
  min: 131072
  tcpCloseWaitTimeout: 1h0m0s
  tcpEstablishedTimeout: 24h0m0s
enableProfiling: false
healthzBindAddress: 0.0.0.0:10256
hostnameOverride: node1
iptables:
  masqueradeAll: false
  masqueradeBit: 14
  minSyncPeriod: 0s
  syncPeriod: 30s
ipvs:
  excludeCIDRs: null
  minSyncPeriod: 0s
  scheduler: ""
  syncPeriod: 30s
mode: "iptables"
```

**Comparación entre los modos IPVS e iptables**:

| Característica | Modo iptables | Modo IPVS |
|----------------|---------------|-----------|
| Rendimiento | Se degrada cuando hay muchos Service | Mejor rendimiento en clústeres grandes |
| Algoritmos de balanceo de carga | Selección aleatoria del backend de forma predeterminada | Admite varios algoritmos (rr, lc, dh, sh, sed, nq) |
| Implementación | Cadenas de filtrado de paquetes de red | Basado en tablas hash |
| Requisitos del kernel | Módulos predeterminados del kernel | Requiere el módulo IPVS del kernel |

### Runtime de contenedores

Un runtime de contenedores es un software que ejecuta contenedores. Kubernetes admite varios runtimes de contenedores mediante la Container Runtime Interface (CRI).

**Principales runtimes de contenedores**:
1. **containerd**: Runtime de contenedores ligero (actualmente, el más utilizado)
2. **CRI-O**: Runtime ligero diseñado específicamente para Kubernetes
3. **Docker Engine**: Requiere un adaptador CRI externo, como cri-dockerd; el dockershim integrado se eliminó en v1.24. Las imágenes OCI creadas con Docker siguen funcionando con containerd/CRI-O.

**Estructura por capas del runtime de contenedores**:

![Diagrama de arquitectura por capas que muestra cómo Kubernetes llama a Container Runtime Interface, que delega en containerd o CRI-O, respaldados cada uno por un runtime de bajo nivel (runc o crun).](../.gitbook/assets/en-core-01-cluster-architecture-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-1.html)

**Ejemplo de configuración de containerd 1.x** (2.x usa distintos ID de plugins; genera los valores predeterminados para la versión instalada):
```toml
# /etc/containerd/config.toml
version = 2

[plugins]
  [plugins."io.containerd.grpc.v1.cri"]
    sandbox_image = "registry.k8s.io/pause:3.10"
    [plugins."io.containerd.grpc.v1.cri".containerd]
      default_runtime_name = "runc"
      [plugins."io.containerd.grpc.v1.cri".containerd.runtimes]
        [plugins."io.containerd.grpc.v1.cri".containerd.runtimes.runc]
          runtime_type = "io.containerd.runc.v2"
          [plugins."io.containerd.grpc.v1.cri".containerd.runtimes.runc.options]
            SystemdCgroup = true
```

**Ejemplo de configuración de CRI-O**:
```toml
# /etc/crio/crio.conf
[crio]
root = "/var/lib/containers/storage"
runroot = "/var/run/containers/storage"
storage_driver = "overlay"
storage_option = ["overlay.mountopt=nodev"]

[crio.runtime]
default_runtime = "runc"
conmon = "/usr/bin/conmon"
conmon_cgroup = "pod"
cgroup_manager = "systemd"

[crio.image]
pause_image = "registry.k8s.io/pause:3.10"
```

### Componentes complementarios

Los complementos son componentes adicionales que amplían la funcionalidad de los clústeres de Kubernetes. Entre los complementos importantes se incluyen:

1. **Plugins de red CNI**: Implementan la red de Pods
   - Calico, Cilium, Flannel, etc.

2. **DNS**: Proporciona el servicio DNS dentro del clúster
   - CoreDNS (predeterminado)

3. **Dashboard**: Proporciona una interfaz de usuario web
   - Headlamp (Kubernetes Dashboard está archivado)

4. **Controlador de Ingress**: Administra el enrutamiento HTTP/HTTPS
   - Traefik, HAProxy, etc.

5. **Metrics Server**: Recopila métricas de uso de recursos
   - Metrics Server

6. **Registro y supervisión**: Recopilación de registros y supervisión
   - Prometheus, Grafana, Elasticsearch, Fluentd, Kibana, etc.

**Ejemplo de configuración de CoreDNS**:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: coredns
  namespace: kube-system
data:
  Corefile: |
    .:53 {
        errors
        health {
            lameduck 5s
        }
        ready
        kubernetes cluster.local in-addr.arpa ip6.arpa {
            pods insecure
            fallthrough in-addr.arpa ip6.arpa
            ttl 30
        }
        prometheus :9153
        forward . /etc/resolv.conf {
            max_concurrent 1000
        }
        cache 30
        loop
        reload
        loadbalance
    }
```

**Ejemplo de configuración de CNI Calico**:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: calico-config
  namespace: kube-system
data:
  calico_backend: "bird"
  cni_network_config: |-
    {
      "name": "k8s-pod-network",
      "cniVersion": "0.3.1",
      "plugins": [
        {
          "type": "calico",
          "log_level": "info",
          "datastore_type": "kubernetes",
          "nodename": "__KUBERNETES_NODE_NAME__",
          "mtu": __CNI_MTU__,
          "ipam": {
            "type": "calico-ipam"
          },
          "policy": {
            "type": "k8s"
          },
          "kubernetes": {
            "kubeconfig": "__KUBECONFIG_FILEPATH__"
          }
        },
        {
          "type": "portmap",
          "snat": true,
          "capabilities": {"portMappings": true}
        }
      ]
    }
```

## Rutas de comunicación del clúster

En un clúster de Kubernetes, los distintos componentes se comunican entre sí. Comprender estas rutas de comunicación es importante para el diseño, la seguridad y la resolución de problemas del clúster.

### Comunicación interna del plano de control

![Diagrama de arquitectura que muestra cómo el scheduler, el controller manager y el cloud controller manager llaman a kube-apiserver, que a su vez lee y escribe el estado del clúster en etcd mediante gRPC.](../.gitbook/assets/en-core-01-cluster-architecture-2.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-2.html)

La comunicación entre los componentes del plano de control es la siguiente:

1. **kube-apiserver y etcd**: kube-apiserver se comunica con etcd para almacenar y recuperar el estado del clúster.
   - Protocolo: gRPC
   - Puerto: 2379/TCP
   - Seguridad: Autenticación basada en certificados TLS

2. **kube-scheduler y kube-apiserver**: kube-scheduler se comunica con kube-apiserver para planificar los Pods.
   - Protocolo: HTTPS
   - Puerto: 6443/TCP (kube-apiserver)
   - Seguridad: Autenticación basada en certificados TLS

3. **kube-controller-manager y kube-apiserver**: Los controladores se comunican con kube-apiserver para observar y modificar el estado del clúster.
   - Protocolo: HTTPS
   - Puerto: 6443/TCP (kube-apiserver)
   - Seguridad: Autenticación basada en certificados TLS

4. **cloud-controller-manager y kube-apiserver**: El controlador de nube se comunica con kube-apiserver para observar el estado del clúster y administrar los recursos de nube.
   - Protocolo: HTTPS
   - Puerto: 6443/TCP (kube-apiserver)
   - Seguridad: Autenticación basada en certificados TLS

### Comunicación entre el plano de control y los nodos

![kubelet y kube-proxy observan el servidor de API; el servidor de API llama por separado a kubelet para obtener registros, ejecutar comandos y reenviar puertos.](../.gitbook/assets/en-core-01-cluster-architecture-3.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-3.html)

La comunicación entre el plano de control y los nodos es la siguiente:

1. **kube-apiserver → kubelet**: El servidor de API llama a la API de kubelet para obtener registros, ejecutar comandos o conectarse (exec/attach) y reenviar puertos.
   - Protocolo: HTTPS
   - Puerto: 10250/TCP (kubelet)
   - Seguridad: Autenticación basada en certificados TLS

2. **kubelet y kube-apiserver**: kubelet se comunica con kube-apiserver para observar los PodSpecs asignados, registrar el nodo e informar del estado y los eventos del nodo y de los Pods.
   - Protocolo: HTTPS
   - Puerto: 6443/TCP (kube-apiserver)
   - Seguridad: Autenticación basada en certificados TLS

3. **kube-proxy y kube-apiserver**: kube-proxy se comunica con kube-apiserver para recuperar información de Service.
   - Protocolo: HTTPS
   - Puerto: 6443/TCP (kube-apiserver)
   - Seguridad: Autenticación basada en certificados TLS

### Comunicación entre nodos

![Diagrama de arquitectura que muestra Pods de dos nodos comunicándose directamente a través de la red CNI sin NAT; se destaca un flujo entre nodos desde un Pod del Node A hasta un Pod del Node B.](../.gitbook/assets/en-core-01-cluster-architecture-4.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-4.html)

La comunicación entre nodos es la siguiente:

1. **Comunicación entre Pods**: Los Pods se comunican entre sí mediante la red proporcionada por los plugins CNI.
   - Protocolo: Depende de la aplicación (TCP, UDP, etc.)
   - Puerto: Depende de la aplicación
   - Seguridad: Se puede controlar mediante políticas de red

2. **Comunicación entre Pods de distintos nodos**: El plugin CNI gestiona la comunicación entre Pods de diferentes nodos.
   - Protocolo: Depende de la aplicación (TCP, UDP, etc.)
   - Puerto: Depende de la aplicación
   - Seguridad: Se puede controlar mediante políticas de red

### Comunicación externa

![Diagrama de arquitectura que muestra un cliente externo que llega directamente a kube-apiserver para administrar el clúster y que accede al tráfico de aplicaciones a través de un Service o Ingress hasta un Pod.](../.gitbook/assets/en-core-01-cluster-architecture-5.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-5.html)

La comunicación con entidades externas es la siguiente:

1. **Cliente y kube-apiserver**: Los usuarios y sistemas externos interactúan con el clúster a través de kube-apiserver.
   - Protocolo: HTTPS
   - Puerto: 6443/TCP (kube-apiserver)
   - Seguridad: Certificados TLS, tokens, autenticación de usuarios, etc.

2. **Tráfico externo y Service**: El tráfico externo accede a las aplicaciones del clúster mediante servicios NodePort o LoadBalancer, o a través de Ingress.
   - Protocolo: HTTP, HTTPS, TCP, UDP, etc.
   - Puerto: Depende de la configuración del Service
   - Seguridad: Depende de la configuración del controlador de Ingress y del Service

### Seguridad de las comunicaciones

La seguridad de las comunicaciones dentro de un clúster de Kubernetes se implementa mediante los siguientes métodos:

1. **Certificados TLS**: Toda la comunicación entre los componentes del plano de control se cifra con certificados TLS.
2. **Autenticación y autorización**: Todas las solicitudes al servidor de API pasan por procesos de autenticación y autorización.
3. **Políticas de red**: La comunicación entre Pods se puede restringir mediante políticas de red.
4. **Secrets cifrados**: Los Secrets almacenados en etcd se pueden cifrar.

**Ejemplo de cifrado de datos de la API en reposo** (configura el servidor de API con `--encryption-provider-config`; vuelve a escribir los Secrets existentes para cifrarlos):
```yaml
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
  - resources:
    - secrets
    providers:
    - aescbc:
        keys:
        - name: key1
          secret: <base64-encoded-key>
    - identity: {}
```

### Configuración de un clúster de alta disponibilidad

Los clústeres de Kubernetes de alta disponibilidad (HA) están diseñados para eliminar puntos únicos de fallo y seguir funcionando sin interrupciones del servicio.

### Alta disponibilidad del plano de control

La alta disponibilidad del plano de control se implementa mediante los siguientes métodos:

1. **Varios nodos del plano de control**: Normalmente, se implementan 3 o 5 nodos del plano de control para proporcionar redundancia
2. **Clúster de etcd**: Se implementa un clúster compuesto por varias instancias de etcd (normalmente 3 o 5)
3. **Balanceador de carga**: Se coloca un balanceador de carga delante de los servidores de API para distribuir el tráfico

**Arquitectura del plano de control de alta disponibilidad**:

![Diagrama de arquitectura que muestra un balanceador de carga distribuyendo el tráfico entre tres nodos replicados del plano de control, cada uno con su propio kube-apiserver, etcd, kube-scheduler y kube-controller-manager.](../.gitbook/assets/en-core-01-cluster-architecture-6.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-6.html)

**Configuración del clúster de etcd**:

![Diagrama de arquitectura que muestra tres nodos etcd conectados en malla completa; el líder replica las escrituras en ambos seguidores mediante el consenso Raft, y los seguidores intercambian votos para elegir al líder.](../.gitbook/assets/en-core-01-cluster-architecture-7.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-7.html)

### Alta disponibilidad de los nodos de trabajo

La alta disponibilidad de los nodos de trabajo se implementa mediante los siguientes métodos:

1. **Varios nodos de trabajo**: Distribuye las cargas de trabajo entre varios nodos de trabajo
2. **Recuperación automática de nodos**: Utiliza las funciones de recuperación automática del proveedor de nube
3. **Escalado automático**: Escalado automático de nodos mediante Cluster Autoscaler
4. **Varias zonas de disponibilidad**: Implementa nodos en varias zonas de disponibilidad

**Implementación distribuida de nodos de trabajo**:

![Diagrama de arquitectura que muestra nodos de trabajo distribuidos de dos en dos entre tres zonas de disponibilidad para aislar los fallos.](../.gitbook/assets/en-core-01-cluster-architecture-8.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-8.html)

### Alta disponibilidad de las aplicaciones

La alta disponibilidad de las aplicaciones se implementa mediante los siguientes métodos:

1. **ReplicaSet/Deployment**: Ejecuta varias réplicas de Pods
2. **Reglas de distribución de Pods**: Distribuye los Pods entre varios nodos mediante anti-afinidad de Pods
3. **PodDisruptionBudget**: Garantiza una disponibilidad mínima durante las interrupciones planificadas
4. **Service y balanceo de carga**: Distribuye el tráfico entre varios Pods

**Ejemplo de anti-afinidad de Pods**:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-server
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web-server
  template:
    metadata:
      labels:
        app: web-server
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
          - labelSelector:
              matchExpressions:
              - key: app
                operator: In
                values:
                - web-server
            topologyKey: "kubernetes.io/hostname"
      containers:
      - name: web-server
        image: nginx:1.30.6
```

**Ejemplo de PodDisruptionBudget**:
```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-server-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: web-server
```

### Estrategia de recuperación ante desastres

Las estrategias de recuperación ante desastres para clústeres de Kubernetes se implementan mediante los siguientes métodos:

1. **Copia de seguridad y recuperación de etcd**: Establece procedimientos periódicos para realizar copias de seguridad de los datos de etcd y recuperarlos
2. **Implementación en varias regiones**: Implementa clústeres en varias regiones
3. **Federación de clústeres**: Administra varios clústeres mediante una federación
4. **Copia de seguridad continua**: Realiza copias de seguridad continuas de los datos de las aplicaciones

**Ejemplo de script para copias de seguridad de etcd**:
```bash
#!/bin/bash
ETCDCTL_API=3 etcdctl snapshot save /backup/etcd-snapshot-$(date +%Y%m%d-%H%M%S).db \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/server.crt \
  --key=/etc/kubernetes/pki/etcd/server.key
```

**Procedimiento de recuperación de etcd (clústeres autogestionados)**:

1. Valida la instantánea con `etcdutl snapshot status`. Restáurala en un nuevo directorio de datos con una versión compatible de `etcdutl`, tal como se muestra arriba.
2. Antes de cambiar los directorios de datos, detén todas las instancias del servidor de API y los procesos etcd afectados siguiendo el manual operativo del clúster. Detener kubelet por sí solo no detiene los contenedores de Pods estáticos que ya están en ejecución.
3. Para recuperar varios miembros, restaura la misma instantánea en cada miembro con un nombre y una URL de par únicos, y con la misma membresía completa de `--initial-cluster`. El ejemplo de un solo miembro de arriba no es un procedimiento de recuperación de alta disponibilidad.
4. Usa `--bump-revision` y `--mark-compacted` para las cachés de observación de Kubernetes; elige un incremento que supere las revisiones posteriores a la instantánea (el valor mostrado es un ejemplo).
5. Actualiza el hostPath del Pod estático de etcd para que apunte al directorio restaurado, reinicia etcd, verifica el cuórum y el estado, y luego reinicia los servidores de API y los controladores. Conserva los datos originales y la copia de seguridad hasta que finalice la verificación.

Sigue la [guía de recuperación de etcd](https://etcd.io/docs/v3.6/op-guide/recovery/). Los usuarios de EKS no operan ni restauran directamente etcd del plano de control administrado.

## Redes del clúster

Las redes de Kubernetes permiten la comunicación entre Pods, servicios y el mundo exterior. El modelo de red de Kubernetes presupone que cada Pod tiene una dirección IP única y puede comunicarse con todos los demás Pods sin NAT.

### Modelo de red

El modelo de red de Kubernetes tiene los siguientes requisitos:

1. **Comunicación entre Pods**: Todos los Pods deben poder comunicarse entre sí sin NAT
2. **Comunicación entre nodos y Pods**: Los agentes de los nodos deben poder comunicarse con los Pods de ese nodo
3. **Comunicación entre Pods y el exterior**: La conectividad externa depende del enrutamiento, del uso de NAT cuando sea necesario y de las políticas de seguridad y salida; no se exige que todos los Pods puedan acceder a Internet

### CNI (Container Network Interface)

CNI es una interfaz estándar para implementar redes en Kubernetes. Hay varios plugins CNI, cada uno con características y rendimiento distintos.

**Principales plugins CNI**:

1. **Calico**: Redes basadas en BGP, con compatibilidad con políticas de red
   - Características: Alto rendimiento, políticas de red, cifrado y compatibilidad con eBPF
   - Casos de uso: Clústeres grandes, entornos que priorizan la seguridad

2. **Cilium**: Redes y seguridad basadas en eBPF
   - Características: Políticas de seguridad L3-L7, alto rendimiento y observabilidad
   - Casos de uso: Microservicios, entornos que priorizan la seguridad

3. **Flannel**: Red de superposición sencilla
   - Características: Configuración sencilla, ligero
   - Casos de uso: Clústeres pequeños, entornos de desarrollo

4. **Weave Net (histórico)**: El proyecto se archivó en junio de 2024; evalúa alternativas mantenidas para nuevas implementaciones.

**Ejemplo de configuración de CNI (Calico)**:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: calico-config
  namespace: kube-system
data:
  calico_backend: "bird"
  cni_network_config: |-
    {
      "name": "k8s-pod-network",
      "cniVersion": "0.3.1",
      "plugins": [
        {
          "type": "calico",
          "log_level": "info",
          "datastore_type": "kubernetes",
          "nodename": "__KUBERNETES_NODE_NAME__",
          "mtu": __CNI_MTU__,
          "ipam": {
            "type": "calico-ipam"
          },
          "policy": {
            "type": "k8s"
          },
          "kubernetes": {
            "kubeconfig": "__KUBECONFIG_FILEPATH__"
          }
        },
        {
          "type": "portmap",
          "snat": true,
          "capabilities": {"portMappings": true}
        }
      ]
    }
```

### Redes de Service

Los Service de Kubernetes proporcionan endpoints estables para un conjunto de Pods. Hay varios tipos de Service, como ClusterIP, NodePort, LoadBalancer y ExternalName.

**Componentes de las redes de Service**:

1. **ClusterIP**: IP virtual accesible solo dentro del clúster
2. **kube-proxy**: Enruta el tráfico dirigido a las IP de Service hacia los Pods
3. **CoreDNS**: Servicio DNS para el descubrimiento de servicios

**Flujo de red de Service**:
```
Client -> kernel rules programmed by kube-proxy (ClusterIP DNAT) -> Pod
```

**Ejemplo de Service**:
```yaml
apiVersion: v1
kind: Service
metadata:
  name: my-service
spec:
  selector:
    app: my-app
  ports:
  - port: 80
    targetPort: 8080
  type: ClusterIP
```

### Redes de Ingress

Ingress administra el enrutamiento HTTP y HTTPS desde fuera del clúster hacia los servicios que están dentro. Los controladores de Ingress implementan los recursos Ingress.

**Principales controladores de Ingress**:
1. **Controladores de Ingress/Gateway mantenidos**: Comprueba el ciclo de vida del controlador y su compatibilidad con Gateway API
2. **AWS Load Balancer Controller**: Aprovisiona ALB para Ingress
3. **Traefik**: Enrutador perimetral nativo de la nube
4. **HAProxy Ingress**: Controlador de Ingress basado en HAProxy

**Flujo de red de Ingress**:
```
Client -> Ingress Controller -> Service -> Pod
```

ingress-nginx de la comunidad dejó de mantenerse en marzo de 2026; consulta el [aviso de retirada](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/). Este ejemplo requiere que haya un controlador Traefik instalado con un IngressClass llamado `traefik`; `/app` se reenvía sin cambios.

**Ejemplo de Ingress**:
```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-ingress
spec:
  ingressClassName: traefik
  rules:
  - host: example.com
    http:
      paths:
      - path: /app
        pathType: Prefix
        backend:
          service:
            name: my-service
            port:
              number: 80
```

### Políticas de red

Las políticas de red permiten controlar la comunicación entre Pods. De forma predeterminada, todos los Pods pueden comunicarse entre sí, pero las políticas de red pueden restringir esta comunicación.

**Ejemplo de política de red**:
```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-network-policy
spec:
  podSelector:
    matchLabels:
      role: db
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          role: frontend
    ports:
    - protocol: TCP
      port: 3306
  egress:
  - to:
    - podSelector:
        matchLabels:
          role: monitoring
    ports:
    - protocol: TCP
      port: 9090
```

### Solución de problemas de red

Herramientas y comandos habituales para diagnosticar problemas de red en Kubernetes:

1. **ping, traceroute**: Pruebas básicas de conectividad de red
2. **tcpdump**: Captura y análisis de paquetes de red
3. **netstat, ss**: Comprobación del estado de las conexiones de red
4. **nslookup, dig**: Pruebas de búsqueda DNS
5. **kubectl exec**: Ejecuta comandos de red dentro de los Pods

**Ejemplo de diagnóstico de red**:
```bash
# Test network connectivity within a pod
kubectl exec -it <pod-name> -- ping <target-ip>

# Test DNS lookup within a pod
kubectl exec -it <pod-name> -- nslookup <service-name>

# Capture network packets within a pod
kubectl exec -it <pod-name> -- tcpdump -i eth0 -n

# Check service endpoints
kubectl get endpointslices -l kubernetes.io/service-name=<service-name>
```

## Almacenamiento del clúster

El almacenamiento de Kubernetes proporciona persistencia de datos para aplicaciones en contenedores. Kubernetes ofrece varias opciones y abstracciones de almacenamiento para ayudar a las aplicaciones a utilizarlo de manera eficiente.

### Arquitectura de almacenamiento

La arquitectura de almacenamiento de Kubernetes consta de los siguientes componentes:

1. **Volúmenes**: Directorios que se pueden montar en los contenedores de los Pods
2. **Persistent Volumes (PV)**: Recursos de almacenamiento del clúster
3. **Persistent Volume Claims (PVC)**: Solicitudes de almacenamiento de los usuarios
4. **Storage Classes**: Definen «clases» o tipos de almacenamiento
5. **CSI (Container Storage Interface)**: Interfaz estándar con los sistemas de almacenamiento

**Flujo de la arquitectura de almacenamiento**:

![Diagrama de arquitectura que muestra cómo el montaje de volumen de un Pod se resuelve mediante un PVC y un PV hasta llegar al backend de almacenamiento real a través de un controlador CSI.](../.gitbook/assets/en-core-01-cluster-architecture-9.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-9.html)

### Tipos de volumen

Kubernetes admite varios tipos de volúmenes:

1. **Volúmenes efímeros**:
   - **emptyDir**: Empieza como un directorio vacío y se elimina cuando se elimina el Pod
   - **configMap**: Monta ConfigMap como volumen
   - **secret**: Monta Secret como volumen
   - **downwardAPI**: Expone información del Pod y del contenedor como archivos

2. **Volúmenes persistentes**:
   - **Almacenamiento en bloques en la nube mediante CSI**: AWS EBS, Azure Disk y GCE Persistent Disk; sus implementaciones heredadas integradas en el árbol de código se eliminaron
   - **nfs**: Volúmenes NFS
   - **csi**: Volúmenes mediante controladores CSI

**Ejemplo de volumen**:
```yaml
apiVersion: v1
kind: Pod
metadata:
  name: test-pd
spec:
  containers:
  - name: test-container
    image: nginx
    volumeMounts:
    - mountPath: /test-pd
      name: test-volume
  volumes:
  - name: test-volume
    persistentVolumeClaim:
      claimName: test-pvc
```

### Persistent Volumes y Claims

Los Persistent Volumes (PV) son recursos de almacenamiento del clúster que aprovisionan los administradores o que se aprovisionan dinámicamente mediante Storage Classes. Los Persistent Volume Claims (PVC) son solicitudes de almacenamiento de los usuarios.

Instala primero el controlador CSI de EBS con los permisos de IAM necesarios. Para el PV estático de abajo, sustituye el ID del volumen y la zona por los de un volumen EBS existente y su zona real. EBS no se puede montar en Fargate; EKS Auto Mode usa `ebs.csi.eks.amazonaws.com` en su lugar.

**Ejemplo de Persistent Volume**:
```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: pv-example
spec:
  capacity:
    storage: 10Gi
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: standard
  csi:
    driver: ebs.csi.aws.com
    volumeHandle: vol-0123456789abcdef0
    fsType: ext4
  nodeAffinity:
    required:
      nodeSelectorTerms:
      - matchExpressions:
        - key: topology.kubernetes.io/zone
          operator: In
          values: [ap-northeast-2a]
```

**Ejemplo de Persistent Volume Claim**:
```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: pvc-example
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 5Gi
  storageClassName: standard
```

### Storage Classes

Las Storage Classes describen las «clases» de almacenamiento que ofrecen los administradores. Permiten aprovisionar PV de forma dinámica cuando se solicitan PVC.

**Ejemplo de Storage Class**:
```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: standard
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  csi.storage.k8s.io/fstype: ext4
  encrypted: "true"
reclaimPolicy: Delete
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
```

### CSI (Container Storage Interface)

CSI proporciona una interfaz estándar entre Kubernetes y los sistemas de almacenamiento. Gracias a CSI, los proveedores de almacenamiento pueden desarrollar sus propios controladores sin modificar el código de Kubernetes.

**Arquitectura de CSI**:

![Diagrama de arquitectura que muestra cómo Kubernetes llama a Container Storage Interface, que delega en un controlador CSI del proveedor para aprovisionar el sistema de almacenamiento subyacente.](../.gitbook/assets/en-core-01-cluster-architecture-10.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-10.html)

**Ejemplo de implementación de un controlador CSI**:
```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: ebs-sc
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  csi.storage.k8s.io/fstype: ext4
  encrypted: "true"
volumeBindingMode: WaitForFirstConsumer
```

### Prácticas recomendadas de almacenamiento

Prácticas recomendadas para usar el almacenamiento de Kubernetes:

1. **Elegir el tipo de almacenamiento adecuado**: Selecciona un tipo de almacenamiento que se ajuste a las características de la carga de trabajo
2. **Usar aprovisionamiento dinámico**: Utiliza el aprovisionamiento dinámico mediante Storage Classes
3. **Elegir los modos de acceso adecuados**: Selecciona modos de acceso que se ajusten a los requisitos de la carga de trabajo
4. **Establecer solicitudes y límites de recursos**: Solicita una capacidad de almacenamiento adecuada
5. **Establecer una estrategia de copia de seguridad y recuperación**: Prepara estrategias de copia de seguridad y recuperación para los datos críticos
6. **Supervisar el almacenamiento**: Supervisa el uso y el rendimiento del almacenamiento

## Escalabilidad del clúster

La escalabilidad de un clúster de Kubernetes se refiere a su capacidad para gestionar cargas y requisitos crecientes. Se puede conseguir mediante el escalado horizontal (ampliar el clúster) y el escalado vertical (aumentar recursos).

### Límites de tamaño del clúster

La [guía de clústeres grandes](https://kubernetes.io/docs/setup/best-practices/cluster-large/) de upstream describe un margen de soporte probado: 5.000 nodos, 150.000 Pods en total, 300.000 contenedores en total y 110 Pods por nodo. Estos criterios se aplican conjuntamente; no son límites universales estrictos de la API. No existe un límite general de 20 contenedores por Pod. La capacidad de Service también depende del rango de direcciones y del plano de datos. Los límites y las cuotas de red de la nube pueden ser menores.

### Escalado horizontal

El escalado horizontal aumenta la capacidad del clúster añadiendo más nodos.

**Escalado automático de nodos**:
Kubernetes Cluster Autoscaler ajusta automáticamente el número de nodos según los requisitos de las cargas de trabajo.

```yaml
# AWS Auto Scaling Group tags example
tags:
  k8s.io/cluster-autoscaler/enabled: "true"
  k8s.io/cluster-autoscaler/my-cluster: "owned"
```

**Fragmento de implementación de Cluster Autoscaler (ejemplo de clúster v1.36)**: Elige una versión con parches que coincida con la versión menor del clúster. Proporciona la ServiceAccount, RBAC de Kubernetes y un rol de IAM dedicado; este fragmento no es una instalación completa.
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cluster-autoscaler
  namespace: kube-system
spec:
  replicas: 1
  selector:
    matchLabels:
      app: cluster-autoscaler
  template:
    metadata:
      labels:
        app: cluster-autoscaler
    spec:
      containers:
      - name: cluster-autoscaler
        image: registry.k8s.io/autoscaling/cluster-autoscaler:v1.36.1
        command:
        - ./cluster-autoscaler
        - --cloud-provider=aws
        - --nodes=2:10:my-asg-group
        - --scale-down-unneeded-time=10m
```

**Karpenter**:
Karpenter es una herramienta nueva de escalado automático de nodos desarrollada por AWS que ofrece un aprovisionamiento de nodos más rápido y eficiente.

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
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default-class
  limits:
    cpu: 1000
    memory: 1000Gi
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

### Escalado vertical

El escalado vertical de las cargas de trabajo ajusta las solicitudes de CPU y memoria de los Pods. VPA no cambia el tamaño del nodo subyacente; la capacidad adicional de los nodos debe aprovisionarse por separado.

**Vertical Pod Autoscaler (VPA)**:
VPA ajusta automáticamente las solicitudes de CPU y memoria de los Pods.

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: my-app-vpa
spec:
  targetRef:
    apiVersion: "apps/v1"
    kind: Deployment
    name: my-app
  updatePolicy:
    updateMode: "Recreate"
  resourcePolicy:
    containerPolicies:
    - containerName: '*'
      minAllowed:
        cpu: 100m
        memory: 50Mi
      maxAllowed:
        cpu: 1
        memory: 500Mi
```

### Escalado de aplicaciones

El escalado a nivel de aplicación se implementa ajustando el número de réplicas de Pods.

**Horizontal Pod Autoscaler (HPA)**:
HPA ajusta automáticamente el número de réplicas de Pods según la utilización de CPU o métricas personalizadas.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: my-app-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: my-app
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 80
```

**KEDA (Kubernetes Event-driven Autoscaling)**:
KEDA proporciona escalado automático basado en eventos, lo que permite escalar según diversas fuentes de eventos.

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: my-app-scaledobject
spec:
  scaleTargetRef:
    name: my-app
  minReplicaCount: 0
  maxReplicaCount: 10
  triggers:
  - type: kafka
    metadata:
      bootstrapServers: kafka.svc:9092
      consumerGroup: my-group
      topic: my-topic
      lagThreshold: "10"
```

### Prácticas recomendadas para la escalabilidad

Prácticas recomendadas para la escalabilidad de clústeres de Kubernetes:

1. **Establecer solicitudes y límites de recursos**: Establece solicitudes y límites de recursos adecuados para todos los Pods
2. **Estrategia de grupos de nodos**: Configura varios grupos de nodos para distintas características de cargas de trabajo
3. **Configurar el escalado automático**: Configura correctamente Cluster Autoscaler, HPA y VPA
4. **Colocar los Pods de manera eficiente**: Utiliza la afinidad de nodos y la afinidad y anti-afinidad de Pods
5. **Supervisar el clúster**: Supervisa continuamente el uso de recursos y el rendimiento
6. **Pruebas de carga**: Realiza pruebas de carga periódicas para validar las estrategias de escalado

## Seguridad del clúster

La seguridad de un clúster de Kubernetes debe implementarse en varias capas. Esto incluye autenticación, autorización, políticas de red, seguridad de Pods y más.

### Autenticación

Métodos para autenticar el acceso al servidor de API de Kubernetes:

1. **Certificados X.509**: Autenticación mediante certificados de cliente TLS
2. **Tokens de ServiceAccount**: Tokens para acceder al servidor de API desde los Pods
3. **OpenID Connect (OIDC)**: Autenticación mediante proveedores de identidad externos
4. **Autenticación de tokens mediante webhook**: Autenticación mediante servicios externos de autenticación
5. **Proxy de autenticación**: Autenticación mediante proxies de autenticación

**Ejemplo de kubeconfig**:
```yaml
apiVersion: v1
kind: Config
clusters:
- name: my-cluster
  cluster:
    certificate-authority-data: <CA-DATA>
    server: https://api.my-cluster.example.com
users:
- name: admin
  user:
    client-certificate-data: <CERT-DATA>
    client-key-data: <KEY-DATA>
contexts:
- name: my-context
  context:
    cluster: my-cluster
    user: admin
current-context: my-context
```

### Autorización

Métodos para controlar las acciones de los usuarios autenticados:

1. **RBAC (Role-Based Access Control)**: Control de acceso basado en roles
2. **ABAC (Attribute-Based Access Control)**: Control de acceso basado en atributos
3. **Autorización de nodos**: Autorización especial para nodos
4. **Autorización mediante webhook**: Autorización a través de servicios externos

**Ejemplo de RBAC**:
```yaml
# Role definition
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  namespace: default
  name: pod-reader
rules:
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get", "watch", "list"]
---
# Role binding
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: read-pods
  namespace: default
subjects:
- kind: User
  name: jane
  apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

### Seguridad de red

Métodos para proteger el tráfico de red dentro del clúster:

1. **Políticas de red**: Controlan la comunicación entre Pods
2. **Comunicación cifrada**: Cifrado de las comunicaciones mediante TLS
3. **Service mesh**: Seguridad de red avanzada mediante Istio, Linkerd, etc.

**Ejemplo de política de red**:
```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
```

### Seguridad de Pods

Implementación de seguridad en el nivel de los Pods:

1. **Contexto de seguridad del Pod**: Ajustes de seguridad en los niveles del Pod y del contenedor
2. **Estándares de seguridad de Pods**: Definen los requisitos de seguridad de los Pods
3. **Perfiles seccomp**: Restricciones de llamadas al sistema
4. **AppArmor/SELinux**: Control de acceso obligatorio

**Ejemplo de contexto de seguridad de Pod**:
```yaml
apiVersion: v1
kind: Pod
metadata:
  name: security-context-pod
spec:
  securityContext:
    runAsUser: 1000
    runAsGroup: 3000
    fsGroup: 2000
  containers:
  - name: app
    image: myapp:1.0
    securityContext:
      allowPrivilegeEscalation: false
      capabilities:
        drop:
        - ALL
```

### Administración de Secrets

Métodos para administrar información confidencial de forma segura:

1. **Secrets de Kubernetes**: Usa recursos Secret básicos
2. **etcd cifrado**: Cifra los Secrets almacenados en etcd
3. **Administración externa de Secrets**: Utiliza HashiCorp Vault, AWS Secrets Manager, etc.

**Ejemplo de configuración de etcd cifrado**:
```yaml
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
  - resources:
    - secrets
    providers:
    - aescbc:
        keys:
        - name: key1
          secret: <base64-encoded-key>
    - identity: {}
```

### Prácticas recomendadas de seguridad

Prácticas recomendadas para la seguridad de clústeres de Kubernetes:

1. **Principio de privilegio mínimo**: Concede únicamente los privilegios mínimos necesarios
2. **Actualizaciones periódicas**: Actualiza periódicamente el clúster y sus componentes
3. **Aislamiento de red**: Restringe la comunicación entre Pods mediante políticas de red
4. **Seguridad de las imágenes**: Usa solo imágenes de confianza e implementa el análisis de vulnerabilidades
5. **Registro de auditoría**: Habilita los registros de auditoría de la actividad del clúster
6. **Referencias de seguridad**: Cumple estándares de seguridad como las referencias CIS

## Actualizaciones del clúster

Las actualizaciones de clústeres de Kubernetes son necesarias para aplicar nuevas funciones, parches de seguridad y correcciones de errores. Deben planificarse y ejecutarse con cuidado.

### Actualización de agosto de 2026: lanzamiento de Kubernetes v1.37 «Garhwal»

[Kubernetes v1.37 «Garhwal»](https://kubernetes.io/blog/2026/08/26/kubernetes-v1-37-release/) se lanzó según lo previsto el 26 de agosto de 2026. La versión incluye 67 mejoras: 16 pasaron a Estable, 23 a Beta, 27 se incorporaron como Alfa y 1 es una función obsoleta o retirada. Aspectos destacados:

- **Los certificados de Pod y ClusterTrustBundles pasan a Estable**: la función PodCertificate, que emite y rota automáticamente certificados X.509 para cargas de trabajo como alternativa a los tokens de ServiceAccount, y el recurso ClusterTrustBundle para distribuir anclas de confianza son ahora funciones estándar ([publicación detallada](https://kubernetes.io/blog/2026/08/28/kubernetes-v1-37-pod-certificates-and-cluster-trust-bundles/))
- **La API de métricas (metrics.k8s.io) pasa a disponibilidad general**: la API de métricas de recursos que utilizan `kubectl top` y HPA pasa a Estable ([publicación detallada](https://kubernetes.io/blog/2026/08/27/kubernetes-v1-37-metrics-api-ga/))
- También pasan a **Estable** varias funciones de DRA (Dynamic Resource Allocation), la inicialización resiliente de watchcache y más / **Beta**: escalado de HPA a cero, configuración de control de admisión basada en manifiestos y más / **Alfa**: checkpoint y restauración en el nivel del Pod, y más
- **Obsolescencias**: kube-dns y `kubectl run --filename/-f` quedan obsoletos; el modo `ipvs` de kube-proxy, ya obsoleto desde v1.35, tiene ahora un calendario para deshabilitarlo de forma predeterminada en v1.40 y eliminarlo en v1.43 ([KEP-5495](https://kep.k8s.io/5495)); además, los Pods estáticos ya no pueden hacer referencia a Secrets ni ConfigMaps. También continúa avanzando la eliminación de la compatibilidad con cgroup v1.

Antes de actualizar, asegúrate de revisar las obsolescencias y eliminaciones en las [notas oficiales de la versión](https://github.com/kubernetes/kubernetes/blob/master/CHANGELOG/CHANGELOG-1.37.md).

### Actualización de septiembre de 2026: v1.37.1 y otras versiones de parches rutinarias

El 23 de septiembre de 2026 se publicaron versiones de parches para todas las versiones menores compatibles: [v1.37.1](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.1), v1.36.5, v1.35.9 y v1.34.12. v1.37.1 es una versión rutinaria de corrección de errores: actualiza la compilación a Go 1.26.8 y corrige, entre otros problemas, un error por el que un DeviceTaintRule sin `spec.deviceSelector` hacía que todos los dispositivos DRA fueran imposibles de planificar, y un pánico que podía terminar kube-proxy de Windows (winkernel) al enumerar un balanceador de carga HNS sin asignaciones de puertos.

Esa misma semana también se publicó la publicación detallada de v1.37 [Seguimiento de cuándo se usó por última vez un PersistentVolumeClaim (Beta)](https://kubernetes.io/blog/2026/09/21/kubernetes-v1-37-pvc-last-used-time/): la función `PersistentVolumeClaimUnusedSinceTime` pasó a Beta (habilitada de forma predeterminada), por lo que el controlador de protección de PVC ahora añade una condición `Unused` a cada PVC, lo que permite identificar PVC huérfanos a los que no hace referencia ningún Pod en ejecución, sin herramientas personalizadas.

### Actualización de septiembre de 2026: análisis detallados de funciones de v1.37

Entre el 14 y el 16 de septiembre de 2026, el blog de Kubernetes publicó una serie de análisis detallados de las funciones de v1.37:

- **[Memory QoS pasa a Beta](https://kubernetes.io/blog/2026/09/14/kubernetes-v1-37-memory-qos-graduates-to-beta/)**: la función `MemoryQoS` está ahora en Beta y habilitada de forma predeterminada en kubelet de v1.37. En nodos Linux que ejecutan cgroup v2, usa el controlador de memoria para orientar mejor al kernel sobre cómo tratar la memoria de los contenedores. La configuración predeterminada de kubelet no escribe valores de `memory.high`/`memory.min`/`memory.low`, así que nada cambia hasta que se establecen explícitamente campos como `memoryThrottlingFactor`.
- **[Los administradores de recursos en el nivel del Pod pasan a Beta](https://kubernetes.io/blog/2026/09/15/kubernetes-v1-37-pod-level-resource-managers-beta/)** (deshabilitados de forma predeterminada): Topology Manager, CPU Manager y Memory Manager de kubelet ahora pueden usar directamente las declaraciones de recursos del Pod (`.spec.resources`) para una colocación alineada con NUMA. Esto permite una asignación híbrida: núcleos exclusivos para los contenedores principales mientras los sidecars ligeros comparten un grupo aislado del Pod.
- **[Refuerzo de la seguridad del almacenamiento de contenedores](https://kubernetes.io/blog/2026/09/16/kubernetes-v1-37-hardening-container-storage/)**: los nuevos modos de permisos de `emptyDir` y las opciones de montaje bind (`noexec`, `nosuid`, `nodev`) permiten aplicar políticas de seguridad —como impedir la ejecución de binarios arbitrarios desde volúmenes con permisos de escritura— directamente en Kubernetes, sin soluciones alternativas.

### Actualización de octubre de 2026: v1.37.2 y otras versiones de parches rutinarias

El 28 de octubre de 2026 se publicaron versiones de parches para todas las versiones menores compatibles: [v1.37.2](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.2), v1.36.6, v1.35.10 y v1.34.13. v1.37.2 actualiza la compilación a Go 1.26.10, que ya no confía en los certificados de CA intermedia comprometidos de eMudhra, y corrige, entre otros problemas, el fallo de los taints de dispositivos `NoExecute` (DeviceTaintRule) al expulsar Pods que usan recursos extendidos respaldados por DRA, la posibilidad de que un Job recreado con el mismo nombre que uno eliminado recientemente no llegara a conciliarse, y una regresión de 1.36 por la que kube-proxy intentaba reducir un sysctl `nf_conntrack_max` que ya tenía un valor suficientemente alto; ahora kube-apiserver también acepta hasta 16384 valores de encabezado de solicitud, lo que evita rechazos HTTP 431 para usuarios suplantados o enrutados por proxy que tienen alrededor de 500 grupos o más. v1.34.13 es el último parche de la línea 1.34, que llegó al fin de vida (EOL) el 27 de octubre de 2026.

### Actualización de noviembre de 2026: publicación de v1.38.0-beta.0

[Kubernetes v1.38.0-beta.0](https://github.com/kubernetes/kubernetes/releases/tag/v1.38.0-beta.0) se publicó el 6 de noviembre de 2026 (compilado con Go 1.27.3) y es la primera beta del ciclo v1.38. Según el [calendario de lanzamientos de v1.38](https://www.kubernetes.dev/resources/release/), la congelación del código viene después, a mediados de noviembre, y la disponibilidad general de v1.38.0 está prevista para el 16 de diciembre de 2026. Una etiqueta beta es una versión preliminar para pruebas, no una versión de producción.

### Actualización de noviembre de 2026: adelanto de v1.38

El 23 de noviembre de 2026, el blog de Kubernetes publicó el [adelanto de Kubernetes v1.38](https://kubernetes.io/blog/2026/11/23/kubernetes-v1-38-sneak-peek/). Presenta planes para v1.38 que podrían cambiar antes del lanzamiento. Aspectos destacados:

- **Cambio incompatible — controlador cgroup**: kubelet de v1.38 usa de forma predeterminada CRI para obtener del runtime de contenedores el controlador cgroup recomendado y sale con un error si no puede obtenerlo del runtime, incluso después de volver a intentarlo
- **Cambio incompatible — recursos en el nivel del Pod y swap**: en los nodos Linux con cgroup v2, cambia el comportamiento de swap de los Pods que usan recursos en el nivel del Pod; los límites de swap empiezan a aplicarse según los ajustes de recursos del Pod
- **Pasarán a Estable**: los recursos en el nivel del Pod (solicitudes y límites de CPU, memoria y hugepages para todo el Pod), el archivo de preferencias de kubectl kuberc y los dispositivos particionables de DRA
- **Nueva función (Alfa)**: la API EvictionRequest, una forma más coordinada para que las aplicaciones y los controladores gestionen las expulsiones, sin sustituir a los PDB
- **En curso**: la eliminación de la compatibilidad con cgroup v1 y los recursos virtuales de webhook, además de obsolescencias y eliminaciones como las variables de entorno para excluirse de WebSocket en kubectl

### Actualización de noviembre de 2026: v1.37.3 y versiones de parches complementarias

El 25 de noviembre de 2026 se publicaron versiones de parches para todas las versiones menores compatibles: [v1.37.3](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.3), v1.36.7 y v1.35.11. Son versiones rutinarias de parches con correcciones de errores; revisa el CHANGELOG de cada línea antes de actualizar.

### Actualización de diciembre de 2026: publicación de v1.38.0-rc.0

[Kubernetes v1.38.0-rc.0](https://github.com/kubernetes/kubernetes/releases/tag/v1.38.0-rc.0), la primera candidata a lanzamiento del ciclo v1.38, se publicó el 4 de diciembre de 2026, y v1.38.0 sigue encaminada para su disponibilidad general el 16 de diciembre de 2026. Ese mismo día, v1.39.0-alpha.0 abrió el ciclo de desarrollo de v1.39. Una etiqueta de candidata a lanzamiento es una versión preliminar para pruebas, no una versión de producción.

### Actualización de diciembre de 2026: v1.37.4 y versiones de parches complementarias

El 9 de diciembre de 2026 se publicaron versiones de parches para todas las versiones menores compatibles: [v1.37.4](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.4), v1.36.8 y v1.35.12. v1.37.4 incluye actualizaciones de dependencias motivadas por seguridad para golang.org/x/net y golang.org/x/text, que corrigen CVE-2026-78663, CVE-2026-78661 y CVE-2026-97045, además de correcciones de errores. Entre ellas, se hace seguro evaluar desde varias goroutines una plantilla JSONPath de client-go analizada; se corrige un error de DRA presente desde 1.34 por el que un ResourceClaim con acceso de administrador bloqueaba el dispositivo de un claim posterior sin acceso de administrador en el mismo Pod; y kubelet concilia los nodos registrados externamente antes de admitir Pods, para que estos no se rechacen por error.

### Actualización de diciembre de 2026: publicación de v1.38.0-rc.1

[Kubernetes v1.38.0-rc.1](https://github.com/kubernetes/kubernetes/releases/tag/v1.38.0-rc.1) se publicó el 10 de diciembre de 2026 como candidata a lanzamiento de la línea v1.38. Según el [calendario de lanzamientos de v1.38](https://www.kubernetes.dev/resources/release/), la disponibilidad general de v1.38.0 sigue prevista para el 16 de diciembre de 2026. Una etiqueta RC es una versión preliminar para pruebas, no una versión de producción.

### Estrategias de actualización

Estrategias para actualizar clústeres de Kubernetes:

1. **Actualización Blue/Green**: Crea por separado un clúster con una versión nueva y migra las cargas de trabajo
2. **Actualización in situ**: Actualiza directamente el clúster existente
3. **Actualización canary**: Actualiza primero solo algunos nodos para validar

### Orden de actualización

Orden habitual para actualizar clústeres de Kubernetes:

1. **Actualización del plano de control**: kube-apiserver, kube-controller-manager, kube-scheduler, etcd
2. **Actualización de DNS y CNI**: CoreDNS, plugins CNI y otros complementos principales
3. **Actualización de los nodos de trabajo**: Actualización secuencial de los nodos de trabajo

**Secuencia de actualización de kubeadm**:

Sigue la [guía de actualización de kubeadm para la versión específica](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/) y configura el repositorio de paquetes `pkgs.k8s.io` de la versión menor de destino. Actualiza solo una versión menor cada vez.

1. Haz una copia de seguridad de etcd y comprueba la compatibilidad de los complementos. Actualiza `kubeadm` en el primer nodo del plano de control, ejecuta `kubeadm upgrade plan` y luego `kubeadm upgrade apply <target-version>`.
2. En los nodos adicionales del plano de control, actualiza `kubeadm` y ejecuta `kubeadm upgrade node`.
3. Drena cada nodo antes de actualizar su kubelet; actualiza los paquetes de kubelet/kubectl a la versión de parche elegida, vuelve a cargar systemd, reinicia kubelet, verifica que el nodo esté listo y quita su marca de cordón.
4. En los nodos de trabajo, actualiza `kubeadm`, ejecuta `kubeadm upgrade node` y luego sigue la secuencia de drenado, actualización de kubelet y retirada del cordón. Mantén kubelet en una versión que no sea posterior a la del servidor de API.

### Consideraciones para la actualización

Consideraciones al actualizar clústeres de Kubernetes:

1. **Cambios en la API**: Revisa los cambios de API de las versiones nuevas
2. **Feature Gates**: Revisa las nuevas Feature Gates y los cambios en sus valores predeterminados
3. **Dependencias**: Comprueba la compatibilidad de los componentes dependientes, como CNI y CSI
4. **Tiempo de inactividad**: Planifica el tiempo de inactividad previsto durante las actualizaciones
5. **Plan de reversión**: Establece un plan de reversión por si surgen problemas

### Prácticas recomendadas para las actualizaciones

Prácticas recomendadas para actualizar clústeres de Kubernetes:

1. **Probar primero en un entorno de pruebas**: Valida la actualización en un entorno de pruebas antes de aplicarla en producción
2. **Actualización gradual**: Actualiza una versión menor cada vez
3. **Copia de seguridad**: Haz una copia de seguridad de los datos de etcd antes de actualizar
4. **Documentación**: Documenta los procedimientos y los resultados de la actualización
5. **Supervisión**: Supervisa el estado del clúster durante y después de la actualización
6. **Ventana de actualización**: Realiza las actualizaciones durante periodos de poco tráfico

## Arquitectura de los clústeres de Amazon EKS

Amazon EKS (Elastic Kubernetes Service) es un servicio de Kubernetes administrado que ofrece AWS. EKS proporciona todas las funciones básicas de Kubernetes y, además, integración con los servicios de AWS y comodidad de administración.

### Descripción general de la arquitectura de EKS

Los clústeres de EKS constan de los siguientes componentes:

1. **Plano de control de EKS**: Plano de control de Kubernetes administrado por AWS
2. **Nodos de EKS**: Nodos de trabajo administrados por los usuarios (instancias EC2)
3. **Grupos de nodos administrados de EKS**: Grupos de nodos administrados por AWS
4. **Perfiles de Fargate de EKS**: Entorno sin servidor para ejecutar contenedores
5. **VPC y subredes**: VPC y subredes para la red del clúster

**Diagrama de la arquitectura de EKS**:

![Diagrama de arquitectura que muestra AWS Cloud alojando un plano de control de EKS administrado, nodos de trabajo operados por el cliente y los servicios de AWS y la red VPC de los que depende el clúster.](../.gitbook/assets/en-core-01-cluster-architecture-11.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-11.html)

### Plano de control de EKS

AWS administra el plano de control de EKS y proporciona alta disponibilidad en varias zonas de disponibilidad.

**Características principales**:
1. **Servicio administrado**: AWS administra el mantenimiento y las actualizaciones del plano de control
2. **Alta disponibilidad**: Se implementa en varias zonas de disponibilidad
3. **Escalado automático**: Escala automáticamente según la carga
4. **Seguridad**: Se integra con los servicios de seguridad de AWS

### Tipos de nodos de EKS

EKS admite varios tipos de nodos:

1. **Nodos autogestionados**: Los usuarios administran directamente las instancias EC2
2. **Grupos de nodos administrados**: AWS administra el ciclo de vida de los nodos
3. **Fargate**: Entorno sin servidor para ejecutar contenedores
4. **EKS Auto Mode**: AWS administra el cómputo y la infraestructura integrada
5. **Nodos híbridos de EKS**: Nodos locales administrados por el cliente

Bottlerocket es un sistema operativo de nodos, no un tipo independiente de administración del cómputo.

**Ejemplo de grupo de nodos administrado**:
```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: ap-northeast-2
managedNodeGroups:
  - name: ng-1
    instanceType: m5.large
    desiredCapacity: 3
    minSize: 2
    maxSize: 5
    volumeSize: 80
    privateNetworking: true
    labels:
      role: worker
    tags:
      nodegroup-role: worker
```

### Redes de EKS

Las redes de EKS se basan en Amazon VPC e incluyen los siguientes componentes:

1. **Plugin VPC CNI**: Integración con la red de AWS VPC
2. **Grupos de seguridad**: Seguridad de red en los niveles de nodo y Pod
3. **Integración con balanceadores de carga**: Integración con ELB, ALB y NLB
4. **Endpoints de VPC**: Comunicación privada con los servicios de AWS

**Ejemplo de configuración del complemento VPC CNI** (valores de configuración JSON, no un ConfigMap):

```json
{
  "enableNetworkPolicy": "true",
  "env": {
    "WARM_IP_TARGET": "5",
    "MINIMUM_IP_TARGET": "10"
  }
}
```

Combina estos valores con la configuración del complemento instalado y valida su Schema antes de actualizarlo. La compatibilidad con Pod ENI usa la variable de entorno `ENABLE_POD_ENI` y requiere además nodos compatibles, permisos de IAM y una SecurityGroupPolicy; una clave de ConfigMap por sí sola no la habilita. Consulta la [configuración de políticas de red](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html).

### Almacenamiento de EKS

EKS se integra con varios servicios de almacenamiento de AWS:

1. **Controlador CSI de EBS**: Administración de volúmenes de Amazon EBS
2. **Controlador CSI de EFS**: Administración de sistemas de archivos de Amazon EFS
3. **Controlador CSI de FSx for Lustre**: Administración de sistemas de archivos de FSx for Lustre
4. **S3**: Almacenamiento de objetos

**Ejemplo del controlador CSI de EBS**:
```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: ebs-sc
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  encrypted: "true"
volumeBindingMode: WaitForFirstConsumer
```

### Seguridad de EKS

EKS se integra con los servicios de seguridad de AWS para proporcionar una seguridad sólida:

1. **Integración con IAM**: Integración de AWS IAM y RBAC de Kubernetes
2. **Seguridad de VPC**: Grupos de seguridad y ACL de red de VPC
3. **AWS KMS**: Integración con KMS para cifrar Secrets
4. **AWS WAF**: Integración con un firewall de aplicaciones web
5. **AWS Shield**: Protección contra DDoS

**Ejemplo de ServiceAccount con rol de IAM**:
```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: s3-reader
  namespace: default
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/s3-reader-role
```

### Supervisión y registro de EKS

EKS se integra con los servicios de supervisión y registro de AWS:

1. **CloudWatch Container Insights**: Supervisión de contenedores
2. **CloudWatch Logs**: Recopilación y análisis de registros
3. **X-Ray**: Rastreo distribuido
4. **Prometheus y Grafana**: Integración de herramientas de supervisión de código abierto

**Ejemplo de CloudWatch Container Insights**:
```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: amazon-cloudwatch
---
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: cloudwatch-agent
  namespace: amazon-cloudwatch
spec:
  selector:
    matchLabels:
      name: cloudwatch-agent
  template:
    metadata:
      labels:
        name: cloudwatch-agent
    spec:
      containers:
      - name: cloudwatch-agent
        image: amazon/cloudwatch-agent:1.300073.0b1828
        # ... additional configuration
```

### Optimización de costos de EKS

Métodos para optimizar los costos de los clústeres de EKS:

1. **Instancias Spot**: Utiliza instancias Spot rentables
2. **Fargate**: Reduce los costos de los recursos inactivos mediante la ejecución de contenedores sin servidor
3. **Escalado automático**: Optimiza los recursos mediante Cluster Autoscaler
4. **Procesadores Graviton**: Utiliza instancias Graviton basadas en ARM
5. **Optimización de las solicitudes de recursos**: Establece solicitudes y límites de recursos adecuados

**Ejemplo de grupo de nodos con instancias Spot**:
```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: ap-northeast-2
managedNodeGroups:
  - name: spot-ng
    instanceTypes: ["m5.large", "m5a.large", "m5d.large", "m5ad.large"]
    spot: true
    desiredCapacity: 3
    minSize: 2
    maxSize: 10
```

## Más información

Para profundizar en la arquitectura del clúster que se describe en este documento, consulta los siguientes temas:

- [Introducción a Kubernetes](../basics/04-kubernetes-introduction.md) - Conceptos básicos e historia de Kubernetes
- [Pods y cargas de trabajo](./02-pods-and-workloads.md) - Administración de las cargas de trabajo que se ejecutan en el clúster
- [Services y redes](./03-services-networking.md) - Configuración de redes dentro del clúster
- [Planificación, preempción y expulsión](./08-scheduling-preemption-eviction.md) - Cómo se colocan los Pods en los nodos
- [Administración del clúster](./09-cluster-administration.md) - Operación y administración del clúster
- [Introducción a EKS](../eks/01-eks-introduction.md) - Descripción general del servicio Amazon EKS
- [Creación de un clúster de EKS](../eks/02-eks-cluster-creation-part1.md) - Cómo crear clústeres de EKS

### Aprendizaje práctico y avanzado

- [Tutoriales oficiales de Kubernetes](https://kubernetes.io/docs/tutorials/) - Aprendizaje mediante práctica
- [Kubernetes The Hard Way](https://github.com/kelseyhightower/kubernetes-the-hard-way) - Creación manual de un clúster de Kubernetes
- [Redes con Cilium](../networking/cilium/01-introduction.md) - Funciones avanzadas de redes y seguridad

## Conclusión

En este documento hemos examinado la arquitectura de los clústeres de Kubernetes, sus componentes principales y cómo trabajan en conjunto. También hemos tratado aspectos importantes como las redes, el almacenamiento, la escalabilidad, la seguridad y las actualizaciones del clúster, además de la arquitectura de los clústeres de Amazon EKS.

Comprender la arquitectura de los clústeres de Kubernetes es la base para diseñar, implementar y operar clústeres de forma eficaz. Con estos conocimientos, puedes crear entornos de Kubernetes estables, escalables y con mayor seguridad.

## Cuestionario

Para comprobar lo que has aprendido en este capítulo, prueba el [cuestionario sobre la arquitectura del clúster](../quizzes/core/01-cluster-architecture-quiz.md).

## Referencias

- [Documentación oficial de Kubernetes](https://kubernetes.io/docs/)
- [Documentación de Amazon EKS](https://docs.aws.amazon.com/eks/)
- [Kubernetes The Hard Way](https://github.com/kelseyhightower/kubernetes-the-hard-way)
- [Kubernetes Patterns](https://www.oreilly.com/library/view/kubernetes-patterns/9781492050278/)
- [Kubernetes Up & Running](https://www.oreilly.com/library/view/kubernetes-up-and/9781492046523/)
- [Kubernetes Best Practices](https://www.oreilly.com/library/view/kubernetes-best-practices/9781492056461/)
