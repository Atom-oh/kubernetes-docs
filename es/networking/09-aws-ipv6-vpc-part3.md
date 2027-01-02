# IPv6 de AWS y conectividad de VPC, parte 3: conectividad de VPC, híbrida y de servicios

> **Última actualización**: 30 de diciembre de 2026

Esta página documenta la compatibilidad y las limitaciones de IPv6 para la conectividad entre VPC, las conexiones locales, los puntos de conexión privados, los balanceadores de carga y DNS. No repite el diseño de IPv4; consulta [Conectividad de VPC entre organizaciones](05-cross-org-vpc-connectivity.md) y [Diseño de conectividad WAN e híbrida](expert/07-wan-hybrid-connectivity.md). La compatibilidad cambia, así que consulta la [lista de compatibilidad con IPv6](https://docs.aws.amazon.com/vpc/latest/userguide/aws-ipv6-support.html) y los documentos vinculados. Los comandos de CLI son **ejemplos que no se ejecutaron**.

![Rutas IPv6 desde una VPC de doble pila a otras VPC (emparejamiento, Transit Gateway, Cloud WAN), redes locales (VPN, Direct Connect), servicios (punto de conexión de VPC, PrivateLink) y clientes (ELB, Route 53).](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part3-0.svg)

## 1. Resumen

| Conexión | IPv6 | Limitación clave |
|---|---|---|
| Emparejamiento de VPC | Compatible (misma región y entre regiones) | Rutas en ambos lados; sin CIDR superpuestos |
| Transit Gateway | Compatible | La compatibilidad con IPv6 de la conexión de VPC se establece en `disable` de forma predeterminada |
| Cloud WAN | Compatible | Opción `Ipv6Support` en las conexiones de VPC |
| VPN de sitio a sitio | Compatible | Solo Transit Gateway y Cloud WAN; no admite gateway privado virtual |
| Direct Connect | Compatible | Añade una sesión BGP de IPv6 en la VIF; AWS asigna las direcciones de pares |
| Punto de conexión de interfaz | Si el servicio lo admite | Elige el tipo de dirección IP del punto de conexión |
| Punto de conexión de gateway (S3, DynamoDB) | Compatible | La lista de prefijos IPv6 solo se usa con el tipo de dirección IP `ipv6` o `dualstack` |
| ALB / NLB / GWLB | Doble pila | Classic Load Balancer no admite IPv6 en una VPC |
| Route 53 | AAAA, PTR, alias, comprobaciones de estado | La resolución y la accesibilidad son independientes |

## 2. Emparejamiento de VPC

Una conexión de emparejamiento transporta tanto IPv4 como IPv6. Asocia CIDR IPv6 a ambas VPC y añade rutas para el CIDR IPv6 del par que apunten a la conexión de emparejamiento. Si solo añades rutas IPv6, obtendrás conectividad únicamente mediante IPv6.

- Los CIDR IPv4 o IPv6 superpuestos impiden crear una conexión de emparejamiento. **Los CIDR IPv4 superpuestos la impiden incluso si solo quieres usar IPv6.**
- No se admite el emparejamiento transitivo.
- No puedes consultar el servidor DNS de Amazon en la VPC del par.

([Limitaciones del emparejamiento de VPC](https://docs.aws.amazon.com/vpc/latest/peering/vpc-peering-basics.html))

## 3. Transit Gateway

La [compatibilidad con IPv6 en una conexión de VPC](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-vpc-attachments.html) se establece en `disable` de forma predeterminada. Al habilitarla, la ENI de Transit Gateway en la subred de la conexión obtiene una dirección IPv6 y, si la propagación de rutas está configurada, los CIDR IPv6 de la VPC se propagan a la tabla de enrutamiento de Transit Gateway.

Esta configuración **no es un filtro de paquetes**. Aunque esté deshabilitada, puedes crear rutas IPv6 estáticas y el tráfico puede entrar si la tabla de rutas de la VPC envía el tráfico IPv6 a Transit Gateway. Bloquéalo mediante rutas, NACL y SG.

```bash
# Example, not run
aws ec2 modify-transit-gateway-vpc-attachment \
  --transit-gateway-attachment-id tgw-attach-EXAMPLE --options Ipv6Support=enable
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block 2001:db8:2000::/56 --transit-gateway-id tgw-EXAMPLE
```

- Las subredes de la conexión necesitan CIDR IPv6 y no puedes crear una conexión con subredes exclusivamente IPv6 ([Conexiones de VPC](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-vpc-attachments.html)).
- Después de añadir IPv6 a una conexión existente, comprueba tanto la configuración de compatibilidad con IPv6 como que la ENI de Transit Gateway tenga realmente una dirección IPv6. No confirmamos que siempre se asigne automáticamente.
- El emparejamiento de Transit Gateway admite el enrutamiento IPv6 mediante rutas estáticas a través del emparejamiento.
- Transit Gateway genera mensajes Packet Too Big para el tráfico que entra en conexiones de VPC y Connect. No admite PMTUD en conexiones VPN, Direct Connect o de emparejamiento ([cuotas](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html)).

## 4. AWS Cloud WAN

Cloud WAN admite IPv4 e IPv6. Una conexión de VPC no puede usar únicamente subredes IPv6 ([Conexión de VPC](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-vpc-attachment.html)). Configura la opción [`Ipv6Support`](https://docs.aws.amazon.com/networkmanager/latest/APIReference/API_CreateVpcAttachment.html) al crear una conexión de VPC y comprueba las rutas IPv6 en los segmentos y las tablas de rutas de la VPC. Para obtener detalles como los CIDR internos de una conexión Connect, consulta la [documentación de Cloud WAN](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-create-policy-version.html). No confirmamos cuál es el valor predeterminado si se omite la opción.

```bash
# Example, not run (you supply the variables)
aws networkmanager create-vpc-attachment --core-network-id core-network-EXAMPLE \
  --vpc-arn "$VPC_ARN" --subnet-arns "$SUBNET_ARN_A" "$SUBNET_ARN_C" \
  --options Ipv6Support=true
```

## 5. VPN de sitio a sitio

Una VPN elige por separado la versión IP de las direcciones externas del túnel y la de los paquetes internos ([tráfico IPv4 e IPv6](https://docs.aws.amazon.com/vpn/latest/s2svpn/ipv4-ipv6.html)).

| Exterior / Interior | Gateway privado virtual | Transit Gateway, Cloud WAN |
|---|---|---|
| IPv4 / IPv4 | Sí | Sí |
| IPv4 / IPv6 | No | Sí |
| IPv6 / IPv6 | No | Sí |
| IPv6 / IPv4 | No | Sí |

- Una conexión VPN **no puede transportar** paquetes internos IPv4 e IPv6 al mismo tiempo. Crea dos conexiones si necesitas ambas versiones.
- No puedes cambiar una conexión existente a IPv6; crea una nueva.
- Con direcciones externas IPv6, el gateway del cliente necesita IPv6 en ambos túneles. La VPN de IP privada no admite direcciones externas IPv6.
- La VPN de sitio a sitio no admite PMTUD ([limitaciones](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPC_VPN.html)); gestiona la MTU mediante el ajuste MSS u otro método similar.
- Las [preguntas frecuentes sobre VPN](https://aws.amazon.com/vpn/faqs/) aún incluyen una afirmación anterior que indica que los puntos de conexión de los túneles solo admiten IPv4. La tabla sigue la Guía del usuario.

## 6. Direct Connect

Una interfaz virtual puede tener una sesión BGP IPv4 y otra IPv6. No puedes especificar las direcciones de los pares IPv6; AWS asigna un `/125`. No se admite BGP multiprotocolo, por lo que cada familia de direcciones tiene su propia sesión ([añadir un par BGP](https://docs.aws.amazon.com/directconnect/latest/UserGuide/add-peer-to-vif.html)).

```bash
# Example, not run: no addresses are given for an IPv6 peer
aws directconnect create-bgp-peer --virtual-interface-id dxvif-EXAMPLE \
  --new-bgp-peer asn=65010,addressFamily=ipv6
```

Para consultar las cuotas de prefijos y el diseño de la VIF, consulta el [capítulo sobre WAN](expert/07-wan-hybrid-connectivity.md). Comprueba que no hayas dejado IPv4 redundante al crear la sesión BGP IPv6 en una sola ruta.

## 7. Puntos de conexión de VPC y PrivateLink

El tipo de dirección IP del [punto de conexión de interfaz](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-aws-services.html) debe coincidir con la compatibilidad del servicio y con las subredes.

| Tipo de dirección IP | Se permite cuando |
|---|---|
| `ipv4` | Todas las subredes seleccionadas tienen IPv4 |
| `ipv6` | Todas las subredes seleccionadas son exclusivamente IPv6 |
| `dualstack` | Todas las subredes seleccionadas tienen IPv4 e IPv6 |

- Un servicio puede admitir IPv6 en su punto de conexión de PrivateLink, pero no en su punto de conexión público, o a la inversa. Compruébalo para cada servicio.
- No se puede acceder desde Internet a la dirección IPv6 de una ENI de punto de conexión (`denyAllIgwTraffic`).
- El tipo de dirección IP del registro DNS determina si se devuelven registros A, AAAA o ambos.
- Un [punto de conexión de gateway](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html) añade rutas de listas de prefijos según su tipo de dirección IP. La ruta IPv6 se añade con `ipv6` (todas las subredes seleccionadas son exclusivamente IPv6) o `dualstack` (todas tienen IPv4 e IPv6). Para obtener registros IPv6, utiliza un punto de conexión de doble pila, como `s3.dualstack.<region>.amazonaws.com`, o configura el tipo de dirección IP del registro DNS. Con un punto de conexión de gateway solo IPv4, el tráfico a direcciones AAAA no lo utiliza. No se puede cambiar el tipo de dirección IP del registro DNS de DynamoDB.
- Para que un **servicio de punto de conexión que proporcionas** acepte IPv6, su NLB debe ser de doble pila; los destinos pueden seguir usando IPv4 ([configurar un servicio de punto de conexión](https://docs.aws.amazon.com/vpc/latest/privatelink/configure-endpoint-service.html)).

## 8. Elastic Load Balancing

El cliente al balanceador de carga (tipo de dirección IP del balanceador de carga) y el balanceador de carga al destino (tipo de dirección IP del grupo de destino) se eligen por separado ([cómo funciona ELB](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html)).

| Balanceador de carga | `ipv4` | `dualstack` | `dualstack-without-public-ipv4` |
|---|---|---|---|
| ALB | Sí | Sí | Sí (no con el esquema interno) |
| NLB | Sí | Sí | No |
| GWLB | Sí | Sí | No |
| Clásico | Sí | No en una VPC | No |

- Un grupo de destino `ipv6` requiere un balanceador de carga de doble pila y destinos IPv6. Si mantienes un grupo de destino IPv4, los clientes pueden usar IPv6 sin cambiar los backends. Sin embargo, un receptor UDP en un balanceador de carga de doble pila no puede usar un grupo de destino IPv4 ([grupos de destino de NLB](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-target-groups.html)), y cuando un NLB reenvía un cliente IPv6 a un destino IPv4, el destino ve la IP privada del NLB, no la dirección del cliente ([atributos](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html)).
- Un NLB de doble pila necesita la configuración del prefijo de NAT de origen IPv6 para tener un receptor UDP ([crear un NLB](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/create-network-load-balancer.html)).
- Si el grupo de seguridad del balanceador de carga no tiene reglas de entrada IPv6, solo fallan los clientes IPv6. Para los balanceadores de carga internos, usa como orígenes los prefijos IPv6 de la VPC o de la red local.
- Se bloquea el acceso a los balanceadores de carga internos de doble pila a través de un gateway de Internet; no se bloquean las rutas de emparejamiento, Transit Gateway, Direct Connect ni VPN.
- Las direcciones de los clientes aparecen como IPv6 en `X-Forwarded-For`, así que comprueba el análisis de IP y las claves de limitación de velocidad de la aplicación.

```bash
# Example, not run: make an internal ALB dualstack
aws elbv2 set-ip-address-type --load-balancer-arn "$INTERNAL_ALB_ARN" \
  --ip-address-type dualstack
```

## 9. Route 53

- Un destino que sirve IPv4 e IPv6 necesita registros `A` y `AAAA`. Para ELB, crea tanto un alias `A` como un alias `AAAA`.
- Crea registros inversos `PTR` por cada dígito hexadecimal bajo `ip6.arpa`. Las comprobaciones de estado pueden probar puntos de conexión IPv6 especificados por dirección IP; las comprobaciones especificadas por nombre de dominio solo usan IPv4 ([preguntas frecuentes sobre Route 53](https://aws.amazon.com/route53/faqs/)).
- Los [puntos de conexión de Route 53 Resolver](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-dual-stack-and-ipv6-only-support-for-amazon-route-53-resolver-endpoints/) admiten doble pila y solo IPv6. En una red local exclusivamente IPv6, comprueba las versiones IP de los puntos de conexión y los firewalls.
- DNS64 es la configuración de subred de la [parte 2](09-aws-ipv6-vpc-part2.md). Que se devuelva un registro AAAA no significa que la ruta esté abierta: si los clientes prefieren AAAA, una ruta IPv6 o una regla de SG ausente se manifiesta como demora o fallo que no se producía con IPv4.

## Preguntas de repaso

[Cuestionario de la parte 3](../quizzes/networking/09-aws-ipv6-vpc-part3-quiz.md)

Anterior: [Parte 2](09-aws-ipv6-vpc-part2.md) · Siguiente: [Parte 4: IPv6 en EKS](09-aws-ipv6-vpc-part4.md)
