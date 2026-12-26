# Validación de la conectividad de los Pod sin SNAT y PrivateLink

> **Versiones compatibles**: EKS 1.36, Cilium 1.18.13-1 (compilación de AWS), complemento CoreDNS v1.14.7-eksbuild.10, configuración predeterminada de VPC CNI
> **Última actualización**: 19 de diciembre de 2026

Algunos firewalls deben identificar los Pod locales por **la IP del Pod**, no por la IP del nodo. Esta página documenta una prueba de ese requisito: se cambió Cilium al enrutamiento nativo con el enmascaramiento deshabilitado y se realizaron 38 comprobaciones de conectividad dentro y fuera del clúster. También abarca la ruta de PrivateLink que permite a los Pod locales llamar a las API de AWS (STS, S3) sin pasar por Internet, y el comportamiento de DNS cuando se interrumpe el enlace.

El entorno de prueba **simula una red local**. Se conecta una segunda VPC mediante un Transit Gateway (TGW) y sus instancias EC2 se registran como nodos híbridos. No se admite ejecutar nodos híbridos en EC2 y se cobra la tarifa de nodo híbrido. Los datos corresponden a una sola ejecución, el 19 de octubre de 2026. Vuelva a validarlos en una red local real a través de Direct Connect o VPN.

## Primero, el alcance de la compatibilidad

En la tabla «Capacidades compatibles» de [Configure CNI for hybrid nodes](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html), el único **modo de red compatible con AWS para Cilium es «encapsulación VXLAN»**. La misma página explica que se puede deshabilitar el enmascaramiento; en ese caso, los bloques CIDR de los Pod deben ser enrutables en la red local, y se recomienda usar Cilium BGP Control Plane para hacerlos enrutables.

| Configuración | Dónde son visibles las IP de los Pod | Compatibilidad de AWS | Hybrid Nodes Gateway |
|---|---|---|---|
| VXLAN + enmascaramiento (predeterminado) | En ningún sitio fuera del clúster: se ve la IP del nodo | Compatible | Se puede usar |
| VXLAN + enmascaramiento desactivado + BGP | De la nube a la red local y en los servidores locales | Compatible | Se puede usar |
| **Enrutamiento nativo + enmascaramiento desactivado** (esta página) | Lo anterior, **más el segmento entre nodos híbridos** | **Fuera del alcance de compatibilidad** | No se puede usar (necesita VTEP, es decir, VXLAN) |

Con VXLAN, el tráfico entre nodos híbridos lleva la IP del nodo en el encabezado externo, por lo que un firewall en ese segmento no puede ver las IP de los Pod. La elección depende de si también necesita las IP de los Pod en ese segmento. La segunda fila, que se mantiene dentro del alcance de compatibilidad, basta en la mayoría de los casos. Considere la tercera fila solo si cuenta con soporte comercial de Cilium o conocimientos internos, en lugar de soporte de AWS.

## Configuración

### Rangos de direcciones

| Rango | Valor | Notas |
|---|---|---|
| VPC de la nube | `10.0.0.0/16` | Nodos y Pod de la nube (VPC CNI) |
| Red de nodos remotos | `172.18.0.0/16` | VPC local simulada (hosts de nodos híbridos) |
| Red de Pod remotos | `172.17.0.0/16` | Grupo de clúster de Cilium, `/25` por nodo |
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

El chart de Cilium no reinicia los agentes cuando cambia el ConfigMap (`rollOutCiliumPods` tiene el valor predeterminado `false`), así que ejecute `kubectl -n kube-system rollout restart ds/cilium` después de cambiar los valores. Luego, compruebe que `cilium-dbg status` muestre `Routing: Network: Native`. El ConfigMap sigue conteniendo `tunnel-protocol: vxlan`, pero no tuvo efecto: una captura en la NIC del host mostró cero paquetes VXLAN (UDP 8472 y 4789).

### Excepciones de enrutamiento y SNAT

| Dónde | Configuración | Motivo |
|---|---|---|
| Enrutador local | El bloque de Pod de cada nodo (`/25`) se dirige a ese nodo | En producción, anuncie las rutas con Cilium BGP Control Plane. La prueba utilizó rutas estáticas en la tabla de rutas de la VPC local; quedan obsoletas cuando un nodo se vuelve a unir y obtiene otro bloque de Pod. |
| Tablas de rutas de la nube, TGW | `172.17.0.0/16` hacia la red local | El tráfico de retorno llega directamente a las IP de los Pod |
| VPC CNI | `AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS=172.17.0.0/16,172.18.0.0/16` | Los Pod de la nube también conservan sus IP al comunicarse con la red local. **Sin el rango de nodos (172.18), los servidores locales ven la IP del nodo de la nube.** |
| Grupo de seguridad del clúster | Todo `172.17.0.0/16`; UDP/TCP 53 desde `172.18.0.0/16` | Tráfico de los Pod y DNS de los Pod hostNetwork (que consultan CoreDNS desde la IP del nodo) |

## Resultados de la matriz de conectividad

Cada comprobación verificó no solo la respuesta HTTP, sino también **la dirección de origen registrada por el servidor**: el registro de acceso de nginx (`$remote_addr`) o, para el servidor fuera de Kubernetes, un listener `socat` que devuelve la dirección del par. Resultado: 38 PASS, 0 FAIL.

| Segmento | Comprobaciones | Qué se comprobó | Resultado |
|---|---|---|---|
| Pod a Pod, directo | 7 | Mismo nodo híbrido, entre nodos híbridos, entre nodos híbridos y de la nube en ambas direcciones, de la nube a la nube | El servidor ve como origen la IP del Pod cliente |
| Service ClusterIP | 3 | De un nodo híbrido a un backend híbrido, de un nodo híbrido a un backend de la nube, de un nodo de la nube a un backend híbrido | kube-proxy reescribe solo el destino; se conserva la IP del Pod de origen |
| DNS | 4 | Nombres de Service desde dos Pod híbridos y un Pod hostNetwork, y un nombre público | Se resuelven a través de CoreDNS (nodos de la nube) y el resolver de la VPC |
| API de Kubernetes | 2 | `kubernetes.default.svc/livez`, token de ServiceAccount | 200 y 403 (autenticado, sin concesión de RBAC) |
| Plano de control a híbrido | 3 | Proxy del servidor de API (ruta del webhook), `exec` y `logs`, metrics-server | Las solicitudes del proxy proceden de una ENI administrada por EKS en la VPC de la nube |
| Servidor local fuera de Kubernetes | 2 | Pod híbrido y Pod de la nube a `socat` en un host híbrido | El servidor recibió las IP de Pod 172.17.x y 10.0.x |
| Internet | 3 | Dos Pod híbridos y un Pod de la nube | Todo sale por la única puerta de enlace NAT de la nube, la única traducción de direcciones en la ruta |
| Política de Cilium | 3 | `fromCIDR: 10.0.0.0/16` en un Pod híbrido | Se bloquea el Pod híbrido, se permite el Pod de la nube y se restablece el acceso tras eliminar la política |
| MTU, transferencia masiva | 2 | 32 MiB en ambas direcciones, comparación de sha256 | Coinciden. MTU del Pod 9001; el ping DF con paquetes de 8500 bytes funciona |
| Destinos IP de ALB | 1 | Dos Pod híbridos | En buen estado |
| PrivateLink | 8 | Véase más abajo | Todos PASS |

La política `fromCIDR` que funciona también demuestra que no hay SNAT. Los Pod de la nube utilizan VPC CNI y no tienen identidad de Cilium, por lo que las políticas solo pueden identificarlos por rango de IP, lo cual funciona únicamente si la IP del Pod llega sin cambios.

La MTU del Pod es 9001 y el límite del TGW es 8500. TCP funcionó porque el TGW limita el MSS. Compruebe por separado la MTU de ruta para los protocolos sin limitación de MSS, como UDP, y para las rutas de DX o VPN.

### Tres fallos en la primera ejecución

| Síntoma | Causa | Solución |
|---|---|---|
| El Pod hostNetwork no puede resolver nombres de Service | Los Pod hostNetwork consultan CoreDNS desde la IP del nodo (172.18.x), y el grupo de seguridad del clúster no tenía una regla para el puerto 53 de ese rango | Permita UDP y TCP 53 desde `172.18.0.0/16` en el grupo de seguridad del clúster |
| El servidor local ve la IP de un nodo cuando el tráfico procede de Pod de la nube | La lista de exclusión de SNAT de VPC CNI incluía el rango de Pod, pero no el rango de nodos locales | Añada `172.18.0.0/16` a `AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS` |
| `GET /version` anónimo devuelve 401 | EKS 1.36 solo permite solicitudes anónimas a los endpoints de estado | Use `/livez` o `/readyz` para comprobar la conectividad |

## Llamadas a las API de AWS desde Pod locales a través de PrivateLink

Para que los Pod locales no usen Internet al llamar a las API de AWS, coloque endpoints de interfaz en la VPC de la nube y acceda a ellos mediante DX o VPN.

```
hybrid Pod (172.17.x)
  -> CoreDNS -> VPC resolver: sts.<region>.amazonaws.com and s3.<region>.amazonaws.com resolve to endpoint ENIs (10.0.x)
  -> TGW (DX/VPN in production), source Pod IP preserved
  -> STS and S3 interface endpoints (2 AZs, private DNS)
```

Los Pod híbridos resuelven los nombres a través del DNS del clúster (CoreDNS) y luego del resolver de la VPC, por lo que se aplica directamente el DNS privado de los endpoints. Los servidores locales fuera de Kubernetes necesitan un [endpoint de entrada de Route 53 Resolver](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-forwarding-inbound-queries.html) para obtener las mismas respuestas.

### Componentes

| Componente | Configuración |
|---|---|
| Endpoint de interfaz de STS | DNS privado habilitado |
| Endpoint de interfaz de S3 | DNS privado habilitado. **En una VPC sin un endpoint de gateway de S3, establezca `DnsOptions.PrivateDnsOnlyForInboundResolverEndpoint: AllResolvers`.** El primer intento sin esta opción falló con el mensaje «To set PrivateDnsOnlyForInboundResolverEndpoint to true, the VPC must have a Gateway endpoint». |
| Grupo de seguridad del endpoint | Solo TCP 443 desde `10.0.0.0/16` (VPC) y `172.17.0.0/16` (Pod híbridos). Se excluye deliberadamente el rango de nodos `172.18.0.0/16` |
| IAM | Proveedor OIDC del clúster, un rol asociado al ServiceAccount (IRSA) |
| Política del bucket | El rol de prueba solo tiene permiso cuando `aws:SourceVpce` es el endpoint de S3 |

No se puede usar un endpoint de gateway de S3 [desde una red local](https://docs.aws.amazon.com/AmazonS3/latest/userguide/privatelink-interface-endpoints.html); los Pod locales necesitan el endpoint de interfaz.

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

Con IRSA, el Pod llama por sí mismo a STS `AssumeRoleWithWebIdentity` con su token proyectado, así que el intercambio del token ya pasa por el endpoint de STS. Cree primero el proveedor OIDC del clúster si aún no existe. Al establecer `AWS_STS_REGIONAL_ENDPOINTS=regional` en `env` del Pod, el SDK utiliza el nombre regional de STS, que está cubierto por el DNS privado.

EKS Pod Identity necesita [configuración adicional](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html) en los nodos híbridos: `enableCredentialsFile` en la configuración de nodeadm y la configuración del complemento Pod Identity Agent `{"daemonsets":{"hybrid":{"create":true}}}`. El DaemonSet predeterminado del agente en el clúster de prueba excluía los nodos híbridos, por lo que esta prueba utilizó IRSA.

### Resultados (los 8, PASS)

| Comprobación | Resultado |
|---|---|
| Resolver `sts`, `s3` y el nombre de host del bucket desde un Pod híbrido | Todos devuelven direcciones de ENI de los endpoints (10.0.x) |
| Pod híbrido: `sts get-caller-identity` (IRSA) | Se devuelve el ARN de rol asumido; el intercambio del token utilizó el endpoint de STS |
| Pod híbrido: `PutObject` | Funciona. La política del bucket bloquea este rol fuera del endpoint, por lo que la solicitud pasó por él |
| Pod de la nube: `GetObject` del mismo objeto | Mismo contenido |
| STS ENI:443 desde un Pod y un Pod hostNetwork en el mismo nodo | El Pod (172.17.x) obtiene HTTP 302; el Pod hostNetwork (172.18.x) agota el tiempo de espera |
| Mismo rol desde fuera del endpoint (estación de trabajo) | Denegado por la condición `aws:SourceVpce` |

El Pod pudo acceder y el Pod hostNetwork quedó bloqueado, aunque ambos salieron por el mismo nodo. **Los grupos de seguridad del lado de AWS también pueden distinguir los Pod locales por el rango de Pod**, lo cual constituye la prueba más directa de que no hay SNAT.

## Qué ocurre con DNS cuando se interrumpe el enlace

Se reprodujo una interrupción de DX o VPN durante unos 95 segundos mediante la adición de rutas de agujero negro (`/17` para los rangos de nodos y Pod locales) a la tabla de rutas del TGW. El cambio de ruta tardó unos 17 segundos en surtir efecto. En cada nodo híbrido, un Pod de sondeo resolvió cada segundo el nombre de un Service local y el de uno de la nube, y luego llamó al Service local por nombre y por ClusterIP. Durante la interrupción, los nodos híbridos pasaron a estar `NotReady` mientras sus Pod seguían ejecutándose (los registros del sondeo no tienen interrupciones); en la primera ejecución volvieron a estar `Ready` unos 23 segundos después de restablecerse el enlace.

| Configuración | Resolución de nombres en los Pod híbridos durante la interrupción | Llamadas al Service local | Notas |
|---|---|---|---|
| Predeterminada: ambas réplicas de CoreDNS en nodos de la nube | **Todas las consultas fallan** (fallaron entre 26 de 43 y 44 muestras) | ClusterIP devuelve 200; por nombre falla | El tráfico dentro de la red local sigue funcionando, pero los nombres no |
| Etiqueta de zona + 3 réplicas + `PreferSameZone` (difiere del ejemplo de la documentación) | Falla aproximadamente la mitad (entre 38 de 44 y 76 de 80) | Las llamadas por nombre fallan intermitentemente | Cilium ignora las sugerencias y sigue distribuyendo tráfico hacia el CoreDNS de la nube inaccesible |
| Etiqueta de zona + 4 réplicas + **`PreferClose`** + distribución por zonas obligatoria + reinicio de Cilium | **0 fallos** (todas las muestras, entre 96 y 97) | Tanto por nombre como por ClusterIP, ambas devuelven 200 | Los Pod de la nube resuelven sin problemas; solo fallan sus llamadas a la red local, como se esperaba |

Las causas encontradas en cada paso:

1. **Use el valor de la documentación de AWS: `PreferClose`. Cilium no aplicó `PreferSameZone`.** El ejemplo de AWS utiliza `trafficDistribution: PreferClose`. La prueba utilizó el nombre más reciente, `PreferSameZone`, porque `PreferClose` pasó a ser un alias obsoleto en Kubernetes 1.35, lo que causó que fallara la mitad de las consultas. En los nodos híbridos, el balanceo de carga de ClusterIP lo realiza Cilium BPF, no kube-proxy, incluso con `kubeProxyReplacement: false`. El EndpointSlice tenía sugerencias de zona, pero `cilium-dbg bpf lb list` seguía mostrando los tres backends de CoreDNS. Con `trafficDistribution: PreferClose`, solo permanecieron los dos backends locales. Las sugerencias del EndpointSlice tienen el mismo aspecto con ambos valores, así que compruebe la lista de backends en Cilium en un nodo híbrido.
2. **Establezca la etiqueta de zona al unir el nodo.** La prueba añadió la etiqueta más tarde y luego reinició Cilium con `kubectl -n kube-system rollout restart ds/cilium`; no se comprobó si surtía efecto sin reiniciar. Unirse con `--node-labels=topology.kubernetes.io/zone=<name>` de kubelet en la configuración de nodeadm evita esa duda.
3. **Las zonas de disponibilidad de la nube sin CoreDNS también son un problema.** Un Pod de la nube cuya zona no tiene CoreDNS distribuye las consultas entre todos los backends, y las consultas que llegan al CoreDNS local fallan durante una interrupción. Ejecute una réplica por cada zona de disponibilidad de la nube y al menos una en la red local.
4. **La antiafinidad preferida no garantizó la ubicación.** Después de reiniciar CoreDNS, una vez las réplicas locales se redujeron a una. `topologySpreadConstraints` con `whenUnsatisfiable: DoNotSchedule` garantiza al menos una réplica por zona.
5. **CoreDNS en nodos híbridos omite PrivateLink.** Reenvía las consultas al resolver del nodo (el DNS local), por lo que `sts` y `s3` se resolvieron en direcciones públicas. Las llamadas seguían funcionando a través de NAT y parecían estar en buen estado, pero las solicitudes de S3 fueron denegadas por la política del bucket `aws:SourceVpce` y fallaron cuatro comprobaciones de la matriz. La solución fue un endpoint de entrada de Route 53 Resolver en la VPC de la nube, además de un bloque `amazonaws.com` en CoreDNS. En una red real, un reenviador condicional en los servidores DNS locales hace lo mismo.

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

El valor `corefile` reemplaza todo el Corefile, por lo que debe incluir el bloque predeterminado `.:53`. Después del cambio de Corefile, una réplica de CoreDNS en un nodo híbrido tardó en aplicar el ConfigMap y respondió durante un tiempo con la configuración anterior; `rollout restart deploy/coredns` lo solucionó. El grupo de seguridad del endpoint de entrada abre el puerto 53 solo para el rango de la VPC y el rango de los Pod híbridos. Durante una interrupción, el endpoint de entrada también queda inaccesible, así que los nombres de las API de AWS no se resuelven, aunque los propios endpoints tampoco están accesibles en ese momento.

## Qué vigilar en operaciones

- **Ubicación de CoreDNS**: AWS recomienda al menos una réplica de CoreDNS en nodos híbridos y otra en nodos de la nube en un clúster de modo mixto ([Configure CoreDNS replicas](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-webhooks.html)). Como muestran las mediciones anteriores, la etiqueta de zona, la distribución por zonas, `trafficDistribution` y Cilium `loadBalancer.serviceTopology: true` deben estar todos bien configurados para que esto ayude durante una interrupción. Interrumpa el enlace de verdad para verificarlo después de cambiar la configuración.
- **Webhooks y rutas al plano de control**: Las solicitudes del proxy del servidor de API procedían de una ENI administrada por EKS en la VPC de la nube. Para ejecutar webhooks en nodos híbridos, los CIDR de los Pod deben ser enrutables y el firewall local debe permitir el rango de la VPC que contiene esas ENI.
- **Deriva de las rutas estáticas**: Un nodo que se vuelve a unir puede obtener otro bloque de Pod. Sin BGP, necesita un paso que concilie las rutas después de cada unión.
- **Salida a Internet**: Esta configuración enviaba la ruta predeterminada local a la nube, así que todo salía por una única puerta de enlace NAT. Si la red local usa su propia ruta a Internet, la NAT y la política del firewall de esa ruta deben reconocer el rango de Pod.
- **Coste**: Los endpoints de interfaz se cobran por hora y por zona de disponibilidad, además de por GB procesado.

## Cuestionario

* [Cuestionario sobre conectividad de los Pod sin SNAT y PrivateLink](../quizzes/eks-hybrid-nodes/12-connectivity-validation-quiz.md)

## Referencias

* [Configure CNI for hybrid nodes](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html): modo de red compatible, enmascaramiento y recomendación de BGP
* [Prepare networking for hybrid nodes](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-networking.html)
* [Configure webhooks for hybrid nodes](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-webhooks.html): ubicación de las réplicas de CoreDNS
* [Configure add-ons for hybrid nodes](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html): Pod Identity Agent
* [Best practices for stability through network disconnections](https://docs.aws.amazon.com/eks/latest/best-practices/hybrid-nodes-network-disconnection-best-practices.html)
* [AWS PrivateLink for Amazon S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/privatelink-interface-endpoints.html)
* [Access AWS services through AWS PrivateLink](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-aws-services.html)
* [Chart de Cilium de Amazon EKS en Amazon ECR Public](https://gallery.ecr.aws/eks/cilium/cilium): existe `1.18.13-1` y no existe `1.18.13-0` (verificado con `helm show chart oci://public.ecr.aws/eks/cilium/cilium --version`) (consultado el 19-12-2026)
* [Hybrid Nodes Gateway](10-hybrid-nodes-gateway.md), [Network Configuration](02-network-configuration.md), [Network Separation Security Review](11-network-separation-security.md)
