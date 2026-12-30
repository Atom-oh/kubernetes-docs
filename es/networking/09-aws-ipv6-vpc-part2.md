# IPv6 de AWS y conectividad de VPC, parte 2: IPv6 en una VPC

> **Última actualización**: 30 de diciembre de 2026

Esta página trata los tipos de subred, las fuentes de direcciones, el enrutamiento, el acceso a destinos solo IPv4 y el control de acceso al añadir IPv6 a una VPC. La última sección es una lista de verificación para los equipos de seguridad. Los fundamentos del protocolo se encuentran en [Parte 1](09-aws-ipv6-vpc-part1.md). Los comandos de CLI son **ejemplos que no se ejecutaron**.

## 1. Tipos de subred

Una VPC debe tener un CIDR IPv4 y no se puede desactivar IPv4 en el nivel de la VPC; se le añade IPv6. Cada subred de la VPC es de uno de estos tres tipos.

| Tipo | Direcciones | Requisitos |
|---|---|---|
| Solo IPv4 | IPv4 | La configuración tradicional |
| Doble pila | IPv4 + IPv6 | Los protocolos son independientes; configure rutas, SG y NACL para cada uno |
| Solo IPv6 | IPv6 | Solo instancias EC2 Nitro; el sistema operativo y la AMI deben funcionar sin una dirección IPv4 de la VPC |

Reglas de tamaño de CIDR ([Bloques CIDR de VPC](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-cidr-blocks.html), [Bloques CIDR de subred](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html)):

- VPC: hasta cinco CIDR IPv6, con tamaños de `/44` a `/60`, en incrementos de 4 bits.
- Subred: de `/44` a `/64`, en incrementos de 4 bits.
- Las **primeras cuatro direcciones y la última** de un CIDR de subred no están disponibles. `<subnet prefix>::1` (por ejemplo, `2001:db8:1234:1a00::1`) es el enrutador de la VPC, al que también se puede acceder mediante una dirección local de enlace EUI-64 y en `fe80:ec2::1`.

Las instancias de una subred solo IPv6 siguen recibiendo direcciones locales de enlace IPv4 (`169.254.0.0/16`) y pueden usar los endpoints locales de enlace IPv4 de los servicios dentro de la VPC ([Subredes](https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html)). Las instancias Nitro también pueden usar los endpoints ULA que se indican a continuación.

| Servicio | Dirección IPv6 | Nota |
|---|---|---|
| Servicio de metadatos de instancias | `fd00:ec2::254` | Habilite el endpoint IPv6 de IMDS en la instancia (`--http-protocol-ipv6 enabled` en una instancia en ejecución, `HttpProtocolIpv6=enabled` al lanzarla) ([instancias nuevas](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-new-instances.html), [instancias existentes](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-existing-instances.html)) |
| Route 53 Resolver | `fd00:ec2::253` | Instancias Nitro |
| Servicio Amazon Time Sync | `fd00:ec2::123` | Instancias Nitro ([documentación](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configure-ec2-ntp.html)) |

Para recibir IPv6, la VPC y la subred necesitan CIDR IPv6, y la subred debe asignar direcciones automáticamente o bien se debe especificar una al lanzar la instancia o en la ENI. La dirección se conserva al detener e iniciar la instancia y se libera cuando esta se termina ([Direccionamiento IP de EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-instance-addressing.html)).

## 2. Fuentes de direcciones: proporcionadas por Amazon, BYOIP, IPAM

AWS denomina **IPv6 pública** a una dirección que AWS puede anunciar en internet, y **IPv6 privada** a una que no se anuncia ni se puede anunciar ([Direccionamiento IP](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-ip-addressing.html)). No es lo mismo que la distinción GUA/ULA de RFC: una GUA también puede ser privada.

| Fuente | Pública/privada | Características |
|---|---|---|
| Proporcionada por Amazon | Pública | `/56` cuando se solicita en la VPC. No se puede elegir el rango y no se debe contar con que sea el mismo después de desasociarlo |
| Grupo propiedad de Amazon en IPAM | Pública | CIDR contiguos en un grupo compartido entre VPC. Las [preguntas frecuentes de VPC](https://aws.amazon.com/vpc/faqs/) indican que la asignación comienza en incrementos de `/52` |
| BYOIPv6 | Pública o privada | Aporte su propio prefijo. Los grupos que se pueden anunciar públicamente no aceptan prefijos menores que `/48` y necesitan un ROA; los grupos no anunciables aceptan hasta `/60` ([BYOIP de EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-byoip.html)) |
| IPv6 privada de IPAM | Privada | ULA o su propia GUA, solo mediante IPAM, sin cargo |

La documentación no coincide en el tamaño mínimo de BYOIP no anunciable: la Guía del usuario de EC2 indica `/60`, mientras que la referencia de la API y el [libro blanco de IPv6 en AWS](https://docs.aws.amazon.com/pdfs/whitepapers/latest/ipv6-on-aws/ipv6-on-aws.pdf) (histórico) indican `/56`. Verifique este punto antes de aprovisionar.

Restricciones de IPv6 privada:

- Los rangos ULA van de `/9` a `/60` dentro de `fd80::/9`. Amazon reserva `fd00::/16`.
- No se puede usar como privada una GUA que no sea de su propiedad, y el aprovisionamiento de GUA privada debe estar habilitado en IPAM.
- Una dirección privada no puede acceder a internet, ni siquiera a través de una puerta de enlace de internet o una puerta de enlace de internet de solo salida; el tráfico se descarta en el límite del IGW. El acceso a internet debe pasar por un recurso que tenga IPv6 pública.

## 3. Tablas de rutas y puertas de enlace

Al asociar un CIDR IPv6 a una VPC, se crea una ruta `local` para él. El resto se añade manualmente. Las rutas IPv4 e IPv6 son independientes.

![Una subred pública de doble pila envía ::/0 a la puerta de enlace de internet, y una subred privada de doble pila envía ::/0 a la puerta de enlace de internet de solo salida. Una subred solo IPv6 envía ::/0 a la puerta de enlace de internet de solo salida y 64:ff9b::/96 a la puerta de enlace NAT de la subred pública.](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part2-0.svg)

| Destino | Objetivo | Significado |
|---|---|---|
| `2001:db8:1234:1a00::/56` | `local` | Dentro de la VPC |
| `::/0` | Puerta de enlace de internet | En ambas direcciones; internet puede iniciar conexiones |
| `::/0` | Puerta de enlace de internet de solo salida | Conexiones iniciadas desde la VPC y sus respuestas |
| `64:ff9b::/96` | Puerta de enlace NAT | NAT64 |

Con IPv6, la puerta de enlace de internet no traduce direcciones; internet ve la dirección de la instancia. Por lo tanto, lo que diferencia las subredes públicas de las privadas es el **objetivo de la ruta**, no la forma de la dirección, y los SG y las NACL determinan el acceso efectivo.

### Puerta de enlace de internet de solo salida

Una [puerta de enlace de internet de solo salida](https://docs.aws.amazon.com/vpc/latest/userguide/egress-only-internet-gateway.html) solo admite IPv6 y es con estado. Bloquea las conexiones IPv6 iniciadas desde internet. No se le puede asociar un grupo de seguridad; controle el tráfico con la NACL de la subred. La puerta de enlace no tiene costo; se cobra la transferencia de datos. El equivalente para IPv4 es una puerta de enlace NAT.

```bash
# Example, not run
aws ec2 create-egress-only-internet-gateway --vpc-id vpc-EXAMPLE
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block ::/0 \
  --egress-only-internet-gateway-id eigw-EXAMPLE
```

## 4. NAT64 y DNS64

Para que una carga de trabajo solo IPv6 pueda acceder a un destino solo IPv4, se utilizan dos funciones en conjunto ([DNS64 y NAT64](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-nat64-dns64.html)).

1. **DNS64**: configuración de la subred. Si el nombre tiene un registro AAAA, se devuelve sin cambios; de lo contrario, Route 53 Resolver sintetiza uno anteponiendo `64:ff9b::/96` a la dirección IPv4, por ejemplo, `192.0.2.10` → `64:ff9b::c000:20a`.
2. **NAT64**: está integrado en las puertas de enlace NAT y no hay que activarlo. Un paquete dirigido a `64:ff9b::/96` recibe como origen la dirección IPv4 de la puerta de enlace NAT y como destino IPv4 los últimos 32 bits. La subred de la puerta de enlace NAT no necesita tener doble pila.

```bash
# Example, not run
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block 64:ff9b::/96 --nat-gateway-id nat-EXAMPLE
aws ec2 modify-subnet-attribute --subnet-id subnet-EXAMPLE --enable-dns64
```

Precauciones:

- DNS64 se aplica a **todos los recursos** de la subred.
- Los literales IPv4 (`http://192.0.2.10/`) omiten DNS, por lo que no se sintetiza ninguna dirección y falla la conexión.
- Si utiliza su propio solucionador de DNS, este debe realizar DNS64 ([RFC 6147](https://www.rfc-editor.org/rfc/rfc6147)).
- Para destinos IPv4 locales, use endpoints de salida de Route 53 Resolver y una ruta a través de una puerta de enlace NAT (incluida la NAT privada).
- Los SG y las NACL de una subred que usa NAT64 deben permitir el tráfico `64:ff9b::/96` ([DNS64 y NAT64](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-nat64-dns64.html)).
- Se aplican cargos por hora y por procesamiento de la puerta de enlace NAT. Acceder directamente a destinos compatibles con IPv6 a través de una puerta de enlace de internet de solo salida o un endpoint de VPC evita el procesamiento NAT.

## 5. Grupos de seguridad y NACL

Las reglas se evalúan por versión de IP. Una regla `0.0.0.0/0` no permite IPv6, y `::/0` no permite IPv4.

| Objeto | Valor predeterminado en una VPC con un CIDR IPv6 |
|---|---|
| Grupo de seguridad predeterminado | Se añade una regla de salida que permite todo para `::/0`; los grupos de seguridad nuevos también permiten todo el tráfico de salida de forma predeterminada |
| NACL predeterminada | Se añaden reglas de entrada y salida que permiten `::/0`, excepto en la dirección (entrada o salida) cuyas reglas ya se hayan modificado |
| NACL personalizada | No se añade nada; escriba usted mismo las reglas IPv6 |

([Grupo de seguridad predeterminado](https://docs.aws.amazon.com/vpc/latest/userguide/default-security-group.html), [ACL de red predeterminada](https://docs.aws.amazon.com/vpc/latest/userguide/default-network-acl.html))

### ICMPv6

- **NACL**: no tienen estado, por lo que necesitan reglas ICMPv6 (protocolo 58). Permita como mínimo Packet Too Big (tipo 2) en entrada y salida. Es fácil que una NACL personalizada restrictiva no incluya esto ni los puertos efímeros de respuesta. La página de AWS sobre [PMTUD y NACL](https://docs.aws.amazon.com/vpc/latest/userguide/path_mtu_discovery.html) muestra los pasos para las reglas con ejemplos solo de IPv4.
- **Grupos de seguridad**: según la [página de MTU de EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html), puede recibir respuestas de PMTUD si la conexión se rastrea automáticamente (puerta de enlace NAT, balanceador de carga, puerta de enlace de internet de solo salida, etc.), no se rastrea o se permite ICMP entrante. Cuando se necesita una regla explícita, use un origen específico, como el CIDR de la VPC o un prefijo local. No abra un grupo de seguridad a `::/0`. El seguimiento automático de las puertas de enlace de internet de solo salida figura en la [página de seguimiento de conexiones](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-connection-tracking.html), que menciona los Network Load Balancers entre los balanceadores de carga.
- Los SG y las NACL no filtran el tráfico hacia o desde Amazon DNS, DHCP, los metadatos de instancias, el Servicio Amazon Time Sync y las direcciones reservadas que utiliza el enrutador de la VPC ([grupos de seguridad](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html), [ACL de red](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html)). Las páginas dicen «DHCP» y no mencionan DHCPv6. No confirmamos cómo se aplican a NDP.

## 6. Comprobaciones de seguridad (equipo azul)

Los controles escritos para IPv4 dejan un punto ciego en cuanto se habilita IPv6. Los comandos de consulta siguientes son ejemplos de solo lectura que no se ejecutaron.

### 6.1 Rutas `::/0`

```bash
aws ec2 describe-route-tables \
  --query "RouteTables[].{id:RouteTableId,r:Routes[?DestinationIpv6CidrBlock=='::/0']}[?length(r)>\`0\`]" \
  --output json
```

- Un objetivo `igw-` representa una ruta desde internet hacia esa subred. Confirme que la subred deba ser pública.
- En una subred privada, `::/0` normalmente apunta a `eigw-`. Si el tráfico de salida pasa por un Transit Gateway o un endpoint de firewall, confirme que el objetivo sea el previsto.
- Al añadir IPv6 a una subred privada que antes usaba solo NAT para IPv4, asegúrese de que no se haya asociado a la tabla de rutas pública.
- Las rutas al IGW para otros prefijos amplios, como `2000::/3`, tienen el mismo efecto.

### 6.2 `::/0` en grupos de seguridad

```bash
aws ec2 describe-security-group-rules \
  --query 'SecurityGroupRules[?IsEgress==`false` && CidrIpv6==`"::/0"`].[GroupId,IpProtocol,FromPort,ToPort]' \
  --output table
```

- Una regla de entrada `::/0` es un hallazgo. Las reglas que solo comprueban `0.0.0.0/0` (reglas personalizadas de AWS Config, políticas de analizadores de IaC, etc.) pueden pasar por alto IPv6.
- Revise también los CIDR IPv6 de las listas de prefijos y los prefijos muy amplios, como `/1`.
- `::/0` para el tráfico de salida es un valor predeterminado. Restrinja el tráfico de salida de las cargas de trabajo que necesiten controlar la exfiltración de datos.

### 6.3 Recursos con direcciones IPv6

```bash
aws ec2 describe-subnets \
  --query 'Subnets[?length(Ipv6CidrBlockAssociationSet)>`0`].[SubnetId,VpcId,AssignIpv6AddressOnCreation]' --output table
aws ec2 describe-network-interfaces \
  --query 'NetworkInterfaces[?length(Ipv6Addresses)>`0` || Ipv6Prefixes].[NetworkInterfaceId,InterfaceType,SubnetId]' \
  --output table
```

- Un servicio que escucha en `[::]` también está abierto a través de IPv6. Compruebe las direcciones de escucha de los puertos de administración.
- `ipv6.deny_all_igw_traffic` tiene el valor predeterminado `true` en los ALB y NLB internos. No bloquea el tráfico a través de peering, Transit Gateway, Direct Connect o VPN.
- [VPC Block Public Access](https://aws.amazon.com/blogs/networking-and-content-delivery/best-practices-for-securing-your-ipv6-infrastructure-on-aws-using-vpc-block-public-access/) bloquea el tráfico de la puerta de enlace de internet y de la puerta de enlace de internet de solo salida, independientemente de las rutas y los SG, en modo bidireccional o solo de entrada.

### 6.4 Puerta de enlace de internet de solo salida

```bash
aws ec2 describe-egress-only-internet-gateways \
  --query 'EgressOnlyInternetGateways[].[EgressOnlyInternetGatewayId,Attachments[0].VpcId]' \
  --output table
```

- La puerta de enlace de solo salida bloquea únicamente las **conexiones iniciadas desde el exterior**; no limita los destinos de salida. Para controlar el tráfico de salida por dominio, se necesita [AWS Network Firewall](https://docs.aws.amazon.com/network-firewall/latest/developerguide/what-is-aws-network-firewall.html) o un proxy.
- Las direcciones IPv6 no quedan ocultas tras NAT, por lo que los registros externos anotan las direcciones de las cargas de trabajo.

### 6.5 Registros de flujo de VPC

Cuando una ENI tiene varias direcciones, `dstaddr` en el formato predeterminado (versión 2) puede diferir de la dirección del paquete original. La documentación actual lo describe para direcciones IPv4 secundarias; no confirmamos el comportamiento de las direcciones IPv6 secundarias en ese caso. Conserve las direcciones originales mediante el formato personalizado `pkt-srcaddr`/`pkt-dstaddr` ([Registros de flujo](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html), [limitaciones](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs-limitations.html)). Los registros de flujo no registran el tráfico hacia Amazon DNS, DHCP, el enrutador predeterminado de la VPC y algunos otros destinos.

| Campo | Importancia para IPv6 |
|---|---|
| `type` | `IPv4` / `IPv6` / `EFA` |
| `pkt-srcaddr`, `pkt-dstaddr` | Direcciones del paquete original (Pods, NAT) |
| `protocol` | `58` es ICMPv6 |
| `flow-direction` | `ingress` / `egress` en relación con la interfaz |
| `traffic-path` | Ruta de salida (IGW, peering, etc.) |
| `action` | `ACCEPT` / `REJECT` |
| `tcp-flags` | Quién inició la conexión (SYN=2, SYN-ACK=18) |

```bash
# Example, not run
aws ec2 create-flow-logs --resource-type VPC --resource-ids vpc-EXAMPLE \
  --traffic-type ALL --log-destination-type cloud-watch-logs \
  --log-group-name /vpc/flowlogs/example --deliver-logs-permission-arn "$FLOW_LOG_ROLE_ARN" \
  --log-format '${version} ${interface-id} ${type} ${srcaddr} ${dstaddr} ${pkt-srcaddr} ${pkt-dstaddr} ${srcport} ${dstport} ${protocol} ${tcp-flags} ${flow-direction} ${traffic-path} ${action} ${start} ${end} ${log-status}'
```

El siguiente registro se creó con fines explicativos y no es un registro real: se rechazó un SYN TCP 22 procedente de una dirección externa.

```text
5 eni-EXAMPLE IPv6 2001:db8:ffff::9 2001:db8:1234:1a01::15 2001:db8:ffff::9 2001:db8:1234:1a01::15 50122 22 6 2 ingress - REJECT 1798600000 1798600060 OK
```

### 6.6 Otros puntos ciegos

- AWS WAF utiliza conjuntos de direcciones IP IPv4 e IPv6 separados; los conjuntos de direcciones IP no pueden contener `0.0.0.0/0` ni `::/0`.
- Una condición IAM `aws:SourceIp` que incluya solo rangos IPv4 se comporta de forma distinta con las solicitudes IPv6.
- Confirme que las detecciones de SIEM, las listas de permitidos y los firewalls locales analicen y normalicen las direcciones IPv6.

## Preguntas de repaso

[Cuestionario de la parte 2](../quizzes/networking/09-aws-ipv6-vpc-part2-quiz.md)

Anterior: [Parte 1](09-aws-ipv6-vpc-part1.md) · Siguiente: [Parte 3: Conectividad](09-aws-ipv6-vpc-part3.md)
