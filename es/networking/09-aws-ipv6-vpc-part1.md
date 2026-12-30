# IPv6 de AWS y conectividad de VPC, parte 1: direccionamiento y protocolos IPv6

> **Última actualización**: 30 de diciembre de 2026

Esta página cubre la arquitectura de direcciones y el comportamiento de enlace local que necesitas conocer antes de aplicar IPv6 a una VPC de AWS. El comportamiento de los protocolos se basa en los RFC y el comportamiento de AWS, en la documentación oficial de AWS. Los comandos de CLI de esta serie solo ilustran la sintaxis y **no se ejecutaron**. No se crearon recursos de AWS.

| Parte | Temas |
|---|---|
| **Parte 1** | Formato y tipos de direcciones, prefijos y subredes, ICMPv6, NDP, SLAAC, DHCPv6, PMTUD |
| [Parte 2](09-aws-ipv6-vpc-part2.md) | Subredes de doble pila y solo IPv6, fuentes de direcciones, enrutamiento, NAT64 y DNS64, grupos de seguridad y NACL, comprobaciones de seguridad |
| [Parte 3](09-aws-ipv6-vpc-part3.md) | Emparejamiento, Transit Gateway, Cloud WAN, VPN, Direct Connect, PrivateLink, ELB, Route 53 |
| [Parte 4](09-aws-ipv6-vpc-part4.md) | Clústeres de EKS con IPv6 |

En [Fundamentos de redes, parte 1](../basics/06-network-fundamentals-part1.md) se ofrece un breve resumen de IPv6 como uno de 25 protocolos.

## 1. Formato de las direcciones IPv6

Una dirección IPv6 tiene 128 bits y se escribe como ocho grupos de 16 bits en hexadecimal, separados por `:`. [RFC 4291](https://www.rfc-editor.org/rfc/rfc4291) define la notación y [RFC 5952](https://www.rfc-editor.org/rfc/rfc5952), la forma canónica recomendada.

| Regla | Ejemplo |
|---|---|
| Forma completa | `2001:0db8:1234:1a01:0000:0000:0000:0015` |
| Omitir los ceros iniciales de cada grupo | `2001:db8:1234:1a01:0:0:0:15` |
| Sustituir una secuencia de grupos de ceros por `::`, solo una vez | `2001:db8:1234:1a01::15` |
| Usar letras hexadecimales en minúscula | `fe80::1` |
| No usar `::` para un solo grupo de ceros | `2001:db8:0:1:1:1:1:1` |
| Si hay varias opciones, usar la secuencia más larga o la primera si tienen la misma longitud | `2001:db8::1:0:0:1` |
| Usar corchetes con una URL o un puerto | `https://[2001:db8::15]:443/` |

Una misma dirección puede escribirse de varias formas. En las búsquedas de registros y las listas de permitidos, compara las direcciones como tipos de dirección (por ejemplo, con `ipaddress` de Python), no como cadenas.

```python
import ipaddress
a = ipaddress.ip_address("2001:0DB8:1234:1A01:0000:0000:0000:0015")
b = ipaddress.ip_address("2001:db8:1234:1a01::15")
print(a == b, a.compressed)   # True 2001:db8:1234:1a01::15
```

## 2. Tipos de direcciones

IPv6 no tiene difusión. La entrega puede ser **unidifusión** (una interfaz), **multidifusión** (todas las interfaces de un grupo) o **cualquier difusión** (la interfaz más cercana entre las que comparten una dirección). La cualquier difusión no tiene un rango propio; se asigna desde el espacio de unidifusión.

| Tipo | Rango | Ámbito y uso |
|---|---|---|
| Unidifusión global (GUA) | `2000::/3` (asignación actual de IANA) | Enrutables en Internet |
| Local única (ULA) | `fc00::/7`, en la práctica `fd00::/8` | Redes privadas. [RFC 4193](https://www.rfc-editor.org/rfc/rfc4193) exige un identificador global aleatorio de 40 bits |
| Enlace local | `fe80::/10` | Válida solo en un enlace; los enrutadores no la reenvían |
| Multidifusión | `ff00::/8` | Entrega a grupos |
| Bucle invertido | `::1/128` | El propio host |
| No especificada | `::/128` | Aún no hay dirección |
| Documentación | `2001:db8::/32`, `3fff::/20` | Solo ejemplos ([RFC 3849](https://www.rfc-editor.org/rfc/rfc3849), [RFC 9637](https://www.rfc-editor.org/rfc/rfc9637)) |
| Prefijo conocido de NAT64 | `64:ff9b::/96` | Incorpora una dirección IPv4 en IPv6 ([RFC 6052](https://www.rfc-editor.org/rfc/rfc6052)) |
| IPv4 asignada | `::ffff:0:0/96` | Representa un par IPv4 en una API de sockets de doble pila |

Una interfaz suele tener varias direcciones: al menos una dirección de enlace local, además de direcciones GUA o ULA y los grupos de multidifusión a los que se ha unido. Todas las interfaces usan `fe80::/64` para el enlace local, así que se selecciona la interfaz con un ID de zona como `fe80::1%eth0`.

Una dirección de multidifusión empieza con `ff`, seguida de 4 bits de indicadores y 4 bits de ámbito. El ámbito `2` es de enlace local, `5` es de sitio local y `e` es global.

| Dirección de multidifusión | Destinos |
|---|---|
| `ff02::1` | Todos los nodos del enlace |
| `ff02::2` | Todos los enrutadores del enlace |
| `ff02::1:2` | Agentes de retransmisión y servidores DHCPv6 |
| `ff02::1:ffXX:XXXX` | Nodo solicitado: un grupo formado a partir de los últimos 24 bits de una dirección de unidifusión |

## 3. Prefijos y subredes

Un prefijo se escribe como `dirección/longitud`, donde la longitud es el número de bits de red. Un segmento LAN normalmente usa `/64`, porque SLAAC presupone un ID de interfaz de 64 bits en muchos tipos de enlace. Las subredes no se reducen contando los hosts, como en IPv4; se elige el prefijo principal según **cuántas subredes se necesitan**.

![La dirección de 128 bits 2001:db8:1234:1a01::15 dividida en un CIDR de VPC /56, un ID de subred de 8 bits y un ID de interfaz de 64 bits. Un /56 proporciona 256 subredes /64.](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part1-0.svg)

Un prefijo principal `/N` contiene `2^(64-N)` subredes `/64`.

| Prefijo principal | Subredes `/64` |
|---|---|
| `/60` | 16 |
| `/56` | 256 |
| `/52` | 4,096 |
| `/48` | 65,536 |
| `/44` | 1,048,576 |

Al dividir `2001:db8:1234:1a00::/56`, se obtienen desde `2001:db8:1234:1a00::/64` hasta `2001:db8:1234:1aff::/64`. Dividir en límites de 4 bits (nibbles) hace que cada dígito hexadecimal represente un nivel de jerarquía. Si `1a0x` es público, `1a1x` privado y `1a2x` para datos, las tablas de enrutamiento y los cortafuegos pueden coincidir con cada nivel usando un solo `/60`. El DNS inverso (`ip6.arpa`) también se delega por nibble.

Escanear una subred IPv6 completa no es práctico, pero eso no constituye un control de acceso: las direcciones se filtran a través de DNS, registros y asignaciones secuenciales.

## 4. ICMPv6

ICMPv6 ([RFC 4443](https://www.rfc-editor.org/rfc/rfc4443)) usa el valor 58 en el campo de encabezado siguiente. Transporta no solo errores, sino también la resolución de direcciones y la detección de enrutadores, por lo que una regla al estilo de IPv4 para «bloquear todo ICMP» interrumpe la comunicación misma.

| Tipo | Nombre | Uso |
|---|---|---|
| 1 | Destino inalcanzable | Destino inalcanzable |
| 2 | Paquete demasiado grande | PMTUD |
| 3 | Tiempo excedido | Se alcanzó el límite de saltos |
| 4 | Problema de parámetro | Error de encabezado |
| 128 / 129 | Solicitud / respuesta de eco | Prueba de accesibilidad |
| 133 / 134 | Solicitud / anuncio de enrutador | Detección de enrutadores y prefijos |
| 135 / 136 | Solicitud / anuncio de vecino | Resolución de direcciones de capa de enlace |
| 137 | Redirección | Siguiente salto mejor |

Empieza la política del cortafuegos a partir de [RFC 4890](https://www.rfc-editor.org/rfc/rfc4890). Para el tráfico de tránsito, no deben descartarse el tipo 1, el tipo 2, el código 0 del tipo 3 ni los códigos 1 y 2 del tipo 4; la solicitud y la respuesta de eco aparecen en la misma sección. NDP (133–137) se usa solo en un enlace.

## 5. NDP (protocolo de detección de vecinos)

NDP ([RFC 4861](https://www.rfc-editor.org/rfc/rfc4861)) cumple las funciones de ARP de IPv4, detección de enrutadores mediante ICMP y redirección, usando mensajes ICMPv6.

- **Resolución de direcciones**: una Solicitud de vecino (NS) se envía a la dirección de multidifusión de nodo solicitado del destino, y un Anuncio de vecino (NA) devuelve la dirección MAC.
- **Detección de enrutadores**: un host envía una Solicitud de enrutador (RS) y el Anuncio de enrutador (RA) del enrutador anuncia el enrutador predeterminado, los prefijos del enlace y el MTU.
- **DAD (detección de direcciones duplicadas)**: una NS comprueba si una dirección ya está en uso antes de utilizarla.
- **NUD (detección de vecinos inalcanzables)**: hace un seguimiento de si un vecino sigue respondiendo.

Los mensajes NDP se envían con un límite de saltos de 255 y los receptores descartan cualquier otro valor. Un paquete que haya atravesado un enrutador tiene un valor menor, por lo que estos mensajes no pueden falsificarse desde fuera del enlace. No se impide la falsificación dentro del mismo enlace (por ejemplo, un RA malicioso); las LAN físicas necesitan funciones como RA Guard en el conmutador.

## 6. SLAAC y DHCPv6

Los indicadores del RA determinan cómo obtiene un host sus direcciones y ajustes.

| Método | Indicadores del RA | Dirección | Otros ajustes |
|---|---|---|---|
| SLAAC ([RFC 4862](https://www.rfc-editor.org/rfc/rfc4862)) | Prefijo A=1 | El host combina el prefijo y el ID de interfaz | DNS, posiblemente mediante la opción RDNSS del RA ([RFC 8106](https://www.rfc-editor.org/rfc/rfc8106)) |
| DHCPv6 sin estado | A=1, O=1 | SLAAC | DNS y otros datos mediante DHCPv6 |
| DHCPv6 con estado ([RFC 9915](https://www.rfc-editor.org/rfc/rfc9915)) | M=1 | Asignada por el servidor DHCPv6 | DHCPv6 |

El proceso de SLAAC es el siguiente: se crea la dirección de enlace local, se ejecuta DAD, se intercambian RS/RA, se forma la dirección global a partir del prefijo y se vuelve a ejecutar DAD. Un ID de interfaz derivado de la dirección MAC puede permitir el seguimiento de un dispositivo, por lo que los sistemas operativos también usan ID temporales o aleatorios.

DHCPv6 funciona sobre UDP: los clientes usan el puerto 546, los servidores y los agentes de retransmisión usan el puerto 547, y los clientes envían mensajes a `ff02::1:2`. DHCPv6 no tiene una opción de enrutador predeterminado, así que **la ruta predeterminada proviene del RA**.

En una VPC, DHCPv6 entrega a la instancia la dirección IPv6 asignada a su ENI ([documento técnico sobre IPv6 en AWS](https://docs.aws.amazon.com/pdfs/whitepapers/latest/ipv6-on-aws/ipv6-on-aws.pdf), que se conserva solo como referencia histórica). Un conjunto de opciones DHCP puede especificar servidores DNS IPv6 ([conjuntos de opciones DHCP](https://docs.aws.amazon.com/vpc/latest/userguide/DHCPOptionSet.html)). No encontramos ningún documento de AWS que indique que una VPC admite SLAAC para configurar direcciones. La dirección debe ser una de las asignadas a la ENI; una dirección autogenerada no supera la comprobación antisuplantación de la VPC.

## 7. PMTUD

Los enrutadores IPv6 no fragmentan paquetes. Cada enlace debe admitir un MTU de al menos 1280 bytes ([RFC 8200](https://www.rfc-editor.org/rfc/rfc8200)). Para paquetes más grandes, se usa PMTUD según [RFC 8201](https://www.rfc-editor.org/rfc/rfc8201).

1. El emisor empieza con el MTU del primer enlace.
2. Un enrutador que no pueda reenviar el paquete lo descarta y devuelve un mensaje ICMPv6 de paquete demasiado grande (tipo 2) con el MTU.
3. El emisor vuelve a enviarlo con ese tamaño o uno menor. Si se necesita fragmentación, solo el host emisor añade un encabezado de fragmento.

Si un cortafuegos bloquea el tipo 2, las solicitudes pequeñas se completan correctamente mientras las respuestas grandes se atascan (un agujero negro). PLPMTUD no depende de ICMP ([RFC 4821](https://www.rfc-editor.org/rfc/rfc4821) para TCP, [RFC 8899](https://www.rfc-editor.org/rfc/rfc8899) para transportes de datagramas).

El MTU varía a lo largo de las rutas de AWS: 1500 a través de puertas de enlace de Internet y VPN ([MTU de EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html)), y 8500 a través de Transit Gateway entre VPC y los adjuntos de Direct Connect, Connect y emparejamiento. Transit Gateway genera mensajes de paquete demasiado grande para el tráfico que entra en los adjuntos de VPC y Connect; no admite PMTUD en los adjuntos de VPN, Direct Connect ni emparejamiento ([cuotas de Transit Gateway](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html)).

## 8. Comandos del host

Ejemplos para Linux; no se ejecutaron.

```bash
ip -6 address show dev eth0      # scope global / link addresses
ip -6 route show                 # default via fe80::...
ip -6 neigh show                 # NDP neighbor cache
ping -6 -c 3 2001:db8:1234:1a01::1
tracepath -6 2001:db8:1234:1a01::15   # path MTU
sudo tcpdump -ni eth0 'icmp6'    # watch NDP and Packet Too Big
```

## Preguntas de repaso

[Cuestionario de la parte 1](../quizzes/networking/09-aws-ipv6-vpc-part1-quiz.md)

Siguiente: [Parte 2: IPv6 en una VPC](09-aws-ipv6-vpc-part2.md)
