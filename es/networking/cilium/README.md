# Análisis profundo de Cilium: el futuro de las redes nativas de la nube

## Descripción general y base revisada

Esta sección aborda las redes, las políticas y la observabilidad de Cilium. Los ejemplos se revisaron con **Cilium/Helm chart 1.20.3**, Cilium CLI **0.20.1** y Hubble CLI **1.20.2**. La página de compatibilidad con Kubernetes de Cilium 1.20 indica que **1.33–1.36** se probaron; una versión 1.37 de upstream no amplía automáticamente esa matriz. Los hosts compatibles son Linux AMD64/AArch64 con kernel **5.10+**, o el equivalente documentado para la distribución, como el kernel 4.18 con backports de RHEL 8.10. Las funciones individuales pueden tener requisitos adicionales.

> **Última actualización**: 7 de diciembre de 2026

### Notas históricas de versiones

Las fechas siguientes son las fechas de publicación en GitHub, en UTC, y describen esas versiones, no las versiones fijadas para las instalaciones actuales. Los backports de funciones varían entre las distintas ramas de versiones.

| Fecha | Versión | Aspectos destacados verificados |
| --- | --- | --- |
| 14 de julio de 2026 | [1.20.0-rc.0](https://github.com/cilium/cilium/releases/tag/v1.20.0-rc.0) | Primera versión candidata de 1.20 |
| 16 de julio de 2026 | [1.19.6](https://github.com/cilium/cilium/releases/tag/v1.19.6), [1.18.12](https://github.com/cilium/cilium/releases/tag/v1.18.12), [1.17.18](https://github.com/cilium/cilium/releases/tag/v1.17.18) | La configuración del registro de acceso de Gateway aparece para 1.19.6/1.18.12; las correcciones de la política de reinicio y la afinidad de ClusterMesh citadas aquí aparecen en 1.19.6, no en las tres versiones |
| 21 de julio de 2026 | [1.20.0-rc.1](https://github.com/cilium/cilium/releases/tag/v1.20.0-rc.1) | Segunda versión candidata de 1.20 |
| 29 de julio de 2026 | [1.20.0](https://github.com/cilium/cilium/releases/tag/v1.20.0) | Versión GA; cambios seleccionados a continuación |
| 3 de agosto de 2026 | [1.21.0-pre.0](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.0) | Versión preliminar del siguiente ciclo; no es la base de implementación de esta guía |
| 18 de agosto de 2026 | [1.20.1](https://github.com/cilium/cilium/releases/tag/v1.20.1) | Documentación de ClusterMesh y correcciones de errores, incluido el manejo de reinicios y de políticas CIDR |
| 18 de agosto de 2026 | [1.19.7](https://github.com/cilium/cilium/releases/tag/v1.19.7) | Incluye correcciones de temporización de interfaces ENI, Service/LB y otras |
| 18 de agosto de 2026 | [1.18.13](https://github.com/cilium/cilium/releases/tag/v1.18.13) | Compatibilidad del firewall de host con VRRP/IGMP y correcciones relacionadas |
| 9 de septiembre de 2026 | [1.21.0-pre.2](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.2) | Versión preliminar; su registro de cambios cubre de pre.0 a pre.2 porque **1.21.0-pre.1 nunca se publicó** |
| 16 de septiembre de 2026 | [1.20.2](https://github.com/cilium/cilium/releases/tag/v1.20.2) | Correcciones de errores, incluidas la asignación y liberación de delegación de prefijos de IPAM ENI y el manejo de CIDR de VPC secundarias, correcciones de ClusterMesh, revisión de políticas para Pods creados justo después de un cambio de política, una regresión de LocalRedirectPolicy y la actualización de clústeres creados en v1.15 o anteriores (versión de CRD `CiliumNodeConfig v2alpha1`) |
| 16 de septiembre de 2026 | [1.19.8](https://github.com/cilium/cilium/releases/tag/v1.19.8), [1.18.14](https://github.com/cilium/cilium/releases/tag/v1.18.14) | Versiones de parche de las ramas anteriores que siguen teniendo soporte |
| 2 de octubre de 2026 | [1.21.0-pre.3](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.3) | Versión preliminar de 1.21 |
| 15 de octubre de 2026 | [1.20.3](https://github.com/cilium/cilium/releases/tag/v1.20.3) | Dependencia de Gateway API v1.6.3, GC de conntrack y manejo de CNP con `nodeSelector`, entre otras correcciones; base revisada actual de esta guía |
| 15 de octubre de 2026 | [1.19.9](https://github.com/cilium/cilium/releases/tag/v1.19.9), [1.18.15](https://github.com/cilium/cilium/releases/tag/v1.18.15) | Versiones de parche de las ramas anteriores que siguen teniendo soporte |
| 23 de octubre de 2026 | [1.20.4](https://github.com/cilium/cilium/releases/tag/v1.20.4), [1.19.10](https://github.com/cilium/cilium/releases/tag/v1.19.10), [1.18.16](https://github.com/cilium/cilium/releases/tag/v1.18.16) | Versiones de parche de seguridad fuera de ciclo para CVE-2026-111943: Go se actualizó a 1.26.10, por lo que los certificados de CA intermedia comprometidos de eMudhra ya no son de confianza; además, incluyen actualizaciones de parches de dependencias y correcciones retroportadas |
| 2 de noviembre de 2026 | [1.21.0-pre.4](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.4) | Versión preliminar de 1.21: peering BGP sin numeración basado en interfaces, masquerading con BPF activado de forma predeterminada, validación de certificados de cliente del frontend de Gateway API (mTLS) y opciones de versión TLS para listeners, Resource IPAM de varios pools en el agent/operator y compatibilidad con Gateway API Inference Extension |
| 2 de diciembre de 2026 | [1.21.0-pre.5](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.5) | Última versión preliminar de 1.21: ENA Express para ENI conectadas por el operator en modo IPAM ENI de AWS (opción `eni-ena-express`: `disabled`/`enabled`/`inherit`), compatibilidad con Kubernetes ClusterNetworkPolicy e instalación de CRD del operator activadas de forma predeterminada, CRD alfa de la API Network QoS (condicionadas por `--enable-qos`), métricas de observabilidad de IPAM de varios pools, una corrección de rendimiento del subsistema FQDN y una restricción que rechaza IPv6 junto con IPsec en modo IPAM ENI. **1.21 solo está disponible como versión preliminar (la GA está prevista para principios de 2027)** y los elementos marcados como 1.21 en esta guía podrían cambiar |

El 14 de septiembre de 2026, el blog de CNCF publicó un [resumen de las funciones de Cilium 1.20](https://www.cncf.io/blog/2026/09/14/cilium-1-20-gateway-api-externalauth-tcproute-udproute-eni-ipam-for-ipv6-and-more/) (Gateway API ExternalAuth, TCPRoute/UDPRoute, IPAM ENI para IPv6 y más), que abarca el mismo alcance que el resumen del anuncio de 1.20.0 que aparece a continuación.

El anuncio de 1.20.0 informa de **más de 2660 commits nuevos**, con el respaldo de una **comunidad de más de 1100 colaboradores**. Esta última cifra representa el tamaño de la comunidad, no el número de autores de esta versión. Entre los aspectos destacados se incluyen:

- Gateway API **1.6.1**, TCPRoute/UDPRoute, BackendTLSPolicy, ListenerSets, ExternalAuth y compatibilidad con CORS, sujetos a la configuración y madurez de la API de cada función.
- Plugins de datapath y `bpf.datapathMode=auto` opcional; el valor predeterminado anunciado sigue siendo veth. Los clústeres de doble pila pueden configurar una dirección de gateway de salida IPv6.
- IPAM ENI IPv6 en **beta** y migración de cluster-pool a multi-pool sin reconstruir el clúster. La migración in situ no garantiza que no haya interrupciones.
- Sugerencias de distribución del tráfico, backends Maglev ponderados e integración estable con MCS; compatibilidad con Kubernetes ClusterNetworkPolicy e identidad de cargas de trabajo basada en ztunnel en **beta**.
- Reducción informada del binario `cilium-cni` de aproximadamente **77 MB a 16 MB**. Las mejoras de ADS/Delta xDS aparecen en el anuncio de 1.20; no las atribuya a las notas de parche de 1.18.13. Estas son afirmaciones de la versión upstream, no mediciones repetidas en esta auditoría.

Consulte las [notas de actualización de 1.20](https://docs.cilium.io/en/v1.20/operations/upgrade/#upgrade-notes) para obtener información sobre Mutual Authentication (**obsoleta en 1.20**, eliminada en la versión preliminar de 1.21), las extensiones Envoy Go eliminadas o sustituidas, las políticas con conocimiento de Kafka, la antigua API CiliumNodeConfig, la integración de libnetwork y los cambios en la configuración personalizada de CNI.

### Aviso de seguridad sobre NetworkPolicy

[GHSA-fm8w-2m5w-9j7r / CVE-2026-56743](https://github.com/cilium/cilium/security/advisories/GHSA-fm8w-2m5w-9j7r) tiene como fecha de publicación del aviso del proyecto el **6 de julio de 2026**. La API del proyecto y la API global de avisos de GitHub exponen fechas distintas: esta última registra el 3 de septiembre. Use la fecha de divulgación del proyecto para esta cronología de versiones; la fecha del registro global no corresponde a una versión de corrección posterior. El problema afecta a **1.19.0–1.19.4** bajo las condiciones de nombres de clúster personalizados indicadas en el aviso: un par de NetworkPolicy estándar de Kubernetes que contenga solo `ipBlock` puede permitir involuntariamente la entrada desde cargas de trabajo del espacio de nombres del Pod seleccionado. **1.19.5** corrige este problema; use una versión parcheada actual adecuada para la implementación. El aviso indica que CiliumNetworkPolicy/ClusterwideNetworkPolicy y las versiones anteriores a 1.19.0 no se ven afectadas por este error específico.

## Introducción

Cilium proporciona redes, seguridad y observabilidad para entornos Kubernetes Linux compatibles. El enrutamiento, IPAM, cifrado y manejo de Service son opciones independientes; elegir eBPF por sí solo no habilita todas las funciones ni garantiza el rendimiento. La antigua integración de Docker libnetwork se eliminó en 1.20, por lo que Docker/Mesos no deben figurar aquí como destinos de instalación actuales intercambiables.

### eBPF y capacidades clave

El kernel verifica los programas eBPF antes de cargarlos y puede compilarlos JIT para ejecutarlos en los hooks compatibles. Esto permite procesar paquetes y proporcionar observabilidad sin un módulo de kernel personalizado; el verificador no demuestra que la aplicación o la política sean correctas. El rendimiento real, la latencia y la memoria dependen de los programas, la plataforma y la carga de trabajo.

Cilium ofrece políticas L3/L4, políticas L7 mediante la integración de Envoy/proxy DNS, WireGuard/IPsec opcionales, balanceo de carga de Service, visibilidad de flujos con Hubble, ClusterMesh y anuncios BGP. La aceleración XDP es opcional y depende del dispositivo y la configuración. Las funciones L7 pueden usar Envoy por nodo; la identidad de cargas de trabajo mediante ztunnel tiene una configuración beta independiente. Instalar únicamente el agent no habilita todos los comportamientos de mesh, cifrado o varios clústeres.

### Comparación con otros proyectos de redes

| Proyecto | Conectividad / IPAM | Políticas y capacidades relacionadas |
| --- | --- | --- |
| Cilium | Enrutamiento nativo o superpuesto; modos de IPAM que incluyen cloud ENI | Dataplane eBPF, políticas de Cilium/Kubernetes, integración L7, Hubble y cifrado opcional |
| Calico | Perfiles nativos/IPIP/VXLAN con Calico o IPAM externo | Iptables/Nftables/BPF en Linux, HNS compatible en Windows; WireGuard en OSS, políticas escalonadas e integración L7 independiente |
| Flannel | Conectividad de Pods mediante backends seleccionados, como VXLAN/host-gw/WireGuard | El daemon de enrutamiento no aplica NetworkPolicy; su chart puede implementar el controlador de políticas de red SIGs con `netpol.enabled`, o puede combinarse con otra implementación de políticas |
| AWS VPC CNI | Asignación de direcciones e interfaces ENI de VPC/redes | Política de red nativa en nodos Linux EC2 compatibles y funcionalidad independiente de SG-for-Pods; EKS Auto Mode es una implementación administrada distinta |

Un modo de enrutamiento no pertenece a la misma categoría que una implementación de procesamiento de paquetes. Calico no se limita a iptables/IPVS, Flannel puede usar un backend cifrado y las políticas de AWS no son sinónimo de grupos de seguridad. Los service mesh son capas opcionales, y la conectividad de VPC entre clústeres no se limita a Transit Gateway. Use una carga de trabajo medida y una matriz de compatibilidad explícita en lugar de clasificaciones universales de rendimiento.

## Arquitectura

El **servidor de API de Kubernetes** almacena los recursos de Kubernetes/Cilium. Los agents de Cilium observan el estado pertinente y programan el dataplane de cada nodo; el Cilium Operator se encarga de responsabilidades a nivel de clúster, como el IPAM seleccionado y el trabajo de identidad/controladores. En esta arquitectura básica no hay ninguna implementación independiente y obligatoria de un «Cilium API Server» para todo el clúster. Los agents tienen API locales, y el servidor de API opcional de ClusterMesh cumple una función distinta.

| Componente | Función |
| --- | --- |
| Cilium Agent | Administración de endpoints, políticas, estado de enrutamiento/Service y eBPF en cada nodo |
| Cilium Operator | Reconciliación a nivel de clúster y trabajo de asignación/controlador dependiente del modo |
| Envoy | Proxy en espacio de usuario para las políticas L7, ingress/Gateway y funciones relacionadas que estén habilitadas |
| Hubble server | API de flujos local al nodo e integrada con el agent |
| Hubble Relay / UI | Agrega flujos / muestra mapas de servicios y flujos |
| Prometheus metrics endpoints | Recopilación independiente de estadísticas; Relay/UI no es la canalización de extracción de métricas |
| cilium / cilium-dbg / hubble | CLI de administración del clúster / diagnósticos del agent / cliente de flujos, respectivamente |

### Redes y rutas de paquetes

El enrutamiento nativo requiere una red subyacente accesible; la tunelización usa VXLAN o Geneve. AWS ENI y Azure IPAM son opciones de asignación/integración con requisitos propios de plataforma. BGP Control Plane de Cilium anuncia la alcanzabilidad a los routers y **no programa el datapath ni proporciona enrutamiento interno del clúster**.

No existe una secuencia universal XDP→TC→Pod. El balanceo de carga a nivel de socket puede actuar antes de que existan paquetes, los hooks TC/netkit dependen del datapath, XDP opcional acelera el tráfico seleccionado y el tráfico L7 puede pasar por Envoy. El tráfico de retorno también depende de las opciones de NAT, conntrack y DSR. Consulte los capítulos de redes y eBPF para el perfil elegido.

## Integración con Amazon EKS

Elija el perfil real de redes y computación antes de instalar nada. El nombre/versión de ejemplo del addon `cilium` / `v1.17.0-eksbuild.1` no corresponde a una distribución de AWS verificada y no es un comando de instalación en esta guía. Si considera usar un addon empaquetado de un proveedor, compruebe el catálogo real de addons de la Región, el editor, la licencia y los tipos de computación compatibles.

| Perfil de EKS | Qué verificar |
| --- | --- |
| Nodos EC2 ordinarios, Cilium ENI sustituye VPC CNI | CNI administrado por upstream o por un socio; el CNI EC2 compatible de AWS es VPC CNI. Planifique la responsabilidad sobre el CNI, IAM, direccionamiento, rutas, bootstrap y migración de nodos |
| Nodos EC2 ordinarios, encadenamiento de AWS VPC CNI | VPC CNI controla las interfaces/IPAM; Cilium conecta después su dataplane. Es necesario recrear los Pods existentes, y L7/IPsec tienen limitaciones documentadas |
| Hybrid Nodes | Siga la guía de CNI especializada de AWS y la matriz de compilaciones de Cilium mantenida por AWS; upstream 1.20.3 no es automáticamente la compilación compatible de AWS |
| Auto Mode | Los plugins de CNI/políticas alternativos no son compatibles; use las funciones administradas de NodeClass/redes |
| Fargate | No se admite la instalación de CNI/DaemonSet alternativos |
| Windows | Los requisitos del agent de Cilium son Linux; no aplique estas instrucciones a los workers de Windows |

La página general de AWS sobre CNI alternativos y la guía especializada de Hybrid difieren en cómo describen la compatibilidad con Calico; un ejemplo de traslado entre repositorios no demuestra que se haya dejado de ofrecer soporte. Para Hybrid Nodes, confirme la distribución exacta, el conjunto de capacidades y el responsable del soporte. En Auto Mode, las redes del sistema y CoreDNS locales al nodo también difieren de la configuración EC2 ordinaria de esta guía; los nodos no Auto Mode que estén en un clúster mixto siguen necesitando la Deployment tradicional de DNS.

### Clúster EC2 preparado con Cilium ENI

Estos son **valores de Cilium Helm para un clúster EC2 IPv4 preparado**, no una receta completa para crear un clúster o migrar uno in situ. Antes de usarlos:

1. Elija una versión de EKS/Kubernetes y una AMI de Linux compatibles, y establezca un único responsable del CNI. No elimine `aws-node` de un clúster existente con cargas de trabajo como atajo.
2. Prepare las taints/planificación de los nodos para que las cargas de trabajo esperen hasta que Cilium administre el nodo. La guía de upstream para EKS usa `node.cilium.io/agent-not-ready=true:NoExecute`; evalúe los efectos sobre la expulsión y el bootstrap en el ciclo de vida real de los nodos.
3. Prepare la capacidad de las subredes, las cuotas de ENI/grupos de seguridad, el acceso a los metadatos del nodo y los permisos EC2 que requiere el operator. El ARN del rol que aparece a continuación es un marcador de posición para un rol de **ServiceAccount de cilium-operator** con confianza configurada correctamente; no es un rol creado por el archivo de valores.
4. Mantenga kube-proxy y DNS funcionando para este ejemplo con `kubeProxyReplacement: false`. Para el modo de reemplazo, siga los requisitos independientes de API directa/DNS de bootstrap. Elija max-Pods según la capacidad real de la instancia/IPAM, no use 110 como valor universal.

Guarde el archivo como `cilium-eni-values.yaml` y reemplace las opciones del rol y las interfaces por valores revisados:

```yaml
eni:
  enabled: true
ipam:
  mode: eni
routingMode: native
kubeProxyReplacement: false
ipv4:
  enabled: true
ipv6:
  enabled: false
# egressMasqueradeInterfaces is intentionally omitted: it only affects iptables masquerade,
# and ENI mode leaves IPv4 masquerade off by default since 1.18.
serviceAccounts:
  operator:
    annotations:
      eks.amazonaws.com/role-arn: arn:aws:iam::111122223333:role/CiliumOperatorENI
```

```bash
helm repo add cilium https://helm.cilium.io/
helm repo update cilium
helm template cilium cilium/cilium --version 1.20.3 \
  --namespace kube-system -f cilium-eni-values.yaml > cilium-eni-rendered.yaml

# After preparing the cluster and reviewing the rendered configuration:
helm install cilium cilium/cilium --version 1.20.3 \
  --namespace kube-system -f cilium-eni-values.yaml
```

Administre esta configuración a través del responsable de la instalación. Un `cilium-config` de reemplazo que contenga solo unas pocas claves puede eliminar otros ajustes necesarios; el antiguo valor `tunnel=disabled` se sustituye por `routingMode: native`. La asignación/permisos de ENI y el comportamiento de SNAT siguen requiriendo validación en tiempo de ejecución; que la renderización se complete correctamente no demuestra que las redes EC2 sean funcionales.

**Nota sobre IPv6:** la referencia de IPAM ENI de 1.20.3 describe IPv6 como beta, mientras que la página de requisitos previos de EKS sigue indicando que la integración ENI solo admite IPv4. Esta guía mantiene un ejemplo IPv4 y señala esa incoherencia en la documentación, en lugar de tratar cualquiera de las dos afirmaciones como prueba de compatibilidad de IPv6 en EKS para producción. Revise los requisitos actuales de subred ENI/dual-stack antes de diseñar IPv6 por separado.

### Alternativa de encadenamiento de VPC CNI

La guía de encadenamiento de upstream requiere VPC CNI 1.11.2+ y documenta este perfil:

```yaml
cni:
  chainingMode: aws-cni
  exclusive: false
enableIPv4Masquerade: false
routingMode: native
kubeProxyReplacement: false
```

Úselo como una **configuración distinta**, no como una superposición sobre los valores de reemplazo de ENI. VPC CNI sigue siendo el asignador. Actualice el addon administrado real a través de su responsable, en lugar de aplicar un DaemonSet histórico de upstream. Evite motores de políticas que compitan por los mismos endpoints. Los Pods existentes no se conectan retroactivamente a Cilium cuando cambia la cadena de CNI; recréelos como parte de un despliegue planificado y verifique que se administren los endpoints. El encadenamiento tiene limitaciones documentadas para las políticas L7/IPsec, así que no suponga que todos los ejemplos posteriores de esta página funcionarán con ese perfil.

### ClusterMesh

ClusterMesh requiere identidades de clúster únicas, versiones compatibles, redes de Pods alcanzables y sin solapamientos, conectividad de API autenticada y un modelo de exposición adecuado. Un Service de tipo LoadBalancer puede crear recursos en la nube y requiere un diseño de red/seguridad deliberado. Crear dos endpoints públicos no basta para conectar clústeres de forma segura. Siga la [guía mantenida de ClusterMesh](13-clustermesh-install-upgrade.md) y el capítulo avanzado correspondientes a la topología elegida.

## Instalación y configuración

### Herramientas de cliente

Use los artefactos oficiales adecuados de Cilium CLI 0.20.1 y Hubble CLI 1.20.2 para el sistema operativo/arquitectura de la estación de trabajo y compruebe las sumas de verificación proporcionadas antes de extraerlos. Linux ARM64 y AMD64 son distintos; macOS usa los artefactos Darwin correspondientes. Las versiones de CLI son independientes de la versión del agent/chart de Cilium. Consulte las [instrucciones de instalación verificada de CLI](../../service-mesh/cilium-service-mesh/README.md).

```bash
cilium version --client
hubble version
```

### Ejemplo de cluster-pool para un clúster no basado en la nube

La siguiente **alternativa** es para un clúster Linux ordinario ya preparado, con kube-proxy y DNS funcionando. Asegúrese de que el rango de Pods de ejemplo `10.244.0.0/16` sea compatible con el clúster y no se solape con los rangos de Service, nodos, VPC o redes conectadas. No use esta configuración de pool en modo ENI.

```yaml
routingMode: tunnel
tunnelProtocol: vxlan
kubeProxyReplacement: false
ipv4:
  enabled: true
ipv6:
  enabled: false
ipam:
  mode: cluster-pool
  operator:
    clusterPoolIPv4PodCIDRList:
    - 10.244.0.0/16
    clusterPoolIPv4MaskSize: 24
hubble:
  enabled: true
  relay:
    enabled: true
  ui:
    enabled: true
  metrics:
    enabled:
    - dns
    - drop
    - tcp
    - flow
    - icmp
    - httpV2
```

Guarde el archivo como `cilium-values.yaml`, renderice el chart fijado y, después, instálelo únicamente en el clúster preparado:

```bash
helm template cilium cilium/cilium --version 1.20.3 \
  --namespace kube-system -f cilium-values.yaml > cilium-rendered.yaml
helm install cilium cilium/cilium --version 1.20.3 \
  --namespace kube-system -f cilium-values.yaml
cilium status --wait
```

Para una versión existente, use el proceso de actualización/GitOps correspondiente, conserve los valores bajo su gestión y siga el procedimiento de actualización específico para esa versión. Repetir ejemplos de `cilium install` no es una forma general de cambiar ajustes individuales.

| Opción | Configuración y requisito previo actuales |
| --- | --- |
| VXLAN/Geneve | `routingMode: tunnel` más `tunnelProtocol`; permita la encapsulación elegida y establezca el MTU para la ruta |
| Enrutamiento nativo | `routingMode: native`; la red subyacente debe enrutar las direcciones de los Pods. `autoDirectNodeRoutes` requiere conectividad directa adecuada, no un enrutamiento arbitrario entre varias subredes |
| Reemplazo de kube-proxy | `kubeProxyReplacement: true` o `false`, no el valor heredado `strict`; el reemplazo requiere `k8sServiceHost`/`k8sServicePort` alcanzables y el plan de bootstrap documentado |
| WireGuard | Habilite el modo de cifrado compatible tras comprobar el kernel/plataforma y las rutas entre pares; no cifra automáticamente todas las rutas de tráfico posibles |
| IPsec | Requiere el Secret de claves documentado, distribución/rotación de claves y un modo compatible; la marca de habilitación de Helm por sí sola no basta |
| XDP/DSR/BBR | Opciones independientes que dependen del dispositivo/kernel/topología, no un ajuste preestablecido universal de instalación |

## Políticas de red

NetworkPolicy de Kubernetes `networking.k8s.io/v1` y las políticas de Cilium `cilium.io/v2` son API distintas. Se pueden combinar varias políticas de permiso. Estos ejemplos usan **espacios de nombres de prueba preparados e independientes** para que el permiso L4 no eluda inadvertidamente la restricción L7. Inspeccione todas las políticas que seleccionen los endpoints reales antes de sacar conclusiones.

### Ejemplo L4

En `cilium-l4-demo`, selecciona los Pods backend y permite la entrada desde Pods frontend del mismo espacio de nombres en TCP 8080:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
  namespace: cilium-l4-demo
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
    ports:
    - port: 8080
      protocol: TCP
```

### Ejemplo HTTP

En un espacio de nombres `cilium-l7-demo` independiente, selecciona los Pods backend y limita el tráfico HTTP sin cifrar en TCP 8080 al método/ruta indicados, desde Pods frontend de ese espacio de nombres. La compatibilidad con el proxy L7 debe estar disponible en el modo CNI elegido; el tráfico HTTP cifrado no se inspecciona automáticamente sin una configuración de terminación compatible.

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-product-read
  namespace: cilium-l7-demo
spec:
  endpointSelector:
    matchLabels:
      k8s:app: backend
  ingress:
  - fromEndpoints:
    - matchLabels:
        k8s:app: frontend
        k8s:io.kubernetes.pod.namespace: cilium-l7-demo
    toPorts:
    - ports:
      - port: '8080'
        protocol: TCP
      rules:
        http:
        - method: GET
          path: ^/api/v1/products$
```

No añada un permiso L4 sin restricciones para los mismos pares/puerto: Cilium documenta que ese permiso elimina el efecto de las restricciones L7 más específicas. Una denegación L7 puede devolver HTTP 403 en lugar de descartar un paquete. Pruebe solicitudes GET permitidas y métodos/rutas denegados con identidades de endpoint reales.

### Ejemplo de DNS/FQDN

En `cilium-dns-demo`, permite consultas DNS a Pods ordinarios de CoreDNS y TCP 443 a las direcciones aprendidas para `api.example.com`. El dominio es un ejemplo; sustitúyalo por un destino aprobado. Se omite el comodín amplio `*.amazonaws.com`, ya que no delimita cuentas ni recursos.

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-api-domain
  namespace: cilium-dns-demo
spec:
  endpointSelector:
    matchLabels:
      k8s:app: web
  egress:
  - toEndpoints:
    - matchLabels:
        k8s:k8s-app: kube-dns
        k8s:io.kubernetes.pod.namespace: kube-system
    toPorts:
    - ports:
      - port: '53'
        protocol: ANY
      rules:
        dns:
        - matchPattern: '*'
  - toFQDNs:
    - matchName: api.example.com
    toPorts:
    - ports:
      - port: '443'
        protocol: TCP
```

El comodín DNS permite consultas al resolver seleccionado, no conexiones a todas las direcciones devueltas. Aun así, puede transportar nombres DNS arbitrarios; limite los nombres consultados cuando sea necesario y tenga en cuenta los sufijos de búsqueda de DNS. NodeLocal DNS u otro resolver requieren seleccionar el destino correcto. Las políticas FQDN autorizan direcciones IP derivadas de DNS; no verifican nombres de host TLS ni autorizan URL HTTP. Las IP compartidas y la autenticación/TLS de la aplicación siguen siendo importantes.

## Observabilidad con Hubble

Los valores de cluster-pool anteriores habilitan Relay/UI y las métricas de los componentes. En una instalación existente, aplique los valores de Hubble previstos a través de quien gestione su configuración. `cilium hubble enable --ui` es un comando de conveniencia compatible, pero `cilium hubble enable --metrics=...` no es una marca de CLI compatible con 0.20.1. Configure `hubble.metrics.enabled` en los valores de Helm. No habilite a la vez los controladores heredados `http` y `httpV2`.

Mantenga activo el reenvío de puertos de Relay en una terminal:

```bash
cilium hubble port-forward --port-forward 4245
```

En otra terminal con Hubble CLI instalado:

```bash
hubble observe --server 127.0.0.1:4245 --namespace cilium-l7-demo
hubble observe --server 127.0.0.1:4245 --protocol http
hubble observe --server 127.0.0.1:4245 --from-label k8s:app=frontend --to-label k8s:app=backend
hubble observe --server 127.0.0.1:4245 --verdict DROPPED
hubble observe --server 127.0.0.1:4245 --http-status 403
```

Este ejemplo local supone la configuración predeterminada del servidor Relay; un Relay con TLS habilitado necesita la confianza/autenticación correspondiente para el cliente. Los eventos HTTP requieren que el tráfico atraviese el proxy L7 configurado. `DROPPED` es un veredicto del datapath, no representa todos los fallos de solicitudes de aplicación. Use `cilium hubble ui` para el reenvío de puertos de la UI y configure por separado la detección de destinos de Prometheus para las métricas. La transmisión de flujos de Hubble no proporciona por sí sola trazas distribuidas de aplicaciones.

## Pruebas y operaciones

Los comandos de conectividad/rendimiento crean cargas de prueba y pueden cambiar políticas o generar mucho tráfico. Use un entorno/espacio de nombres de prueba revisado y los permisos correspondientes; esta auditoría no los ejecutó en un clúster.

```bash
cilium connectivity test --help
cilium connectivity perf --help
```

El subcomando de rendimiento es `cilium connectivity perf`; `connectivity test --test=performance` solo proporciona un filtro de nombre de prueba y no ejecuta las pruebas de rendimiento. Registre las versiones de software, la topología, el tráfico y los resultados sin procesar antes de comparar el rendimiento/latencia.

Para la inspección, distinga la CLI de administración de **`cilium-dbg` del lado del agent**:

```bash
cilium status --verbose
kubectl get cnp,ccnp -A
kubectl get pods -n kube-system -l k8s-app=cilium -o wide

# Choose the agent Pod on the affected node.
CILIUM_POD=replace-with-actual-cilium-pod
kubectl exec -n kube-system "$CILIUM_POD" -c cilium-agent -- cilium-dbg endpoint list
kubectl exec -n kube-system "$CILIUM_POD" -c cilium-agent -- cilium-dbg map list
kubectl exec -n kube-system "$CILIUM_POD" -c cilium-agent -- cilium-dbg metrics list
kubectl logs -n kube-system "$CILIUM_POD" -c cilium-agent --since=15m --tail=200 --timestamps
```

`cilium endpoint list`, `cilium bpf maps list` y `cilium metrics list` no son comandos equivalentes de la CLI de administración. `cilium sysdump` puede recopilar material de diagnóstico; proteja los datos de infraestructura/registros resultantes. Que un agent esté Ready o que una extracción de métricas se complete correctamente no sustituye las pruebas de aplicación y de políticas negativas.

### Prioridades operativas

- Mida antes de habilitar la preasignación de mapas, XDP, DSR, BBR o un patrón fijo de dispositivos. Consumen recursos o cambian las rutas de los paquetes y requieren comprobaciones específicas de cada función.
- Introduzca la denegación predeterminada en un ámbito seleccionado, permitiendo explícitamente las dependencias de DNS, API, identidad y aplicaciones. Compruebe los Pods nuevos y las transiciones de actualización, así como las conexiones establecidas.
- Mantenga las comprobaciones de aceptación de cifrado, rotación de certificados/claves, aplicación de políticas y observabilidad separadas. Conserve una ruta de administración/recuperación utilizable.
- Revise la matriz actual de plataformas y la ruta de actualización compatible. Los anuncios históricos de versiones no establecen la compatibilidad actual de implementación.

## Índice del análisis en profundidad

**[Introducción a Cilium y conceptos básicos](01-introduction.md)**
- Descripción general e historia de Cilium
- Fundamentos de redes de contenedores
- Comprensión de CNI (Container Network Interface)
- Características diferenciadoras de Cilium

**[Análisis profundo de la tecnología eBPF](02-ebpf.md)**
- Introducción a la tecnología eBPF y su historia
- Cómo funciona eBPF dentro del kernel
- Tipos de programas y mapas eBPF
- Uso de eBPF en Cilium

**[Modelos de redes y VXLAN](03-networking.md)**
- Comparación de modelos de redes de contenedores
- Análisis profundo de la tecnología VXLAN
- Redes superpuestas de Cilium
- Técnicas de optimización del rendimiento
- Mecanismos de enrutamiento (encapsulación frente a enrutamiento nativo)
- Redes de proveedores de nube (AWS ENI, Google Cloud)

**[IPAM y políticas de red](04-ipam-policy.md)**
- Estrategias de gestión de direcciones IP (IPAM)
- Integración de IPAM de Kubernetes y Cilium
- Diseño e implementación de políticas de red
- Escenarios de varios clústeres
- Análisis profundo de los modos de IPAM (ámbito del clúster, ámbito de host de Kubernetes, Multi-Pool)
- IPAM de proveedores de nube (Azure IPAM, AWS ENI, GKE)
- IPAM basado en CRD

**[Redes L2-L7 y balanceo de carga](05-l2-l7-networking.md)**
- Comprensión de las capas del modelo OSI (L2, L3, L4, L7)
- Funciones de Cilium específicas de cada capa
- Integración de Service Mesh
- Arquitectura de balanceo de carga
- Configuración y modos de implementación de masquerading
- Manejo de fragmentos IPv4

**[Seguridad y visibilidad](06-security-visibility.md)**
- Funciones de seguridad de Cilium
- Visibilidad y supervisión de la red
- Arquitectura y uso de Hubble
- Detección de amenazas en tiempo real

**[Temas avanzados y casos reales](07-advanced-topics.md)**
- Ajuste del rendimiento y solución de problemas
- Estrategias de implementación a gran escala
- Casos prácticos reales
- Hoja de ruta futura y dirección del desarrollo

**[Internals del datapath eBPF](08-ebpf-datapath-internals.md)**
- Conjunto de programas, puntos de conexión y llamadas de cola
- Catálogo de mapas BPF, dimensionamiento y flujo de compilación/carga
- Ruta de aplicación de políticas y canalización de eventos de Hubble

**[Enrutamiento superpuesto y nativo](09-overlay-native-routing.md)**
- VXLAN/Geneve, identidad en el VNI, MTU y recorridos de paquetes
- Enrutamiento nativo, masquerading, enrutamiento del host, DSR y netkit
- Tabla de decisiones de EKS: superposición frente a ENI frente a encadenamiento de VPC CNI

**[Análisis profundo de IPAM](10-ipam-deep-dive.md)**
- Todos los modos de IPAM, cálculo de dimensionamiento y matriz de decisiones
- Multi-Pool, `CiliumPodIPPool`, ENI, LB IPAM, Node IPAM
- Solución de problemas de agotamiento y cambios de API de 1.21

**[BGP, IP de balanceadores de carga y egreso](11-bgp-lb-egress-edge.md)**
- CRD de BGP Control Plane v2, anuncios e inspección
- Anuncios L2, Egress Gateway, Local Redirect Policy
- Requisitos de Gateway API y exposición interna exclusiva en EKS

**[mTLS, cifrado e identidad](12-mtls-encryption-identity.md)**
- Modelo de identidad, semántica de políticas y modo de auditoría
- Cronología de Mutual Authentication, mTLS de cargas de trabajo con ztunnel
- WireGuard, IPsec, Hubble y gestión de certificados

**[Versiones, instalación/actualización y Cluster Mesh](13-clustermesh-install-upgrade.md)**
- Matriz de funciones de 1.17 a 1.21, reglas de actualización y reversión
- Particularidades de instalación en EKS, Cluster Mesh y MCS-API

## Recursos adicionales

- [Análisis profundo de conceptos de redes](networking-concepts.md)
- [Glosario y abreviaturas](glossary.md)

## Referencias

- [Compatibilidad de Cilium 1.20 con Kubernetes](https://github.com/cilium/cilium/blob/v1.20.3/Documentation/network/kubernetes/compatibility.rst)
- [Requisitos del sistema para Cilium](https://github.com/cilium/cilium/blob/v1.20.3/Documentation/operations/system_requirements.rst)
- [Requisitos previos de EKS](https://github.com/cilium/cilium/blob/v1.20.3/Documentation/installation/requirements-eks.rst)
- [IPAM ENI de Cilium](https://github.com/cilium/cilium/blob/v1.20.3/Documentation/network/concepts/ipam/eni.rst)
- [Compatibilidad de AWS con CNI alternativos](https://docs.aws.amazon.com/eks/latest/userguide/alternate-cni-plugins.html)
- [CNI de AWS Hybrid Nodes](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)
- [Semántica de políticas L7 de Cilium](https://github.com/cilium/cilium/blob/v1.20.3/Documentation/security/policy/layer7.rst)
- [Proyecto Hubble](https://github.com/cilium/hubble)
- [Redes e integración de políticas de Flannel](https://github.com/flannel-io/flannel)
- [Terminología comparativa de Calico](../calico/glossary.md)

## Cuestionario

Para comprobar lo que ha aprendido en esta sección, pruebe el [cuestionario de análisis profundo de Cilium](../../quizzes/networking/cilium/01-introduction-quiz.md).
