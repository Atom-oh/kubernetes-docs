# 07. Diseño de conectividad WAN e híbrida

> **Última actualización**: 15 de diciembre de 2026
> **Límite del laboratorio**: solo revisión de diseño (verificación documental). Este cuaderno no crea circuitos, VPN, conexiones de Direct Connect ni Transit Gateways.
> **Estado de verificación**: se consultaron las guías de usuario de AWS Direct Connect, Site-to-Site VPN y Transit Gateway, así como los RFC citados; al redactar este capítulo no se **configuró ni midió** ninguna conexión. Para las actualizaciones de diciembre de 2026, se consultaron la tabla de políticas de Transit Gateway y las páginas de NAT 1:1, conexiones de funciones de red y protección de datos de Site-to-Site VPN. Los elementos de AWS Interconnect, Cloud WAN, Multipath Resilience y Route 53 se resumen únicamente a partir de sus publicaciones de What's New, por lo que sus límites y comportamiento más allá de lo indicado en esas publicaciones no están verificados.

Al terminar este cuaderno, deberías poder **predecir la ruta en cada dirección** entre los sitios locales y una Región de AWS, y explicar con pruebas qué regla elige la siguiente ruta cuando falla un enlace, cuánto tarda y qué se reduce (ancho de banda, MTU).

Completa primero [Política de enrutamiento y convergencia medida](02-routing-policy-convergence.md). Ese capítulo explica qué significan LOCAL_PREF, AS_PATH, MED y las comunidades; este solo pregunta **hasta qué punto** AWS las respeta. Repasa los tipos de circuitos en [Fundamentos de redes, parte 5: tipos de WAN](../../basics/06-network-fundamentals-part5.md#wan-types) y NAT/CGNAT en [Parte 5: NAT, PAT y CGNAT](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat).

**Preparación:** no se necesita una cuenta ni un circuito. Todas las tareas se evalúan según las tablas de este capítulo y la documentación oficial. Implementar realmente el mismo diseño implica cargos por el puerto de Direct Connect, las conexiones VPN, las conexiones de Transit Gateway y la transferencia de datos; **el coste y la limpieza corren por cuenta del alumno**. No crees recursos fuera de una cuenta de laboratorio existente y aprobada.

## 1. Lee con una pregunta que responder

El temario del examen solo determina qué leer. Las cifras y el comportamiento proceden de los documentos oficiales de la primera columna.

| Lectura | Temario del examen relacionado | Pregunta que debes responder con tus propias palabras |
|---|---|---|
| [MEF 70.2](https://www.mplify.net/resources/mef-70-2-sd-wan-service-attributes-and-service-framework/), [Guía de alta disponibilidad de Cisco Catalyst SD-WAN](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/ha-scaling/ios-xe-17/high-availability-book-xe/m-high-availability-and-scaling.html) | ENCOR 350-401 Arquitectura: elementos del plano de control y del plano de datos de SD-WAN | ¿Qué ocurre con los túneles de datos cuando no se puede alcanzar el plano de control de la superposición? |
| [Opciones de túnel de Site-to-Site VPN](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNTunnels.html), [opciones de enrutamiento](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNRoutingTypes.html) | ANS-C01 Dominio 1 Diseño de redes, Dominio 2 Implementación de redes | ¿Cuál de los dos túneles usa AWS para enviar tráfico y qué cambia esa elección? |
| [Políticas de enrutamiento y comunidades BGP de Direct Connect](https://docs.aws.amazon.com/directconnect/latest/UserGuide/routing-and-bgp.html) | ANS-C01 Dominios 1 y 2 | ¿En qué orden compara AWS el mismo prefijo anunciado a través de dos VIF? |
| [Cómo funciona Transit Gateway](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html) | ANS-C01 Dominios 1 y 2 | Cuando el mismo CIDR llega por DX y VPN, ¿cuál gana y afecta AS_PATH a la decisión? |
| [Cuotas de Direct Connect](https://docs.aws.amazon.com/directconnect/latest/UserGuide/limits.html), [cuotas de VPN](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-limits.html), [cuotas de TGW](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html) | ANS-C01 Dominio 1 | ¿Qué límite alcanza primero el diseño: ancho de banda, cantidad de rutas o MTU? |
| [RFC 5880 (BFD)](https://www.rfc-editor.org/rfc/rfc5880.html), [RFC 7296 (IKEv2)](https://www.rfc-editor.org/rfc/rfc7296.html) | Principios de protocolos | ¿Qué dos valores se multiplican para obtener el tiempo de detección de fallos? |

Después de leer, dibuja los sitios, circuitos y componentes de AWS, usando **estilos de línea distintos** para las **sesiones BGP** y los **enlaces por los que realmente pasan los paquetes**. Como mostró el [cuaderno 02](02-routing-policy-convergence.md), una sesión no significa que los datos fluyan por ella; la puerta de enlace de Direct Connect que aparece a continuación es el ejemplo habitual.

## 2. Infraestructura subyacente y superposición

Registra el diseño de WAN en dos capas. La **infraestructura subyacente** es el circuito que realmente transporta los paquetes (MPLS, acceso a Internet, Direct Connect); la **superposición** son los túneles y las políticas que se construyen sobre ella (IPsec VPN, SD-WAN). Una superposición no puede cambiar la latencia, la pérdida ni la ruta física compartida de la infraestructura subyacente: dos túneles sobre dos circuitos en el mismo conducto siguen compartiendo un único punto de fallo.

| Modelo | Plano de control (quién decide la ruta) | Plano de datos (por dónde pasan los paquetes) | Qué comprobar en un diseño |
|---|---|---|---|
| MPLS L3VPN | Los PE del proveedor separan las rutas de los clientes en VRF y las intercambian mediante BGP; entre CE y PE se usan protocolos estáticos, OSPF, BGP, etc. | La red MPLS del proveedor; el cliente nunca ve las etiquetas | Protocolo CE–PE, SLA del proveedor, separación física con respecto a otros operadores |
| Internet + IPsec | Ambos extremos, mediante rutas estáticas o BGP dentro del túnel | ESP por la Internet pública, con mejor esfuerzo | Número de túneles, recorrido por NAT, MTU dependiente del algoritmo |
| SD-WAN | Un controlador central distribuye las políticas y las rutas | Túneles IPsec entre los bordes WAN, a través de varias infraestructuras subyacentes a la vez | Comportamiento cuando no se puede alcanzar a los controladores, medición de rutas por túnel, políticas por aplicación |

**Interpretar SD-WAN como planos de control y de datos:** MEF 70.2 define el servicio SD-WAN por separado de los servicios de conectividad subyacentes que lo sustentan, y define los túneles entre sitios (TVC) y las políticas por flujo de aplicación como atributos distintos (consulta los términos en [Parte 5](../../basics/06-network-fundamentals-part5.md#wan-types)). En Cisco Catalyst SD-WAN, los SD-WAN Controllers coordinan el plano de control e intercambian información de control mediante sesiones de emparejamiento OMP; el Validator autentica los dispositivos y coordina las conexiones de control entre los Controllers y los routers. Los datos fluyen por conexiones IPsec entre routers, y BFD se ejecuta automáticamente en esas conexiones para detectar fallos. Así pues, decir que «SD-WAN detecta fallos rápidamente» se refiere a **BFD en los túneles de datos**; la redundancia de los controladores es una decisión de diseño aparte.

En AWS, un dispositivo SD-WAN en una VPC se empareja con un Transit Gateway mediante BGP a través de una conexión Connect. Un par Connect (túnel GRE) transporta hasta 5 Gbps, y una conexión puede tener hasta 4 pares. El ejercicio de este capítulo no usa Connect, pero la sección 8 lo incluye en la comparación de ancho de banda.

## 3. IPsec Site-to-Site VPN

**Definición:** cada conexión de AWS Site-to-Site VPN tiene **dos túneles**, cada uno con una dirección IP pública única y terminado en una zona de disponibilidad distinta. Configura ambos para obtener redundancia; cuando uno deja de estar disponible (por ejemplo, durante el mantenimiento), el tráfico pasa automáticamente al otro túnel de esa conexión.

**Comportamiento:**

- **Versión de IKE:** los túneles pueden permitir IKEv1 e IKEv2. AWS recomienda encarecidamente IKEv2 y recomienda usar IKEv1 solo cuando el dispositivo no admita IKEv2.
- **Uso de túneles según la dirección:** el tráfico de las instalaciones locales a AWS usa ambos túneles. El tráfico de AWS a las instalaciones locales prefiere un túnel y conmuta al otro si se produce un fallo en el lado de AWS, por lo que la puerta de enlace del cliente debe **permitir el enrutamiento asimétrico**. En una puerta de enlace privada virtual (VGW), se selecciona un túnel entre todas las conexiones VPN de la puerta de enlace como ruta de salida, y no se admite ECMP.
- **Enrutamiento estático frente a BGP:** elige el enrutamiento dinámico si el dispositivo admite BGP. AWS recomienda dispositivos compatibles con BGP porque las comprobaciones de actividad de BGP ayudan a conmutar al segundo túnel. Si seleccionas BGP, no puedes especificar también rutas estáticas.
- **ECMP:** las VPN de un Transit Gateway pueden agregar túneles con ECMP **solo con enrutamiento dinámico**; las VPN con enrutamiento estático no admiten ECMP.
- **Ancho de banda:** un túnel estándar transporta hasta 1,25 Gbps (hasta 140.000 PPS). Un túnel Large Bandwidth transporta hasta 5 Gbps, pero solo está disponible para VPN conectadas a un Transit Gateway o Cloud WAN; ambos túneles deben usar el mismo ajuste de ancho de banda, y no se admite Accelerated VPN.
- **Actividad:** el tiempo de espera de Dead Peer Detection es de 30 segundos o más, y la acción de tiempo de espera es `Clear` (terminar la sesión IKE, detener el túnel y borrar las rutas), `None` o `Restart`. AWS Knowledge Center indica que el tiempo de espera predeterminado de BGP para VPN es de 30 segundos.
- **Puerta de enlace del cliente detrás de NAT:** una puerta de enlace detrás de NAT usa el recorrido por NAT (NAT-T, RFC 3948), que encapsula ESP en UDP. La tabla de MTU de la sección 7 muestra que habilitar NAT-T reduce la MTU para el mismo algoritmo. Una sucursal detrás de CGNAT no puede aceptar primero una sesión entrante (consulta [Parte 5](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)), así que diseña esa sucursal para que inicie el túnel.

**En la práctica:** no informes que «hay dos túneles, así que la redundancia está resuelta». Los dos túneles hacen redundante el extremo de AWS; si comparten una sola puerta de enlace del cliente y un solo circuito de Internet, esos dos elementos son puntos únicos de fallo. Para obtener redundancia en el lado del cliente, añade una segunda puerta de enlace del cliente y una segunda conexión VPN.

### Actualización de diciembre de 2026: intercambio de claves poscuántico

Según el [anuncio del 19 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/site-to-site-vpn-post-quantum/), los túneles de Site-to-Site VPN ahora pueden usar métodos de intercambio de claves poscuánticos, que se configuran en las opciones del túnel mediante las API `CreateVpnConnection` y `ModifyVpnTunnelOptions`. No tiene coste adicional y está disponible en todas las Regiones comerciales y de AWS GovCloud (EE. UU.) donde se ofrece Site-to-Site VPN.

La [página de protección de datos de VPN](https://docs.aws.amazon.com/vpn/latest/s2svpn/data-protection.html) describe el mecanismo:

- Solo se aplica a **túneles IKEv2**. Después del intercambio inicial de Diffie-Hellman, se pueden añadir hasta siete rondas adicionales de intercambio de claves, según lo definido en RFC 9370.
- Una ronda que usa ML-KEM (NIST FIPS 203) deriva las claves del túnel tanto del intercambio Diffie-Hellman **como** del intercambio ML-KEM (intercambio híbrido de claves).
- Para habilitarlo, añade una ronda adicional de intercambio de claves para la fase 1 y la fase 2, y permite el método 35 (ML-KEM-512), 36 (ML-KEM-768) o 37 (ML-KEM-1024). Los túneles existentes no cambian hasta que configures estas opciones.

**Impacto en el diseño:** la puerta de enlace del cliente debe admitir RFC 9370 y el método elegido. Si marcas la ronda como `required` y el dispositivo no la admite, **el túnel no se establece**. En el diseño de conmutación por error de la sección 6, eso supone perder silenciosamente la ruta de respaldo: cambia un túnel o una conexión cada vez, confirma el `TunnelState` de ambos túneles después del cambio y mantén los túneles IKEv1 con sus ajustes actuales (la función no se aplica a ellos).

## 4. Direct Connect

**Definición:** Direct Connect enlaza tu red con un router de AWS en una ubicación de Direct Connect mediante un cable estándar de fibra óptica Ethernet. Creas **interfaces virtuales (VIF)** para llegar a VPC o servicios públicos de AWS, evitando que los proveedores de servicios de Internet formen parte de la ruta. El dispositivo debe admitir VLAN 802.1Q, BGP y autenticación BGP MD5.

**Tipos de conexión:**

| Tipo | Velocidad | VIF | Notas |
|---|---|---|---|
| Dedicada | 1, 10, 100, 400 Gbps | Hasta 50 VIF públicas/privadas y hasta 4 VIF de tránsito, 51 en total (no se puede aumentar) | Fibra monomodo, estándar de transceptor fijo según la velocidad del puerto |
| Alojada | Valores aprovisionados por el socio, de 50 Mbps a 25 Gbps | 1 (no se puede aumentar) | Solo los socios que cumplen los requisitos ofrecen 1 Gbps o más; 25 Gbps solo donde hay puertos de 100 Gbps. AWS limita el tráfico y descarta el exceso |

**Tipos de VIF:**

- **VIF privada:** llega a una VPC mediante IP privadas. Si se conecta directamente a una VGW, llega a una VPC de la misma Región; si se conecta a una puerta de enlace de Direct Connect, llega a VGW de distintas cuentas y Regiones.
- **VIF pública:** llega a servicios públicos de AWS mediante IP públicas. Los prefijos públicos que anuncies deben ser tuyos, y AWS filtra el tráfico entrante para comprobar que su origen sea uno de tus prefijos anunciados.
- **VIF de tránsito:** llega a Transit Gateways asociados a una puerta de enlace de Direct Connect, en cualquier conexión dedicada o alojada y a cualquier velocidad.

**Puerta de enlace de Direct Connect:** recurso global asociado a VGW, Transit Gateways o una red central de Cloud WAN. AWS la describe como un **conjunto distribuido de reflectores de rutas BGP** que opera fuera de la ruta del tráfico de datos, por lo que no crea un punto único de fallo. Al igual que el reflector de rutas del cuaderno 02, refleja rutas y no transporta paquetes. Una puerta de enlace admite hasta 20 VGW, 6 Transit Gateways y 30 VIF privadas o de tránsito.

**Límites de rutas:** estos pueden provocar interrupciones directamente, así que inclúyelos en la tabla de diseño.

- En el sentido de las instalaciones locales a AWS, por una VIF privada o de tránsito, una sesión BGP acepta de forma predeterminada 100 rutas para IPv4 y 100 para IPv6; los controles de prefijos permiten aumentar el límite a 1.000 de cada tipo. **Si se anuncian más rutas que las asignadas, la sesión BGP pasa al estado inactivo y se informa como DOWN.**
- Una sesión BGP de VIF pública acepta 1.000 rutas.
- En el sentido de AWS a las instalaciones locales por una VIF de tránsito, cada Transit Gateway anuncia hasta 200 prefijos combinados de IPv4 e IPv6.

**Prefijos permitidos:** para una asociación con Transit Gateway, la puerta de enlace de Direct Connect anuncia **exactamente** los prefijos permitidos que introduzcas. Si el CIDR de la VPC es `10.20.0.0/16` y el prefijo permitido es `10.0.0.0/8`, las instalaciones locales reciben solo `10.0.0.0/8`. En cambio, para una asociación con VGW, los prefijos permitidos actúan como filtro que deja pasar los CIDR iguales o más pequeños. La trampa de la sección 6 empieza aquí.

<a id="dx-lag"></a>

**LAG:** un grupo de agregación de enlaces usa LACP para agrupar varias conexiones en un único punto de conexión de Direct Connect y formar una conexión lógica. Reglas:

- Todas las conexiones deben ser dedicadas y usar el mismo ancho de banda.
- Un LAG admite hasta 4 conexiones por debajo de 100 Gbps, o hasta 2 conexiones de 100 o 400 Gbps.
- Todas las conexiones deben terminar en el mismo punto de conexión de Direct Connect; no se admite un LAG multichasis (MLAG).
- Todas las conexiones funcionan en modo activo/activo. Un LAG tiene un atributo de enlaces mínimos (0 de forma predeterminada); si se configura, todo el LAG se desactiva cuando quedan operativas menos conexiones, lo que evita sobrecargar las conexiones que siguen activas.

Un LAG añade **capacidad**, pero termina en el mismo dispositivo y en la misma ubicación, y no sobrevive a un fallo de ubicación. Como se indicaba en la Parte 5, un solo flujo no puede superar el ancho de banda de un enlace miembro. Diseña la redundancia de ubicación con los modelos de Resiliency Toolkit: **Resiliencia máxima** apunta a un SLA del 99,99 % y **Resiliencia alta** al 99,9 %, en ambos casos solo si se cumplen todos los requisitos del SLA de Direct Connect; **Desarrollo y pruebas** distribuye las conexiones entre dispositivos distintos de una misma ubicación.

**MACsec:** compatible con conexiones **dedicadas** de 10, 100 y 400 Gbps en ubicaciones seleccionadas; no está disponible en conexiones dedicadas de 1 Gbps ni en ninguna conexión alojada. Es cifrado L2 salto a salto, por lo que el dispositivo necesita adyacencia L2 directa con el dispositivo de AWS, y cualquier tramo de última milla debe ser transparente para L2. Solo se admiten claves de 256 bits, y las conexiones de 100/400 Gbps requieren numeración extendida de paquetes (XPN). En un LAG se usa una sola clave MACsec para todos los enlaces en todo momento.

### Actualización de diciembre de 2026: AWS Interconnect, última milla y multicloud

**Interconnect - last mile** es una conexión privada administrada entre un centro de datos, una sucursal o una instalación de coubicación y AWS. Se solicita desde la consola de AWS o el portal del socio, sin pedir conexiones cruzadas ni configurar routers. Según el [anuncio de disponibilidad general de Megaport del 4 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/interconnect-last-mile-ga-megaport/) y el [anuncio de disponibilidad general de AT&T del 30 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/interconnect-last-mile-ga-att/):

- De forma predeterminada, cada conexión se aprovisiona en **dos ubicaciones físicamente diversas con cuatro enlaces redundantes**, con un SLA de disponibilidad del 99,99 % **hasta el puerto de Direct Connect** y mantenimiento sin tiempo de inactividad.
- El tráfico entre AWS y los dispositivos del borde del socio se cifra con MACsec de forma predeterminada.
- El ancho de banda se puede ampliar bajo demanda, desde 1 Gbps hasta 100 Gbps, en la consola.
- En las publicaciones de vista previa ([Megaport, 22 de octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-announces-AWS-interconnect-last-mile-megaport-preview/); [Equinix, 4 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/interconnect-last-mile-preview-equinix/)), se eligen una Región, un ancho de banda y una **puerta de enlace de Direct Connect**. AWS y el socio aprovisionan la capacidad con antelación, y configuran el emparejamiento BGP, las VLAN y los ASN por ti.

| Socio | Estado según la publicación más reciente | Áreas metropolitanas mencionadas por AWS |
|---|---|---|
| Lumen | Disponibilidad general | Nueva York y, después, Virginia del Norte ([5 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/interconnect-last-mile-northern-virginia/)) |
| AT&T | Disponibilidad general (30 de noviembre de 2026) | Virginia del Norte; se anunció San José para finales de diciembre de 2026 |
| Megaport | Disponibilidad general (4 de diciembre de 2026) | San José y Virginia del Norte |
| Equinix | Vista previa: conexiones de 1 Gbps sin coste | San José (a US West (N. California)) y Virginia del Norte (a US East (N. Virginia)) |

Todas las áreas metropolitanas mencionadas están en Estados Unidos, por lo que **no se indica ninguna de Asia-Pacífico**. El alcance de las Regiones es otra cuestión: Lumen indica que sus conexiones de Virginia del Norte llegan a todas las Regiones públicas de AWS, excepto las de China, además de a las Local Zones; la vista previa de Equinix se limita a US West (N. California) y US East (N. Virginia); las otras publicaciones mencionan áreas metropolitanas, pero no especifican a qué Regiones puede llegar una conexión. Como la conexión termina en una puerta de enlace de Direct Connect, sigue aplicando las reglas de prefijos permitidos y Transit Gateway de este capítulo. Las publicaciones no especifican cómo se exponen BFD y las comunidades BGP de la sección 6 en estas conexiones, por lo que no están verificadas aquí.

**Interconnect - multicloud** aprovisiona conexiones privadas desde AWS a otros proveedores de nube. Según el [anuncio del 17 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-announces-AWS-interconnect-multicloud-azure-ga/), ahora está disponible de forma general con Microsoft Azure, además de Google Cloud y Oracle Cloud Infrastructure. Con Azure solo está disponible en US East (N. Virginia), Asia Pacific (Sydney) y Europe (Frankfurt); **Asia Pacific (Seoul) no aparece en la lista**.

## 5. Transit Gateway

**Definición:** un Transit Gateway es un router virtual regional para el tráfico entre VPC y redes locales. Una conexión es tanto un origen como un destino de paquetes; se pueden conectar VPC, conexiones VPN, concentradores VPN, puertas de enlace de Direct Connect, conexiones Connect, conexiones de emparejamiento y conexiones de funciones de red (AWS Network Firewall o un servicio de punto de conexión de Gateway Load Balancer; consulta la actualización al final de esta sección).

**Reglas de las tablas de rutas:**

- Una conexión está **asociada a una** tabla de rutas (o, en su lugar, a una tabla de políticas; consulta la actualización más abajo) y puede **propagarse a muchas**. No se pueden filtrar las rutas propagadas.
- Una VPN con enrutamiento dinámico anuncia al cliente los prefijos de su tabla de rutas asociada mediante BGP. Una conexión de puerta de enlace de Direct Connect anuncia sus prefijos permitidos.
- Para un mismo destino, una ruta estática tiene prioridad sobre una ruta propagada, y la ruta propagada no aparece en la tabla.
- Transit Gateway muestra solo la ruta preferida. Cuando la misma ruta llega por DX y VPN, la tabla muestra la ruta de DX; la ruta de VPN solo aparece cuando deja de anunciarse la ruta de DX.
- Las conexiones de emparejamiento solo admiten rutas estáticas.

**Orden de evaluación de rutas:** primero gana la ruta más específica. Para un mismo CIDR procedente de distintos tipos de conexión, la prioridad es:

1. Rutas estáticas (por ejemplo, rutas estáticas de Site-to-Site VPN)
2. Rutas del sistema (para NAT 1:1)
3. Rutas referenciadas por listas de prefijos
4. Rutas propagadas desde VPC
5. Rutas propagadas desde puertas de enlace de Direct Connect
6. Rutas propagadas desde Transit Gateway Connect
7. Rutas de Site-to-Site VPN propagadas por Direct Connect privado
8. Rutas propagadas desde Site-to-Site VPN
9. Rutas propagadas desde concentradores de Site-to-Site VPN
10. Rutas propagadas desde Client VPN
11. Rutas propagadas desde el emparejamiento de Transit Gateway (Cloud WAN)

Los atributos BGP se comparan solo para el mismo CIDR procedente del **mismo tipo de conexión**: primero el AS_PATH más corto, luego el MED más bajo y, cuando es compatible, eBGP antes que iBGP. A las rutas anunciadas sin MED se les asigna un valor predeterminado de 0 en las conexiones de Direct Connect y de 100 en las conexiones VPN y Connect. No se admite ECMP entre distintos tipos de conexión (por ejemplo, VPN y VPC); en su lugar, el orden de evaluación anterior selecciona una ruta.

**MTU y ancho de banda:** el tráfico entre VPC, Direct Connect, Connect y conexiones de emparejamiento tiene una MTU de 8500 bytes; el tráfico por VPN tiene una MTU de 1500. Transit Gateway aplica ajuste de MSS a todos los paquetes. Path MTU Discovery solo se admite para el tráfico que entra por conexiones VPC y Connect, no por VPN, Direct Connect ni conexiones de emparejamiento. El ancho de banda de una conexión VPC y el de una puerta de enlace de Direct Connect es de hasta 100 Gbps por dirección y por zona de disponibilidad.

<a id="tgw-2026-updates"></a>

### Actualización de diciembre de 2026: tablas de políticas, NAT 1:1 y conexiones de funciones de red

**Enrutamiento basado en políticas (PBR).** Según el [anuncio del 30 de julio de 2026](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-transit-gateway-policy-based-routing/), PBR pasó a estar disponible de forma general en todas las Regiones comerciales donde está disponible Transit Gateway, y el [anuncio del 14 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-transit-gateway-policy-based-routing/) lo amplía a AWS GovCloud (US-East) y AWS GovCloud (US-West). No tiene cargos adicionales a las tarifas estándar de Transit Gateway. Según las páginas sobre [conceptos de tablas de políticas](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-policy-tables-concepts.html) y [limitaciones](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-policy-tables-limitations.html):

- Una conexión se asocia a **una tabla de políticas o una tabla de rutas, pero no a ambas**.
- Una regla de política coincide con cualquier combinación de CIDR de origen, CIDR de destino, protocolo, puerto de origen y puerto de destino (un campo omitido coincide con cualquier valor; los rangos de puertos solo se aplican a TCP `6` y UDP `17`) y designa una **tabla de rutas de destino**. Las reglas del cliente (números del 1 al 50.000) se evalúan en orden ascendente y **gana la primera coincidencia**; las entradas administradas por el sistema, como el aislamiento de segmentos de Cloud WAN en conexiones de emparejamiento, que aparecen con el número de regla `*`, se evalúan antes.
- **Si ninguna regla coincide, el paquete se descarta** (denegación implícita). Añade una regla general con un número alto cuando el tráfico que no coincide deba seguir llegando a una tabla de rutas.

PBR no sustituye el orden de evaluación anterior; elige **qué tabla de rutas** lo aplica. La tabla seleccionada sigue reenviando según el prefijo más largo y el orden de tipos de conexión.

**Trampa para el diseño de conmutación por error de la sección 6:** asociar una tabla de políticas a una conexión de **Site-to-Site VPN o Connect** detiene **todos los anuncios de rutas BGP** a ese par. Las conexiones de puerta de enlace de Direct Connect siguen anunciando sus prefijos permitidos. Mantén la VPN de respaldo asociada a una tabla de rutas, como en la arquitectura de referencia de la [publicación del blog de redes de AWS](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-policy-based-routing-for-aws-transit-gateway/). Esa misma publicación añade dos reglas operativas: escribe una regla de retorno para cada regla de ida, para que las respuestas vuelvan a través del mismo firewall con estado, y ten en cuenta que las reglas de protocolo o puerto quizá no se apliquen a los paquetes fragmentados.

**NAT 1:1.** Según el [anuncio del 23 de octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-transit-gateway-cloud-wan-1-1-nat/), Transit Gateway y Cloud WAN traducen las direcciones en la propia conexión, mediante la integración regional con una puerta de enlace NAT privada, en todas las Regiones comerciales donde operan; los precios se indican en la página de precios de Amazon VPC. La [página de NAT 1:1](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat.html) lo define así:

- Una regla asigna un CIDR original de **una conexión** a un CIDR NAT con la **misma longitud de prefijo**; se conservan los bits de host (`10.0.0.5` pasa a ser `100.64.1.5`) y los puertos no cambian.
- La traducción es **sin estado** y funciona en ambos sentidos, por lo que cualquiera de los dos lados puede iniciar conexiones. Solo admite **IPv4**; IPv6 pasa sin traducirse.
- Se admite en conexiones VPC, de puerta de enlace de Direct Connect, Site-to-Site VPN, Connect, emparejamiento y concentrador VPN; no se admite en conexiones de emparejamiento de Cloud WAN, conexiones de tablas de rutas, conexiones de funciones de red ni Client VPN. No se puede habilitar NAT en una conexión VPC que tenga habilitado el **modo de dispositivo**, y una conexión Connect y su conexión de transporte no pueden tener NAT habilitado simultáneamente.
- Para dos CIDR idénticos, traduce **ambos** lados; traducir solo uno falla porque la VPC sin traducir entrega las respuestas localmente a su propio CIDR.

Las «rutas del sistema (para NAT 1:1)» del paso 2 del orden de evaluación son estas rutas NAT. Según la [página sobre el comportamiento del enrutamiento](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat-routing.html), en una puerta de enlace de Direct Connect o una conexión VPN BGP con `NatSystemRouteSupport` establecido en `enable` (el valor predeterminado), la ruta del sistema para un CIDR NAT permanece activa solo mientras tu red anuncia una ruta que se superpone al CIDR original; de lo contrario, se convierte en una **ruta negra**. Las reglas son específicas de cada conexión, así que una traducción en la conexión de la puerta de enlace DX no sigue el tráfico cuando pasa a la VPN de respaldo: configura reglas coincidentes en ambas rutas, o la ruta de conmutación por error transportará direcciones distintas. AWS también señala que hay una breve pérdida de tráfico mientras cambian las reglas NAT, así que programa los cambios durante una ventana de mantenimiento.

**Conexiones de funciones de red de tipo Gateway Load Balancer.** Según el [anuncio del 17 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/transit-gateway-gwlb-integration/), un Transit Gateway puede conectarse directamente a un servicio de punto de conexión de Gateway Load Balancer (incluso en otra cuenta). Transit Gateway crea y administra un punto de conexión de GWLB en cada zona de disponibilidad que selecciones (hasta 16, según la [guía de conexiones](https://docs.aws.amazon.com/vpc/latest/tgw/manage-nf-attachment-gwlb.html)), por lo que la VPC de inspección no necesita subredes de puntos de conexión ni tablas de rutas propias. Las [conexiones de funciones de red](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nf-fw.html) admiten asociación con tablas de rutas y **solo rutas estáticas**, sin propagación. Un [anuncio complementario](https://aws.amazon.com/about-aws/whats-new/2026/11/transit-gateway-firewall-context-sharing/) añade el uso compartido de contexto: Transit Gateway incorpora en el tráfico enviado al firewall la conexión de origen, la VPC, la subred y los grupos de seguridad. Ambas funciones están disponibles en todas las Regiones comerciales donde operan los servicios, excepto Middle East (Bahrain) y Middle East (UAE), además de las Regiones de GovCloud (EE. UU.). El diseño de las rutas de inspección y sus límites se trata en [Inspección GWLB y GENEVE](../../security/16-gwlb-geneve-inspection.md#tgw-network-function-attachment); este capítulo solo registra la conexión como otro tipo en las tablas de rutas.

### Actualización de diciembre de 2026: Cloud WAN y resiliencia entre Regiones

- **Comunidades BGP en conexiones de Direct Connect** ([12 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/cloud-wan-bgp-community-directconnect/)): antes, la política de enrutamiento de Cloud WAN solo evaluaba las comunidades BGP en conexiones Site-to-Site VPN y Connect. Ahora también las evalúa en las conexiones de Direct Connect, de modo que puedes etiquetar rutas en las instalaciones locales, filtrarlas o darles preferencia dentro de Cloud WAN (por ejemplo, producción frente a recuperación ante desastres) y propagar las comunidades de vuelta por Direct Connect. Estas coincidencias de políticas de Cloud WAN son distintas de las comunidades de preferencia local `7224:7xxx` que Direct Connect respeta por sí mismo en la sección 6.
- **Flow Logs** ([11 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-cloud-wan-flow-logs/)): se pueden habilitar VPC Flow Logs para toda una red central, un borde de red central o conexiones individuales. Los registros incluyen direcciones, puertos, protocolo, volumen de tráfico y contadores de pérdida de paquetes, además de metadatos de Cloud WAN (segmento, Región, saltos de inserción de servicios y conexión), y se entregan a CloudWatch Logs, S3 o Data Firehose. Cloud WAN no añade cargos; se aplican los cargos del destino.
- **Ejecución de prueba de políticas** ([2 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-cloud-wan-policy-dry-run/)): compara las rutas que produciría una nueva versión de una política de red central con las rutas vigentes en cada segmento, grupo de funciones de red y ubicación de borde; marca cada ruta como añadida, eliminada, modificada o sin modificar, y señala las rutas superpuestas. Es de solo lectura y no bloquea la implementación, así que adjunta su resultado a una revisión de cambios en vez de tratarlo como un control de aprobación.
- **Multipath Resilience** ([17 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-tgw-cloudwan-99999-sla/)): para el emparejamiento de VPC entre Regiones, las conexiones de emparejamiento de Transit Gateway entre Regiones y el tráfico de Cloud WAN entre Regiones, la red envía copias de cada paquete por rutas físicamente diversas y entrega la primera copia que llega, con el respaldo de un SLA de disponibilidad del 99,999 %. Está disponible de forma general en US East (N. Virginia), US East (Ohio), US West (N. California), US West (Oregon) y Europe (Ireland); **Asia Pacific (Seoul) no aparece en la lista**. La publicación limita la función a esas rutas de la red troncal de AWS y no menciona tramos de Direct Connect ni VPN, así que mantén los SLA híbridos de la sección 4 en filas separadas.

<a id="failover-design"></a>

## 6. Diseño de conmutación por error: DX principal, VPN de respaldo

Lee esta sección **por dirección**. La política de **tu router** elige la ruta de las instalaciones locales a AWS; el **orden de evaluación de AWS** elige la ruta de AWS a las instalaciones locales. Si cambias un solo lado, las rutas serán asimétricas y un firewall con estado podría descartar las respuestas.

![Animación de conmutación por error híbrida. ① El router local (AS 65010, 10.10.0.0/16) aprende dos rutas BGP a la VPC 10.20.0.0/16, una por DX y otra por VPN; elige la ruta de DX con LOCAL_PREF 200 y envía un paquete a 10.20.1.10 por la VLAN 802.1Q 101 de la conexión DX (VIF de tránsito). ② Después de la ubicación de DX, el paquete llega a Transit Gateway con su destino intacto, y la tabla de rutas de TGW lo reenvía a la conexión de la VPC. La puerta de enlace de DX solo refleja rutas BGP y no forma parte de la ruta de datos. ③ Se corta el enlace de DX. Cuando BFD no recibe tres respuestas a intervalos de 300 ms, la sesión BGP se desactiva, las rutas de DX se retiran en ambos lados y la mejor ruta local cambia al túnel VPN con LOCAL_PREF 100. ④ El siguiente paquete toma la ruta VPN: IPsec añade ESP y una cabecera IP externa (origen 203.0.113.10, destino 198.51.100.10) y el paquete cruza Internet. ⑤ En la conexión VPN de Transit Gateway se elimina ESP y el paquete original dirigido a 10.20.1.10 se reenvía a la VPC. El tráfico de retorno también usa la ruta propagada por VPN porque la ruta de DX ya no está.](../../.gitbook/assets/en-networking-expert-07-wan-hybrid-connectivity-anim-0.svg)

### De AWS a las instalaciones locales: la ruta que elige AWS

**En un Transit Gateway**, se aplica tal cual el orden de evaluación de la sección 5:

1. **Primero, el prefijo más largo.** Si las instalaciones locales anuncian `10.10.1.0/24` por VPN y `10.10.0.0/16` por DX, el tráfico a `10.10.1.0/24` va por VPN. Para mantener DX como ruta principal, anuncia **prefijos idénticos** por ambas rutas.
2. **Para el mismo CIDR, el tipo de conexión prevalece sobre AS_PATH.** Las rutas propagadas por una puerta de enlace DX siempre tienen prioridad sobre las rutas propagadas por VPN, por lo que anteponer AS_PATH a los anuncios de VPN no cambia la elección entre DX y VPN. En cambio, una **ruta estática** en la VPN tiene prioridad sobre la ruta propagada por DX y hace que la VPN pase silenciosamente a ser la ruta principal. Configura la VPN de respaldo con BGP.
3. **Los atributos BGP solo se comparan dentro de un mismo tipo**, por ejemplo, entre varias VIF de DX o varias conexiones VPN.

**En una VGW**, la lista es distinta: para el mismo prefijo, las rutas BGP de Direct Connect tienen prioridad sobre las rutas estáticas de VPN, que a su vez tienen prioridad sobre las rutas BGP de VPN; entre rutas BGP de VPN gana el AS_PATH más corto y, después, el MED más bajo cuando el primer AS coincide. No combines las dos listas.

**Entre varias VIF de DX**, AWS compara las rutas de VIF privadas y de tránsito en este orden:

| Orden | Criterio | Uso en los diseños |
|---|---|---|
| 1 | Prefijo más largo | Expresar activo/pasivo mediante rutas más específicas |
| 2 | Comunidad de preferencia local | `7224:7300` (alta), `7224:7200` (media), `7224:7100` (baja); comunidades estándar, evaluadas antes que AS_PATH. Las comunidades extendidas, como los destinos de rutas, no se evalúan para determinar la preferencia y podrían eliminarse |
| 3 | Longitud de AS_PATH | Anteponer AS cuando el prefijo y la preferencia local sean iguales |
| 4 | MED | Prioridad más baja; AWS no recomienda depender de él |
| Empate | ECMP | Las VIF con la misma longitud de AS_PATH y los mismos atributos distribuyen la carga |

Si no se usan comunidades, AWS prefiere las ubicaciones de Direct Connect **asociadas a esa Región**. Para el modo activo/activo, aplica la misma comunidad (por ejemplo, `7224:7200`) a todas las VIF; para activo/pasivo, aplica `7224:7300` a la VIF principal y `7224:7100` a la de respaldo. Estas comunidades establecen la preferencia para el tráfico **de retorno** a las instalaciones locales.

**Prevención de bucles:** AWS considera un bucle cualquier ruta cuyo AS_PATH contenga dos o más veces el ASN de Direct Connect `7224` y no la instala. Esto ocurre cuando se vuelven a anunciar por otra VIF las rutas aprendidas de AWS a través de una VIF; filtra las rutas aprendidas de AWS para que no se vuelvan a anunciar a AWS.

### De las instalaciones locales a AWS: la ruta que elige tu router

AWS anuncia la misma ruta de VPC por DX (los prefijos permitidos) y por VPN (las rutas de la tabla de rutas de TGW). Tu router las compara según las reglas de selección BGP del cuaderno 02, así que un LOCAL_PREF más alto para las rutas aprendidas por DX hace que DX sea la ruta principal. Los valores LOCAL_PREF 200/100 de la animación representan esa política.

**La trampa de los prefijos permitidos:** si el prefijo permitido se resume como `10.0.0.0/8` mientras la VPN anuncia `10.20.0.0/16` desde la tabla de rutas de TGW, tu router elige el **prefijo más largo de VPN**. LOCAL_PREF solo compara rutas para el mismo prefijo y no puede resolverlo. Iguala la longitud del prefijo permitido a la del lado de VPN, o resume de la misma manera en tu router las rutas aprendidas por VPN.

### Presupuesto de tiempo de detección

| Mecanismo | Valor | Naturaleza de la fuente |
|---|---|---|
| BFD en DX | BFD asíncrono se habilita automáticamente en el lado de AWS, pero solo surte efecto cuando se configura en el router; intervalo mínimo de 300 ms, multiplicador 3 | Preguntas frecuentes y guía de usuario de Direct Connect |
| BGP de DX sin BFD | La sesión se interrumpe tras un tiempo de espera de 90 segundos sin mensajes keepalive | AWS Knowledge Center |
| BGP de VPN | Tiempo de espera predeterminado de 30 segundos | AWS Knowledge Center |
| DPD de VPN | 30 segundos o más; acción de tiempo de espera `Clear`, `None` o `Restart` | Guía de usuario de VPN |

Cuando BFD detecta un fallo, la relación de vecindad BGP se interrumpe rápidamente en vez de esperar a que venza el tiempo de espera. Según RFC 5880, el tiempo de detección de BFD es el multiplicador remoto por el intervalo negociado, así que 300 ms × 3 equivalen aproximadamente a 0,9 segundos. Sin embargo, **el tiempo de detección no es el tiempo de recuperación**. La recuperación también incluye la retirada y propagación de rutas, la programación de FIB en ambos routers y la conmutación en la dirección inversa; AWS no publica valores fijos para esos procesos. En un documento de diseño, cita los valores de detección y marca el resto como **suposiciones hasta medirlo**, usando los puntos de medición del cuaderno 02 (momento de la acción, primer cambio, cambio de FIB, recuperación sostenida).

### Actualización de diciembre de 2026: comunidades BGP para señalizar mantenimiento

Según el [anuncio del 9 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/direct-connect-maintenance-bgp/), Direct Connect ahora añade dos comunidades BGP a las rutas de los puntos de conexión que están en mantenimiento: `7224:2200` y la comunidad conocida RFC 8326 GRACEFUL_SHUTDOWN (`65535:0`). Esto indica explícitamente que se debe conmutar el tráfico antes de retirar las rutas. Se sigue anteponiendo AS_PATH antes del mantenimiento, pero anteponer AS_PATH por sí solo no siempre bastaba para desviar el tráfico, en particular cuando los clientes usan longitudes distintas de anteposición de AS_PATH en sus propias redes. Una política del router que identifique estas comunidades y reduzca la preferencia de esas rutas amplía el diseño de conmutación por error anterior para incluir el mantenimiento planificado.

### Actualización de diciembre de 2026: conmutación por error DNS y resolución a través de rutas híbridas

BGP mueve paquetes entre rutas; DNS mueve clientes entre puntos de conexión. Dos cambios de Route 53 añaden esta segunda capa a los diseños híbridos:

- **Comprobaciones de estado de puntos de conexión privados** ([19 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/route-53-private-endpoint-health-checks/)): Route 53 puede comprobar el estado de destinos privados por dirección IP, dominio o puerto mediante HTTP, HTTPS o TCP, incluidos los puntos de conexión locales a los que se puede llegar desde la VPC por Direct Connect o Site-to-Site VPN, y usar el resultado en los registros de zonas alojadas privadas. Así, la conmutación por error ya no requiere un bucle de alarma de CloudWatch y Lambda. AWS afirma que la detección y la conmutación por error de DNS están diseñadas para completarse en segundos en vez de minutos, pero la publicación no indica un valor fijo; inclúyelo en el presupuesto de tiempo anterior como una **suposición hasta medirlo**. Disponible en todas las Regiones comerciales.
- **Global Resolver mediante Cloud WAN** ([17 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/route-53-global-resolver-cloud-wan/)): los clientes locales reenvían consultas DNS a direcciones anycast enrutables de forma privada (IPv4 o IPv6, elegidas para que no entren en conflicto con las direcciones de Cloud WAN) a través de conexiones existentes de Direct Connect o VPN, con conmutación por error automática entre las dos o más Regiones que habilites. Las vistas de DNS seleccionan qué zonas alojadas privadas y reglas de DNS Firewall se aplican a cada segmento de Cloud WAN. Disponible donde estén disponibles tanto Global Resolver como Cloud WAN.

**Comprobación de diseño:** si una comprobación de estado DNS y una conmutación por error BGP reaccionan al mismo fallo, registra ambas en la tabla de escenarios y comprueba que sean coherentes. Una respuesta DNS que envía a los clientes al sitio de recuperación ante desastres mientras BGP sigue prefiriendo la ruta principal (o viceversa) constituye por sí misma un fallo asimétrico.

## 7. MTU y MSS en los túneles

| Segmento | MTU | Notas |
|---|---|---|
| Site-to-Site VPN | Hasta 1446 bytes, MSS 1406 | No admite tramas jumbo ni Path MTU Discovery; el valor es menor con algunos algoritmos y NAT-T |
| VIF privada | 1500 o 9001 | Tramas de capa de enlace de 1522 o 9023 bytes |
| VIF de tránsito | 1500 o 8500 | Las tramas jumbo en Transit Gateway solo admiten 8500 |
| Transit Gateway | 8500 entre VPC, DX, Connect y emparejamiento; 1500 por VPN | Ajuste de MSS en todos los paquetes; PMTUD solo para tráfico entrante por VPC y Connect |

Por ejemplo, los valores de MTU/MSS de VPN que recomienda AWS (MSS IPv4):

| Cifrado | Integridad | NAT-T | MTU | MSS |
|---|---|---|---|---|
| AES-GCM-16 | N/A | deshabilitado | 1446 | 1406 |
| AES-GCM-16 | N/A | habilitado | 1438 | 1398 |
| AES-CBC | SHA1/SHA2-256 | deshabilitado | 1438 | 1398 |
| AES-CBC | SHA2-512 | habilitado | 1406 | 1366 |

**Comportamiento:**

- AWS recomienda que la puerta de enlace del cliente fragmente los paquetes **antes del cifrado**. La VPN vuelve a ensamblar los fragmentos antes de reenviarlos, así que comprueba también que el paquete reensamblado quepa en el siguiente segmento (por ejemplo, Direct Connect).
- Cambiar una VIF a una MTU jumbo puede actualizar la conexión subyacente e interrumpir todas sus VIF hasta 30 segundos; realiza el cambio durante una ventana de mantenimiento.
- Si dos VIF privadas anuncian la misma ruta con MTU distintas, o si una Site-to-Site VPN anuncia la misma ruta, se usa una MTU de 1500.

**Punto de diseño:** en un diseño de conmutación por error, **la MTU que importa es la de la ruta de respaldo**. Una conexión TCP establecida por DX con un MSS grande que pasa a VPN puede perder, sin aviso, sus paquetes grandes con el bit DF establecido en segmentos que no admiten PMTUD. En este ejercicio, compara dos opciones: limitar en el router el MSS de los flujos híbridos al valor de VPN para el algoritmo elegido, o mantener la VIF en 1500 mientras VPN sea la ruta de respaldo.

## 8. Compensaciones entre ancho de banda, latencia y coste

| Conexión | Ancho de banda (límite oficial) | Latencia y calidad | Unidad de redundancia | Elementos de coste |
|---|---|---|---|---|
| DX dedicada | 1/10/100/400 Gbps, agrupados con LAG | Ruta dedicada que evita a los proveedores de servicios de Internet | Conexión, dispositivo y ubicación (modelos de Resiliency Toolkit) | Horas de puerto, transferencia de datos salientes |
| DX alojada | De 50 Mbps a 25 Gbps | Cruza la red del socio; AWS limita el tráfico a la velocidad contratada | Por conexión alojada, red del socio | Los mismos elementos de AWS y los cargos del socio |
| Túnel VPN estándar | Hasta 1,25 Gbps, 140.000 PPS por túnel | Ruta por Internet, con mejor esfuerzo | Dos túneles (lado de AWS); la puerta de enlace del cliente y el circuito son elementos aparte | Horas de conexión, transferencia de datos salientes, IPv4 pública por túnel |
| Túnel VPN Large Bandwidth | Hasta 5 Gbps por túnel (solo TGW y Cloud WAN) | Como el estándar; mismo límite de MTU | Igual que arriba | Precio por hora de conexión específico |
| ECMP de VPN en TGW | Suma de varios túneles con enrutamiento dinámico | Distribución por flujo; el ancho de banda de un flujo está limitado al de un túnel | Por túnel y conexión | Cargos de VPN y horas de conexión de TGW y procesamiento por GB |
| Connect (SD-WAN) | 5 Gbps por par, 4 pares por conexión | Sigue la infraestructura de transporte subyacente (VPC o DX) | Por par y conexión | Horas de conexión de TGW y procesamiento de la conexión de transporte |

Transit Gateway cobra por hora de conexión y por GB de datos procesados desde conexiones VPC, Direct Connect y VPN. Los precios unitarios varían con el tiempo y según la Región, así que el diseño solo registra **elementos de coste**; calcula los importes a partir de las páginas de precios el día que los consultes.

## 9. Ejercicio de diseño: dos sitios y una Región

Es una verificación documental que no crea recursos. Etiqueta los resultados como **revisión de diseño**.

**Datos de entrada:**

| Ubicación | Direcciones y ASN | Conectividad |
|---|---|---|
| Sitio A (centro de datos de la sede central) | `10.10.0.0/16`, AS 65010 | Una conexión dedicada de 10 Gbps en cada una de dos ubicaciones distintas de DX (DX-1, DX-2), una VIF de tránsito en cada una; un circuito de Internet con una puerta de enlace del cliente |
| Sitio B (sucursal) | `10.30.0.0/16`, AS 65030 | Dos circuitos de Internet de distintos operadores, una puerta de enlace del cliente y una conexión VPN por circuito; sin DX |
| Región | VPC `10.20.0.0/16`, un Transit Gateway (ASN de ejemplo de Amazon 64512), una puerta de enlace de Direct Connect (ASN de ejemplo 64513) | La puerta de enlace de DX y las tres VPN se conectan al mismo TGW |

El tráfico entre los sitios A y B usa el servicio MPLS existente y queda fuera del alcance. Supón que todas las VPN usan BGP, IKEv2 y AES-GCM con NAT-T deshabilitado.

**Objetivos de nivel de servicio:** son metas de diseño del alumno, no SLA de AWS.

- Sitio A → VPC: mantener al menos 5 Gbps ante el fallo de cualquier conexión, dispositivo o ubicación de DX, y aspirar a recuperar la ruta de datos en ambos sentidos en un plazo de 5 segundos desde la detección del fallo. Si fallan ambas conexiones de DX, se acepta el funcionamiento degradado por VPN.
- Sitio B → VPC: mantener la conexión ante el fallo de un circuito o de una puerta de enlace del cliente; se acepta una conmutación dentro del tiempo de espera de BGP.

**Tareas:**

1. **Tabla de anuncios:** para cada ruta, registra quién anuncia qué prefijos: los prefijos permitidos de la puerta de enlace de DX, las rutas de la tabla de rutas de TGW que recibe cada VPN y lo que anuncian los sitios A y B a AWS. Compáralo con las cuotas (100 de forma predeterminada por sesión BGP de DX, 200 por TGW).
2. **Tabla de políticas:** establece el LOCAL_PREF del sitio A (DX-1, DX-2, VPN), las comunidades de preferencia local de las VIF de DX y las asociaciones y propagaciones de la tabla de rutas de TGW. Decide si las dos conexiones DX funcionarán en modo activo/activo o activo/pasivo según el objetivo de 5 Gbps.
3. **Predicción de rutas:** para cada escenario, registra las rutas Sitio A → VPC, VPC → Sitio A, Sitio B → VPC y VPC → Sitio B, indicando **el paso de la regla** que determina cada una (por ejemplo, «paso 5 del orden de evaluación de TGW, propagada por la puerta de enlace de DX»).
4. **Presupuesto de tiempo:** para cada escenario, registra el mecanismo de detección y su valor, enumera los elementos que mantienes como suposiciones hasta medirlos y determina si se cumple el objetivo.
5. **Decisión sobre MTU:** elige la MTU de la VIF de tránsito y el límite de MSS del sitio A, e indica el motivo.

| Escenario | Sitio A → VPC | VPC → Sitio A | Regla aplicada | Detección | Ancho de banda restante | Veredicto |
|---|---|---|---|---|---|---|
| Estado normal | | | | | | |
| Falla la conexión DX-1 | | | | | | |
| Falla por completo la ubicación 1 de DX | | | | | | |
| Fallan tanto DX-1 como DX-2 | | | | | | |
| Falla DX-1 y BFD no está configurado en el router del sitio A | | | | | | |
| Falla un circuito del sitio B | | | | | | |
| Se recupera DX-1 | | | | | | |

**Criterios de revisión:** cada celda debe citar al menos una regla de los documentos de referencia. Comprueba lo siguiente:

- ¿Explicaste por qué VPC → Sitio A usa DX en condiciones normales, citando el orden de evaluación de TGW, y no diciendo que «DX es más rápido»?
- ¿Evitaste las rutas estáticas en la VPN? Si usaste una, ¿comprobaste que la VPN gana incluso en condiciones normales?
- ¿Tienen la misma longitud los prefijos permitidos y los anunciados por la VPN? Si no, ¿en qué dirección se desvía tráfico hacia la VPN?
- ¿Comprobaste que el escenario sin BFD no cumple el objetivo de 5 segundos (90 segundos de tiempo de espera de BGP)?
- Cuando ambas conexiones DX están caídas, ¿registraste que el ancho de banda se reduce a los límites de VPN (1,25 Gbps por túnel estándar, suma de túneles con ECMP) y que un solo flujo no puede superar el ancho de banda de un túnel?
- ¿Calculaste el tamaño de la MTU a partir de la ruta de respaldo?

## 10. Observación del fallo y la recuperación

Sin un entorno real, esta sección sirve para practicar cómo decidir **qué pruebas permitirían confirmar cada veredicto**. Si más adelante puedes reproducir un escenario en un entorno existente y aprobado, recopila estas pruebas.

| Capa | Qué observar | Qué no demuestra por sí sola esa evidencia |
|---|---|---|
| Tabla BGP del router | Ambas rutas posibles, LOCAL_PREF, indicador de mejor ruta | La ruta de retorno del lado de AWS |
| FIB del router y captura | Interfaz de salida real, ESP en la interfaz del túnel | El éxito de todos los flujos de aplicaciones |
| Tabla de rutas de TGW | La única ruta preferida; la ruta VPN de respaldo aparece solo después de retirar la ruta DX | La ruta que realmente siguieron los paquetes |
| CloudWatch | `TunnelState` de VPN, `VirtualInterfaceBgpStatus` de la VIF de DX | Cuándo empezó y terminó la pérdida del plano de datos |
| Sondeos específicos del origen | Intervalo de pérdida, inicio de la recuperación sostenida | Paquetes grandes o todos los puertos |

**La conmutación de retorno también es un fallo.** Cuando DX se recupera y BGP vuelve a establecerse, la ruta propagada por la puerta de enlace de DX vuelve a ganar en TGW y la ruta DX con LOCAL_PREF más alto vuelve a ganar en tu router. Por eso, el tráfico vuelve **automáticamente**, con otro cambio de ruta y de MTU. Un enlace inestable puede hacer que la ruta cambie repetidamente; define de antemano el criterio de recuperación sostenida (por ejemplo, respuestas consecutivas y un periodo de observación). Como en el cuaderno 02, que no se observe pérdida solo significa que la resolución del muestreo no detectó una interrupción.

## 11. Entregables y criterios para completar el ejercicio

| Entregable | Se considera terminado cuando |
|---|---|
| Diagrama de topología | Las sesiones y los enlaces de datos están diferenciados, y la puerta de enlace de DX está fuera de la ruta de datos |
| Tablas de anuncios y políticas | Se han registrado y cotejado con las cuotas los prefijos permitidos, los anuncios de VPN, LOCAL_PREF, las comunidades y las asociaciones/propagaciones de TGW |
| Tabla de escenarios | Los siete escenarios tienen rutas en ambos sentidos, la regla aplicada, valores de detección, ancho de banda restante y un veredicto |
| Decisión sobre MTU | Incluye un valor de MSS calculado a partir de la ruta de respaldo y su tabla de origen |
| Lista de incógnitas | Los elementos sin valores fijos publicados, como el tiempo de propagación de rutas y de programación de FIB, están marcados como suposiciones hasta medirlos |

Has terminado cuando puedes explicar, con fuentes, las reglas de selección por dirección, la relación entre el orden de los tipos de conexión y AS_PATH, la trampa de los prefijos permitidos, la diferencia entre el tiempo de detección y el de recuperación, y por qué la ruta de respaldo determina la MTU. Incorpora las tablas de resultados a la revisión de cambios del [proyecto final de automatización](06-automation-capstone.md) y continúa con las rutas dentro de la nube en [Diseño de nube y CNI](05-cloud-cni-design.md). Para consultar las opciones de VPC entre organizaciones, ve a [Conectividad de VPC entre organizaciones](../05-cross-org-vpc-connectivity.md); para conocer los requisitos de red de EKS Hybrid Nodes, consulta [Configuración de red de Hybrid Nodes](../../eks-hybrid-nodes/02-network-configuration.md). Por último, realiza el [cuestionario](../../quizzes/networking/expert/07-wan-hybrid-connectivity-quiz.md).

## Referencias

AWS Direct Connect

- [¿Qué es Direct Connect?](https://docs.aws.amazon.com/directconnect/latest/UserGuide/Welcome.html) (tipos de VIF, requisitos de red, BFD, elementos de precio)
- [Cuotas de Direct Connect](https://docs.aws.amazon.com/directconnect/latest/UserGuide/limits.html)
- [Conexiones alojadas](https://docs.aws.amazon.com/directconnect/latest/UserGuide/hosted_connection.html)
- [Interfaces virtuales y MTU](https://docs.aws.amazon.com/directconnect/latest/UserGuide/WorkingWithVirtualInterfaces.html)
- [Políticas de enrutamiento y comunidades BGP](https://docs.aws.amazon.com/directconnect/latest/UserGuide/routing-and-bgp.html)
- [Puertas de enlace de Direct Connect](https://docs.aws.amazon.com/directconnect/latest/UserGuide/direct-connect-gateways-intro.html), [Interacciones con los prefijos permitidos](https://docs.aws.amazon.com/directconnect/latest/UserGuide/allowed-to-prefixes.html)
- [Grupos de agregación de enlaces](https://docs.aws.amazon.com/directconnect/latest/UserGuide/lags.html), [Seguridad MAC](https://docs.aws.amazon.com/directconnect/latest/UserGuide/MACsec.html), [Resiliency Toolkit](https://docs.aws.amazon.com/directconnect/latest/UserGuide/resiliency_toolkit.html)
- [Preguntas frecuentes sobre Direct Connect](https://aws.amazon.com/directconnect/faqs/) (valores predeterminados de BFD, conexiones compatibles con MACsec)
- [AWS Knowledge Center: habilitar BFD para Direct Connect](https://repost.aws/knowledge-center/enable-bfd-direct-connect) (tiempo de espera de BGP de 90 segundos sin BFD)
- [Métricas de CloudWatch para el estado de BGP de la interfaz virtual de Direct Connect](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-cloudwatch-metrics-for-aws-direct-connect-virtual-interface-bgp-health-and-prefix-count/)

AWS Site-to-Site VPN

- [Opciones de túnel](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNTunnels.html), [Configurar opciones de túnel](https://docs.aws.amazon.com/vpn/latest/s2svpn/tunnel-configure.html)
- [Opciones de enrutamiento](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNRoutingTypes.html), [Enrutamiento estático y dinámico](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-static-dynamic.html), [Tablas de rutas y prioridad de rutas](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-route-priority.html)
- [Cuotas de Site-to-Site VPN](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-limits.html) (ancho de banda, PPS, MTU, cantidad de rutas)
- [Protección de datos en Site-to-Site VPN](https://docs.aws.amazon.com/vpn/latest/s2svpn/data-protection.html) (intercambio híbrido de claves poscuántico, métodos ML-KEM del 35 al 37)
- [Prácticas recomendadas para un dispositivo de puerta de enlace del cliente](https://docs.aws.amazon.com/vpn/latest/s2svpn/cgw-best-practice.html) (IKEv2, fragmentación antes del cifrado, MTU/MSS por algoritmo)
- [Monitorizar túneles VPN con CloudWatch](https://docs.aws.amazon.com/vpn/latest/s2svpn/monitoring-cloudwatch-vpn.html)
- [AWS Knowledge Center: solucionar problemas de un túnel VPN con registros BGP](https://repost.aws/knowledge-center/vpn-bgp-logs-troubleshoot-tunnel) (tiempo de espera predeterminado de 30 segundos)
- [Precios de AWS VPN](https://aws.amazon.com/vpn/pricing/)

AWS Transit Gateway

- [Cómo funciona AWS Transit Gateway](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html) (conexiones, asociación y propagación, orden de evaluación de rutas, ECMP)
- [Cuotas de Transit Gateway](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html) (ancho de banda, MTU, ajuste de MSS, PMTUD)
- [Precios de AWS Transit Gateway](https://aws.amazon.com/transit-gateway/pricing/)
- [Conceptos de tablas de políticas](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-policy-tables-concepts.html), [Limitaciones de las tablas de políticas](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-policy-tables-limitations.html), [Presentación del enrutamiento basado en políticas para AWS Transit Gateway](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-policy-based-routing-for-aws-transit-gateway/)
- [NAT 1:1 en AWS Transit Gateway](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat.html), [Comportamiento del enrutamiento para NAT 1:1](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat-routing.html)
- [Conexiones de funciones de red](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nf-fw.html), [Administrar una conexión de función de red de tipo Gateway Load Balancer](https://docs.aws.amazon.com/vpc/latest/tgw/manage-nf-attachment-gwlb.html)

AWS Interconnect, Cloud WAN y Route 53 (publicaciones de What's New citadas en las actualizaciones de diciembre de 2026)

- [Guía del usuario de AWS Interconnect](https://docs.aws.amazon.com/interconnect/latest/userguide/what-is-interconnect.html)
- [Flow Logs de Cloud WAN](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cwan-flow-logs), [Políticas de enrutamiento de Cloud WAN](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-routing-policies.html)
- [Comprobaciones de estado de Route 53 para puntos de conexión privados](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/health-checks-private-endpoints.html), [Route 53 Global Resolver](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/gr-what-is-global-resolver.html)

Normas y documentos de proveedores

- [RFC 5880: detección de reenvío bidireccional](https://www.rfc-editor.org/rfc/rfc5880.html)
- [RFC 7296: IKEv2](https://www.rfc-editor.org/rfc/rfc7296.html), [RFC 9370: intercambios múltiples de claves en IKEv2](https://www.rfc-editor.org/rfc/rfc9370.html), [RFC 4303: ESP](https://www.rfc-editor.org/rfc/rfc4303.html), [RFC 3948: encapsulación UDP de paquetes ESP de IPsec](https://www.rfc-editor.org/rfc/rfc3948.html)
- [RFC 4271: BGP-4](https://www.rfc-editor.org/rfc/rfc4271.html), [RFC 1997: comunidades BGP](https://www.rfc-editor.org/rfc/rfc1997.html), [RFC 6996: reserva de sistemas autónomos para uso privado](https://www.rfc-editor.org/rfc/rfc6996.html)
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html), [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html) (direcciones de ejemplo)
- [MEF 70.2: atributos del servicio SD-WAN y marco de servicios](https://www.mplify.net/resources/mef-70-2-sd-wan-service-attributes-and-service-framework/)
- [Guía de configuración de alta disponibilidad de Cisco Catalyst SD-WAN](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/ha-scaling/ios-xe-17/high-availability-book-xe/m-high-availability-and-scaling.html)

Temario del examen (usado solo para elegir los temas)

- [Guía del examen AWS Certified Advanced Networking - Specialty (ANS-C01)](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01.html)
- [Cisco 350-401 ENCOR](https://www.cisco.com/site/us/en/learn/training-certifications/exams/encor.html)
