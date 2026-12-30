# Fundamentos de redes, parte 1: el modelo por capas, las capas de enlace y enrutamiento

> **Última actualización**: 14 de septiembre de 2026

::: tip Esta es una serie de cinco partes
**Parte 1: El modelo por capas, las capas de enlace y enrutamiento** *(este documento)* ·
[Parte 2: La capa de transporte y TLS](./06-network-fundamentals-part2.md) ·
[Parte 3: Protocolos de aplicación](./06-network-fundamentals-part3.md) ·
[Parte 4: El recorrido de una solicitud y la nube](./06-network-fundamentals-part4.md) ·
[Parte 5: Dispositivos de red, LAN y WAN](./06-network-fundamentals-part5.md)
:::

Una solicitud del navegador depende de varios protocolos que trabajan en conjunto. La secuencia exacta depende de las cachés, la reutilización de conexiones, la versión de IP y la versión de HTTP, así que para solucionar problemas hay que examinar más que solo HTTP.

Esta serie recorre 25 protocolos y mecanismos de redes, **capa por capa, de abajo hacia arriba**. La razón para empezar desde abajo es sencilla: todas las capas superiores se diseñan suponiendo que las capas inferiores ya funcionan. Si se lee de arriba hacia abajo, uno acaba preguntándose una y otra vez: «Pero ¿cómo funciona *esa* parte?».

Todas las entradas siguen la misma estructura: **definición en una línea → cómo funciona → dónde plantea problemas en la práctica**.

---

## 0. El mapa de capas en una página

| Capa | Función | Protocolos que se tratan aquí |
|---|---|---|
| Aplicación | Semántica del servicio en sí | HTTP/3, WebSocket, WebRTC, gRPC, DNS, DoH, DHCP, MQTT, SSH, SMTP |
| Seguridad | Cifrado y autenticación (se apoya en el transporte) | TLS |
| Transporte | Entrega de datos de extremo a extremo | TCP, UDP, QUIC |
| Internet / Enrutamiento | Elección de rutas entre redes | IPv4, IPv6, ICMP, BGP, OSPF, NAT |
| Enlace | Entrega dentro de un segmento físico | Ethernet, Wi-Fi, VLAN, PPP, ARP |

Algunas entradas no respetan los límites bien definidos entre capas. TLS queda entre el transporte y la aplicación, QUIC funciona sobre UDP mientras cumple la función de una capa de transporte, y ARP conecta IP con la capa de enlace. NAT es más una función que un protocolo. Estas «excepciones» explican la mayoría de los problemas de redes en entornos reales.

---

![Muestra la ruta de las capas de enlace y enrutamiento desde una laptop, pasando por un conmutador L2 y un enrutador doméstico, hasta el borde del ISP, el núcleo de Internet gestionado por BGP, un enrutador del centro de datos que usa OSPF y, por último, el servidor, con el protocolo y la MTU de cada segmento.](../.gitbook/assets/en-basics-06-network-fundamentals-part1-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-06-network-fundamentals-part1-0.html)

---

## 1. Capa de enlace: mover bits dentro de un segmento

A la capa de enlace le importa una sola cosa: **cómo entregar bits al dispositivo que está justo a tu lado.** Tanto si el destino final está en el siguiente rack como en el otro extremo del planeta, esta capa solo se encarga del siguiente salto.

### Ethernet

**Definición:** El estándar de la capa de enlace que transporta tramas en redes locales cableadas.

**Cómo funciona:** Los datos se encapsulan en tramas, con las direcciones MAC de destino y de origen al principio. Para el unidifusión conocido, un conmutador usa su tabla MAC para seleccionar el puerto de destino. Las tramas de difusión y de unidifusión desconocida normalmente se inundan dentro de la VLAN; el comportamiento de la multidifusión depende de la configuración. Las primeras redes Ethernet dependían de la detección de colisiones (CSMA/CD), pero en las redes conmutadas modernas y dúplex completo las colisiones prácticamente han desaparecido.

**En la práctica:** Para el tráfico IP de Ethernet, una MTU de 1500 significa que hay un paquete IP de 1500 bytes dentro de la trama, sin contar el encabezado Ethernet ni el FCS. Las MTU jumbo dependen del dispositivo y de la ruta; 9001 es un valor compatible con EC2, no un tamaño Ethernet universal. En la nube, añadir una VPN o una red superpuesta reduce la MTU efectiva debido a los encabezados adicionales de encapsulación. Si falla el descubrimiento de MTU, puede generarse un agujero negro que se manifiesta como «el ping funciona, pero las respuestas grandes se quedan esperando». Es uno de los modos de fallo que más cuesta diagnosticar.

**MTU frente a MSS:** La MSS limita los bytes de datos TCP, no la trama completa. Con una MTU de 1500, el cálculo con encabezados básicos da 1460 para IPv4 (1500−20−20) o 1440 para IPv6 (1500−40−20). El emisor reduce aún más los datos reales si incluye opciones de IP/TCP. TCP intercambia la MSS durante el protocolo de enlace, así que, cuando los problemas de MTU se repiten en un túnel, ajustar la MSS en el enrutador (forzar una MSS de TCP más baja) es una solución alternativa muy utilizada.

### Wi-Fi

**Definición:** El estándar de la capa de enlace que transporta tramas LAN por un segmento inalámbrico (IEEE 802.11).

**Cómo funciona:** Como el aire es un medio compartido, Wi-Fi es fundamentalmente distinto de Ethernet. Wi-Fi evita depender de la detección de colisiones durante la transmisión y usa CSMA/CA: comprueba que el canal esté despejado antes de enviar y luego usa ACK/reintentos para el tráfico de unidifusión ordinario; el comportamiento de difusión y multidifusión es distinto. En otras palabras, la retransmisión ya está integrada en la capa de enlace.

**En la práctica:** La retransmisión de la capa de enlace, sumada a la retransmisión de TCP, aumenta la variación de la latencia (jitter). Los problemas de calidad en tiempo real se atribuyen a menudo a «un fallo del servidor», cuando el verdadero culpable es el segmento inalámbrico del cliente. El RTT del servidor por sí solo no permite localizar la causa; hay que correlacionarlo con el tiempo de procesamiento de la aplicación y con las métricas de reintentos, señal y cola del cliente/AP.

### VLAN

**Definición:** Técnica para segmentar una infraestructura de conmutación compartida en redes lógicas L2 (IEEE 802.1Q).

**Cómo funciona:** Una trama etiquetada con 802.1Q lleva una etiqueta VLAN de 4 bytes. Los puertos de acceso pueden transportar tramas sin etiquetar que el conmutador asigna a una VLAN. Las difusiones solo llegan a los hosts de la misma VLAN, por lo que se puede segmentar una red sin modificar el cableado. El tráfico entre VLAN debe pasar por un dispositivo L3 (un enrutador o un conmutador L3).

**En la práctica:** Las VLAN proporcionan segmentación lógica L2, no aislamiento físico ni criptográfico. Los controles de enrutamiento y cortafuegos determinan qué tráfico entre segmentos está permitido. Las VPC, las subredes y los grupos de seguridad cumplen funciones distintas en las redes de la nube; no son sustitutos directos de las VLAN.

> 📎 Para saber cómo EKS estructura su VPC, consulta [Fundamentos de redes de EKS](../eks/03-eks-networking-part1.md).

### PPP

**Definición:** Protocolo que transporta paquetes por un enlace punto a punto que conecta exactamente dos nodos.

**Cómo funciona:** A diferencia de Ethernet, no se necesitan direcciones; solo hay un nodo en cada extremo del enlace. En cambio, PPP proporciona el establecimiento del enlace, autenticación opcional y negociación de protocolos de capas superiores (LCP/NCP).

**En la práctica:** Parece una reliquia de la era del acceso telefónico, pero sigue presente como PPPoE en una gran parte de las conexiones residenciales a Internet. Con cargas útiles Ethernet estándar de 1500 bytes, el encabezado PPPoE habitual de 6 bytes, más el campo de protocolo PPP de 2 bytes, deja 1492 bytes para IP; las capas subyacentes negociadas con un tamaño mayor pueden mantener los 1500. Una reducción no contabilizada a 1492 puede causar los problemas de MTU descritos anteriormente.

### ARP

**Definición:** Protocolo que resuelve una dirección IPv4 del siguiente salto en el enlace y obtiene la dirección MAC correspondiente.

**Cómo funciona:** La capa IP dice «envía esto a 10.0.1.5», pero Ethernet solo entiende direcciones MAC. Así que el host difunde «¿quién tiene 10.0.1.5?» y el host propietario responde. El resultado se almacena en caché con estados y tiempos de espera de vecinos específicos del sistema operativo. Para un destino fuera del enlace, el host resuelve la dirección MAC de la puerta de enlace, no la del host remoto.

**En la práctica:** ARP no tiene autenticación. Cualquiera puede responder «esa IP es mía», que es precisamente lo que hace posible la suplantación de ARP. Esta misma característica también se usa de forma legítima: durante una conmutación por error, el nuevo nodo activo difunde un ARP gratuito para anunciar a los vecinos la asignación de VIP a MAC; además, los conmutadores aprenden la ubicación de la MAC de origen a partir de la trama. Cuando una configuración de alta disponibilidad basada en VIP tarda en conmutar por error, una causa probable es el retraso en la actualización de la caché.

> 📎 Para saber cómo Cilium integra el comportamiento L2/de enrutamiento con eBPF, consulta [Redes con Cilium](../networking/cilium/03-networking.md).

---

## 2. Capa de Internet y enrutamiento: cruzar redes

Si la capa de enlace te lleva «a la puerta de al lado», esta capa te lleva «al otro lado del planeta». La pregunta central es: **¿adónde debería ir este paquete ahora?**

### IPv4

**Definición:** Protocolo de la capa de Internet basado en direcciones de 32 bits.

**Cómo funciona:** Cada paquete contiene las IP de origen y destino; cada enrutador busca en su tabla de enrutamiento la ruta más específica (coincidencia con el prefijo más largo) y reenvía el paquete al siguiente salto. La entrega es del mejor esfuerzo: sin garantías ni orden. Esas garantías son responsabilidad de la capa superior (TCP).

**En la práctica:** IPv4 tiene aproximadamente 4.300 millones de direcciones posibles, y su escasez hizo que NAT se usara ampliamente y convirtió los rangos privados (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16) en el estándar de las redes internas. El primer obstáculo que encuentran las grandes organizaciones durante la migración a la nube es la superposición de estos rangos privados: si los CIDR locales y de la VPC se superponen, no se puede enrutar directamente por VPN o Direct Connect sin una solución planificada de renumeración, traducción o proxy. El diseño de las direcciones IP es algo que debe definirse al inicio del proyecto.

#### IPv4, CIDR y un ejemplo de subred {#ipv4-cidr-subnet}

IPv4 tiene cuatro octetos de 8 bits. En la notación CIDR, `/26` fija los primeros 26 bits como prefijo de red y deja `32 − 26 = 6` bits para hosts. Las direcciones siguientes son ejemplos para documentación de [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html), no puntos de conexión públicos de prueba.

Para una dirección de interfaz **`192.0.2.130/26`**:

| Paso | Cálculo o resultado |
|---|---|
| Máscara de subred | `255.255.255.192`; el último octeto es `11000000` en binario |
| Direcciones por bloque | `2^6 = 64`; los bloques del último octeto empiezan en `0`, `64`, `128`, `192` |
| Dirección de red | `130 AND 192 = 128` (`10000010 AND 11000000 = 10000000`), así que `192.0.2.128/26` |
| Dirección de difusión | Se establecen en 1 los seis bits de host: `192.0.2.191` |
| Rango ordinario de hosts | `192.0.2.129`–`192.0.2.190`: 62 direcciones |

La interfaz posee `.130`; `.128/26` identifica su subred. En una subred de difusión ordinaria, las porciones de host con todos los bits en cero y todos en uno identifican las direcciones de red y de difusión. Si se configura una puerta de enlace, esta ocupa una dirección del rango de hosts; CIDR no exige que sea la primera dirección de host.

No apliques «restar dos» a todos los prefijos. [RFC 3021](https://www.rfc-editor.org/rfc/rfc3021.html) permite usar ambas direcciones de un `/31` en un enlace punto a punto compatible. Un `/32` identifica una sola dirección, a menudo como ruta de host; no implica que haya un par Ethernet conectado directamente. Las reglas de asignación en la nube son distintas: las subredes IPv4 estándar de AWS VPC reservan las primeras cuatro direcciones y la última, por lo que quedan **59 direcciones asignables en un `/26`**, con excepciones como BYOIP. Consulta las [reglas de subredes de VPC](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html) para conocer el modo de asignación.

#### Prefijo más largo, siguiente salto y ARP {#longest-prefix-next-hop}

La búsqueda de rutas ocurre **antes** de resolver vecinos. Considera esta tabla de enrutamiento ilustrativa en un host Linux con `192.0.2.130/26` en `eth0`:

| Prefijo de destino | Siguiente salto / interfaz |
|---|---|
| `192.0.2.128/26` | Directamente en `eth0` (en el enlace) |
| `198.51.100.0/24` | A través de `192.0.2.129` en `eth0` |
| `198.51.100.128/25` | A través de `192.0.2.190` en `eth0` |
| `0.0.0.0/0` | Predeterminada a través de `192.0.2.129` en `eth0` |

Dentro de la tabla seleccionada, elige la ruta coincidente con el **prefijo más largo** ([RFC 1812 §5.2.4.3](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.2.4.3)):

- Para `192.0.2.150`, la ruta `/26` está en el enlace: si falta la entrada de vecino, resuelve **`.150` directamente** mediante ARP.
- Para `198.51.100.140`, coinciden `/24`, `/25` y `/0`; gana `/25`. Resuelve mediante ARP la puerta de enlace **`192.0.2.190`**, no el destino remoto.
- Para `203.0.113.10`, solo coincide `/0`: usa la puerta de enlace **`192.0.2.129`**.

Para un paquete enrutado, el destino Ethernet es la MAC de la puerta de enlace, mientras que el destino IP sigue siendo el host remoto (si no hay NAT). Una métrica más baja en la ruta predeterminada no prevalece sobre una ruta `/25` coincidente. Las reglas de políticas de Linux pueden seleccionar tablas distintas; inspecciona la búsqueda real con `ip route get` en el espacio de nombres de red pertinente, tal como se describe en el [manual de ip-route(8)](https://man7.org/linux/man-pages/man8/ip-route.8.html). El host y un contenedor pueden tener rutas y tablas de vecinos distintas.

### IPv6

**Definición:** Protocolo de nueva generación de la capa de Internet con direcciones de 128 bits.

**Cómo funciona:** Con direcciones de 128 bits, el agotamiento no es un problema. El encabezado base tiene un formato fijo de 40 bytes y no tiene suma de comprobación de encabezado; los enrutadores no fragmentan paquetes IPv6. SLAAC permite que los hosts configuren sus propias direcciones sin DHCP, y NDP (Neighbor Discovery Protocol) sustituye a ARP.

**En la práctica:** IPv6 no es compatible con versiones anteriores de IPv4, así que las implementaciones reales usan doble pila, lo que implica mantener dos conjuntos de reglas de cortafuegos y políticas de seguridad. La falta de reglas en la ruta IPv6 es una brecha de seguridad frecuente. Una dirección IPv6 global no hace que una carga de trabajo sea accesible desde Internet por sí sola. AWS sigue exigiendo enrutamiento y tráfico permitido por los grupos de seguridad/NACL; una puerta de enlace de Internet de solo salida puede permitir el tráfico IPv6 saliente sin conexiones entrantes no solicitadas.

**Mecanismos de transición:** Hay tres formas prácticas de coexistir con IPv4: **doble pila** (ejecutar ambas en paralelo; es la opción más común, pero duplica las políticas), **túneles** (encapsular paquetes IPv6 en IPv4 para cruzar segmentos que solo admiten v4) y **NAT64/DNS64** (traducir para que los clientes que solo usan IPv6 puedan acceder a servidores IPv4; los operadores móviles lo usan a gran escala como 464XLAT). Kubernetes también admite Services de doble pila, así que el diseño del CIDR del clúster puede contemplar un rango IPv6 desde el principio. Los formatos de dirección, NDP y SLAAC, y su uso en VPC y EKS, se tratan en [IPv6 de AWS y conectividad de VPC](../networking/09-aws-ipv6-vpc-part1.md).

### ICMP

**Definición:** Protocolo de control que informa de errores y estados de la red.

**Cómo funciona:** ICMP transporta información de control y puede incluir cargas útiles Echo o datos citados del paquete original: destino inaccesible, TTL excedido, fragmentación necesaria, etc. `ping` usa Echo Request/Reply; `traceroute` incrementa el TTL (o Hop Limit de IPv6) un salto a la vez y lee los mensajes Time Exceeded que vuelven.

**En la práctica:** Bloquear ICMP por completo «por seguridad» es habitual y causa directamente el agujero negro de MTU mencionado antes. PMTUD clásico de IPv4 usa ICMP Tipo 3 Código 4, mientras que IPv6 usa ICMPv6 Packet Too Big Tipo 2. Bloquear los mensajes necesarios puede causar agujeros negros; PLPMTUD puede, en cambio, probar tamaños de paquete sin depender de ICMP. Permite el tráfico necesario para errores y descubrimiento según la versión de IP y la política.

> 📎 Para ver cómo se manifiesta este fallo en EKS, consulta [Análisis en profundidad de redes de EKS](../eks/03-eks-networking-part3.md).

#### Interpretar las pruebas de ICMP y traceroute {#icmp-traceroute-interpretation}

En el reenvío IPv4, un enrutador reduce el TTL del paquete; si llega a cero, el enrutador descarta esa sonda y normalmente devuelve **ICMP Time Exceeded (Tipo 11, Código 0)**. Esto es lo esperado para una sonda cuyo TTL se ha establecido deliberadamente en un valor bajo; no demuestra que fallen los paquetes normales de la aplicación. El error cita una parte del paquete original para que el emisor pueda asociar la respuesta con su sonda ([RFC 792](https://www.rfc-editor.org/rfc/rfc792.html)).

Separa la **sonda saliente** de la **respuesta que regresa**. Todos estos métodos comunes de traceroute pueden recibir ICMP Time Exceeded de enrutadores intermedios:

| Sonda enviada | Respuesta habitual al llegar al destino |
|---|---|
| UDP a un puerto de destino sin usar | ICMP Destination Unreachable, Port Unreachable (IPv4 Tipo 3, Código 3) |
| ICMP Echo Request | ICMP Echo Reply |
| TCP SYN a un puerto elegido | TCP SYN/ACK para un puerto que escucha, o RST para uno cerrado |

Los valores predeterminados y las opciones varían según la implementación; el [manual de Linux traceroute(8)](https://man7.org/linux/man-pages/man8/traceroute.8.html) documenta los métodos UDP, ICMP y TCP. Una sonda TCP prueba cómo se gestiona ese puerto, pero ni siquiera un SYN/ACK demuestra que TLS o HTTP funcionen.

Un `*` significa que **no llegó ninguna respuesta coincidente antes de que venciera el tiempo de espera**. Puede que la sonda se haya filtrado, que el enrutador suprima o limite la frecuencia de sus respuestas, o que la respuesta se haya perdido en la ruta de retorno. Que un salto no responda mientras los saltos posteriores sí lo hacen no demuestra que haya pérdidas de extremo a extremo. Cada RTT mostrado incluye una ruta de retorno que puede diferir de la ruta de ida; además, el balanceo de carga puede exponer distintos enrutadores en diferentes sondas. Antes de localizar un fallo, compara observaciones repetidas con los resultados del destino y de la aplicación.

Traceroute explora principalmente los saltos; que las sondas pequeñas tengan éxito no valida la MTU de la ruta. Puede que un paquete IPv4 más grande con DF activado aún necesite **Fragmentation Needed (Tipo 3, Código 4)** para descubrir una MTU menor. Distingue ese mensaje de Time Exceeded y Port Unreachable, y conserva las distinciones sobre IPv6 y PLPMTUD indicadas arriba.

> 📎 Aplica el razonamiento sobre rutas y sondas en el [laboratorio de enrutamiento e ICMP de Linux](../networking/07-linux-network-diagnostics.md#routing-icmp-lab) y luego aplícalo a la solución de problemas en contenedores y Kubernetes.

### OSPF

**Definición:** Protocolo de enrutamiento de estado de enlace que calcula rutas óptimas dentro de un único sistema autónomo.

**Cómo funciona:** Cada enrutador inunda el área con la información de estado de sus enlaces, de modo que los enrutadores de la misma área convergen en una información de estado de enlace coherente; luego, cada uno ejecuta el algoritmo de Dijkstra para calcular las rutas más cortas. Los costos de las interfaces se configuran (a menudo se derivan del ancho de banda) y las redes se dividen en áreas para escalar.

**En la práctica:** OSPF es un IGP (para redes internas). La convergencia es rápida y las rutas se encuentran automáticamente, pero cada enrutador mantiene información de estado de enlace de las áreas a las que está conectado, por lo que, a escala, el diseño de las áreas determina el rendimiento.

### BGP

**Definición:** Protocolo de enrutamiento por vector de rutas que intercambia información de accesibilidad entre sistemas autónomos (AS).

**Cómo funciona:** El objetivo de BGP es distinto del de OSPF: no elige «la ruta más rápida», sino «la ruta que prefiere la política». Cada AS anuncia los prefijos a los que puede llegar junto con la ruta de AS; los receptores clasifican las rutas por atributos como la longitud de AS_PATH, Local Preference y MED. El enrutamiento de todo Internet depende de esto.

**En la práctica:** BGP confía en los anuncios de forma predeterminada, por eso los anuncios erróneos de prefijos pueden provocar interrupciones generalizadas. La validación de origen RPKI comprueba si el origen del prefijo está autorizado; no valida toda la ruta de AS ni detiene todas las fugas de rutas. Desde la perspectiva de la nube, Direct Connect usa BGP; Site-to-Site VPN puede usar BGP o enrutamiento estático compatible, por lo que los números de AS, el diseño de los prefijos anunciados y las preferencias de ruta para la redundancia (AS_PATH prepending y similares) son aspectos de diseño importantes.

> 📎 Para saber cómo Calico usa BGP dentro de un clúster, consulta [Análisis en profundidad de BGP con Calico](../networking/calico/04-bgp-deep-dive.md).

### NAT

**Definición:** Función que traduce direcciones IP y, en el caso de NAPT/PAT, puertos de transporte.

**Cómo funciona:** Un caso habitual es que muchos hosts privados compartan una dirección pública mediante PAT/NAPT. La traducción también puede ser de una dirección privada a otra; no siempre se trata de compartir direcciones para acceder a Internet pública. Una tabla de traducción mantiene asignaciones por sesión para que los paquetes de retorno encuentren el camino de vuelta al host interno correcto.

**En la práctica:** NAT es el ejemplo emblemático de una violación de las capas: un dispositivo L3 que reescribe puertos L4 y que rompe la conectividad de extremo a extremo, premisa original de Internet. Como consecuencia, P2P se vuelve difícil y hacen falta soluciones alternativas como STUN/TURN (consulta WebRTC más abajo). En la nube, los problemas prácticos son el agotamiento de puertos de NAT Gateway y los cargos por procesamiento de datos. Para las cargas de trabajo con mucho tráfico saliente, los puntos de conexión de VPC pueden reducir el procesamiento de NAT para los servicios de AWS compatibles; compara los cargos por hora y por datos, así como la ruta del tráfico, antes de dar por hecho que ahorrarás.

---

**Siguiente:** [Parte 2: La capa de transporte y TLS](./06-network-fundamentals-part2.md)

## Referencias de verificación

- https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html
- https://www.rfc-editor.org/rfc/rfc894
- https://www.rfc-editor.org/rfc/rfc6691
- https://www.rfc-editor.org/rfc/rfc4638
- https://www.rfc-editor.org/rfc/rfc5227
- https://www.rfc-editor.org/rfc/rfc792
- https://www.rfc-editor.org/rfc/rfc8899
- https://www.rfc-editor.org/rfc/rfc2328
- https://www.rfc-editor.org/rfc/rfc6811
- https://docs.kernel.org/networking/bridge.html
- https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html
- https://docs.aws.amazon.com/vpc/latest/userguide/egress-only-internet-gateway.html
- https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNRoutingTypes.html
- https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-scenarios.html
- https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-pricing.html
