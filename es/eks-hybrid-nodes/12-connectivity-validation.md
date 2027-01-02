# Validación de la conectividad de los Pods sin SNAT y PrivateLink

> **Versiones compatibles**: EKS 1.36, Cilium 1.18.13-1 (compilación de AWS), complemento CoreDNS v1.14.7-eksbuild.10, configuración predeterminada de VPC CNI
> **Última actualización**: 19 de diciembre de 2026

Algunos firewalls deben identificar los Pods locales por su **IP de Pod**, no por la IP del nodo. Esta página documenta una prueba de ese requisito: se cambió Cilium al enrutamiento nativo con el enmascaramiento desactivado y se realizaron 38 comprobaciones de conectividad dentro y fuera del clúster. También cubre la ruta de PrivateLink que permite que los Pods locales llamen a las API de AWS (STS, S3) sin pasar por Internet, y cómo se comporta DNS cuando se interrumpe el enlace.

El entorno de prueba **simula una red local**. Una segunda VPC está conectada mediante un Transit Gateway (TGW), y sus instancias EC2 están registradas como nodos híbridos. No se admite ejecutar nodos híbridos en EC2 y se cobra la tarifa de nodo híbrido. Las cifras corresponden a una sola ejecución, realizada el 19 de octubre de 2026. Valídalas de nuevo en una red local real a través de Direct Connect o VPN.

Informe relacionado sobre la prueba: [Pruebas de EKS Hybrid Nodes de conectividad de Pods sin SNAT, PrivateLink y CoreDNS durante una interrupción del enlace](https://blog.atomai.click/eks-hybrid-nodes-demos/) (en coreano).

## Primero, el alcance de la compatibilidad

En la tabla «Capacidades compatibles» de [Configurar CNI para nodos híbridos](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html), el único **modo de red** de Cilium compatible con AWS es «Encapsulación VXLAN». La misma página explica que se puede desactivar el enmascaramiento; en ese caso, los CIDR de los Pods deben ser enrutables en la red local, y se recomienda Cilium BGP Control Plane para hacerlos enrutables.

| Configuración | Dónde son visibles las IP de los Pods | Compatibilidad de AWS | Hybrid Nodes Gateway |
|---|---|---|---|
| VXLAN + enmascaramiento (predeterminado) | En ningún sitio fuera del clúster: se ve la IP del nodo | Compatible | Se puede usar |
| VXLAN + enmascaramiento desactivado + BGP | De la nube a la red local y en los servidores locales | Compatible | Se puede usar |
| **Enrutamiento nativo + enmascaramiento desactivado** (esta página) | Lo anterior, **más el segmento entre nodos híbridos** | **Fuera del alcance de la compatibilidad** | No se puede usar (necesita VTEP, es decir, VXLAN) |

Con VXLAN, el tráfico entre nodos híbridos lleva la IP del nodo en el encabezado externo, así que un firewall en ese segmento no puede ver las IP de los Pods. La elección depende de si también necesitas las IP de los Pods en ese segmento. La segunda fila, que está dentro del alcance de la compatibilidad, es suficiente para la mayoría de los casos. Considera la tercera fila solo si cuentas con soporte comercial de Cilium o experiencia interna, en lugar de soporte de AWS.

## Configuración

### Rangos de direcciones

| Rango | Valor | Notas |
|---|---|---|
| VPC de la nube | `10.0.0.0/16` | Nodos y Pods de la nube (VPC CNI) |
| Red de nodos remotos | `172.18.0.0/16` | VPC local simulada (hosts de nodos híbridos) |
| Red de Pods remotos | `172.17.0.0/16` | Grupo de clúster de Cilium, `/25` por nodo |
| Service | `172.16.0.0/16` | |

### Valores de Cilium (superpuestos a los valores base)

```yaml
routingMode: native
ipv4NativeRoutingCIDR: "172.17.0.0/16"   # remote pod network
autoDirectNodeRoutes: false              # hosts are in different subnets; the on-prem router forwards
enableIPv4Masquerade: false              # no SNAT
vtep:
  enabled: false                         # no gateway
```

El chart de Cilium no reinicia los agentes cuando cambia el ConfigMap (`rollOutCiliumPods` tiene `false` como valor predeterminado), así que ejecuta `kubectl -n kube-system rollout restart ds/cilium` después de cambiar los valores. Luego, comprueba que `cilium-dbg status` muestre `Routing: Network: Native`. El ConfigMap sigue conteniendo `tunnel-protocol: vxlan`, pero no tuvo ningún efecto: una captura en la NIC del host mostró cero paquetes VXLAN (UDP 8472 y 4789).

### Excepciones de enrutamiento y SNAT

| Dónde | Configuración | Motivo |
|---|---|---|
| Enrutador local | El bloque de Pods (`/25`) de cada nodo hacia ese nodo | En producción, anúncialo con Cilium BGP Control Plane. La prueba usó rutas estáticas en la tabla de rutas de la VPC local; quedan obsoletas cuando un nodo se vuelve a unir y recibe un bloque de Pods diferente. |
| Tablas de rutas de la nube, TGW | `172.17.0.0/16` hacia la red local | El tráfico de retorno llega directamente a las IP de los Pods |
| VPC CNI | `AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS=172.17.0.0/16,172.18.0.0/16` | Los Pods de la nube también conservan su IP hacia la red local. **Sin el rango de nodos (172.18), los servidores locales ven la IP del nodo de la nube.** |
| Grupo de seguridad del clúster | Todo `172.17.0.0/16`; UDP/TCP 53 desde `172.18.0.0/16` | Tráfico de los Pods y DNS de los Pods con hostNetwork (que consultan CoreDNS desde la IP del nodo) |

## Resultados de la matriz de conectividad

Cada comprobación verificó no solo la respuesta HTTP, sino también **la dirección de origen registrada por el servidor**: el registro de acceso de nginx (`$remote_addr`) o, para el servidor fuera de Kubernetes, un receptor `socat` que devuelve la dirección del par. Resultado: 38 PASS, 0 FAIL.

| Segmento | Comprobaciones | Qué se verificó | Resultado |
|---|---|---|---|
| De Pod a Pod, directo | 7 | Mismo nodo híbrido, entre nodos híbridos, entre híbrido y nube en ambas direcciones, de nube a nube | La dirección de origen que ve el servidor = IP del Pod cliente |
| Service ClusterIP | 3 | De híbrido a backend híbrido, de híbrido a backend de nube, de nube a backend híbrido | kube-proxy reescribe solo el destino; se conserva la IP del Pod de origen |
| DNS | 4 | Nombres de Service desde dos Pods híbridos y un Pod con hostNetwork, y un nombre público | Resueltos mediante CoreDNS (nodos de la nube) y el resolver de la VPC |
| API de Kubernetes | 2 | `kubernetes.default.svc/livez`, token de ServiceAccount | 200 y 403 (autenticado, sin autorización RBAC) |
| Plano de control a híbrido | 3 | Proxy del servidor de API (ruta del webhook), `exec` y `logs`, metrics-server | Las solicitudes del proxy provienen de una ENI administrada por EKS en la VPC de la nube |
| Servidor local fuera de Kubernetes | 2 | Pod híbrido y Pod de la nube hacia `socat` en un host híbrido | El servidor recibió las IP de Pods 172.17.x y 10.0.x |
| Internet | 3 | Dos Pods híbridos, un Pod de la nube | Todo sale por la única puerta de enlace NAT de la nube, la única traducción de direcciones de la ruta |
| Política de Cilium | 3 | `fromCIDR: 10.0.0.0/16` en un Pod híbrido | Pod híbrido bloqueado, Pod de la nube permitido; se restauró tras eliminar la política |
| MTU, transferencia masiva | 2 | 32 MiB en ambas direcciones, comparación de sha256 | Coinciden. MTU del Pod de 9001; el ping DF con paquetes de 8500 bytes funciona |
| Destinos IP de ALB | 1 | Dos Pods híbridos | En buen estado |
| PrivateLink | 8 | Ver más abajo | Todos PASS |

La política `fromCIDR` que funciona también demuestra que no hay SNAT. Los Pods de la nube usan VPC CNI y no tienen identidad de Cilium, por lo que las políticas solo pueden seleccionarlos por rango de IP, algo que solo funciona si la IP del Pod llega sin cambios.

La MTU del Pod es 9001 y el límite de TGW es 8500. TCP funcionó porque TGW limita el MSS. Comprueba por separado la MTU de la ruta para los protocolos sin limitación de MSS, como UDP, y para las rutas de DX o VPN.

### Tres fallos en la primera ejecución

| Síntoma | Causa | Solución |
|---|---|---|
| El Pod con hostNetwork no puede resolver nombres de Service | Los Pods con hostNetwork consultan CoreDNS desde la IP del nodo (172.18.x), y el grupo de seguridad del clúster no tenía una regla para el puerto 53 de ese rango | Permite UDP y TCP 53 desde `172.18.0.0/16` en el grupo de seguridad del clúster |
| El servidor local ve una IP de nodo de los Pods de la nube | La lista de exclusión de SNAT de VPC CNI incluía el rango de Pods, pero no el rango de nodos locales | Añade `172.18.0.0/16` a `AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS` |
| `GET /version` anónimo devuelve 401 | EKS 1.36 permite solicitudes anónimas solo a los endpoints de estado | Usa `/livez` o `/readyz` para las comprobaciones de conectividad |

## Llamadas de los Pods locales a las API de AWS mediante PrivateLink

Para evitar que los Pods locales accedan a Internet al llamar a las API de AWS, coloca endpoints de interfaz en la VPC de la nube y accede a ellos mediante DX o VPN.

```
hybrid Pod (172.17.x)
  -> CoreDNS -> VPC resolver: sts.<region>.amazonaws.com and s3.<region>.amazonaws.com resolve to endpoint ENIs (10.0.x)
  -> TGW (DX/VPN in production), source Pod IP preserved
  -> STS and S3 interface endpoints (2 AZs, private DNS)
```

Los Pods híbridos resuelven nombres mediante el DNS del clúster (CoreDNS) y luego el resolver de la VPC, así que se aplica el DNS privado de los endpoints. Los servidores locales fuera de Kubernetes necesitan un [endpoint de entrada de Route 53 Resolver](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-forwarding-inbound-queries.html) para obtener las mismas respuestas.

### Componentes

| Componente | Configuración |
|---|---|
| Endpoint de interfaz de STS | DNS privado habilitado |
| Endpoint de interfaz de S3 | DNS privado habilitado. **En una VPC sin un endpoint de gateway de S3, establece `DnsOptions.PrivateDnsOnlyForInboundResolverEndpoint: AllResolvers`.** El primer intento sin esta configuración falló con el mensaje «To set PrivateDnsOnlyForInboundResolverEndpoint to true, the VPC must have a Gateway endpoint». |
| Grupo de seguridad del endpoint | Solo TCP 443 desde `10.0.0.0/16` (VPC) y `172.17.0.0/16` (Pods híbridos). Se excluye deliberadamente el rango de nodos `172.18.0.0/16` |
| IAM | Proveedor OIDC del clúster, un rol asociado al ServiceAccount (IRSA) |
| Política del bucket | El rol de prueba solo tiene permiso cuando `aws:SourceVpce` es el endpoint de S3 |

Un endpoint de gateway de S3 [no se puede usar desde la red local](https://docs.aws.amazon.com/AmazonS3/latest/userguide/privatelink-interface-endpoints.html); los Pods locales necesitan el endpoint de interfaz.

La política del bucket que aparece a continuación bloquea solo al rol de prueba cuando está fuera del endpoint. No afecta a otros principales, como los operadores.

```json
{
  "Sid": "TestRoleOnlyThroughEndpoint",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "s3:*",
  "Resource": ["arn:aws:s3:::<bucket>", "arn:aws:s3:::<bucket>/*"],
  "Condition": {
    "StringNotEquals": {"aws:SourceVpce": "<s3-endpoint-id>"},
    "ArnEquals": {"aws:PrincipalArn": "<test-role-arn>"}
  }
}
```

### IRSA y Pod Identity

Con IRSA, el Pod llama por sí mismo a STS `AssumeRoleWithWebIdentity` usando su token proyectado, por lo que el intercambio del token ya pasa por el endpoint de STS. Primero, crea el proveedor OIDC del clúster si aún no existe. Si estableces `AWS_STS_REGIONAL_ENDPOINTS=regional` en el `env` del Pod, el SDK usará el nombre regional de STS, que está cubierto por el DNS privado.

EKS Pod Identity requiere [configuración adicional](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html) en los nodos híbridos: `enableCredentialsFile` en la configuración de nodeadm y la configuración del complemento Pod Identity Agent `{"daemonsets":{"hybrid":{"create":true}}}`. El DaemonSet predeterminado del agente en el clúster de prueba excluía los nodos híbridos, así que esta prueba usó IRSA.

### Resultados (los 8 PASS)

| Comprobación | Resultado |
|---|---|
| Resolver `sts`, `s3` y el nombre del host del bucket desde un Pod híbrido | Todos devuelven direcciones de ENI de los endpoints (10.0.x) |
| Pod híbrido: `sts get-caller-identity` (IRSA) | Se devuelve el ARN del rol asumido; el intercambio del token usó el endpoint de STS |
| Pod híbrido: `PutObject` | Funciona. La política del bucket bloquea este rol fuera del endpoint, por lo que la solicitud pasó por él |
| Pod de la nube: `GetObject` del mismo objeto | El mismo contenido |
| ENI de STS:443 desde un Pod y un Pod con hostNetwork en el mismo nodo | El Pod (172.17.x) recibe HTTP 302; el Pod con hostNetwork (172.18.x) agota el tiempo de espera |
| El mismo rol desde fuera del endpoint (estación de trabajo) | Denegado por la condición `aws:SourceVpce` |

El Pod pudo conectarse y el Pod con hostNetwork quedó bloqueado, aunque ambos salieron por el mismo nodo. **Los grupos de seguridad del lado de AWS también pueden distinguir los Pods locales por su rango de Pods**, lo que constituye la evidencia más directa de que no hay SNAT.

## Qué ocurre con DNS cuando se interrumpe el enlace

Se reprodujo una interrupción de DX o VPN durante unos 95 segundos al añadir rutas negras (`/17` para los rangos de nodos y Pods locales) a la tabla de rutas de TGW. El cambio de ruta tardó unos 17 segundos en aplicarse. En cada nodo híbrido, un Pod de sondeo resolvió cada segundo el nombre de un Service local y el de un Service de la nube; luego llamó al Service local por nombre y por ClusterIP. Durante la interrupción, los nodos híbridos pasaron a `NotReady`, mientras sus Pods seguían ejecutándose (los registros del sondeo no tienen interrupciones); en la primera ejecución, volvieron a estar `Ready` unos 23 segundos después de restablecerse el enlace.

| Configuración | Resolución de nombres en los Pods híbridos durante la interrupción | Llamadas al Service local | Notas |
|---|---|---|---|
| Predeterminada: las dos réplicas de CoreDNS en nodos de la nube | **Todas las consultas fallan** (fallaron 26 de 43 a 44 muestras) | ClusterIP devuelve 200; por nombre falla | El tráfico dentro de la red local sigue funcionando, pero la resolución de nombres no |
| Etiqueta de zona + 3 réplicas + `PreferSameZone` (difiere del ejemplo de la documentación) | Falla aproximadamente la mitad (38 de 76 a 80 muestras) | Las llamadas por nombre fallan de forma intermitente | Cilium ignora las sugerencias y sigue distribuyendo las solicitudes entre los CoreDNS de la nube, que son inaccesibles |
| Etiqueta de zona + 4 réplicas + **`PreferClose`** + distribución forzada por zona + reinicio de Cilium | **0 fallos** (las 96 a 97 muestras) | Tanto por nombre como por ClusterIP devuelve 200 | Los Pods de la nube resuelven correctamente; solo fallan sus llamadas a la red local, como se esperaba |

Causas encontradas en cada paso:

1. **Usa el valor de la documentación de AWS, `PreferClose`. Cilium no actuó con `PreferSameZone`.** El ejemplo de AWS usa `trafficDistribution: PreferClose`. La prueba usó el nombre más reciente, `PreferSameZone`, porque `PreferClose` pasó a ser un alias obsoleto en Kubernetes 1.35, y eso provocó que fallara la mitad de las solicitudes. En los nodos híbridos, el balanceo de carga de ClusterIP lo realiza Cilium BPF, no kube-proxy, incluso con `kubeProxyReplacement: false`. El EndpointSlice tenía sugerencias de zona, pero `cilium-dbg bpf lb list` seguía mostrando los tres backends de CoreDNS. Con `trafficDistribution: PreferClose`, solo quedaban los dos backends locales. Las sugerencias de EndpointSlice se ven iguales con ambos valores, así que comprueba la lista de backends de Cilium en un nodo híbrido.
2. **Establece la etiqueta de zona al unirse.** La prueba añadió la etiqueta después y luego reinició Cilium con `kubectl -n kube-system rollout restart ds/cilium`; no se comprobó si surte efecto sin reiniciar. Unirse con `kubelet --node-labels=topology.kubernetes.io/zone=<name>` en la configuración de nodeadm evita esa incertidumbre.
3. **Las zonas de disponibilidad de la nube sin CoreDNS también son un problema.** Un Pod de la nube cuya zona no tiene CoreDNS se distribuye entre todos los backends, y las consultas que llegan a CoreDNS en la red local fallan durante una interrupción. Ejecuta una réplica por cada zona de disponibilidad de la nube y al menos una en la red local.
4. **La anti-afinidad preferente no garantizó la ubicación.** Tras reiniciar CoreDNS, las réplicas locales se redujeron una vez a una. `topologySpreadConstraints` con `whenUnsatisfiable: DoNotSchedule` garantiza al menos una réplica por zona.
5. **CoreDNS en nodos híbridos omite PrivateLink.** Reenvía las consultas al resolver del nodo (DNS local), por lo que `sts` y `s3` se resolvieron en direcciones públicas. Las llamadas siguieron funcionando mediante NAT y parecían estar en buen estado, pero las solicitudes de S3 fueron denegadas por la política del bucket `aws:SourceVpce` y fallaron cuatro comprobaciones de la matriz. La solución fue un endpoint de entrada de Route 53 Resolver en la VPC de la nube, además de un bloque `amazonaws.com` en CoreDNS. En una red real, un reenviador condicional en los servidores DNS locales hace lo mismo.

Valores finales de configuración del complemento CoreDNS (`aws eks update-addon --configuration-values`):

```json
{
  "replicaCount": 4,
  "trafficDistribution": "PreferClose",
  "topologySpreadConstraints": [{
    "maxSkew": 1, "topologyKey": "topology.kubernetes.io/zone", "whenUnsatisfiable": "DoNotSchedule",
    "labelSelector": {"matchLabels": {"k8s-app": "kube-dns"}}
  }],
  "corefile": "...default .:53 block...\namazonaws.com:53 {\n    errors\n    cache 30\n    forward . <inbound endpoint IP 1> <inbound endpoint IP 2>\n}"
}
```

El valor `corefile` reemplaza el Corefile entero, así que debe incluir el bloque predeterminado `.:53`. Después del cambio en Corefile, una réplica de CoreDNS en un nodo híbrido tardó en recoger el ConfigMap y respondió durante un tiempo con la configuración anterior; `rollout restart deploy/coredns` lo solucionó. El grupo de seguridad del endpoint de entrada permite el puerto 53 solo desde el rango de la VPC y el rango de Pods híbridos. Durante una interrupción, el endpoint de entrada también es inaccesible, por lo que los nombres de las API de AWS no se resuelven; de todos modos, los propios endpoints tampoco son accesibles en ese momento.

## Qué vigilar en las operaciones

- **Ubicación de CoreDNS**: AWS recomienda al menos una réplica de CoreDNS en nodos híbridos y una en nodos de la nube en un clúster de modo mixto ([Configurar réplicas de CoreDNS](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-webhooks.html)). Como muestran las mediciones anteriores, la etiqueta de zona, la distribución por zona, `trafficDistribution` y `loadBalancer.serviceTopology: true` de Cilium deben estar configurados correctamente para que esto ayude durante una interrupción. Interrumpe el enlace de verdad para verificarlo después de cambiar la configuración.
- **Webhooks y rutas del plano de control**: Las solicitudes del proxy del servidor de API provinieron de una ENI administrada por EKS en la VPC de la nube. Para ejecutar webhooks en nodos híbridos, los CIDR de los Pods deben ser enrutables y el firewall local debe permitir el rango de la VPC que contiene esas ENI.
- **Desajuste de rutas estáticas**: Un nodo que vuelve a unirse puede recibir un bloque de Pods diferente. Sin BGP, necesitas un paso que reconcilie las rutas después de cada unión.
- **Salida a Internet**: Esta configuración envió la ruta predeterminada local a la nube, así que todo salió por una única puerta de enlace NAT. Si la red local usa su propia ruta a Internet, la política NAT y de firewall de esa ruta debe conocer el rango de Pods.
- **Coste**: Los endpoints de interfaz se cobran por hora y por zona de disponibilidad, además de por GB procesado.

## Cuestionario

* [Cuestionario sobre conectividad de Pods sin SNAT y PrivateLink](../quizzes/eks-hybrid-nodes/12-connectivity-validation-quiz.md)

## Referencias

* [Configurar CNI para nodos híbridos](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html): modo de red compatible, enmascaramiento y recomendación de BGP
* [Preparar la red para nodos híbridos](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-networking.html)
* [Configurar webhooks para nodos híbridos](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-webhooks.html): ubicación de las réplicas de CoreDNS
* [Configurar complementos para nodos híbridos](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html): Pod Identity Agent
* [Prácticas recomendadas para mantener la estabilidad durante las desconexiones de red](https://docs.aws.amazon.com/eks/latest/best-practices/hybrid-nodes-network-disconnection-best-practices.html)
* [AWS PrivateLink para Amazon S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/privatelink-interface-endpoints.html)
* [Acceder a los servicios de AWS mediante AWS PrivateLink](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-aws-services.html)
* [Chart de Cilium de Amazon EKS en Amazon ECR Public](https://gallery.ecr.aws/eks/cilium/cilium): existe `1.18.13-1` y no existe `1.18.13-0` (verificado con `helm show chart oci://public.ecr.aws/eks/cilium/cilium --version`) (consultado el 19 de diciembre de 2026)
* [Hybrid Nodes Gateway](10-hybrid-nodes-gateway.md), [Configuración de red](02-network-configuration.md), [Revisión de seguridad de la separación de redes](11-network-separation-security.md)
