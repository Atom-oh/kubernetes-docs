# Fundamentos de redes, parte 5: dispositivos de red, conceptos básicos de LAN y WAN

> **Última actualización**: 19 de noviembre de 2026

::: tip Esta es una serie de cinco partes
[Parte 1: El modelo por capas, las capas de enlace y de enrutamiento](./06-network-fundamentals-part1.md) ·
[Parte 2: La capa de transporte y TLS](./06-network-fundamentals-part2.md) ·
[Parte 3: Protocolos de aplicación](./06-network-fundamentals-part3.md) ·
[Parte 4: El recorrido de una solicitud y la nube](./06-network-fundamentals-part4.md) ·
**Parte 5: Dispositivos de red, LAN y WAN** *(este documento)*
:::

En las partes 1 a 4 recorrimos los protocolos capa por capa. Esta parte abarca los **dispositivos** que procesan esos protocolos y los **diseños de LAN y WAN** que los conectan. Las tramas Ethernet, ARP, la coincidencia de prefijo más largo y la definición básica de NAT ya se explican en la [parte 1](./06-network-fundamentals-part1.md), así que no se repiten aquí. En cambio, esta parte se centra en qué examina cada dispositivo, qué decisión toma y dónde fallan la redundancia y la traducción de direcciones.

El alcance corresponde a las áreas de Fundamentos de redes, Acceso a la red y Servicios IP del CCNA (200-301), y al dominio 1 de CompTIA Network+ (N10-009). Los temarios de los exámenes solo sirvieron para estructurar el índice. Las cifras y el comportamiento de los protocolos se verificaron con los estándares y la documentación de fabricantes y de AWS que se citan en Referencias al final; el comportamiento básico de dispositivos como hubs y AP se presenta como una definición general.

Al igual que en la parte 1, cada tema sigue la secuencia **definición → cómo funciona → en qué problemas puede causar en la práctica**.

---

<a id="device-roles"></a>

## 1. Funciones de los dispositivos: quién consulta qué

La forma más clara de distinguir los dispositivos es preguntar **qué tabla consulta el dispositivo** cuando decide adónde enviar lo que llegó por un puerto.

| Dispositivo | Entrada principal | Tabla consultada | Decisión |
|---|---|---|---|
| Hub (repetidor) | Nada (señales de bits) | Ninguna | Repite la señal por todos los demás puertos |
| Switch L2 | MAC de destino + VLAN | Tabla de direcciones MAC | El unidifusión conocida se envía por un puerto; la difusión y los destinos desconocidos se inundan dentro de la VLAN |
| Switch L3 | MAC dentro de una VLAN, IP de destino entre subredes | Tabla MAC + enrutamiento (FIB) | Conmuta dentro de una VLAN y enruta entre VLAN mediante interfaces virtuales por VLAN (SVI) que actúan como puertas de enlace |
| Router | IP de destino | FIB creada a partir de la tabla de enrutamiento | Reenvía al siguiente salto de la ruta con el prefijo más largo, reduce el TTL en 1 y escribe un encabezado L2 nuevo |
| Firewall con estado / NGFW | Tupla de 5 elementos y estado de la conexión; un NGFW también identifica la aplicación | Reglas de políticas + tabla de estado (conexiones) | Las conexiones nuevas se evalúan según las reglas; los paquetes de respuesta posteriores pasan si coinciden con la tabla de estado |
| Balanceador de carga | Tupla de 5 elementos en L4; host, ruta y encabezados HTTP en L7 | Reglas del listener, estado de los grupos de destino | Elige un destino en buen estado y le reenvía el tráfico |
| AP inalámbrico | MAC de la estación, SSID | Lista de estaciones asociadas, asignación de SSID a VLAN | Conecta las tramas 802.11 a la red de distribución cableada |

Puntos que conviene tener en cuenta para cada dispositivo:

- Un **hub** es un dispositivo L1 y nunca examina direcciones. Todo lo que se conecta a él comparte un medio semidúplex, por lo que las transmisiones simultáneas colisionan.
- Un **switch L2** aprende la **MAC de origen** de cada trama asociándola al puerto de entrada y a la VLAN, y elige el puerto de salida a partir de la **MAC de destino**. No modifica la trama (la excepción es añadir o quitar una etiqueta 802.1Q en un trunk).
- Un **switch L3** es hardware de conmutación con enrutamiento integrado. Como en el ejemplo de Cisco, se crea una SVI por VLAN y se usa su dirección como puerta de enlace predeterminada de esa VLAN.
- Un **router** no reenvía a otras interfaces un paquete que recibe como difusión L2 (RFC 1812 §5.3.4, salvo que los destinos sean multidifusión IP), ni reenvía la difusión limitada `255.255.255.255` (§5.3.5.1). Por eso, una interfaz de router (o SVI) delimita un dominio de difusión. Un paquete enrutado recibe un TTL más bajo y nuevas MAC de origen y de destino, pero conserva las mismas direcciones IP salvo que intervenga NAT.
- Un **firewall con estado** realiza seguimiento de las conexiones, así que no hace falta escribir reglas separadas para los paquetes de respuesta. NIST SP 800-41 distingue entre filtros de paquetes, inspección con estado (que mantiene una entrada por conexión en una tabla de estado) y firewalls de aplicaciones y pasarelas proxy; además, denomina UTM a un firewall que incorpora detección de malware y funciones similares. «NGFW» no es un término de NIST; es un término de los fabricantes para productos que agrupan identificación de aplicaciones y usuarios, prevención de intrusiones y funciones similares.
- Un **balanceador de carga** toma decisiones distintas según la capa. En AWS, un ALB evalúa las reglas del listener por orden de prioridad y luego elige un destino del grupo de destinos de la regla; un NLB elige un destino mediante un hash de flujo basado en el protocolo, las IP y los puertos de origen y destino, y el número de secuencia TCP, y mantiene cada conexión TCP en un único destino durante toda su vida útil.
- Un **AP** hace de puente entre las redes inalámbrica y cableada. Es común asignar cada SSID a una VLAN distinta, de modo que las estaciones inalámbricas pasen por las mismas decisiones de switches y routers descritas arriba.

**En la práctica:** al acotar el origen de una falla, busca «la tabla que consulta este dispositivo». En Linux, `bridge fdb show` muestra las MAC aprendidas por un puente, `ip route get <destination>` muestra la decisión de enrutamiento y las herramientas de conntrack muestran la tabla de seguimiento de conexiones (estado y NAT). Si falta la entrada que esperas, la causa está en un paso anterior a ese dispositivo.

### Dominios de colisión y dominios de difusión

**Definición:** un **dominio de colisión** es el alcance de un medio compartido donde colisionan las transmisiones simultáneas; un **dominio de difusión** es el alcance al que llega una trama de difusión L2.

**Cómo funciona:**

- Un hub coloca todos sus puertos en un único dominio de colisión.
- Un switch asigna a cada puerto su propio dominio de colisión. En enlaces dúplex completo, la transmisión y la recepción están separadas y no se producen colisiones (consulta [Ethernet en la parte 1](./06-network-fundamentals-part1.md#ethernet)).
- Una VLAN constituye un dominio de difusión. Si la misma VLAN abarca varios switches conectados mediante trunks, todo ese tramo sigue siendo **un solo** dominio de difusión.
- Las interfaces de router y las SVI no reenvían difusiones, por lo que separan los dominios de difusión.

**Recuento con un ejemplo:** un switch transporta las VLAN 10, 20 y 30, y se conecta a un router (con tres subinterfaces) mediante un trunk. Un puerto del switch tiene conectado un hub con cuatro PC.

| Pregunta | Respuesta | Motivo |
|---|---|---|
| Número de dominios de difusión | 3 | Uno por VLAN; el router detiene las difusiones entre VLAN |
| Dominios de colisión para los cuatro PC conectados al hub | 1 | Un hub es un medio compartido, así que los cuatro PC comparten un dominio de colisión |
| Un host por puerto del switch | 1 por puerto | Los puertos del switch separan los dominios de colisión y el dúplex completo implica que no hay colisiones reales |

**En la práctica:** en un dominio de difusión grande, las difusiones como ARP y DHCP activan la CPU de todos los hosts, y un bucle afecta a más hosts. Por eso las VLAN se mantienen pequeñas y el tráfico entre ellas se enruta.

---

<a id="vlan-trunk"></a>

## 2. VLAN y trunks 802.1Q

La definición de VLAN y la regla de que el tráfico entre VLAN requiere un dispositivo L3 se encuentran en [VLAN en la parte 1](./06-network-fundamentals-part1.md#vlan). Esta sección examina qué contiene realmente la etiqueta y qué puede fallar en un trunk.

### La etiqueta 802.1Q

**Definición:** IEEE 802.1Q inserta una etiqueta de 4 bytes después de la MAC de origen de una trama Ethernet para indicar a qué VLAN pertenece.

**Cómo funciona:** la etiqueta tiene cuatro campos.

| Campo | Tamaño | Significado |
|---|---|---|
| TPID | 16 bits | Valor `0x8100`: indica que la trama tiene una etiqueta 802.1Q |
| PCP | 3 bits | Prioridad de 0 a 7 (802.1p) |
| DEI (antes CFI) | 1 bit | Indica las tramas que pueden descartarse primero cuando hay congestión |
| VID | 12 bits | ID de VLAN. Los valores van de 0 a 4095, pero 0 y 4095 están reservados, así que las VLAN reales usan del 1 al 4094 |

La etiqueta añade 4 bytes, por lo que una trama etiquetada puede tener hasta 1522 bytes; el dispositivo que inserta la etiqueta vuelve a calcular el FCS.

### Puertos de acceso, puertos trunk y VLAN nativa

**Definición:**

- Un **puerto de acceso** pertenece a una VLAN e intercambia tramas sin etiquetar con el host.
- Un **puerto trunk** transporta varias VLAN por un mismo enlace y etiqueta cada trama con su VID.
- La **VLAN nativa** es la VLAN que atraviesa un trunk **sin etiquetar**.

**Cómo funciona:** según la documentación de Cisco Catalyst, la VLAN nativa predeterminada es la **VLAN 1**; el dispositivo asigna a la VLAN nativa las tramas sin etiquetar que recibe por un trunk y envía sin etiquetar las tramas de la VLAN nativa. La VLAN nativa **debe coincidir** en ambos extremos del trunk. Si no coincide, las tramas sin etiquetar de la VLAN de un extremo terminan en otra VLAN en el otro extremo, lo que rompe la separación entre VLAN; Cisco advierte que esto puede provocar bucles de spanning tree. De forma predeterminada, un trunk permite todas las VLAN del 1 al 4094.

**En la práctica:**

- Limita la lista de VLAN permitidas en cada trunk a las que necesita, cambia la VLAN nativa por una VLAN sin usar y mantén la configuración coherente en ambos extremos.
- Linux puede crear una subinterfaz etiquetada con `ip link add link eth0 name eth0.10 type vlan id 10`. Así es como los hipervisores y los nodos Kubernetes bare metal se conectan a un puerto trunk.

### Enrutamiento entre VLAN: router-on-a-stick

Colocar una subinterfaz de router por VLAN en un único trunk permite que un router actúe como puerta de enlace para varias VLAN. La animación de abajo sigue una trama desde el PC-A en la VLAN 10 hasta el PC-B en la VLAN 20. Lo importante es que sube y vuelve a bajar por el mismo cable.

![Animación del enrutamiento entre VLAN. ① El PC-A (VLAN 10, 10.0.10.5) detecta que el destino está en otra subred, así que direcciona la trama a la MAC de la puerta de enlace 10.0.10.1. ② El switch de acceso L2 aprende la MAC de origen en el puerto 1 de la VLAN 10 y envía la trama por el trunk 802.1Q con una etiqueta VLAN 10. ③ La búsqueda de ruta del router para 10.0.20.0/24 elige la subinterfaz .20, reduce el TTL de 64 a 63 y escribe un encabezado L2 nuevo (las direcciones IP no cambian). ④ La trama vuelve por el mismo trunk con la etiqueta VLAN 20. ⑤ El switch quita la etiqueta y reenvía la trama por el puerto de acceso de la VLAN 20; el PC-B (10.0.20.7) la recibe.](../.gitbook/assets/en-basics-06-network-fundamentals-part5-anim-0.svg)

Cuando un switch L3 realiza la misma función, enruta entre las SVI dentro del propio switch en lugar de subir y bajar por un trunk. El tráfico entre VLAN ya no utiliza dos veces el ancho de banda del trunk; por eso se usan switches L3 cuando el tráfico entre VLAN es intenso.

---

<a id="stp-lacp-fhrp"></a>

## 3. Prevención de bucles y redundancia: STP, LACP y FHRP

Los enlaces y dispositivos redundantes aumentan la disponibilidad, pero crean bucles en L2 y plantean el problema de «¿quién es la puerta de enlace predeterminada?» en la puerta de enlace L3. Tres tecnologías resuelven cada una uno de estos problemas.

### STP y RSTP

**Definición:** el protocolo Spanning Tree (STP, IEEE 802.1D) bloquea algunos enlaces redundantes entre switches para que la topología L2 forme un árbol sin bucles. RSTP (802.1w, posteriormente incorporado a 802.1D-2004) es su versión de convergencia rápida.

**Por qué se necesita:** los encabezados IP incluyen un TTL, pero **los encabezados Ethernet no**. Si hay un bucle entre switches, una trama de difusión nunca desaparece: sigue circulando y multiplicándose (una tormenta de difusión), y la misma MAC de origen aparece en varios puertos, por lo que las tablas MAC cambian constantemente.

**Cómo funciona:**

1. **Elección del puente raíz:** el switch con el ID de puente más bajo (prioridad + MAC) se convierte en la raíz. La prioridad predeterminada es 32768; por lo tanto, si no se configura nada, el switch con la MAC más baja, a menudo el más antiguo, se convierte en raíz.
2. **Funciones de los puertos:** cada switch que no es raíz elige su mejor puerto hacia la raíz como **puerto raíz**; en cada segmento, el puerto que envía la mejor BPDU se convierte en **puerto designado**. Los puertos restantes se bloquean (las funciones alternativa y de respaldo en RSTP).
3. **Convergencia:** 802.1D se basa en temporizadores. Los valores predeterminados son: hello, 2 s; antigüedad máxima, 20 s; retardo de reenvío, 15 s. Un puerto pasa dos períodos de retardo de reenvío, unos 30 s, en los estados de escucha y aprendizaje. RSTP reduce los estados a descarte, aprendizaje y reenvío; en enlaces punto a punto, pasa al reenvío mediante un intercambio de propuesta y acuerdo, en vez de esperar a que se cumplan los temporizadores. Los puertos de host se configuran como puertos de borde (PortFast de Cisco) y pasan al reenvío de inmediato.

**En la práctica:** no dejes la prioridad del puente raíz con los valores predeterminados; bájala en los switches de núcleo o distribución para fijarlo donde quieras. Si un switch cualquiera se convierte en raíz, el tráfico da un rodeo por él. Recuerda también que los enlaces bloqueados no transportan tráfico durante el funcionamiento normal. LACP, que se describe a continuación, y la arquitectura spine-leaf de la sección 4 sortean esta limitación de distintas maneras.

### LACP y EtherChannel

**Definición:** la agregación de enlaces (IEEE 802.1AX) agrupa varios enlaces paralelos punto a punto y dúplex completo entre dos dispositivos en un único enlace lógico (un LAG). LACP es el protocolo de control que usan ambos extremos para negociar la agrupación; Cisco llama EtherChannel al enlace agrupado.

**Cómo funciona:** STP ve el LAG como un solo enlace, por lo que no bloquea los enlaces agrupados. Las tramas se asignan a un enlace miembro mediante un hash de valores como direcciones y puertos, de modo que **un mismo flujo siempre usa el mismo enlace**. Cisco documenta la posibilidad de agrupar hasta ocho puertos compatibles.

**En la práctica:** agrupar cuatro enlaces de 10 Gbps no permite que **una** conexión TCP supere los 10 Gbps; la capacidad agregada solo puede aprovecharse con muchos flujos. Añadir miembros al LAG como solución a «una sola tarea de copia de seguridad va lenta» quizá no ayude. Los LAG de AWS Direct Connect también usan LACP para agrupar conexiones en el mismo punto de conexión (no se admiten LAG de varios chasis); los detalles se explican en el [cuaderno de ejercicios avanzado 07: WAN y conectividad híbrida](../networking/expert/07-wan-hybrid-connectivity.md#dx-lag).

### FHRP: VRRP y HSRP

**Definición:** un protocolo de redundancia de primer salto (FHRP) permite que varios routers compartan una **IP virtual y una MAC virtual**, de modo que los hosts puedan seguir funcionando si falla un router, sin cambiar la configuración de su puerta de enlace predeterminada.

**Por qué se necesita:** un host tiene una única dirección de puerta de enlace predeterminada. Si ese router deja de funcionar, el host no puede salir de su subred aunque haya otro router en la misma subred.

**Cómo funciona VRRPv3 (RFC 9568, que reemplaza RFC 5798):**

- Entre los routers con el mismo ID de router virtual (VRID), uno se convierte en **Activo** (Maestro en RFC 5798) y gestiona el tráfico enviado a la IP virtual. La MAC virtual IPv4 es `00-00-5E-00-01-{VRID}` y la IPv6 es `00-00-5E-00-02-{VRID}`.
- El router Activo envía anuncios a la dirección de multidifusión IPv4 `224.0.0.18` mediante el número de protocolo IP 112. El intervalo de anuncio predeterminado es de 100 centésimas de segundo (1 s).
- El router que realmente posee la IP virtual tiene prioridad 255; el valor predeterminado para los routers de respaldo es 100. La prioridad 0 del router Activo indica que ha dejado de participar en VRRP, por lo que un router de respaldo toma el relevo tras esperar solo Skew_Time, en vez de todo el intervalo de caída. La apropiación preventiva está activada de forma predeterminada.
- Un router de respaldo pasa a ser Activo si no recibe anuncios durante `Active_Down_Interval = 3 × advertisement interval + Skew_Time`, donde `Skew_Time = ((256 − priority) × advertisement interval) / 256`. Con prioridad 100 y un intervalo de 1 s, Skew_Time es de aproximadamente 0,61 s, por lo que el relevo se produce al cabo de unos **3,61 s**.

**HSRP:** el FHRP de Cisco, publicado como RFC 2281 (informativo). Los valores predeterminados son hello, 3 s, y hold, 10 s; la MAC virtual de la versión 1 es `0000.0c07.acXX` (XX es el número del grupo).

**En la práctica:** la MAC virtual se mueve al nuevo router Activo, así que los vecinos y los switches deben aprender su nueva ubicación justo después de la conmutación por error (consulta ARP gratuito en [ARP en la parte 1](./06-network-fundamentals-part1.md#arp)). Mide el tiempo de conmutación por error como la suma de los temporizadores FHRP, la convergencia de STP y la convergencia del enrutamiento ascendente.

---

<a id="lan-topologies"></a>

## 4. Topologías de LAN: jerárquica y spine-leaf

### Campus: dos y tres capas

**Definición:** tradicionalmente, las LAN de campus se dividen en las capas de acceso, distribución y núcleo.

| Capa | Función |
|---|---|
| Acceso | El borde de la red donde se conectan los hosts |
| Distribución | Agrega los switches de acceso y proporciona el límite L2/L3, las políticas de acceso y las rutas redundantes |
| Núcleo | La red troncal que conecta todos los bloques, además del centro de datos y la WAN |

**Cómo funciona:** la guía de diseño de Cisco recomienda un diseño de **dos capas (núcleo colapsado)**, que combina distribución y núcleo, para sitios pequeños como un solo edificio; describe el diseño de **tres capas** como adecuado para sitios grandes con varios bloques de distribución, donde la separación facilita el aislamiento de fallas y el control de cambios.

### Centro de datos: spine-leaf

**Definición:** en una estructura spine-leaf (Clos), **cada leaf se conecta a cada spine** (una malla completa entre las dos capas) y los servidores se conectan a los leaf. Este documento supone una estructura básica de dos capas en la que los leaf no se conectan entre sí y los spine tampoco; existen variantes, como el diseño multinivel de Cisco ACI, que sitúa una segunda capa de leaf debajo de la primera.

**Cómo funciona:**

- Los enlaces entre leaf y spine son L3, y ECMP distribuye los flujos por todas las rutas a través de los spine. STP no bloquea nada, así que todos los enlaces ascendentes transportan tráfico a la vez.
- Bajo ese supuesto, el tráfico hacia un servidor conectado a otro leaf siempre sigue la ruta **leaf → spine → leaf**: tres switches (dos enlaces entre switches). Todos los pares de servidores están a la misma distancia, lo que proporciona la latencia uniforme que Cisco menciona como ventaja de este diseño.
- Añade leaf para obtener más puertos y spine para obtener más ancho de banda.

| Comparación | Arquitectura tradicional de tres capas (L2 + STP) | Spine-leaf (L3 + ECMP) |
|---|---|---|
| Enlaces redundantes | STP bloquea algunos | ECMP usa todos |
| Distancia entre servidores | Depende de la ubicación | Constante: leaf → spine → leaf |
| Extensión de L2 | Extiende ampliamente las VLAN | Superposición VXLAN/EVPN cuando se necesita |

**En la práctica:** cuando una VLAN debe abarcar varios leaf en una estructura spine-leaf, ejecuta una superposición VXLAN/EVPN sobre la infraestructura subyacente L3. La manera de demostrar con pruebas los identificadores, las rutas y el plano de datos se explica en el [cuaderno de ejercicios avanzado 03: EVPN para centros de datos](../networking/expert/03-datacenter-evpn.md).

---

<a id="nat-pat-cgnat"></a>

## 5. NAT, SNAT, PAT y CGNAT

La definición básica de NAT y el hecho de que «un dispositivo L3 toca los puertos L4» se explican en [NAT en la parte 1](./06-network-fundamentals-part1.md#nat). Esta sección aclara los términos, muestra cómo se llena realmente una tabla de traducción y cuándo se queda sin capacidad.

### Términos

| Término | Qué modifica | Ejemplo |
|---|---|---|
| NAT básico (incluido el 1:1 estático) | Solo la dirección IP | Una IP privada ↔ una IP pública; cómo una puerta de enlace de Internet de AWS gestiona IPv4 públicas |
| NAPT / PAT | Dirección IP + identificador de transporte (puerto TCP/UDP, ID de consulta ICMP) | Varios hosts internos comparten una IP pública |
| SNAT | Dirección de origen (y puerto) | Tráfico que sale a Internet |
| DNAT | Dirección de destino (y puerto) | Reenvío de puertos, un balanceador de carga que reenvía tráfico a un destino |

RFC 3022 define NAT básico y NAPT como «NAT tradicional». Las sesiones se inician desde la red privada hacia el exterior, y el primer paquete saliente crea la asignación. SNAT y DNAT proceden de los nombres de los destinos de netfilter de Linux; PAT suele implementarse como una forma de SNAT.

### Recorrido por una tabla de traducción PAT

El ejemplo usa espacio privado RFC 1918 para los hosts internos y rangos de documentación RFC 5737 (`203.0.113.0/24`, `198.51.100.0/24`) para la IP pública y el servidor. En la animación de abajo, los dos hosts internos usan deliberadamente **el mismo puerto de origen, 50000**. Con una sola IP pública, el dispositivo NAT los distingue mediante el **puerto** público.

![Animación de PAT. ① El Host-A (10.0.1.10) de la red privada 10.0.1.0/24 envía un paquete desde el origen 10.0.1.10:50000 al servidor 198.51.100.20:443. ② El dispositivo NAT añade la fila de traducción 10.0.1.10:50000 → 203.0.113.10:30001 y envía el paquete con el origen 203.0.113.10:30001. ③ El Host-B (10.0.1.20) también usa el puerto de origen 50000, así que NAT le asigna un puerto distinto en la misma IP pública y añade la fila 10.0.1.20:50000 → 203.0.113.10:30002. ④ La respuesta del servidor vuelve al destino 203.0.113.10:30002 y NAT busca en la tabla por el puerto público y encuentra la fila 2. ⑤ NAT vuelve a escribir el destino como 10.0.1.20:50000 y entrega el paquete al Host-B.](../.gitbook/assets/en-basics-06-network-fundamentals-part5-anim-1.svg)

Al regresar, NAT examina el **destino (IP pública:puerto)**. Si no encuentra ninguna fila coincidente, por ejemplo porque la conexión se abrió desde el exterior o la asignación ya caducó, el paquete no puede llegar a ningún host interno. Por eso, para acceder desde el exterior a un servidor detrás de NAT hace falta una asignación estática aparte (DNAT).

### Agotamiento de puertos

**Cómo funciona:** el campo de puerto tiene 16 bits, así que una sola IP pública solo puede mantener un número limitado de conexiones simultáneas al mismo destino. AWS publica explícitamente el límite de la puerta de enlace NAT:

- Hasta **55 000** conexiones simultáneas **por dirección IPv4 pública y por destino único** (IP de destino, puerto de destino y protocolo)
- Hasta 8 direcciones IPv4 por puerta de enlace NAT (1 principal + 7 secundarias), es decir, hasta 440 000 conexiones al mismo destino; una puerta de enlace NAT pública está limitada de forma predeterminada a 2 IP elásticas, así que se necesita aumentar la cuota
- Cuando no se puede asignar un puerto de origen, la métrica de CloudWatch `ErrorPortAllocation` supera cero
- Una conexión inactiva durante 350 s agota el tiempo de espera; si se vuelve a enviar tráfico por ella después, la puerta de enlace NAT responde con un RST

**En la práctica:** cuando los Pods de cientos de nodos Kubernetes llaman a **una sola API externa** (una IP:443), solo hay un destino, así que ese límite se alcanza primero. Prueba a reutilizar conexiones (keep-alive, grupos de conexiones), añadir IP secundarias, dividir las subredes entre varias puertas de enlace NAT y sacar del recorrido de NAT el tráfico hacia los servicios de AWS compatibles mediante puntos de conexión de VPC (consulta la explicación de las rutas salientes en la [parte 4](./06-network-fundamentals-part4.md)). Para las conexiones que permanecen inactivas, configura TCP keepalive por debajo de 350 s.

### CGNAT y 100.64.0.0/10

**Definición:** CGNAT (NAT de nivel de operador) es una modalidad de NAT a gran escala en la que un operador coloca a muchos abonados detrás de una sola dirección IPv4 pública. A menudo, el tráfico se traduce una vez en el router del abonado y otra en la CGN del operador.

**Cómo funciona:**

- RFC 6598 asigna **`100.64.0.0/10`, el espacio de direcciones compartidas**, para el segmento entre la CGN y el equipo en las instalaciones del cliente (CPE). Es un espacio **separado** de los rangos privados RFC 1918 (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), así que no entra en conflicto con el rango RFC 1918 que el abonado utilice en su red interna.
- Los paquetes y la información de enrutamiento de este rango no deben cruzar los límites del proveedor, y los proveedores deben filtrar los anuncios entrantes que lo incluyan.
- RFC 6888 exige que una CGN admita limitar los puertos externos por abonado y que, cuando se agoten los recursos, descarte el paquete nuevo en lugar de eliminar las asignaciones existentes. Para identificar a un abonado a partir de los registros se necesitan la dirección externa, el puerto externo y la hora exacta.

**En la práctica:**

- Los usuarios móviles y algunos usuarios residenciales pueden compartir una IP pública. Bloquear o limitar la tasa solo por IP puede afectar a usuarios que no tienen relación entre sí, y la investigación de incidentes necesita el **puerto y la hora exacta**, además de la IP.
- Una sucursal detrás de CGNAT no puede aceptar conexiones iniciadas desde el exterior, así que diseña las VPN de sitio a sitio para que se inicien desde la sucursal.
- AWS permite asociar bloques CIDR de `100.64.0.0/10` con una VPC. Esto lo convierte en una opción cuando escasea el espacio de direcciones privadas, pero primero comprueba que ninguna red local ni segmento del operador al que necesites acceder use el mismo rango.

---

<a id="wan-types"></a>

## 6. Tipos de WAN

**Definición:** una WAN conecta sitios separados geográficamente (sedes centrales, sucursales, centros de datos y la nube). La mayor parte se contrata a operadores, así que la pregunta es: «¿qué servicio contratamos?».

| Tipo | Qué se contrata | Enrutamiento y direccionamiento | Ventajas | Aspectos a tener en cuenta |
|---|---|---|---|---|
| Línea arrendada | Un circuito punto a punto de ancho de banda fijo entre dos sitios | Los routers de ambos extremos intercambian rutas directamente | Ancho de banda y latencia uniformes, sin compartir con otros clientes | Un circuito por cada par de sitios, costo elevado |
| MPLS L3VPN | Enrutamiento virtual dedicado al cliente dentro de la red MPLS del operador | Los routers PE del operador asocian las conexiones del cliente a VRF; enrutamiento estático, RIP, OSPF o BGP entre CE y PE | Conectividad entre todos los sitios, SLA del operador | Dependencia del operador, más caro que los circuitos de Internet |
| Internet de banda ancha | Fibra, cable o acceso a Internet similar | Dirección pública o CGNAT, sin control sobre la ruta | Bajo costo por unidad de ancho de banda | Calidad de mejor esfuerzo; la confidencialidad depende de una superposición propia, como IPsec |
| LTE/5G | Acceso de datos móviles | Normalmente detrás de NAT del operador, difícil para conexiones entrantes | Puesta en marcha rápida sin cableado, buena opción de respaldo | Latencia y ancho de banda variables, modelo de tarifas |
| SD-WAN | Una superposición administrada sobre los circuitos anteriores | Las políticas por flujo de aplicación eligen la ruta del túnel | Combina circuitos y permite elegir rutas por aplicación | Persisten las limitaciones de calidad de la infraestructura subyacente |

**Cómo funciona:**

- En **MPLS L3VPN** (RFC 4364), los routers PE del operador mantienen tablas de enrutamiento llamadas VRF junto a la tabla de reenvío predeterminada y asocian el circuito de conexión de cada cliente a una VRF. Las rutas de los clientes transportadas por BGP reciben un prefijo de 8 bytes llamado Route Distinguisher que las convierte en direcciones VPN-IPv4, de modo que no se mezclen dos clientes que usen el mismo rango privado. CE y PE intercambian rutas mediante enrutamiento estático, RIP, OSPF o BGP.
- **SD-WAN** es un modelo de servicio, no un tipo de circuito. MEF 70.2 define el servicio SD-WAN por separado de los servicios de conectividad subyacente (acceso a Internet, MPLS, etc.), define los túneles entre sitios como conexiones virtuales de túnel (TVC) y denomina Policy a las reglas de ruta por flujo de aplicación.
- Los puntos de entrada de la WAN a la nube son AWS Site-to-Site VPN y Direct Connect (consulta el mapeo de la nube en la [parte 4](./06-network-fundamentals-part4.md)). El diseño de redundancia, la selección de rutas BGP, la MTU del túnel y la comparación de costos se explican en el [cuaderno de ejercicios avanzado 07: WAN y conectividad híbrida](../networking/expert/07-wan-hybrid-connectivity.md).

**En la práctica:** al elegir una WAN, registra algo más que el ancho de banda: latencia y fluctuación, cómo funciona la conmutación por error y si los circuitos llegan desde distintos operadores y por rutas distintas (diversidad física). Si dos circuitos comparten un conducto, una sola excavadora puede interrumpir ambos.

---

<a id="cloud-mapping"></a>

## 7. En la nube

La [parte 4](./06-network-fundamentals-part4.md) comparó de forma general los conceptos tradicionales con AWS. Esta tabla se limita a los **dispositivos y las decisiones** que se tratan aquí, e indica qué se mantiene igual y qué cambia.

| Dispositivo o función tradicional | Equivalente en AWS | Qué cambia |
|---|---|---|
| Puerta de enlace predeterminada de la subred (router, SVI) | Router de VPC y tablas de rutas de VPC | AWS reserva la dirección de red de la subred + 1 para el router de VPC; las tablas de rutas incluyen automáticamente una ruta `local` para el CIDR de la VPC |
| FHRP (VRRP, HSRP) | No lo configuras tú | La dirección de puerta de enlace corresponde al router de VPC y las VPC no admiten difusión, así que no hay traspaso L2 de una IP y MAC virtuales; diseña la redundancia con varias AZ y comprobaciones de estado del balanceador de carga |
| Router de borde de Internet + NAT 1:1 estático | Puerta de enlace de Internet (IGW) | Componente redundante y escalado horizontalmente de la VPC que proporciona lógicamente NAT 1:1 a las instancias con direcciones IPv4 públicas |
| Dispositivo PAT | Puerta de enlace NAT | 55 000 conexiones simultáneas por IP y por destino, hasta 8 IP, escala automáticamente de 5 Gbps a 100 Gbps, sin asociación de grupo de seguridad, tiempo de espera por inactividad de 350 s |
| Router de núcleo, concentrador WAN | Transit Gateway | Router virtual regional; cada conexión se asocia a una tabla de rutas y puede propagar rutas a varias tablas |
| Firewall con estado | Grupo de seguridad | Con estado; solo reglas de permiso, se evalúan todas las reglas; nivel de instancia (interfaz de red) |
| ACL sin estado en una interfaz de router | ACL de red | Sin estado; las reglas de permiso y denegación se evalúan en orden ascendente según el número de regla y se aplica la primera coincidencia; nivel de subred; el tráfico de respuesta por puertos efímeros debe permitirse explícitamente |

**Cuándo puede causar una interrupción la diferencia entre el grupo de seguridad y la ACL de red:** una ACL de red no permite automáticamente el tráfico de respuesta. Cuando una instancia de la subred actúa como cliente, la respuesta vuelve a un **puerto efímero** elegido por el sistema operativo de esa instancia, así que la ACL de entrada debe permitir ese rango. Según la documentación de AWS, muchos kernels de Linux usan 32768–61000, Windows Server 2008 y versiones posteriores usan 49152–65535, y las puertas de enlace NAT, ELB y Lambda usan 1024–65535. Si solo se usan grupos de seguridad, las respuestas se permiten automáticamente y este problema no ocurre.

---

## Conclusión

En última instancia, los dispositivos son máquinas que consultan una tabla para tomar una decisión: un switch lee su tabla MAC, un router su FIB, un firewall su tabla de estado, un balanceador de carga sus reglas del listener y un dispositivo NAT su tabla de traducción. La redundancia implica sus propios compromisos en cada nivel: bucles en L2 (STP), distribución por flujo en enlaces agrupados (LACP) y traspaso de la titularidad de una dirección virtual en la puerta de enlace (FHRP).

Al investigar una falla, comprueba «qué había en la tabla del último dispositivo que gestionó correctamente el paquete». Las pruebas que muestran directamente la tabla —por ejemplo, dónde se aprendió una MAC, el resultado de una búsqueda de ruta, una entrada en una tabla de estado o de NAT, o `ErrorPortAllocation` de una puerta de enlace NAT— son más útiles que las conjeturas.

---

## Próximos documentos

- [Cuaderno de ejercicios avanzado 03: EVPN para centros de datos](../networking/expert/03-datacenter-evpn.md): superposiciones VXLAN/EVPN en arquitecturas spine-leaf
- [Itinerario de estudio avanzado de redes](../networking/expert/README.md): mapa completo de cuadernos de ejercicios, incluida la WAN y la conectividad híbrida, la CDN y el borde
- [Itinerario de aprendizaje de redes](../networking/README.md#learning-path): desde contenedores y Services hasta implementaciones de CNI
- [Parte 4: El recorrido de una solicitud y la nube](./06-network-fundamentals-part4.md): el mapeo completo de AWS y Kubernetes

## Referencias

Estándares y RFC

- [IEEE 802.1Q-2022: Bridges and Bridged Networks](https://standards.ieee.org/ieee/802.1Q/10323/)
- [IEEE 802.1AX: Link Aggregation](https://1.ieee802.org/tsn/802-1ax-rev/)
- [RFC 9568: VRRP Version 3 for IPv4 and IPv6](https://www.rfc-editor.org/rfc/rfc9568.html) (reemplaza RFC 5798), [RFC 5798](https://www.rfc-editor.org/rfc/rfc5798.html)
- [RFC 2281: Cisco Hot Standby Router Protocol (HSRP)](https://www.rfc-editor.org/rfc/rfc2281.html)
- [RFC 3022: Traditional IP Network Address Translator](https://www.rfc-editor.org/rfc/rfc3022.html)
- [RFC 6598: IANA-Reserved IPv4 Prefix for Shared Address Space](https://www.rfc-editor.org/rfc/rfc6598.html)
- [RFC 6888: Common Requirements for Carrier-Grade NATs](https://www.rfc-editor.org/rfc/rfc6888.html)
- [RFC 1918: Address Allocation for Private Internets](https://www.rfc-editor.org/rfc/rfc1918.html)
- [RFC 1812: Requirements for IP Version 4 Routers](https://www.rfc-editor.org/rfc/rfc1812.html)
- [RFC 4364: BGP/MPLS IP Virtual Private Networks](https://www.rfc-editor.org/rfc/rfc4364.html)
- [RFC 5737: IPv4 Address Blocks Reserved for Documentation](https://www.rfc-editor.org/rfc/rfc5737.html)
- [NIST SP 800-41 Rev. 1: Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final)
- [MEF 70.2: SD-WAN Service Attributes and Service Framework](https://www.mplify.net/resources/mef-70-2-sd-wan-service-attributes-and-service-framework/) ([PDF](https://www.mplify.net/wp-content/uploads/MEF-70.2.pdf))

Documentación de fabricantes

- [Cisco: Inter-Switch Link and IEEE 802.1Q Frame Format](https://www.cisco.com/c/en/us/support/docs/lan-switching/8021q/17056-741-4.html)
- [Cisco Catalyst 9300: Configuring VLAN Trunks](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-12/configuration_guide/vlan/b_1712_vlan_9300_cg/configuring_vlan_trunks.html)
- [Cisco: Configure InterVLAN Routing with Catalyst Switches](https://www.cisco.com/c/en/us/support/docs/lan-switching/inter-vlan-routing/41260-189.html)
- [Cisco: Understand Rapid Spanning Tree Protocol (802.1w)](https://www.cisco.com/c/en/us/support/docs/lan-switching/spanning-tree-protocol/24062-146.html)
- [Cisco: Understand and Tune Spanning Tree Protocol Timers](https://www.cisco.com/c/en/us/support/docs/lan-switching/spanning-tree-protocol/19120-122.html)
- [Cisco Meraki: Determining the RSTP/STP Root Bridge](https://documentation.meraki.com/MS/Port_and_VLAN_Configuration/Determining_the_RSTP%2F%2F%2F%2FSTP_Root_Bridge_on_an_MS_Switch_network)
- [Cisco: Understand EtherChannel Load Balance and Redundancy](https://www.cisco.com/c/en/us/support/docs/lan-switching/etherchannel/12023-4.html)
- [Cisco: Medium Enterprise Design Profile, LAN Design](https://www.cisco.com/en/US/docs/solutions/Enterprise/Medium_Enterprise_Design_Profile%28MEDP%29/chap2.html)
- [Cisco: Massively Scalable Data Center Network Fabric White Paper](https://www.cisco.com/c/en/us/products/collateral/switches/nexus-9000-series-switches/white-paper-c11-743245.html), [Cisco ACI Multi-tier Architecture White Paper](https://www.cisco.com/c/en/us/solutions/collateral/data-center-virtualization/application-centric-infrastructure/white-paper-c11-742214.html)
- [Linux ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html), [bridge(8)](https://man7.org/linux/man-pages/man8/bridge.8.html), [iptables-extensions(8): SNAT and DNAT targets](https://man7.org/linux/man-pages/man8/iptables-extensions.8.html)

Documentación de AWS

- [NAT gateway basics](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-basics.html), [Troubleshoot NAT gateways](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-troubleshooting.html), [NAT gateway CloudWatch metrics](https://docs.aws.amazon.com/vpc/latest/userguide/metrics-dimensions-nat-gateway.html)
- [Internet gateways](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html)
- [How AWS Transit Gateway works](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html)
- [Compare security groups and network ACLs](https://docs.aws.amazon.com/vpc/latest/userguide/infrastructure-security.html#VPC_Security_Comparison), [Custom network ACLs and ephemeral ports](https://docs.aws.amazon.com/vpc/latest/userguide/custom-network-acl.html)
- [VPC CIDR blocks](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-cidr-blocks.html), [Subnet sizing (reserved addresses)](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html)
- [How Elastic Load Balancing works](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html)
- [Direct Connect link aggregation groups](https://docs.aws.amazon.com/directconnect/latest/UserGuide/lags.html)
