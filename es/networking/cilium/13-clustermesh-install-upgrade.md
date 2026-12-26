# Parte 13: Versiones, instalación/actualización y Cluster Mesh

> **Referencia de revisión**: Cilium 1.20.2 (estable, 2026-09-16); Cilium CLI 0.20.1; Hubble CLI 1.20.2. Los elementos marcados **[versión preliminar 1.21]** proceden de v1.21.0-pre.3 y pueden cambiar antes de la versión GA.
> **Última actualización**: 19 de diciembre de 2026

Este capítulo responde a tres preguntas operativas que las partes anteriores solo tratan de forma somera: qué versión de Cilium incluye cada función y con qué grado de madurez, cómo instalarla y actualizarla de forma segura (con detalles específicos de EKS), y cómo funciona Cluster Mesh desde el plano de control. Anteriormente, el repositorio solo tenía una breve sección sobre Cluster Mesh en [IPAM y políticas de red](04-ipam-policy.md); este capítulo es la guía detallada.

Partes relacionadas: [Introducción](01-introduction.md), [Redes](03-networking.md), [IPAM](10-ipam-deep-dive.md), [BGP, LB y egreso](11-bgp-lb-egress-edge.md), [mTLS, cifrado e identidad](12-mtls-encryption-identity.md).

## Índice

1. Línea de versiones y versiones de las herramientas
2. Matriz de funciones por versión (de 1.17 a la versión preliminar 1.21)
3. Cambios de 1.20.1 a 1.20.2
4. Compatibilidad y requisitos
5. Instalación con Helm (chart OCI, verificación)
6. Detalles de la instalación en EKS
7. Procedimiento de actualización y reversión
8. Configuración del día 2: detección de desviaciones, CiliumNodeConfig, migración de identidades
9. Arquitectura de Cluster Mesh
10. Configuración de Cluster Mesh
11. Servicios globales, afinidad y sincronización de EndpointSlice
12. MCS-API (servicios multiclúster)
13. Políticas entre clústeres
14. Cluster Mesh en EKS
15. Prácticas
16. Diferencias entre versiones, resolución de problemas, límites de validación y fuentes

---

## 1. Línea de versiones y versiones de las herramientas

Cilium publica tres artefactos con versiones independientes que es fácil confundir.

| Artefacto | Versión actual en esta revisión | Notas |
|---|---|---|
| Cilium (agente, operador, Helm Chart) | 1.20.2 (2026-09-16) | `version` y `appVersion` del chart son ambos 1.20.2 en el árbol v1.20.2 (`install/kubernetes/cilium/Chart.yaml`) |
| Cilium CLI (`cilium`) | 0.20.1 (2026-09-24) | Los cambios de 0.20.1 solo afectan a dependencias/CI y actualizan la dependencia de Cilium a v1.20.2 |
| Hubble CLI (`hubble`) | 1.20.2 (2026-10-07) | La etiqueta anterior era 1.19.4; no existen etiquetas 1.20.0/1.20.1 de Hubble CLI. 1.20.2 corrige la salida de `compact` para los eventos de veredicto de políticas con la máscara de campos predeterminada |
| Ramas de backport | 1.19.8 y 1.18.14 (ambas 2026-09-16) | También se publicaron el mismo día que 1.20.2 |
| Versión preliminar | 1.21.0-pre.3 (2026-10-02) | `v1.21.0-pre.1` nunca se publicó; el registro de cambios de pre.2 cubre desde pre.0 hasta pre.2 |

Cilium CLI tiene una línea de versiones independiente de la del agente; pasa `--version` explícitamente cuando quieras una versión específica del agente.

Historial de versiones en torno a esta revisión:

| Versión | Fecha | Observación |
|---|---|---|
| v1.20.0 | 2026-07-29 | 2660 commits (texto de la versión) |
| v1.20.1 | 2026-08-18 | Revisión general de la documentación de Cluster Mesh, corrección de un endpoint para el manejo de políticas CIDR después del reinicio del agente |
| v1.20.2 | 2026-09-16 | Versión estable de mantenimiento; consulta la sección 3 |
| v1.21.0-pre.0 | 2026-08-03 | |
| v1.21.0-pre.2 | 2026-09-09 | |
| v1.21.0-pre.3 | 2026-10-02 | |
| v1.21.0-pre.5 | 2026-12-03 | Versión preliminar más reciente |
| v1.20.6 | 2026-12-17 | Versión estable más reciente |

Considera 1.21.0-pre.x una versión preliminar: los nombres de las opciones, los valores predeterminados y las notas de actualización todavía pueden cambiar.

## 2. Matriz de funciones por versión (de 1.17 a la versión preliminar 1.21)

Los términos de madurez se citan de las notas de la versión o de la documentación incluida en el árbol (`.. include:: /beta.rst` banners) de la versión indicada. Un guion significa que la función aún no existe.

### 2.1 Funciones principales

| Función | 1.17 | 1.18 | 1.19 | 1.20 | 1.21 pre.3 |
|---|---|---|---|---|---|
| Versión mínima del kernel | 5.4 | 5.10 (4.18 en RHEL 8.10) | 5.10 | 5.10 | 5.10 (LLVM >= 21.1 para compilación nativa) |
| Kubernetes probado | consulta la documentación de 1.17 | hasta 1.33 (bibliotecas Go 1.33) | bibliotecas 1.35 | de 1.33 a 1.36 | de 1.34 a 1.37 |
| CRD de Gateway API | v1.2.1 | v1.3.0 | v1.4 | v1.6.1 | v1.6.1 |
| Helm Chart OCI `quay.io/cilium/charts/cilium` | no | no | sí | sí (recomendado) | sí |
| MCS-API | beta (introducida) | beta, reflejo de EndpointSlice | beta, CRD `v1alpha1`, instalación automática de CRD | estable, `v1beta1` (`v1alpha1` aún compatible) | `v1beta1`; correcciones en los nombres de EndpointSlice reflejados |
| Ámbito predeterminado de las políticas de Cluster Mesh | todos los clústeres | todos los clústeres; se introduce la opción `policy-default-local-cluster` (valor predeterminado false) | solo el clúster local (valor predeterminado true) | solo el clúster local; entidad `cluster-mesh` | solo el clúster local |
| `clustermesh.apiserver.tls.authMode` | `legacy` (predeterminado) | `legacy` (predeterminado) | `migration` (predeterminado) | `migration` (predeterminado) | `cluster` (nuevo `cluster-strict`) |
| KVStoreMesh | activado de forma predeterminada desde 1.16 | `kvstoremesh.enabled` obsoleto | activado de forma predeterminada | activado de forma predeterminada, valor obsoleto | siempre activado, valor eliminado |
| Asignación de identidades Double Write | introducida (beta) | beta | beta | beta | beta; `cilium-dbg preflight migrate-identity` obsoleto |
| IPAM multipool | beta | beta (+KVStore, IPsec, túnel) | estable | estable; migración in situ de cluster-pool a multipool | Azure IPAM pasa a multipool; API `CiliumPodIPPool` `cilium.io/v2` + `reservedRanges` |
| IPAM IPv6 de ENI | - | - | - | beta | el masquerading IPv6 está desactivado de forma predeterminada en el modo ENI |
| Autenticación mutua (SPIFFE/SPIRE) | existe | existe | desactivada de forma predeterminada | obsoleta | eliminada (se quitó el puerto 4250 de la tabla del firewall) |
| ztunnel | - | - | beta | beta (CA interna o SPIRE) | beta (`encryption-ztunnel.rst` en el árbol 1.21 aún incluye el banner `beta.rst`) |
| Política L7 compatible con Kafka | compatible | obsoleta | obsoleta | eliminada | eliminada |
| Extensiones Go de Envoy (proxylib) | compatibles | obsoletas | obsoletas | eliminadas | eliminadas |
| BGPv1 `CiliumBGPPeeringPolicy` | compatible | obsoleta | eliminada | - | - |
| Detección de desviaciones del ConfigMap (`configDriftDetection`) | - | incorporada mediante backport a las versiones de mantenimiento de 1.18.x | incorporada mediante backport a las versiones de mantenimiento de 1.19.x | nativa en 1.20.0 | igual |
| Modo de datapath | `veth` (predeterminado), `netkit` (beta), `netkit-l2`, `lb-only` | veth, netkit | BIG TCP en túneles, PLPMTUD | `bpf.datapathMode=auto` (netkit si es compatible; si no, veth; veth sigue siendo el valor predeterminado) | sin cambios |

### 2.2 Aspectos destacados de cada versión

**1.17** (2025-02, 2761 commits): anotaciones QoS de Pod (prioridad de egreso Guaranteed/Burstable/BestEffort); se introduce MCS-API; balanceo de carga de servicios por protocolo (TCP/UDP); algoritmo LB por Service (maglev/random); modo de lista de denegación para `loadBalancerSourceRanges`; IP estática de AWS mediante etiquetas y pools multipool de una sola IP; MTU dinámico; selección de etiquetas `CiliumCIDRGroup`; política HTTP en rangos de puertos; Gateway API 1.2.1 con direcciones estáticas de Gateway; ConfigMap dinámico de métricas de Hubble; modo de asignación de identidades Double Write (migración entre KVStore y CRD).

**1.18** (3298 commits): rediseño del plano de control de LB; IPsec VXLAN-in-IPsec; varias pasarelas de egreso (también para rangos IPv6); limitación de la tasa de ingreso de ancho de banda; red subyacente IPv6 para túneles; nombres de políticas de Hubble y campo `policy log`; la entidad `cluster` puede restringirse al clúster local; failover del apiserver mediante `k8s.apiServerURLs`; CRD de BGP, `CiliumCIDRGroup` y `CiliumLoadBalancerIPPool` promovidos a estable `cilium.io/v2`; delegación de prefijos de AWS en modo ENI; Gateway API 1.3.0 y `CiliumGatewayClassConfig`; la versión mínima del kernel sube a 5.10. Cambios de comportamiento: en modo ENI, el valor predeterminado de `enableIPv4Masquerade` cambia de true a false (usa `upgradeCompatibility` por debajo de 1.18 o establécelo explícitamente); el operador necesita `ec2:DescribeRouteTables` en modo ENI; `io.cilium.k8s.policy.serviceaccount` se añade a las etiquetas de identidad predeterminadas, lo que provoca una rotación temporal de identidades durante la actualización.

**1.19** (2934 commits): se habilita el clúster local como ámbito predeterminado de las políticas; se desactiva la autenticación mutua de forma predeterminada; IPAM multipool pasa a estable; Helm Charts OCI; ztunnel beta; modos de cifrado estrictos para IPsec y WireGuard; campos de política de Kafka obsoletos y se eliminan `FromRequires/ToRequires`; se elimina BGPv1; las CRD de MCS-API se instalan automáticamente (`clustermesh.mcsapi.installCRDs`); se rehace la generación de certificados para que CronJob deje de ser un hook de Helm (compatible con Argo CD y `--wait`); Gateway API 1.4; GAMMA GRPCRoute.

**1.20** (2026-07-29): Gateway API 1.6.1 (ListenerSet, BackendTLSPolicy, TCPRoute/UDPRoute, ExternalAuth, CORS); plugins de datapath; `bpf.datapathMode=auto`; IP de egreso IPv6 de la pasarela de egreso; BGP mediante `cilium-dbg shell -- bgp/*` y GoBGP 4.6.1; IPv6 de ENI (beta); migración in situ de cluster-pool a multipool; distribución del tráfico `PreferSameZone`/`PreferSameNode`; ponderaciones de Maglev mediante `service.cilium.io/weight` (0 drena); MCS-API estable; entidad de política `cluster-mesh`; niveles admin/baseline de Kubernetes ClusterNetworkPolicy; detección de desviaciones del ConfigMap; el binario `cilium-cni` se reduce de 77 MB a 16 MB; K8s 1.36, Envoy 1.37.x. **Eliminado en 1.20**: extensiones Go de Envoy (proxylib), política L7 compatible con Kafka, `CiliumNodeConfig` `v2alpha1`, `clustermesh.enableMCSAPISupport` (usa `clustermesh.mcsapi.enabled`), certificados como valores para Cluster Mesh, `cilium-docker-plugin`, las opciones antiguas `encryption.strictMode.*` (ahora `encryption.strictMode.egress.*`), `--node-port-algorithm`/`--node-port-mode`, `--ces-slice-mode`, `encryption.ipsec.interface`. **Cambios de comportamiento**: `bpf.tproxy=true` es incompatible con netkit; el acceso NodePort dentro del clúster desde Pods sin SocketLB (o con `socketLB.hostNamespaceOnly=true`) ahora se balancea en el Pod cliente, por lo que tanto la política de egreso del cliente como la de ingreso del backend deben permitirlo; se rechazan durante la admisión los `CiliumNetworkPolicy`/`CiliumClusterwideNetworkPolicy` vacíos (sin `spec`/`specs`); los certificados autogenerados de Cluster Mesh tienen una validez predeterminada de un año y CronJob los regenera cada cuatro meses; certgen exige que la validez de la CA sea >= a la validez de los certificados hoja (`certgen.enforceCAValidityThroughoutLeavesDuration=false` desactiva la comprobación).

**Versión preliminar 1.21** (v1.21.0-pre.3): xDS delta (`envoy.xdsMode=delta-split`); Cilium Network Driver (DRA, SR-IOV); persistencia de sesión de Gateway API; listas de prefijos administradas por AWS en las políticas; KVStoreMesh activado incondicionalmente; valor predeterminado de Cluster Mesh `authMode` establecido en `cluster`; se elimina la autenticación mutua; `encryption.nodeEncryption` (WireGuard) queda obsoleto y se prevé eliminarlo en 1.22; se elimina la opción del operador `--aws-use-primary-address` (usa `eni.nodeSpec.usePrimaryAddress`); las anotaciones `cec.cilium.io/*` de los metadatos de infraestructura de Gateway/GAMMA ya no se propagan al `CiliumEnvoyConfig` generado; el operador migra automáticamente las versiones de almacenamiento de objetos obsoletos; bibliotecas de Kubernetes 1.37. La nota de la versión pre.2 «Activar BPF masquerading de forma predeterminada» no se refleja en el árbol pre.3 (consulta Límites de validación).

## 3. Cambios de 1.20.1 a 1.20.2

`gh api repos/cilium/cilium/compare/v1.20.1...v1.20.2` informa de 204 commits (la API trunca la lista de archivos en 300, por lo que el recuento de archivos modificados no es fiable). No se auditó la lista de commits para detectar entradas relacionadas con funciones, así que lee las notas de la versión antes de dar por sentado que la actualización es de bajo riesgo; hay varias correcciones importantes para configuraciones específicas.

| Área | Corrección |
|---|---|
| IPAM de ENI de AWS | El operador liberaba IP delegadas por prefijo como IP individuales incluso cuando estaban en uso; la asignación fallaba cuando una subred se quedaba sin prefijos; el agente se bloqueaba al iniciarse en modo ENI cuando `ipv4NativeRoutingCIDR` era un CIDR secundario de VPC; correcciones del enrutamiento IPv6 de ENI (endpoint de estado, ingreso, IPsec); se restauraron las reglas de enrutamiento de endpoint de ENI tras un cambio de configuración de masquerading; se redujo la carga de EC2 IMDS |
| Cluster Mesh | Una condición de carrera poco frecuente dejaba conectado un clúster remoto eliminado; se reforzó la validación de los backends de Service recibidos desde Cluster Mesh; la gestión de usuarios etcd de clustermesh-apiserver no revocaba roles obsoletos al cambiar la configuración (los usuarios del Helm Chart no se ven afectados) |
| Actualización | Los clústeres creados con Cilium 1.15 o anterior no podían actualizarse porque se eliminó la versión CRD `CiliumNodeConfig` `v2alpha1`. Usa 1.20.2 o posterior para actualizar esos clústeres a 1.20 |
| Opciones ignoradas | Ahora funcionan cinco opciones que se aceptaban pero se ignoraban silenciosamente: `vtep-sync-interval`, `enable-xt-socket-fallback`, `eni-delete-on-termination` con una configuración CNI personalizada, Helm `enableIdentityMark` fuera del modo chaining, `lb-retry-backoff-max`; también se corrigieron cuatro opciones de Hubble que nunca llegaban a su destino |
| Datapath | Correcciones para UDP fragmentado clasificado erróneamente como WireGuard, suma de comprobación de error ICMP en tráfico LB con SNAT, recuperación DSR y origen ICMP de PMTU, anuncios L2 con `externalTrafficPolicy: Local`, regresiones de LocalRedirectPolicy, métricas de denegación de egreso `policy-deny-response: icmp` |
| Política | Un Pod creado justo después de un cambio de NetworkPolicy podía mostrar una revisión obsoleta durante un máximo de dos minutos; bloqueo del mapa de políticas con puertos con nombre concurrentes; identidades que persistían el doble de lo previsto |
| Gateway API | ExternalAuth de `HTTPRoute` ahora falla de forma cerrada si un `backendRef` no es válido; la documentación indica que Gateway API necesita iptables y módulos netfilter TPROXY cuando `bpf.tproxy` es false (valor predeterminado) |
| BGP | La detección automática de pares `defaultGateway` elegía la tabla de enrutamiento equivocada |

Actualizaciones de imágenes y charts en 1.20.2: certgen v0.4.9 a v0.4.11; Envoy v1.37.5 a v1.37.6; hubble-ui v0.13.5 a v0.13.6; SPIRE 1.15.2 a 1.15.3. El diff de `values.yaml` solo contiene etiquetas de imagen y una anotación de esquema, y la clave de ConfigMap `enable-identity-mark` ahora solo se representa cuando se establece `enableIdentityMark`.

Cambios en la documentación de 1.20.2: se eliminaron dos entradas de la lista de configuración requerida del kernel en `system_requirements.rst` (`CONFIG_CRYPTO_USER_API_HASH` y `CONFIG_INET_XFRM_MODE_TUNNEL`), y la introducción de Cluster Mesh incorporó una sección «Seguridad»: todos los clústeres de una mesh forman un único dominio de confianza, así que conecta solo clústeres que confíen mutuamente entre sí y tengan posturas de seguridad equivalentes.

Recomendación: usa `--version 1.20.2` para usuarios de ENI, implementaciones de Cluster Mesh y cualquier clúster creado con Cilium 1.15 o anterior.

## 4. Compatibilidad y requisitos

### 4.1 Compatibilidad de versiones

| Elemento | 1.20.2 | 1.21.0-pre.3 |
|---|---|---|
| Kubernetes (probado) | 1.33, 1.34, 1.35, 1.36 | 1.34, 1.35, 1.36, 1.37 |
| Kernel de Linux | >= 5.10 (RHEL 8.10: 4.18) | >= 5.10 |
| clang/LLVM (solo compilación nativa del agente) | >= 18.1 | >= 21.1 |
| CRD de Gateway API | v1.6.1 obligatorio | v1.6.1 |
| `kubeVersion` del Helm Chart | `>= 1.21.0-0` (la restricción del chart, no el rango probado) | igual |
| Cilium CLI | 0.20.1 | n/a |
| Hubble CLI | 1.20.2 | n/a |

Versiones mínimas del kernel para funciones específicas, según los requisitos del sistema de 1.20.2: multicast en AMD64 >= 5.10 y en AArch64 >= 6.0; BIG TCP IPv6 >= 5.19; BIG TCP IPv4 >= 6.3; netkit >= 6.8 con `CONFIG_NETKIT=y`. Nota de 1.19: IPsec junto con el reemplazo de kube-proxy y BPF masquerade habilita automáticamente el enrutamiento del host mediante BPF, que requiere la corrección del kernel para CVE-2025-37959.

Cluster Mesh añade otra restricción: las versiones de Cilium de todos los clústeres conectados no pueden diferir en más de una versión menor (por ejemplo, 1.19.x puede unirse a 1.18.x y 1.20.x, pero no a 1.17.x).

### 4.2 Puertos

Abre estos puertos entre nodos solo mediante una referencia a un grupo de seguridad o un CIDR privado (nunca `0.0.0.0/0`):

| Puerto | Propósito |
|---|---|
| UDP 8472 | Túnel VXLAN |
| UDP 6081 | Túnel Geneve |
| TCP 4240 más ICMP tipo 8/0 | Comprobaciones de estado |
| TCP 4244 | Servidor Hubble |
| TCP 4245 | Hubble Relay |
| UDP 51871 | WireGuard |
| ESP (protocolo IP 50) | IPsec (los grupos de seguridad de AWS bloquean ESP salvo que una regla lo permita) |
| TCP 4250 | Autenticación mutua (presente en la documentación de 1.20; eliminado de la documentación de 1.21) |
| TCP 2379 | clustermesh-apiserver entre clústeres |

### 4.3 CRD de Gateway API

Cilium 1.20 requiere CRD de Gateway API v1.6.1 (`gateway_api_version = 'v1.6.1'` en `Documentation/conf.py`, `sigs.k8s.io/gateway-api v1.6.1` en `go.mod`). El Helm Chart no las instala. CRD obligatorias: GatewayClass, Gateway, HTTPRoute, GRPCRoute, ReferenceGrant, BackendTLSPolicy, TLSRoute. Opcionales (la función permanece desactivada si no están presentes): TCPRoute, UDPRoute, ListenerSet. Requisitos previos: `kubeProxyReplacement=true`, `l7Proxy=true` e iptables más módulos TPROXY, a menos que `bpf.tproxy=true` (beta). Aplica con `kubectl apply --server-side`.

Precaución con TLSRoute: si ya usas TLSRoute, instala TLSRoute v1.6.1 del canal experimental, que aún incluye `v1alpha2`. Instalar TLSRoute v1.6 del canal estándar hace que los objetos TLSRoute existentes dejen de poder leerse (en la práctica, desaparecen). Primero haz una copia de seguridad de los objetos (`kubectl get tlsroutes -A -o yaml`).

## 5. Instalación con Helm

El Helm Chart está disponible en dos ubicaciones:

| Ubicación | Estado |
|---|---|
| `oci://quay.io/cilium/charts/cilium` | Documentada como recomendada desde 1.19; los charts están firmados con cosign y se pueden fijar por digest |
| `https://helm.cilium.io/` (`helm repo add cilium`) | Repositorio clásico, totalmente compatible |

Las versiones de chart no llevan el prefijo `v` (`--version 1.20.2`); las etiquetas de imagen sí. Los registros OCI no son compatibles con `helm search`; enumera las versiones con `crane ls quay.io/cilium/charts/cilium`. Verifica la firma de un chart:

```bash
cosign verify \
  --certificate-identity-regexp='https://github.com/cilium/cilium/.*' \
  --certificate-oidc-issuer=https://token.actions.githubusercontent.com \
  quay.io/cilium/charts/cilium:1.20.2
```

Guarda los valores en un archivo bajo control de versiones e instala con `-f values.yaml`; no dependas de un montón de opciones `--set`, porque la sección 7 requiere que vuelvas a proporcionar los valores en cada actualización de versión menor.

## 6. Detalles de la instalación en EKS

### 6.1 Qué modo usar

| Modo | Helm | Datapath / IPAM | Notas |
|---|---|---|---|
| ENI (predeterminado de upstream para EKS) | `eni.enabled=true` | Enrutamiento nativo (el chart establece `routingMode` en nativo de forma predeterminada cuando `eni.enabled`), IPAM de AWS ENI, almacén de datos CRD de Kubernetes | Los Pods reciben IP enrutables desde la VPC; el operador necesita privilegios de la API de EC2; `aws-node` no debe ejecutarse en nodos de Cilium |
| Overlay | omite `eni.enabled` (el valor predeterminado del chart es túnel/VXLAN) | VXLAN, IPAM cluster-pool | Más Pods por nodo que el límite de ENI; el tráfico de Pod a VPC recibe SNAT a la IP del nodo; el servidor API de EKS no puede enrutar a las IP de Pod de overlay, por lo que los webhooks deben usar la red del host o ser accesibles mediante un Service/ingress; vacía las cadenas iptables `AWS-SNAT-CHAIN-0/1` y `AWS-CONNMARK-CHAIN-0/1` que dejó VPC CNI |
| Chaining sobre VPC CNI | `cni.chainingMode=aws-cni`, `cni.exclusive=false`, `enableIPv4Masquerade=false`, `routingMode=native` | VPC CNI proporciona la conectividad de red y Cilium añade políticas/visibilidad | Requiere VPC CNI >= 1.11.2; reinicia los Pods existentes después de habilitarlo. Las limitaciones del modo chaining están enumeradas en upstream (`cni-chaining-limitations.rst`); léelas antes de elegir este modo |
| EKS Hybrid Nodes | Chart compilado por AWS `oci://public.ecr.aws/eks/cilium/cilium` | Overlay VXLAN, cluster-pool | Consulta 6.4 |
| EKS Auto Mode | no compatible | n/a | Consulta 6.5 |

### 6.2 Instalación en modo ENI

Cilium gestiona las ENI, así que impide que VPC CNI se ejecute en los nodos administrados por Cilium. Aplica un parche al DaemonSet `aws-node` con un selector de nodo que ningún nodo tenga (comando de upstream, literal):

```bash
kubectl -n kube-system patch daemonset aws-node --type='strategic' \
  -p='{"spec":{"template":{"spec":{"nodeSelector":{"io.cilium/aws-node-enabled":"true"}}}}}'
```

Aplica taints a los grupos de nodos administrados para que los Pods de aplicaciones esperen a Cilium (recomendación de upstream):

```yaml
# eksctl ClusterConfig fragment
managedNodeGroups:
- name: ng-1
  taints:
  - key: "node.cilium.io/agent-not-ready"
    value: "true"
    effect: "NoExecute"
```

Archivo de valores (todas las claves existen en el chart 1.20.2; `eni.enabled=true` establece la imagen del operador, las rutas de endpoint, la gestión de CiliumNode y los valores predeterminados de masquerading IPv4, y la validación del chart falla si se establece `ipam.mode=eni` sin `eni.enabled=true`):

```yaml
# values-eks-eni.yaml  (Cilium 1.20.2)
eni:
  enabled: true
kubeProxyReplacement: true
k8sServiceHost: <EKS-API-ENDPOINT-FQDN-without-scheme>
k8sServicePort: 443
cluster:
  name: eks-a
  id: 1   # keep below 128 in ENI mode (see the cluster.id note in the Helm reference)
```

```bash
helm install cilium oci://quay.io/cilium/charts/cilium --version 1.20.2 \
  -n kube-system -f values-eks-eni.yaml
```

Notas:

- Con el reemplazo de kube-proxy debes establecer `k8sServiceHost` y `k8sServicePort` antes de eliminar kube-proxy; de lo contrario, el agente no podrá acceder al servidor API.
- El operador necesita privilegios de EC2 (consulta la sección upstream `ec2privileges`) y, desde 1.18, `ec2:DescribeRouteTables`.
- En 1.18, el valor predeterminado de `enableIPv4Masquerade` en modo ENI cambió a false. Si actualizas un clúster ENI anterior a 1.18 y dependes de masquerading, establécelo explícitamente o usa `upgradeCompatibility`.
- IPv6 de ENI está en fase beta en 1.20 (`eni.rst`). Una página upstream (`requirements-eks.rst`) todavía dice que ENI solo admite IPv4; sigue las notas de la versión y `eni.rst`.
- Usa 1.20.2 para ENI: corrige la liberación de delegación de prefijos, la asignación cuando se agotan los prefijos de la subred y el bloqueo del enrutamiento nativo con un CIDR secundario de VPC.
- Las IP de Pod proceden del pool `default`; en modo ENI no se usan `CiliumPodIPPool` ni la anotación `ipam.cilium.io/ip-pool` (`eni.rst`). Consulta [IPAM](10-ipam-deep-dive.md).

### 6.3 AMI

Los requisitos del sistema de 1.20.2 incluyen Amazon Linux 2 y Bottlerocket como compatibles (todas las versiones), Ubuntu >= 20.04, RHEL >= 8.6, Talos >= 1.5.0 y Flatcar (con una salvedad sobre DHCP para ENI). Amazon Linux 2023 no aparece por nombre; su kernel es más reciente que el mínimo 5.10, pero esto es una inferencia, no una afirmación de upstream. La documentación de AWS sobre Hybrid Nodes indica que Ubuntu 20.04 y RHEL 8 no cumplen el requisito de kernel para Cilium 1.18.3.

### 6.4 EKS Hybrid Nodes

AWS admite Cilium en nodos híbridos solo mediante la compilación mantenida por AWS en el repositorio público de ECR `oci://public.ecr.aws/eks/cilium/cilium` (en la documentación de AWS aparecen versiones como `1.17.9-0` y `1.18.3-0`; en esta revisión no se verificó la lista de compilaciones más recientes de AWS). VPC CNI es incompatible con los nodos híbridos. La configuración predeterminada de AWS usa un overlay VXLAN con IPAM cluster-pool; el CIDR del pool debe coincidir con la red de Pod remota de EKS, no debe solaparse con los CIDR de nodos, VPC o Service y no debe cambiarse después de la implementación. Fija el agente y el operador a los nodos híbridos con la afinidad `eks.amazonaws.com/compute-type In hybrid` y usa BGP Control Plane para hacer enrutables los CIDR de Pod. La tabla de compatibilidad de AWS indica que Cilium Ingress y Cilium Gateway son compatibles con nodos híbridos (configuraciones predeterminadas; consulta las páginas de AWS sobre [CNI](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html) e [Ingress](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-ingress.html)). `envoy.enabled: false` aparece solo en los valores de ejemplo de referencia de AWS; como Cilium Ingress/Gateway y la política de red L7 necesitan Envoy, actívalo si los usas y sigue las indicaciones de la página de ingress de AWS. En esa configuración, Cilium no es compatible con los nodos en la nube de AWS.

### 6.5 EKS Auto Mode

EKS Auto Mode no funciona con Cilium. AWS documenta que Auto Mode no admite plugins CNI alternativos ni plugins de políticas de red (guía del usuario de EKS, páginas «alternate CNI plugins» y «auto networking»), y la documentación upstream de Cilium no tiene ninguna página sobre Auto Mode. Usa un grupo de nodos administrado estándar o nodos autoadministrados para Cilium.

### 6.6 Regla de exposición para este repositorio

Nada en este capítulo requiere un listener público. Si los clientes externos a la VPC deben acceder a una aplicación, usa CloudFront con un origen de VPC hacia un ALB/NLB interno. El Service de clustermesh-apiserver también debe ser interno (sección 14).

## 7. Procedimiento de actualización y reversión

### 7.1 Reglas

1. Solo se prueban las actualizaciones y reversiones entre versiones menores consecutivas (de 1.19 a 1.20 y de vuelta). No omitas ninguna versión menor.
2. Primero actualiza a la versión de mantenimiento más reciente de tu versión menor actual, para que exista un destino de reversión con todas las correcciones.
3. Actualiza todos los componentes (agente, operador, Hubble Relay, clustermesh-apiserver) a la misma versión; no actualices solo el agente.
4. El tráfico L3/L4 sufre poco o ningún impacto; las conexiones que pasan por proxies en espacio de usuario (política L7, Ingress, Gateway API, Envoy) se interrumpen y los clientes deben volver a conectarse. Las reglas de políticas nuevas se posponen en un nodo hasta que su agente vuelva a estar activo.
5. Nunca uses `helm upgrade --reuse-values` entre versiones menores: ignora los nuevos valores predeterminados del chart y puede generar manifiestos defectuosos. `--reuse-values` solo es aceptable si la versión del chart no cambia (por ejemplo, la actualización de la configuración de Cluster Mesh más adelante en este capítulo).
6. Establece `upgradeCompatibility` en la versión menor en que instalaste originalmente (no en aquella desde la que estás actualizando). Fija valores predeterminados antiguos en el ConfigMap representado; por ejemplo, restaura el valor predeterminado de masquerading de ENI anterior a 1.18.
7. Para clústeres creados con 1.15 o anterior, actualiza a 1.20.2 o posterior, no a 1.20.0/1.20.1.

### 7.2 Procedimiento

```bash
# 0. Save and review current values for renamed/removed keys
helm get values cilium -n kube-system -o yaml > old-values.yaml

# 1. Pre-flight: pre-pulls the new image on every node and validates existing CNPs
helm install cilium-preflight oci://quay.io/cilium/charts/cilium --version 1.20.2 \
  -n kube-system \
  --set preflight.enabled=true --set agent=false --set operator.enabled=false
#   (add k8sServiceHost/k8sServicePort when kube-proxy replacement is on)
kubectl -n kube-system get ds cilium-pre-flight-check   # READY must equal the node count
kubectl -n kube-system get deploy cilium-pre-flight-check   # must be 1/1
kubectl -n kube-system logs deployment/cilium-pre-flight-check -c cnp-validator --previous
helm delete cilium-preflight -n kube-system

# 2. Upgrade (NO --reuse-values); 1.19 is the minor you installed originally in this example
helm upgrade cilium oci://quay.io/cilium/charts/cilium --version 1.20.2 \
  -n kube-system -f old-values.yaml --set upgradeCompatibility=1.19

# 3. Watch
kubectl -n kube-system rollout status ds/cilium
kubectl -n kube-system rollout status deploy/cilium-operator
cilium status --wait
```

Un Deployment de comprobación previa que permanece en `READY 0/1` significa que al menos un CiliumNetworkPolicy existente no supera la validación con la nueva versión; corrige la política antes de actualizar.

### 7.3 Reversión

```bash
helm history cilium -n kube-system
helm rollback cilium <REVISION> -n kube-system
# or, for the DaemonSet only:
kubectl -n kube-system rollout undo daemonset/cilium
```

Si ya usaste funciones de la nueva versión menor (nuevos CR, opciones del ConfigMap), lee las notas de actualización de esa versión antes de revertir; la reversión restaura los manifiestos antiguos, pero no los objetos creados por la nueva versión.

### 7.4 Gestión de CRD

| Familia de CRD | Quién las instala/actualiza | Acción |
|---|---|---|
| CRD de Cilium (`cilium.io`) | El operador/agente las registra y actualiza al iniciarse | Ninguna, pero verifica con `kubectl get crd \| grep cilium.io` después de la actualización. En 1.20 se eliminó `CiliumNodeConfig` `v2alpha1`; usa `cilium.io/v2` |
| Gateway API | Tú (manual, `kubectl apply --server-side`) | Usa la versión de la sección 4.3; haz antes una copia de seguridad de TLSRoute |
| MCS-API (`multicluster.x-k8s.io`) | Chart, cuando `clustermesh.mcsapi.enabled=true`, salvo que `clustermesh.mcsapi.installCRDs=false` (desde 1.19) | Establece `installCRDs=false` si otro controlador las administra |
| Versiones almacenadas obsoletas | **[versión preliminar 1.21]** el operador migra automáticamente las versiones de almacenamiento | `CiliumPodIPPool` `v2` pasa a ser la versión de almacenamiento |

### 7.5 Acciones de actualización por versión menor que debes comprobar

Lee siempre las «Upgrade Notes» de la versión menor de destino. Entre los elementos mencionados anteriormente que suelen causar problemas están: el valor predeterminado de masquerading de ENI y `ec2:DescribeRouteTables` (1.18); la rotación de etiquetas de identidad por la nueva etiqueta de cuenta de servicio (1.18); el cambio a true de `policy-default-local-cluster` (1.19, consulta la sección 13); la autenticación mutua desactivada de forma predeterminada (1.19); opciones eliminadas y eliminación de Kafka/proxylib (1.20); `bpf.tproxy` con netkit y balanceo de carga de NodePort en el cliente (1.20); valor predeterminado `authMode=cluster` y eliminación del valor `kvstoremesh.enabled` (versión preliminar 1.21).

## 8. Configuración del día 2

### 8.1 Detección de desviaciones del ConfigMap

Muchas opciones solo surten efecto después de reiniciar un agente. Tras editar el ConfigMap `cilium-config` (mediante `helm upgrade` o `cilium config set`), el agente en ejecución puede diferir del ConfigMap. La detección de desviaciones permite observarlo. Es nativa en 1.20.0 y se incorporó mediante backport a las versiones de mantenimiento 1.18.x y 1.19.x (está en los charts v1.18.14 y v1.19.8, pero no en v1.18.0 ni v1.19.0).

```yaml
configDriftDetection:
  enabled: true        # enable-dynamic-config: watch the ConfigMap
  driftChecker: true   # enable-drift-checker: compare desired vs active
  ignoredKeys: []      # for example ["devices"] for keys that are intentionally different
```

El agente registra una advertencia por cada clave que no coincide y expone la métrica gauge `cilium_drift_checker_config_delta`. `0` significa que están sincronizados; un valor mayor que 0 significa que el agente no ha aplicado el ConfigMap actual y necesita reiniciarse. Genera una alerta si `cilium_drift_checker_config_delta > 0` durante más tiempo que tu ventana de despliegue.

`cilium config set <key> <value>` edita el ConfigMap y reinicia los agentes de forma predeterminada; pasa `--restart=false` para aplazar el reinicio y permitir que la métrica de desviación muestre el cambio pendiente.

### 8.2 CiliumNodeConfig (anulaciones por nodo)

`CiliumNodeConfig` (`apiVersion: cilium.io/v2`, espacio de nombres `kube-system`) anula las claves del ConfigMap/agente en los nodos que coinciden con `spec.nodeSelector` (un selector vacío `{}` coincide con todos). Los cambios se aplican solo cuando se vuelve a crear el Pod del agente o se reinicia el nodo. `v2alpha1` se eliminó en 1.20.

```yaml
apiVersion: cilium.io/v2
kind: CiliumNodeConfig
metadata:
  namespace: kube-system
  name: enable-xdp
spec:
  nodeSelector:
    matchLabels:
      io.cilium.xdp-offload: "true"
  defaults:
    bpf-lb-acceleration: native
```

Usos habituales: habilitar XDP o BIG TCP IPv6 solo en nodos con hardware adecuado, y desplegar gradualmente el reemplazo de kube-proxy (etiqueta los nodos migrados con `io.cilium.migration/kube-proxy-replacement=true`, aplica un parche al DaemonSet de kube-proxy con una afinidad `NotIn` para esa etiqueta, establece `kube-proxy-replacement: "true"` en CiliumNodeConfig y elimina el Pod del agente de cada nodo). `k8sServiceHost` y `k8sServicePort` deben estar establecidos antes de que desaparezca kube-proxy.

### 8.3 Migración de identidades de KVStore a CRD («Double Write», beta)

Se introdujo en 1.17 y todavía está marcada como beta en 1.20.2 y en la versión preliminar 1.21 pre.3. El modo de asignación es la opción del agente `--identity-allocation-mode`, establecida mediante el valor de Helm `identityAllocationMode` (que representa la clave de ConfigMap `identity-allocation-mode` en el chart).

| Paso | Modo | Orden de despliegue | Fuente de verdad |
|---|---|---|---|
| 0 | `kvstore` | | KVStore |
| 1 | `doublewrite-readkvstore` | primero el operador, después los agentes | KVStore (las identidades también se escriben como CRD, pero no se usan) |
| 2 | `doublewrite-readcrd` | primero el operador, después los agentes | CRD (se siguen escribiendo en KVStore para facilitar una reversión rápida) |
| 3 | `crd` | primero los agentes, después el operador | Solo CRD; KVStore se puede retirar |

Espera a que converjan entre pasos. El operador expone métricas gauge en el espacio de nombres `cilium_operator`. La página de actualización upstream todavía muestra los nombres antiguos `cilium_operator_identity_*_count`, pero el código de `operator/doublewrite/metrics.go` (v1.20.2) registra `doublewrite_crd_identities`, `doublewrite_kvstore_identities`, `doublewrite_crd_only_identities` y `doublewrite_kvstore_only_identities`, que aparecen como `cilium_operator_doublewrite_*`. Comprueba con `curl` en el puerto de métricas del operador los nombres exactos de tu versión. Las diferencias transitorias son normales porque la recolección de elementos no utilizados de KVStore y CRD se ejecuta en momentos distintos (`--identity-gc-interval`, `--identity-heartbeat-timeout`). La migración inversa (de CRD a KVStore) se realiza repitiendo los pasos en orden inverso. Recuperación desde cero: sin ningún agente en ejecución en modo `crd`, `kubectl delete ciliumid --all`.

La herramienta de ejecución única `cilium-dbg preflight migrate-identity` está documentada en 1.20.2 con limitaciones (no se permiten cambios de identidad y no hay una reversión sencilla) y está obsoleta en la versión preliminar 1.21; usa Double Write.

## 9. Arquitectura de Cluster Mesh

Cluster Mesh conecta los planos de control de varios clústeres de Kubernetes para compartir identidades, endpoints, nodos y servicios, mientras que el tráfico de Pod fluye directamente de nodo a nodo, sin pasarela ni proxy.

```
 Cluster 1                                         Cluster 2
 ┌──────────────────────────────┐                  ┌──────────────────────────────┐
 │ clustermesh-apiserver (Deploy)│                 │ clustermesh-apiserver (Deploy)│
 │  ┌────────┐ ┌──────────────┐ │  mTLS etcd 2379  │  ┌────────┐ ┌──────────────┐ │
 │  │ etcd   │◄┤ apiserver    │ │◄────────────────►│  │ etcd   │◄┤ apiserver    │ │
 │  │(local  │ │ (sync local  │ │  (via internal LB│  │        │ │              │ │
 │  │ state) │ │  state -> etcd)│ │   / NodePort)   │  │        │ │              │ │
 │  └───▲────┘ └──────────────┘ │                  │  └───▲────┘ └──────────────┘ │
 │      │      ┌──────────────┐ │                  │      │      ┌──────────────┐ │
 │      └──────┤ kvstoremesh  │─┼─ pulls remote ──►│      └──────┤ kvstoremesh  │ │
 │             └──────▲───────┘ │   cluster state  │             └──────▲───────┘ │
 │   agents read ONLY │ local   │                  │   agents read ONLY │ local   │
 │   ┌────────────────┴─┐       │                  │   ┌────────────────┴─┐       │
 │   │ cilium-agent (DS)│       │                  │   │ cilium-agent (DS)│       │
 │   └─────────┬────────┘       │                  │   └─────────┬────────┘       │
 └─────────────┼────────────────┘                  └─────────────┼────────────────┘
               └──────── Pod -> Pod, node to node (VXLAN/Geneve or native) ───────┘
```

Componentes (v1.20.2 `intro.rst`, `values.yaml`):

- **clustermesh-apiserver** es un Deployment con tres contenedores. `etcd` es una instancia integrada única sin almacenamiento persistente; su estado se reconstruye a partir del servidor API de Kubernetes al iniciarse y se expone mediante mTLS. `apiserver` sincroniza el estado local de Cilium y Kubernetes (nodos, endpoints, identidades, servicios) con ese etcd (`etcdQPS: 50`). `kvstoremesh` extrae el estado de cada clúster remoto a la caché etcd local (`etcdQPS: 100`).
- **KVStoreMesh**: los agentes solo leen el estado remoto desde la caché local, por lo que no abren cada uno conexiones a todos los etcd remotos. Es el valor predeterminado desde 1.16; el valor `clustermesh.apiserver.kvstoremesh.enabled` quedó obsoleto en 1.18 y, en la **[versión preliminar 1.21]**, se activa incondicionalmente y el valor se elimina.
- **Réplicas**: `clustermesh.apiserver.replicas` tiene el valor predeterminado 1. Cada réplica ejecuta su propio clúster etcd; los clientes remotos eligen uno a través del Service. `service.enableSessionAffinity` (valor predeterminado `HAOnly`, además de `Always` y `Never`) reduce las resincronizaciones completas después de volver a conectarse. `podDisruptionBudget` está desactivado de forma predeterminada.
- **Modo KVStore**: si Cilium ya usa un etcd externo como almacén de estado/identidades, Cluster Mesh puede reutilizarlo (`clustermesh.apiserver.kvstoremesh.kvstoreMode: external`); `external` no se puede combinar con el modo de asignación de identidades `crd`.
- **Dominio de confianza único** (v1.20.2 `intro.rst`): un clúster comprometido puede envenenar a los demás, así que conecta solo clústeres que confíen mutuamente entre sí y tengan posturas de seguridad equivalentes.

### 9.1 Plano de datos

Los Pods remotos aparecen en la ipcache local con el nodo remoto como endpoint del túnel (overlay), o se enrutan a través de la red subyacente (enrutamiento nativo). Como las identidades incluyen el ID del clúster, una decisión de política en el clúster 1 para tráfico procedente de un Pod del clúster 2 usa la identidad numérica del Pod remoto y funciona sin ninguna pasarela. Por eso son obligatorios los CIDR de Pod no solapados y la conectividad de las IP de nodo.

## 10. Configuración de Cluster Mesh

### 10.1 Requisitos previos

| Requisito | Detalle |
|---|---|
| Mismo modo de datapath | Todos los clústeres en overlay o todos con enrutamiento nativo |
| Diferencia entre versiones menores de Cilium | Como máximo una versión menor |
| CIDR de Pod únicos y no solapados | Entre todos los nodos de todos los clústeres |
| Accesibilidad entre nodos | Mediante el InternalIP de cada nodo (peering, TGW o VPN) |
| Firewall | TCP 2379 (clustermesh-apiserver), TCP 4240 e ICMP (estado), UDP 8472/6081 (túnel), UDP 51871 (WireGuard) |
| Solo enrutamiento nativo | `ipv4NativeRoutingCIDR` debe cubrir el CIDR de Pod de cada clúster (por ejemplo, `10.0.0.0/8`), y los Pods deben poder enrutarse entre clústeres en todos los puertos |

### 10.2 Nombre e ID del clúster

| Ajuste | Regla |
|---|---|
| `cluster.name` | Máximo 32 caracteres, regex `^([a-z0-9][-a-z0-9]*)?[a-z0-9]$` (`pkg/clustermesh/types/types.go`); único por clúster. No se puede usar `default` cuando el ID no es cero |
| `cluster.id` | De 1 a 255 de forma predeterminada; 0 significa que no está establecido y está reservado. Con `maxConnectedClusters: 511`, el rango llega hasta 511. **Modo ENI y chaining de aws-cni**: el chart rechaza los ID 128-255 (y 384-511 con `maxConnectedClusters: 511`) salvo que `extraConfig.allow-unsafe-policy-skb-usage=true` (`templates/validate.yaml:160-168`, cilium/cilium#21330); usa ID inferiores a 128 en EKS con modo ENI |
| `clustermesh.maxConnectedClusters` | `255` (predeterminado) o `511`; debe ser idéntico en todos los clústeres; establécelo solo durante la instalación |

Compensación: el ID del clúster ocupa bits de la identidad numérica. Con 255 clústeres, el número máximo de identidades locales al clúster es 65535; con 511, baja a 32767. Cambiar `maxConnectedClusters` en un clúster activo puede interrumpir conexiones y hacer que las políticas se apliquen incorrectamente. El comentario de `cluster.id` en `values.yaml` todavía dice de 1 a 255; está desactualizado para el caso de 511. Cambiar el nombre o el ID del clúster en uno activo requiere reiniciar todas las cargas de trabajo, porque las identidades incluyen el ID del clúster.

### 10.3 TLS y authMode

| Valor | Significado |
|---|---|
| `clustermesh.apiserver.tls.auto.method` | `helm` (los certificados se renuevan solo con `helm upgrade`, así que actualiza al menos una vez al año), `cronJob` (programación predeterminada `0 0 1 */4 *`, cada cuatro meses), `certmanager` |
| `tls.auto.certValidityDuration` | `365` días |
| CA compartida | Todos los clústeres deben compartir una CA: copia el Secret `cilium-ca` al otro clúster antes de habilitarlo o establece `tls.caBundle` |
| Certificados proporcionados por el usuario | Secrets `clustermesh-apiserver-{server,admin,remote,local}-cert`; CN: servidor `clustermesh-apiserver.<ns>.svc` (SAN `*.mesh.cilium.io`, `127.0.0.1`, `::1`, nombres DNS adicionales), admin `admin-<cluster>`, local `local-<cluster>`, remoto `remote` (1.20) o `remote-<cluster-name>` (modo `cluster`) |

`authMode` controla qué usuario de etcd utiliza cada clúster al conectarse a un clustermesh-apiserver remoto:

| authMode | Comportamiento | Valor predeterminado en |
|---|---|---|
| `legacy` | Todos los clústeres usan el usuario `remote` | 1.17, 1.18 (`values.yaml`: línea 3416 de v1.17.18, línea 3634 de v1.18.14) |
| `migration` | Se crean usuarios por clúster, pero la autenticación sigue usando `remote`; es necesario para pasar de legacy a cluster o viceversa sin interrupciones | 1.19, 1.20 |
| `cluster` | Cada clúster se autentica como `remote-<cluster-name>`; solo tiene sentido si se comparte la misma CA | **[versión preliminar 1.21]** |
| `cluster-strict` | **[versión preliminar 1.21]** Igual que `cluster`, pero sin el usuario compartido `remote`; habilítalo solo después de que todos los clústeres usen `cluster` | - |

Acción para 1.21: con `clustermesh.useAPIServer=true` y `tls.auto.enabled=false`, vuelve a emitir el certificado remoto con CN `remote-<cluster-name>` o establece `authMode` de nuevo en `migration` o `legacy`. Se espera que la transición sea transparente con certificados automáticos. Cuando `clustermesh.config.enabled=false`, debes crear tú mismo el ConfigMap `clustermesh-remote-users` (nota de 1.19). Cambios en la validez de los certificados: en 1.19 se rehízo la generación (CronJob dejó de ser un hook de Helm); en 1.20 el valor predeterminado es una validez de un año, con regeneración cada cuatro meses, y se exige que la validez de la CA sea >= a la de los certificados hoja; la clave de 1.20 `clustermesh.apiserver.tls.server.{extraDnsNames,extraIpAddresses}` pasó a `clustermesh.apiserver.tls.auto.server.*`.

### 10.4 Configuración de Helm

Valores por clúster (estructura de la guía de configuración upstream; la anotación de LB interno es la anotación de esquema estándar de AWS Load Balancer Controller; no se verificó si los comentarios del chart la mencionan):

```yaml
# cluster1.yaml
cluster:
  name: cluster1
  id: 1
clustermesh:
  useAPIServer: true
  config:
    enabled: true
  apiserver:
    service:
      type: LoadBalancer
      annotations:
        service.beta.kubernetes.io/aws-load-balancer-scheme: internal
    tls:
      auto:
        enabled: true
        method: cronJob
        server:
          extraDnsNames:
            - cluster1.example.com
```

```yaml
# clusters.yaml  (shared; the local cluster entry is ignored by each cluster)
clustermesh:
  config:
    clusters:
      cluster1:
        address: cluster1.example.com
        port: 2379
      cluster2:
        address: cluster2.example.com
        port: 2379
```

Aplica usando la misma versión del chart ya instalada (este es el único caso en que `--reuse-values` es aceptable, como indica la guía upstream) y copia antes la CA:

```bash
helm upgrade cilium oci://quay.io/cilium/charts/cilium --version 1.20.2 -n kube-system \
  --kube-context $CLUSTER1 --reuse-values -f clusters.yaml -f cluster1.yaml

kubectl --context $CLUSTER1 get secret -n kube-system cilium-ca -o yaml | \
  kubectl --context $CLUSTER2 create -f -

helm upgrade cilium oci://quay.io/cilium/charts/cilium --version 1.20.2 -n kube-system \
  --kube-context $CLUSTER2 --reuse-values -f clusters.yaml -f cluster2.yaml
```

Exposición del Service: `clustermesh.apiserver.service.type` es `NodePort` de forma predeterminada (`nodePort: 32379`). Upstream recomienda `LoadBalancer` para obtener una dirección estable; `NodePort` necesita IP de nodo estables; `ClusterIP` necesita que los ClusterIP sean enrutables entre clústeres. En AWS, usa siempre `service.beta.kubernetes.io/aws-load-balancer-scheme: internal` (y limita `loadBalancerSourceRanges` a los CIDR de las VPC pares) o NodePort/ClusterIP sobre peering/TGW; un LB orientado a Internet para este plano de control infringe la política de este repositorio y expone el dominio de confianza de la mesh. Acompáñalo de un grupo de seguridad que permita TCP 2379 solo desde el grupo de seguridad de nodos del clúster par o desde un CIDR privado.

Mesh parcial: proporciona a cada clúster un mapa `clusters` que incluya solo los clústeres a los que deba conectarse. También se admiten `ips` estáticas por clúster; **[versión preliminar 1.21]** cambiar las IP estáticas ya no reinicia los Pods y se puede configurar `clustermesh.apiserver.service.port`.

Alternativa con CLI (un wrapper de Helm, práctico para prácticas):

```bash
cilium install --set cluster.name=$CLUSTER1 --set cluster.id=1 --context $CLUSTER1
cilium install --set cluster.name=$CLUSTER2 --set cluster.id=2 --context $CLUSTER2
cilium clustermesh enable --context $CLUSTER1
cilium clustermesh enable --context $CLUSTER2
cilium clustermesh connect --context $CLUSTER1 --destination-context $CLUSTER2   # one direction is enough
cilium clustermesh status --context $CLUSTER1 --wait
cilium connectivity test --context $CLUSTER1 --multi-cluster $CLUSTER2
```

### 10.5 Espacios de nombres: `defaultGlobalNamespace`

`clustermesh.defaultGlobalNamespace` (valor predeterminado `true`; presente en el chart 1.20.2, pero no en el chart 1.19.8) controla si se exportan los CiliumEndpoints, CiliumIdentities y Services de un espacio de nombres. Anota un espacio de nombres con `clustermesh.cilium.io/global: "true"` o `"false"` para anular el valor. Tanto el espacio de nombres de origen como el de destino deben ser globales para permitir la conectividad y las políticas entre clústeres; además, un Service global debe estar en un espacio de nombres global y llevar la anotación del servicio. Establecer el valor predeterminado en `false` limita el estado sincronizado entre clústeres, lo que ayuda a la escalabilidad.

### 10.6 Antigüedad de los datos: `cacheTTL`

`clustermesh.cacheTTL` tiene el valor predeterminado `"0s"`: los datos en caché de un clúster remoto desconectado nunca se revocan. Establece una duración (por ejemplo, `"15m"`) para descartar los datos remotos obsoletos si no se restablece la conectividad dentro de ese plazo.

## 11. Servicios globales, afinidad y sincronización de EndpointSlice

Un Service global usa el mismo nombre de Service y espacio de nombres en cada clúster, y tiene la anotación `service.cilium.io/global: "true"`. Los backends de todos los clústeres se combinan.

| Anotación | Efecto |
|---|---|
| `service.cilium.io/global: "true"` | Hace que el Service sea global. Si algún clúster omite la anotación o la establece en false, el Service de ese clúster sigue siendo local |
| `service.cilium.io/shared: "false"` | No exporta los backends de este clúster, pero sí consume los remotos. Si ambos son globales y `shared` está habilitado en ambos, cada clúster ve los backends locales y remotos; un clúster con `shared: "false"` no exporta ninguno |
| `service.cilium.io/affinity: none\|local\|remote` | `local`: usa los backends locales en buen estado y recurre a los remotos solo si todos los locales dejan de estar disponibles; `remote` funciona a la inversa; `none` (predeterminado) no establece preferencias |
| `service.cilium.io/global-sync-endpoint-slices: "true"` | **Beta.** También crea EndpointSlice para los backends remotos, de modo que los controladores de terceros puedan verlos; requiere Helm `clustermesh.enableEndpointSliceSynchronization=true` y reiniciar el operador. Los Services globales sin cabecera lo obtienen de forma predeterminada |

```yaml
apiVersion: v1
kind: Service
metadata:
  name: rebel-base
  annotations:
    service.cilium.io/global: "true"
    service.cilium.io/affinity: "local"
spec:
  type: ClusterIP
  ports:
  - port: 80
  selector:
    name: rebel-base
```

Inspecciona la afinidad con `cilium-dbg service list --clustermesh-affinity` (los backends preferidos muestran `(preferred)`). Limitaciones: el balanceo de carga de Global NodePort y de los clientes que usan la red del host hacia backends remotos solo funciona con el reemplazo de kube-proxy (o con `socketLB.enabled=true` y `socketLB.hostNamespaceOnly=true`). El controlador de ingress de Cilium funciona en una mesh sin sincronización de EndpointSlice; otros controladores de ingress podrían necesitarla. Métrica añadida en 1.19: `cilium_agent_clustermesh_remote_cluster_endpoints`.

## 12. MCS-API (servicios multiclúster)

MCS-API es la API de Kubernetes SIG-Multicluster: un `ServiceExport` publica un Service y cada clúster recibe un `ServiceImport` cuyo nombre DNS es `<svc>.<ns>.svc.clusterset.local`. Cilium implementa la importación como un Service derivado llamado `derived-<hash>` que reutiliza el mecanismo de Global Services, por lo que los dos mecanismos son compatibles.

| Elemento | Valor |
|---|---|
| Madurez | beta en 1.19 (CRD `multicluster.x-k8s.io/v1alpha1`); estable en 1.20 (`v1beta1`, `v1alpha1` aún compatible) |
| Habilitación | `clustermesh.mcsapi.enabled=true` (sustituye a `clustermesh.enableMCSAPISupport`, eliminado) |
| CRD | Las instala el chart (`clustermesh.mcsapi.installCRDs`, valor predeterminado true) |
| CoreDNS | `clustermesh.mcsapi.corednsAutoConfigure.enabled` (requiere CoreDNS >= 1.12.2, valor predeterminado en Kubernetes >= 1.35). Método manual: ClusterRole `coredns-mcsapi` (listar/observar `serviceimports`) y el plugin de CoreDNS `multicluster clusterset.local` |
| Espacio de nombres | El espacio de nombres del Service debe existir en todos los clústeres |

```yaml
apiVersion: multicluster.x-k8s.io/v1beta1
kind: ServiceExport
metadata:
  name: rebel-base
spec:
  exportedLabels:
    app.kubernetes.io/name: rebel-base
  exportedAnnotations:
    service.cilium.io/affinity: local
```

Propiedades conciliadas entre las exportaciones: SessionAffinity, Ports (unión), Type (ClusterSetIP o Headless), InternalTrafficPolicy, TrafficDistribution y etiquetas/anotaciones. Si hay un conflicto, Cilium establece una condición de conflicto en el estado de `ServiceExport` y resuelve el conflicto según el momento de creación, empezando por el más antiguo; por tanto, corrige los conflictos en lugar de depender de la resolución automática. No se admite un nombre DNS por clúster; exporta `mysvc-eu` y `mysvc-us` por separado. Los nombres de host de los Pods de StatefulSet se resuelven como `<hostname>.<cluster>.<svc>.<ns>.svc.clusterset.local`. Gateway API puede usar un `ServiceImport` como `backendRef`. **[versión preliminar 1.21]** los EndpointSlice reflejados cuyos nombres superen los 40 caracteres después de quitar el prefijo pueden volver a crearse durante una actualización, lo que causaría una breve interrupción.

## 13. Políticas entre clústeres

- **Ámbito predeterminado (1.19+)**: los selectores coinciden solo con los endpoints del clúster local (`policy-default-local-cluster`, Helm `clustermesh.policyDefaultLocalCluster: true`). Hasta 1.18, el valor predeterminado era todos los clústeres. Antes de actualizar desde 1.18, realiza una auditoría con `cilium clustermesh inspect-policy-default-local-cluster --all-namespaces` (o `-p <namespace>`); una nota anterior indicaba que un error de CLI de este comando se había corregido en el árbol 1.21 pre.3, pero no se verificó, así que confirma la salida del comando en tu versión de CLI.
- **Seleccionar un clúster remoto** con la etiqueta `io.cilium.k8s.policy.cluster`:

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-cross-cluster
spec:
  endpointSelector:
    matchLabels:
      name: x-wing
  egress:
  - toEndpoints:
    - matchLabels:
        name: rebel-base
        io.cilium.k8s.policy.cluster: cluster2
```

Cualquier clúster: usa `matchExpressions: [{key: io.cilium.k8s.policy.cluster, operator: Exists}]` en su lugar.

- **Entidades**: `cluster` incluye los nodos remotos de una mesh, salvo que se restrinja al clúster local (opción de 1.18); 1.20 añade `cluster-mesh`, que abarca todos los endpoints de los clústeres conectados en mesh y todo lo que incluye `cluster`.
- Las políticas no se replican: aplícalas en cada clúster.
- La autenticación mutua (SPIRE) no es compatible con Cluster Mesh y se elimina por completo en la versión preliminar 1.21; según las notas de service mesh de este repositorio, ztunnel tampoco es compatible con Cluster Mesh. Consulta [mTLS, cifrado e identidad](12-mtls-encryption-identity.md).
- El firewall del host tiene restricciones al combinarse con Cluster Mesh (`host.rst`). El cifrado del plano de datos es independiente del mTLS del plano de control; WireGuard o IPsec deben configurarse de la misma manera en todos los clústeres y UDP 51871 debe estar abierto entre ellos. Aquí no se volvieron a verificar las salvedades exactas de Cluster Mesh con cifrado.

## 14. Cluster Mesh en EKS

La guía upstream `eks-clustermesh-prep.rst` usa `eksctl`, dos VPC con CIDR no solapados (por ejemplo, `10.0.0.0/16` y `10.1.0.0/16`, evitando `172.17.0.0/16`), VPC peering y un grupo de seguridad que permite tráfico desde sí mismo y desde el grupo par. Esa guía también crea subredes públicas con una puerta de enlace de Internet. Para este repositorio, adáptala de la siguiente manera.

- Solo subredes privadas para los nodos; sin IP públicas ni EIP en los nodos.
- Conecta las VPC mediante peering (o usa un Transit Gateway) y añade rutas al CIDR par en las tablas de enrutamiento privadas.
- Las reglas de los grupos de seguridad deben referenciar los grupos de seguridad de los nodos de ambos clústeres (o los CIDR privados); nunca `0.0.0.0/0` ni `::/0`.
- Expón clustermesh-apiserver mediante un NLB interno (`aws-load-balancer-scheme: internal`) o NodePort a través del enlace de peering, con `loadBalancerSourceRanges` establecido en el CIDR de la VPC par.
- El modo ENI proporciona IP de Pod enrutables desde la VPC, por lo que el enrutamiento nativo solo requiere que `ipv4NativeRoutingCIDR` cubra los rangos de Pod de ambas VPC. En modo overlay, solo se necesita conectividad entre nodos (UDP 8472).
- Usa valores distintos de `cluster.name`/`cluster.id` para cada clúster de EKS y el mismo `maxConnectedClusters`. En modo ENI, mantén `cluster.id` por debajo de 128, porque el chart rechaza los valores 128-255 (y 384-511 con `maxConnectedClusters: 511`) a menos que se establezca `extraConfig.allow-unsafe-policy-skb-usage=true` (`validate.yaml:160-168`).

## 15. Prácticas

> Estas prácticas no se ejecutaron en un clúster activo durante esta revisión; se contrastaron con el código fuente y la documentación upstream. Ejecútalas solo en clústeres desechables.

### Práctica 1: Cluster Mesh de dos clústeres

Requisitos previos: dos clústeres desechables cuyos nodos puedan comunicarse entre sí (dos clústeres kind en un mismo host Docker, con valores distintos de `networking.podSubnet`/`serviceSubnet` y `disableDefaultCNI: true`, o dos clústeres de EKS en VPC conectadas mediante peering), Helm 3, Cilium CLI 0.20.1, contextos `$CLUSTER1`/`$CLUSTER2`.

1. Instala Cilium 1.20.2 en cada clúster con valores distintos de `cluster.name` y `cluster.id`, y CIDR de Pod no solapados (las listas cluster-pool deben ser distintas).
2. Copia la CA: `kubectl --context $CLUSTER1 get secret -n kube-system cilium-ca -o yaml | kubectl --context $CLUSTER2 create -f -`.
3. Aplica los archivos de valores de la sección 10.4. En kind (sin balanceador de carga), usa `service.type: NodePort` y enumera las IP de los nodos en `clustermesh.config.clusters.<name>.ips` con el puerto `32379`.
4. Ejecuta `cilium clustermesh status --context $CLUSTER1 --wait` y luego `cilium connectivity test --context $CLUSTER1 --multi-cluster $CLUSTER2`.

Verificación: `cilium clustermesh status` indica que clustermesh-apiserver está listo y que el clúster remoto está conectado; `kubectl exec -n kube-system ds/cilium -c cilium-agent -- cilium-dbg status --all-clusters` muestra el clúster remoto como listo, con su ID de clúster y `synchronization status` en true para todo; `cilium-dbg node list` incluye los nodos remotos.

Limpieza: ejecuta `helm uninstall cilium -n kube-system` en ambos clústeres o elimina los clústeres desechables. Reversión de una conexión fallida: elimina las entradas de `-f clusters.yaml` y vuelve a ejecutar `helm upgrade` con la misma versión del chart.

### Práctica 2: Service global, `shared` y afinidad

Requisito previo: práctica 1.

1. Crea en ambos clústeres el mismo espacio de nombres, un Deployment y un Service `rebel-base` con `service.cilium.io/global: "true"`; haz que los Pods respondan con el nombre de su clúster.
2. Desde un Pod cliente del clúster 1, ejecuta un bucle de curl y observa las respuestas de ambos clústeres.
3. Anota el Service del clúster 1 con `service.cilium.io/affinity=local` y repite; las respuestas proceden solo del clúster 1. Reduce a cero los backends locales y observa el failover al clúster 2.
4. Establece `service.cilium.io/shared: "false"` en el clúster 2 y observa que el clúster 1 no ve ningún backend del clúster 2, mientras que el clúster 2 sigue accediendo al clúster 1.

Verificación: `cilium-dbg service list --clustermesh-affinity` en el agente muestra los backends preferidos; `cilium-dbg bpf lb list` muestra las direcciones de los backends remotos.

Limpieza: elimina el espacio de nombres en ambos clústeres.

### Práctica 3: MCS-API

Requisito previo: práctica 1 con `clustermesh.mcsapi.enabled=true` y `corednsAutoConfigure.enabled=true` (reinicia CoreDNS si lo configuras manualmente).

1. Crea el espacio de nombres y el Service en ambos clústeres y, después, un `ServiceExport` del mismo nombre en cada uno.
2. Desde un Pod, resuelve `rebel-base.<namespace>.svc.clusterset.local` y ejecuta curl.
3. Haz que los puertos exportados difieran entre clústeres e inspecciona `kubectl get serviceexport -o yaml` para ver la condición de conflicto.

Verificación: existe un `ServiceImport` en ambos clústeres y aparece un Service derivado llamado `derived-<hash>`; el nombre DNS se resuelve.

Limpieza: elimina los ServiceExport, los Services y los espacios de nombres.

### Práctica 4: Simulacro de actualización con detección de desviaciones

Requisito previo: un clúster desechable con 1.19.8 instalado desde un archivo de valores y con el endpoint de métricas de Prometheus accesible (o usa `cilium-dbg metrics list`).

1. Guarda los valores: `helm get values cilium -n kube-system -o yaml > old-values.yaml`.
2. Ejecuta el chart de comprobación previa para 1.20.2 y confirma que las comprobaciones se superen; luego elimínalo.
3. Actualiza con `--version 1.20.2 -f old-values.yaml --set upgradeCompatibility=1.19`.
4. Cambia una clave de ConfigMap que solo requiere reiniciar el agente con `cilium config set --restart=false <key> <value>` y consulta la métrica de desviación: `kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg metrics list | grep drift_checker_config_delta`.
5. Revierte: `helm history cilium -n kube-system` y luego `helm rollback cilium <REVISION> -n kube-system`.

Verificación: `cilium_drift_checker_config_delta` es distinto de cero después del paso 4 y vuelve a 0 después de reiniciar los agentes; `cilium status` indica que el estado es correcto después de la actualización y de la reversión.

Limpieza: elimina el clúster desechable. Nota sobre la reversión: esta práctica prueba el proceso de reversión; no la ejecutes en un clúster que haya usado funciones exclusivas de 1.20.

### Práctica 5: Anulación por nodo con CiliumNodeConfig

Requisito previo: cualquier clúster Cilium 1.20.2 con al menos dos nodos.

1. Etiqueta un nodo: `kubectl label node <node> io.cilium.test-override=true`.
2. Aplica un `CiliumNodeConfig` en `kube-system` que seleccione esa etiqueta con una clave `defaults` inocua, como `debug: "true"`.
3. Elimina el Pod del agente en el nodo etiquetado y en otro nodo sin etiqueta.

Verificación: el agente recreado en el nodo etiquetado muestra la anulación en su configuración efectiva (`cilium-dbg config`); el que está en el nodo sin etiqueta no la muestra.

Limpieza: elimina CiliumNodeConfig, quita la etiqueta y vuelve a crear el Pod del agente.

## Diferencias entre versiones

| Área | 1.18 | 1.19 | 1.20 | 1.21 pre.3 |
|---|---|---|---|---|
| Versión mínima del kernel | 5.10 | 5.10 | 5.10 | 5.10 (LLVM 21.1) |
| CRD de Gateway API | 1.3.0 | 1.4 | 1.6.1 | 1.6.1 |
| Helm Chart OCI | no | sí | sí (recomendado) | sí |
| MCS-API | beta | beta (`v1alpha1`, CRD automáticas) | estable (`v1beta1`) | `v1beta1` |
| Ámbito predeterminado de las políticas de Cluster Mesh | todos los clústeres | solo local | solo local; entidad `cluster-mesh` | solo local |
| Valor predeterminado de authMode | `legacy` | `migration` | `migration` | `cluster` (+ `cluster-strict`) |
| KVStoreMesh | `enabled` obsoleto | activado de forma predeterminada | activado de forma predeterminada | siempre activado |
| Autenticación mutua | existe | desactivada de forma predeterminada | obsoleta | eliminada |
| Kafka L7 / proxylib | obsoleta | Kafka obsoleto | eliminados | eliminados |
| BGPv1 | obsoleto | eliminado | - | - |
| IPAM multipool | beta | estable | + migración de cluster-pool | Azure IPAM pasa a multipool |
| Double Write | beta | beta | beta | beta; `migrate-identity` obsoleto |
| configDriftDetection | incorporada mediante backport | incorporada mediante backport | nativa | igual |
| Valor predeterminado de masquerading de ENI | IPv4 pasó a false | false | false | masquerading IPv6 desactivado |

## Resolución de problemas

| Síntoma | Comprobación |
|---|---|
| El clúster remoto no se conecta | `cilium clustermesh status --wait`; `kubectl exec -n kube-system ds/cilium -c cilium-agent -- cilium-dbg troubleshoot clustermesh [cluster...]` (DNS, conectividad, TLS, autorización de etcd); con KVStoreMesh, también `kubectl exec -n kube-system deploy/clustermesh-apiserver -c kvstoremesh -- clustermesh-apiserver kvstoremesh-dbg troubleshoot` |
| Estado de cada clúster remoto | `cilium-dbg status --all-clusters` (nodos, endpoints, identidades, servicios, exportaciones de MCS-API, reconexiones, `has-quorum`, `cluster-id`, `kvstoremesh`, estado de sincronización); `... kvstoremesh-dbg status --verbose` |
| Registros | agente: `New remote cluster configuration`, `Connection to remote cluster established`, `Unable to establish etcd connection to remote cluster`; `kubectl logs -n kube-system deployment/clustermesh-apiserver -c apiserver` |
| Errores TLS | CA distintas (copia `cilium-ca`), certificados caducados (método `helm` después de un año), CN incorrecto para `authMode`; Secrets `cilium-clustermesh` y `cilium-kvstoremesh` |
| Resolución de nombres de `*.mesh.cilium.io` | hostAliases asigna `cluster1.mesh.cilium.io` a la IP del LB, en el DaemonSet (sin KVStoreMesh) o en el Deployment de clustermesh-apiserver (con KVStoreMesh) |
| Puerto | TCP 2379 debe permitirse en el grupo de seguridad mediante referencia o CIDR privado |
| Tráfico entre clústeres denegado | `cilium-dbg identity list` (etiqueta `io.cilium.k8s.policy.cluster`), `cilium-dbg bpf ipcache list`, `cilium-dbg service list`, `cilium-health status`; recuerda el ámbito predeterminado de las políticas del clúster local desde 1.19 y que ambos espacios de nombres deben ser globales |
| CIDR solapados o ID duplicados | `cilium-dbg node list` muestra rangos de nodo en conflicto; para corregirlo hay que volver a asignar las IP y reiniciar las cargas de trabajo |
| Actualización bloqueada en 1.20 desde un clúster antiguo | Usa 1.20.2 o posterior (el error de la CRD `CiliumNodeConfig v2alpha1`) |
| Cambio de configuración sin efecto | `cilium_drift_checker_config_delta > 0`: reinicia los agentes |

## Límites de validación y fuentes

Las prácticas no se ejecutaron en un clúster activo durante esta revisión y se contrastaron con el código fuente y la documentación upstream de las etiquetas indicadas a continuación. Los datos que no se pudieron verificar se enumeran aquí en lugar de afirmarse como hechos:

- Si Cilium 1.21 habilita BPF masquerading de forma predeterminada. La nota de la versión pre.2 dice que sí, pero el árbol pre.3 muestra que el valor predeterminado del daemon es `false`, el valor predeterminado del chart `bpf.masquerade` es false y la sección «Changed Options» de `upgrade-next.inc` está vacía.
- Cluster Mesh con WireGuard/IPsec: no se volvieron a comprobar las salvedades exactas.
- Limitaciones del modo chaining en EKS; el comando exacto para quitar el complemento kube-proxy administrado por EKS; si Amazon Linux 2023 aparece por nombre.
- Versiones de las compilaciones de Cilium mantenidas por AWS posteriores a 1.17.9-0 y 1.18.3-0.
- La madurez de `bpf.tproxy` y de IPv6 de ENI más allá de la etiqueta «beta» citada.
- La fecha de publicación de 1.19.0 y la matriz exacta de versiones de Kubernetes probadas en 1.17.
- La etiqueta «estable» de MCS-API procede del texto de la versión v1.20.0; el código fuente confirma la eliminación del banner beta y las CRD `v1beta1`.
- Nombres de las métricas de Double Write: la página de actualización upstream y el código no coinciden (sección 8.3); se siguió el código de v1.20.2.
- El valor predeterminado `kubeVersion` del chart es una restricción del chart, no el rango de versiones de Kubernetes probadas.

Fuentes:

- [Documentación de Cilium v1.20.2: operations/upgrade.rst](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/operations/upgrade.rst)
- [Notas de actualización de v1.20.2](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/operations/upgrade-current.inc)
- [Documentación de Cluster Mesh de v1.20.2](https://github.com/cilium/cilium/tree/v1.20.2/Documentation/network/clustermesh)
- [Resolución de problemas de Cluster Mesh en v1.20.2](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/operations/troubleshooting_clustermesh.rst)
- [Instalación de Helm y EKS en v1.20.2](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/installation/k8s-install-helm.rst), [requirements-eks.rst](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/installation/requirements-eks.rst)
- [IPAM de ENI de v1.20.2](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/network/concepts/ipam/eni.rst)
- [Requisitos del sistema de v1.20.2](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/operations/system_requirements.rst)
- [Configuración por nodo de v1.20.2](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/configuration/per-node-config.rst), [detección de desviaciones del ConfigMap](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/configuration/configmap-drift-detection.rst)
- [Valores de Helm de v1.20.2](https://github.com/cilium/cilium/blob/v1.20.2/install/kubernetes/cilium/values.yaml)
- [Código de métricas de Double Write de v1.20.2](https://github.com/cilium/cilium/blob/v1.20.2/operator/doublewrite/metrics.go)
- [Notas de actualización de v1.21.0-pre.3](https://github.com/cilium/cilium/blob/v1.21.0-pre.3/Documentation/operations/upgrade-next.inc), [values.yaml](https://github.com/cilium/cilium/blob/v1.21.0-pre.3/install/kubernetes/cilium/values.yaml)
- Notas de las versiones: [v1.20.2](https://github.com/cilium/cilium/releases/tag/v1.20.2), [v1.20.0](https://github.com/cilium/cilium/releases/tag/v1.20.0), [v1.19.0](https://github.com/cilium/cilium/releases/tag/v1.19.0), [v1.18.0](https://github.com/cilium/cilium/releases/tag/v1.18.0), [v1.17.0](https://github.com/cilium/cilium/releases/tag/v1.17.0), [v1.21.0-pre.3](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.3)
- AWS: páginas de la guía del usuario de EKS sobre plugins CNI alternativos, redes de Auto Mode y CNI de nodos híbridos.
- Lista de versiones de Cilium para las filas v1.20.6, v1.20.2 y v1.21.0-pre.5: `gh release list -R cilium/cilium --limit 10` (consultado el 2026-12-19).

## Cuestionario

Ponte a prueba con el [cuestionario de la parte 13](../../quizzes/networking/cilium/13-clustermesh-install-upgrade-quiz.md).
