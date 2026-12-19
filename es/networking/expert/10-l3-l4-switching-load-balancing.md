# 10. Switches L3 y switches L4: hardware de reenvío y balanceo de carga

> **Última actualización**: 15 de diciembre de 2026
> **Límites del laboratorio**: solo ejercicio de escritorio. Completarás una hoja de correspondencias y un plan de migración en papel; este cuaderno no configura ningún switch ni balanceador de carga, no crea ningún recurso de AWS ni objeto de Kubernetes y no envía tráfico a ningún sistema.
> **Estado de verificación**:
>
> - **Verificado:**
>   - AWS: las guías de usuario de Elastic Load Balancing para Network, Application y Gateway Load Balancers; la referencia de la API de ELB; la guía de usuario de Amazon VPC (comprobaciones de origen/destino); la guía de AWS Transit Gateway; y la documentación de AWS Load Balancer Controller (anotaciones de Service y la guía de NLB, consultadas en el código fuente de la documentación del controlador en GitHub, `main`).
>   - Estándares: RFC 2991, RFC 2992, RFC 9568, RFC 7239 y la especificación del protocolo PROXY.
>   - Linux y HAProxy: las páginas de Linux Virtual Server, `ipvsadm(8)`, la documentación del kernel de Linux `ip-sysctl` e `ipvs-sysctl`, la documentación de DPVS y el manual de configuración de HAProxy 3.0.
>   - Fabricantes: guías de Cisco NX-OS (modos de switching, regiones ACL TCAM, CoPP, vPC), la ruta de switching de Cisco CEF, las notas sobre polarización de CEF y seguimiento de CRC de Nexus 9000, la nota de TCAM de Cisco Catalyst 4500, la descripción general de la arquitectura de Junos y la página de solución de problemas de filtros de firewall de Junos, y material de F5 sobre SNAT (una guía de estudio para certificación y un capítulo del manual de BIG-IP 11.6, no una guía de producto actual).
> - **No verificado:**
>   - Los tamaños de los búferes y el comportamiento ante micro ráfagas en cualquier plataforma.
>   - Si una plataforma determinada mantiene su tabla de rutas en TCAM.
>   - La duplicación de sesiones L7 o TLS de cualquier fabricante durante una conmutación por error.
>   - El temporizador de envejecimiento MAC predeterminado (no se proporciona ningún valor).
>   - El nombre «half NAT» para NAT solo de destino.
>   - Explicaciones generales ofrecidas sin una cita del fabricante: cómo compara las entradas una TCAM y por qué es costosa, la diferencia entre las tablas de un switch L3 y un router, las definiciones de chasis y stack, las columnas MAC y TTL de los recorridos de la sección 7, el comportamiento de ARP gratuito de los productos que mueven la VIP con la MAC propia de cada unidad y la fila DSR de la tabla de conmutación por error.
>   - Cualquier dato medido: no se configuró ni midió nada; los números del ejercicio corresponden a un escenario ilustrativo.

Al terminar este cuaderno, deberías poder:

- explicar qué hace el ASIC y qué hace la CPU dentro de un switch L3;
- seguir una trama enrutada a través de la tabla MAC, TCAM, FIB y la reescritura de adyacencia;
- seguir las direcciones de origen y destino en los tres modos clásicos de reenvío de un balanceador de carga;
- indicar qué sesiones de cliente sobreviven a la conmutación por error de un balanceador de carga;
- asignar una VIP de un «switch L4» local a un NLB o ALB interno delante de EKS, y enumerar qué cambia.

Este capítulo se basa en [Fundamentos de redes, parte 5](../../basics/06-network-fundamentals-part5.md) y no vuelve a enseñarlos: funciones de los dispositivos ([sección 1](../../basics/06-network-fundamentals-part5.md#device-roles)), VLAN, 802.1Q y router-on-a-stick ([sección 2](../../basics/06-network-fundamentals-part5.md#vlan-trunk)), STP, LACP y VRRP/HSRP ([sección 3](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)), niveles de campus y spine-leaf ([sección 4](../../basics/06-network-fundamentals-part5.md#lan-topologies)), NAT, PAT y agotamiento de puertos ([sección 5](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)) y la primera tabla de correspondencias de AWS ([sección 7](../../basics/06-network-fundamentals-part5.md#cloud-mapping)). RIB, BGP y la diferencia entre la tabla de enrutamiento y la tabla de reenvío del kernel se explican en la [sección 2 del cuaderno 02](./02-routing-policy-convergence.md). VXLAN/EVPN e IRB en una estructura de red se explican en las secciones 1 y 2 del [cuaderno 03](./03-datacenter-evpn.md). ECMP de Transit Gateway a través de VPN se explica en las secciones 3 y 5 del [cuaderno 07](./07-wan-hybrid-connectivity.md). Las anotaciones del lado de Kubernetes para AWS Load Balancer Controller se explican en [AWS Load Balancer Controller](../03-aws-lb-controller.md), y las rutas de inspección GENEVE en [GWLB y GENEVE](../../security/16-gwlb-geneve-inspection.md). Un balanceador de carga Envoy administrado se explica en [ELB para Envoy](../08-elb-for-envoy.md), y la creación de reglas WAF en el [cuaderno 11](./11-waf-rule-engineering.md).

**Preparación:** un editor de texto y los documentos anteriores. No se necesita una cuenta de AWS ni un dispositivo de red. Crear por tu cuenta el lado de AWS implica cargos de balanceador de carga, transferencia de datos y EKS; **es responsabilidad del estudiante asumir esos costos y realizar la limpieza.**

## 1. Lee con una pregunta que responder

| Lectura | Pregunta que debes responder con tus propias palabras |
|---|---|
| [Cisco NX-OS: Configuring Control Plane Policing](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x_chapter_010111.html), [Junos OS architecture overview](https://networkingdocs.hpe.com/documentation/us/en/software/junos/junos-overview/topics/concept/junos-software-architecture.html) | ¿Qué tráfico llega a ver la CPU del switch y por qué hay que limitar la velocidad de ese tráfico? |
| [Cisco: How to Choose the Best Router Switching Path](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/13706-20.html) | ¿Por qué se almacena la información de alcanzabilidad (FIB) por separado de la reescritura MAC (adyacencia)? |
| [RFC 2991](https://www.rfc-editor.org/rfc/rfc2991.html), [RFC 2992](https://www.rfc-editor.org/rfc/rfc2992.html), [Cisco: CEF polarization](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/116376-technote-cef-00.html) | ¿Cuántos flujos cambian de ruta cuando se elimina un siguiente salto ECMP y por qué todos los niveles de switches pueden escoger el mismo enlace? |
| [LVS: VS/NAT](http://www.linuxvirtualserver.org/VS-NAT.html), [VS/DR](http://www.linuxvirtualserver.org/VS-DRouting.html), [ARP problem](http://www.linuxvirtualserver.org/docs/arp.html), [`ipvsadm(8)`](https://git.kernel.org/pub/scm/utils/kernel/ipvsadm/ipvsadm.git/plain/ipvsadm.8) | En cada modo, ¿qué campos de encabezado reescribe el balanceador de carga y en qué dirección viaja la respuesta? |
| [Atributos de grupos de destino de NLB](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html), [Cómo funciona Elastic Load Balancing](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html) | ¿Cuándo ve el destino de un NLB la dirección del cliente y cuándo la del balanceador de carga? |

Después de leer, dibuja en papel un switch L3 y un par de balanceadores de carga, y marca, para cada tabla de las secciones 3 y 6, dónde reside (ASIC, CPU o ambos).

<a id="switch-planes"></a>

## 2. Tres planos en un mismo equipo: control, datos y administración

La guía de seguridad de Cisco NX-OS divide un switch en tres planos: el **plano de datos** «gestiona todo el tráfico de datos», el **plano de control** «gestiona todo el tráfico de control de los protocolos de enrutamiento» y el **plano de administración** ejecuta los componentes que se usan para administrar el dispositivo (SSH, SNMP y similares).

| Plano | Se ejecuta en | Construye o usa | Cómo falla |
|---|---|---|---|
| Datos (reenvío) | ASIC de reenvío o procesador de red de cada tarjeta de línea o del switch fijo | Usa la tabla MAC, las entradas TCAM, la FIB y la tabla de adyacencia programadas en el hardware | Entradas incorrectas o ausentes; descartes al llenarse las colas |
| Control | CPU (supervisor o motor de enrutamiento) | Ejecuta OSPF, BGP, STP, LACP y ARP; construye la RIB e introduce la FIB en el hardware | Convergencia lenta; sobrecarga de la CPU por el tráfico desviado a ella |
| Administración | CPU | SSH, SNMP, API, registro | Se pierde el acceso y no hay visibilidad, aunque el reenvío puede continuar |

Juniper describe la misma separación: el Routing Engine «controla las actualizaciones de enrutamiento y la administración del sistema», y el Packet Forwarding Engine realiza «el switching de paquetes de capa 2 y capa 3, las búsquedas de rutas y el reenvío de paquetes». El Routing Engine deriva «una tabla de rutas activas, llamada tabla de reenvío», «que luego se copia al Packet Forwarding Engine», y Juniper señala que esta tabla «se puede actualizar sin interrumpir el reenvío del router».

**Qué llega a la CPU.** Solo el tráfico dirigido al propio switch (protocolos de enrutamiento, ARP para sus propias direcciones, SSH), además de las excepciones que el hardware no puede gestionar. La nota de Cisco sobre la ruta de switching llama **punt** al segundo caso: CEF «no puede conmutar este paquete» y lo pasa a una ruta de software más lenta. Un switch cuya CPU está ocupada procesando paquetes desviados puede descartar sus propios mensajes keepalive de BGP o LACP; por eso la sección 4 incorpora la protección del plano de control.

**Switch L3 frente a router.** «Los routers enrutan y los switches conmutan» ya no es una regla útil: ambos reenvían paquetes IP mediante una FIB. Las diferencias prácticas son los aspectos en los que se hace hincapié en el diseño, así que consulta la ficha técnica de la plataforma que realmente tienes.

| Propiedad | Switch L3 típico | Router típico |
|---|---|---|
| Densidad de puertos | Muchos puertos Ethernet de una o dos velocidades | Menos puertos, de distintos tipos |
| Reenvío | Canalización ASIC de función fija a velocidad de línea para las funciones admitidas | Procesador de red o ruta de software que admite más funciones por paquete |
| Conjunto de funciones | VLAN, SVI, ACL, QoS, ECMP; capacidad limitada para NAT, túneles o VPN | Tablas de rutas grandes, NAT, IPsec, MPLS, políticas avanzadas |
| Interfaces WAN | Normalmente ninguna | Seriales, Ethernet de operador y, a veces, módulos ópticos o celulares |
| Búferes | A menudo poco profundos y compartidos entre puertos | A menudo más profundos, dimensionados para las diferencias de velocidad WAN |

Este cuaderno no proporciona tamaños de búferes ni de tablas: varían según la plataforma y la versión del software. Si un diseño depende de un valor, búscalo en la documentación de esa plataforma y cítalo.

<a id="forwarding-tables"></a>

## 3. Tablas de reenvío: tabla MAC, TCAM, FIB y adyacencia

### Tabla MAC (CAM)

La búsqueda L2 descrita en la [sección 1 de la parte 5](../../basics/06-network-fundamentals-part5.md#device-roles) es una tabla de coincidencia exacta indexada por (VLAN, MAC). **Aprende** la MAC de origen de cada trama asociándola al puerto de entrada, **envejece** las entradas que no se han visto durante el tiempo de envejecimiento configurado y **difunde** las tramas cuyo destino se desconoce (y las difusiones) a todos los puertos de la VLAN. Una coincidencia exacta encaja en la memoria direccionable por contenido binaria habitual o en tablas hash; por eso la tabla MAC suele llamarse tabla CAM. La difusión de unidifusión desconocida es normal durante un momento después del envejecimiento o de un cambio de topología, y una difusión sostenida es un síntoma: una causa frecuente es una ruta asimétrica en la que una dirección nunca actualiza la entrada MAC.

### TCAM: coincidencia ternaria para ACL, QoS y políticas

Una CAM **ternaria** almacena, para cada bit, 0, 1 o «no importa». La nota de Cisco Catalyst 4500 muestra una entrada ACL que debe «Coincidir: los 32 bits de la dirección IP de origen», mientras que todos los demás campos son «No importa», y explica que la plataforma admite «la lista de control de acceso (ACL) y la función QoS a velocidad de línea mediante la memoria direccionable por contenido ternaria (TCAM)». Una búsqueda en TCAM compara el paquete con todas las entradas a la vez y devuelve la coincidencia de mayor prioridad, así que una ACL de muchas entradas no consume más tiempo por paquete que una ACL de una sola entrada. El mismo mecanismo sirve para la clasificación de QoS y el enrutamiento basado en políticas (PBR), y algunas plataformas también lo usan para la coincidencia de prefijo más largo de la tabla de rutas.

La TCAM es escasa porque cada entrada se compara en paralelo en cada búsqueda, lo que consume área del chip y energía. Por eso, los fabricantes la dividen en regiones por función y permiten redimensionarlas:

- Cisco NX-OS: «Puedes cambiar el tamaño de las regiones de memoria ternaria direccionable por contenido (TCAM) para ACL en el hardware». Con la actualización atómica predeterminada, la guía indica que, si los recursos de TCAM son insuficientes, el dispositivo informa de un error y la actualización de la ACL falla; una actualización no atómica «descarta todo el tráfico hasta que se completa la actualización de la ACL».
- Cisco Catalyst 4500: «Si se agota la TCAM, los paquetes podrían reenviarse por la ruta de la CPU, lo que puede reducir el rendimiento de esos paquetes».
- Junos (QFX): cuando un filtro supera la TCAM disponible, «El filtro no se aplica, pero la operación de confirmación de la configuración del filtro de firewall se completa en el módulo CLI».

La lección es que hay tres comportamientos de fallo distintos en tres plataformas: que una configuración se confirme no demuestra que esté en el hardware. La prueba es la salida de recursos de hardware o de programación de ACL de la plataforma, no la configuración en ejecución.

### FIB y tabla de adyacencia

El plano de control selecciona las rutas que se incorporan a la RIB ([la sección 2 del cuaderno 02](./02-routing-policy-convergence.md) diferencia la tabla de BGP, la tabla de enrutamiento y la tabla de reenvío). El plano de reenvío necesita dos estructuras más pequeñas. La nota de Cisco sobre CEF describe «la separación entre la información de alcanzabilidad (en la tabla Cisco Express Forwarding) y la información de reenvío (en la tabla de adyacencia)»: la FIB responde «qué siguiente salto corresponde a este prefijo», y una adyacencia contiene «una cadena de reescritura de encabezado MAC y una interfaz de salida que se usan para llegar a un host o router adyacente determinado». Ambas están «preconstruidas a partir de la información de la tabla de enrutamiento y de la caché ARP». Muchos prefijos comparten una adyacencia, así que una nueva dirección MAC del siguiente salto modifica una entrada en vez de miles.

<a id="worked-lookup"></a>

### Búsqueda ilustrativa: de VLAN 10 a VLAN 20 mediante SVI

Un switch L3 tiene la SVI VLAN 10 `10.0.10.1/24` y la SVI VLAN 20 `10.0.20.1/24`, ambas con la MAC de router del switch `SW-MAC`. El host A (`10.0.10.5`, `MAC-A`), en el puerto de acceso 1, envía tráfico al host B (`10.0.20.7`, `MAC-B`), en el puerto de acceso 7. A ya ha resuelto su puerta de enlace `10.0.10.1` a `SW-MAC`.

| Paso | Tabla consultada | Resultado | Trama y paquete después de este paso |
|---|---|---|---|
| 1. Entrada por el puerto 1 (acceso, VLAN 10) | Tabla MAC: aprender (VLAN 10, `MAC-A`) → puerto 1 | El destino `SW-MAC` es la MAC del router, así que la trama pasa a la etapa L3 en lugar de a la búsqueda L2 | dst `SW-MAC`, src `MAC-A`, VLAN 10; IP `10.0.10.5` → `10.0.20.7`, TTL 64 |
| 2. ACL de entrada en SVI 10 | TCAM | Permitir (o descartar aquí, antes de cualquier operación de enrutamiento) | Sin cambios |
| 3. Búsqueda de ruta | FIB, coincidencia del prefijo más largo | `10.0.20.0/24` conectado en VLAN 20; adyacencia para `10.0.20.7` | Sin cambios |
| 4. Reescritura de adyacencia | Tabla de adyacencia (construida a partir de ARP) | Cadena de reescritura: dst `MAC-B`, src `SW-MAC`, VLAN 20 de salida | dst `MAC-B`, src `SW-MAC`, VLAN 20; IP sin cambios, **TTL 63**, suma de comprobación del encabezado recalculada |
| 5. Búsqueda L2 de salida | Tabla MAC: (VLAN 20, `MAC-B`) → puerto 7 | Unidifusión conocida, un puerto | Igual |
| 6. ACL de salida y cola | TCAM, luego la cola de salida del puerto | Permitir; se transmite sin etiqueta por el puerto de acceso | Igual |

Si en el paso 4 no se encuentra ninguna entrada ARP para `10.0.20.7`, el hardware aún no tiene una cadena de reescritura, así que el paquete se desvía a la CPU, que envía la solicitud ARP; cada plataforma se comporta de manera distinta en cuanto a retener o descartar los paquetes que llegan mientras tanto. Compáralo con [router-on-a-stick en la parte 5](../../basics/06-network-fundamentals-part5.md#vlan-trunk): se producen los mismos cambios de TTL y de MAC, pero dentro del ASIC del switch, en lugar de tras subir y bajar por un troncal. Las direcciones IP nunca cambian; solo las cambia NAT, que es tarea del balanceador de carga en la sección 7.

<a id="l3-features"></a>

## 4. Funciones y límites de los switches L3

### SVI, puerto enrutado y subinterfaz

| Interfaz | Qué es | Uso típico |
|---|---|---|
| SVI (interfaz VLAN) | Interfaz L3 virtual para toda una VLAN; cualquier puerto de la VLAN puede alcanzarla | Puerta de enlace predeterminada para hosts en puertos de acceso, enrutamiento entre VLAN |
| Puerto enrutado | Puerto físico retirado del switching L2 al que se asigna una dirección IP | Enlaces ascendentes punto a punto en una estructura enrutada (spine-leaf), sin STP en el enlace |
| Subinterfaz | Una interfaz L3 por cada etiqueta 802.1Q en un puerto enrutado | Router-on-a-stick, establecimiento de peering con varias VRF o clientes por un solo enlace |

<a id="ecmp-hashing"></a>

### ECMP y hashing

Cuando hay varios siguientes saltos de igual costo, un switch debe distribuir el tráfico sin reordenar los paquetes de un mismo flujo. Aplica un hash a los campos que identifican un flujo (a menudo la 5-tupla: protocolo, IP de origen y destino, puerto de origen y destino) y asigna el resultado a un siguiente salto, de modo que un flujo siempre siga una misma ruta. [RFC 2991](https://www.rfc-editor.org/rfc/rfc2991.html) y [RFC 2992](https://www.rfc-editor.org/rfc/rfc2992.html) comparan los métodos de asignación según cuántos flujos cambian de ruta al añadir o eliminar un siguiente salto:

| Método | Cómo se elige el siguiente salto | Flujos afectados cuando cambia uno de N siguientes saltos |
|---|---|---|
| Módulo N | hash mod N | (N−1)/N, el más disruptivo |
| Umbral de hash | Cada siguiente salto tiene asignada una región de igual tamaño del espacio de hash | Entre 1/4 y 1/2 |
| Mayor peso aleatorio (HRW) | Cada siguiente salto recibe un peso del hash; gana el más alto | 1/N, pero el trabajo por búsqueda es aproximadamente N veces mayor |

De esto se desprenden dos consecuencias. Primero, un flujo grande no puede usar más de una ruta, igual que un flujo en un LAG ([sección 3 de la parte 5](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)). Segundo, la **polarización**: Cisco define la polarización de CEF como «el efecto que se produce cuando un algoritmo hash elige una ruta determinada», causado por el «uso del mismo algoritmo hash y de la misma entrada de hash» en niveles sucesivos. El conjunto de flujos que el nivel 1 envió al enlace ascendente izquierdo llega al nivel 2 ya filtrado, y si el nivel 2 aplica el mismo hash los envía todos a su propio enlace ascendente izquierdo, dejando los demás inactivos. Entre las soluciones de Cisco están variar la entrada del hash entre niveles, «alternar entre un número par e impar de enlaces ECMP en cada nivel» o añadir al hash un valor por router (un «ID universal»). La alternativa de AWS, ECMP de Transit Gateway a través de túneles VPN, se explica en la [sección 3 del cuaderno 07](./07-wan-hybrid-connectivity.md).

### ACL de hardware

Las ACL se compilan en entradas TCAM (sección 3). Sus límites son la capacidad de la TCAM, la forma en que algunas funciones (rangos de puertos, grupos de objetos) se expanden a varias entradas y el comportamiento de las actualizaciones cuando se modifica algo. Las ACL de hardware sin estado evalúan cada paquete por separado, así que el tráfico de respuesta necesita su propio permiso: la misma lección que se aplica a una ACL de red de VPC en la [sección 7 de la parte 5](../../basics/06-network-fundamentals-part5.md#cloud-mapping). En cambio, un firewall con estado o un balanceador de carga mantiene una tabla de sesiones.

### Protección del plano de control (CoPP)

Cisco: «La protección del plano de control (CoPP) protege el plano de control y lo separa del plano de datos». Las amenazas a las que responde «suelen implicar altas tasas de tráfico dirigido al módulo supervisor o a la CPU»; los dos mecanismos son «la limitación y el control de la velocidad», de modo que el dispositivo «limita los paquetes para evitar que el módulo supervisor quede sobrecargado». En NX-OS, si no se elige ninguna opción durante la configuración inicial, «el software aplica una limitación estricta» (la política `copp-system-p-policy-strict`). Dos consecuencias operativas: una clase de CoPP demasiado restrictiva descarta ARP o BGP legítimos durante una ráfaga y parece un fallo intermitente del protocolo, y `ping` a la dirección propia del switch mide la ruta de la CPU, no la ruta de reenvío.

### Store-and-forward y cut-through

La guía de Cisco Nexus 9000 define los modos. **Cut-through** (el modo predeterminado en esa plataforma) comienza a reenviar «en cuanto el switch ha leído los datos del destino en el encabezado del paquete»; **store-and-forward** «comprueba si hay errores de redundancia cíclica (CRC) en cada trama antes de reenviarla», y en ese modo «se descartan los paquetes con errores FCS». Store-and-forward «se activa automáticamente en un puerto cuando el switch detecta que está sobresuscrito y que la velocidad de entrada supera la capacidad de switching del puerto de salida», por ejemplo, 10G de entrada y 1G de salida. Por tanto, una trama dañada puede atravesar un switch cut-through. La nota de Cisco sobre seguimiento de CRC para Nexus 9000 describe lo que ocurre: el switch no puede comprobar la FCS antes de reenviar, así que reemplaza el CRC por uno deliberadamente inválido (lo «estropea»), reenvía el resto de la trama e incrementa el contador de errores de entrada o de CRC en su propia interfaz de entrada. El siguiente dispositivo cut-through vuelve a contar la trama alterada, así que el switch que informa de errores no tiene por qué ser el origen. Desde NX-OS 10.2(1), un contador de CRC alterados por separado permite distinguir ambos casos; rastrea el problema salto a salto hasta el primer puerto de entrada cuyos errores no estén alterados y comprueba ese enlace.

### Búferes y micro ráfagas

Un switch pone paquetes en cola cuando varios puertos de entrada envían tráfico a un mismo puerto de salida al mismo tiempo. Una **micro ráfaga** es una sobrecarga de este tipo que dura microsegundos o milisegundos: la cola se desborda y descarta paquetes, aunque la media de utilización de un minuto siga mostrando el enlace como poco utilizado. La evidencia es el contador de descartes de salida o de descartes de cola de ese puerto, no el gráfico de utilización. La arquitectura y el tamaño de los búferes varían según la plataforma y no se verifican aquí.

<a id="mlag-vpc"></a>

## 5. Chasis, switches fijos, stacking y MLAG

Un switch de **chasis** tiene módulos supervisores (plano de control, a menudo redundantes), tarjetas de línea (puertos y ASIC de reenvío) y una estructura de switching entre las tarjetas; un switch **fijo** lo tiene todo en una sola caja. Un **stack** conecta varios switches fijos mediante enlaces de stacking para que actúen como un único switch con un solo plano de control, lo que también significa que un fallo de software o una actualización pueden afectar a todos los miembros.

**MLAG** (agregación de enlaces entre varios chasis; la versión de Cisco es vPC) mantiene dos planos de control separados, pero presenta un único par LACP al dispositivo inferior, de modo que un servidor o un switch de acceso puede agrupar enlaces a dos switches ([LACP en la parte 5](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)) sin que STP bloquee ninguno. En la guía de Cisco NX-OS, vPC permite que los enlaces conectados físicamente a dos switches Nexus 9000 aparezcan ante un tercer dispositivo como un único port channel. El **enlace peer** es «el enlace usado para sincronizar el estado entre los dispositivos vPC peer»; el enlace **peer-keepalive** «supervisa que un vPC peer siga activo», y «por el enlace vPC peer-keepalive no circula tráfico de datos ni de sincronización». Si falla el enlace peer mientras el keepalive sigue indicando que el peer está activo, «el dispositivo vPC secundario deshabilita todos los puertos vPC de su dispositivo para evitar bucles y la desaparición o difusión del tráfico». Esa regla es la que evita el split brain: que ambos switches reenvíen de forma independiente con estados MAC y ARP incoherentes.

Los pares de balanceadores de carga (sección 9) afrontan el mismo problema y usan la misma idea: una ruta de heartbeat separada y una regla que determina qué lado se detiene cuando los dos no pueden ponerse de acuerdo.

<a id="slb-vocabulary"></a>

## 6. El «switch L4»: vocabulario

En los centros de datos empresariales y financieros coreanos, **L4 스위치 (switch L4)** es el término del sector para un dispositivo de balanceo de carga de servidores (SLB), y «switch L7» o ADC (controlador de entrega de aplicaciones) designa uno que también trabaja con HTTP. Productos de fabricantes como F5, Citrix (NetScaler), Radware (Alteon), A10 Networks y Piolink cumplen esta función. La sintaxis de comandos varía entre ellos, así que este cuaderno usa términos independientes del fabricante y, cuando resulta útil una implementación concreta de referencia, Linux IPVS (LVS) y HAProxy, cuya documentación es pública.

| Término | Significado | Implementación de referencia |
|---|---|---|
| VIP (IP virtual) y puerto de servicio | Dirección y puerto a los que se conectan los clientes, por ejemplo `10.0.200.100:443` | Servicio virtual IPVS `-t host:port` |
| Servidor real, pool o grupo | Servidores detrás de la VIP, cada uno con una IP, un puerto y un peso | Servidores reales de IPVS; líneas `server` de HAProxy |
| Comprobación de estado | Sonda que retira los servidores reales que fallan: **L3** (eco ICMP; solo demuestra que el host responde), **L4** (conexión TCP; demuestra que algo está escuchando), **L7** (solicitud HTTP con estado o contenido esperado; demuestra que la aplicación responde) | HAProxy `check` considera que un servidor está disponible «cuando se puede establecer una conexión»; con `option httpchk`, «las respuestas 2xx y 3xx se consideran válidas» |
| Planificación | Cómo una nueva conexión elige un servidor: round robin, round robin ponderado, menos conexiones, menos conexiones ponderadas, hash de origen o de destino | IPVS `rr`, `wrr`, `lc`, `wlc` (el predeterminado), `sh`, `dh`, `mh` (hashing Maglev) |
| Persistencia (afinidad) | Enviar las conexiones posteriores del mismo cliente al mismo servidor: por **IP de origen** (cualquier protocolo, pero falla para muchos usuarios detrás de una misma NAT) o mediante una **cookie** insertada (solo HTTP) | IPVS `-p [timeout]`, 300 segundos predeterminados; HAProxy `cookie <name> insert`, que se inserta «si el cliente todavía no tenía una cookie» |
| Tabla de sesiones (conexiones) | Estado por conexión: IP:puerto del cliente, VIP:puerto, servidor elegido, asignación NAT, estado TCP, temporizadores | IPVS mantiene una tabla hash de conexiones y elimina una entrada cuando la conexión «termina o agota el tiempo de espera» |

Una **tabla de persistencia** es independiente de la tabla de sesiones: asigna un cliente (por ejemplo, su IP de origen) a un servidor durante el tiempo de espera de persistencia, incluso entre conexiones; en cambio, una entrada de sesión existe solo mientras dura una conexión.

<a id="lb-forwarding-modes"></a>

## 7. Modos de reenvío con recorridos de encabezados

Los tres modos clásicos se diferencian por **lo que reescribe el balanceador de carga** y, por tanto, por **el recorrido de respuesta**. IPVS los denomina directamente: `-m` enmascaramiento (NAT), `-g` gatewaying (enrutamiento directo, el valor predeterminado de `ipvsadm`) y `-i` túnel IP-in-IP.

Direcciones: cliente `10.1.20.50` en una LAN de usuarios (llega al centro de datos a través de routers), puerto efímero `51000`.

### NAT en línea (solo NAT de destino, modo gateway)

El balanceador de carga se sitúa **entre** dos subredes: la VIP `10.0.100.10:443` en su lado frontal, los servidores reales `10.0.200.11` y `10.0.200.12` escuchando en el puerto `8443` detrás de él, y la dirección de su lado posterior `10.0.200.1` es la **puerta de enlace predeterminada de los servidores reales**. La página de LVS indica este requisito: «la ruta predeterminada de los servidores reales debe ser el servidor virtual». LVS llama a este modo VS/NAT (`ipvsadm -m`), y algunos textos lo llaman half NAT. No es lo que DPVS llama NAT completa (FNAT): en ese modo se reescriben ambas direcciones, y la documentación de DPVS dice que «las direcciones de cliente originales se sustituyen por las direcciones locales de DPVS en el modo de reenvío Fullnat». Ese es el caso SNAT de un solo brazo que se presenta a continuación: «un solo brazo» describe la topología, «NAT completa» la traducción.

| Salto | IP:puerto de origen | IP:puerto de destino | Quién reescribió qué | L2 y TTL |
|---|---|---|---|---|
| Cliente → LB | `10.1.20.50:51000` | `10.0.100.10:443` | Todavía nadie | MAC src = último router, MAC dst = lado frontal del LB; el TTL ya se redujo en cada router del trayecto |
| LB → servidor | `10.1.20.50:51000` | `10.0.200.11:8443` | LB: destino (DNAT), se crea una entrada de sesión | MAC src = lado posterior del LB, MAC dst = servidor; TTL −1 (el LB enruta el paquete) |
| Servidor → LB (respuesta, a través de la puerta de enlace predeterminada) | `10.0.200.11:8443` | `10.1.20.50:51000` | Nadie; el servidor ve la **dirección real del cliente** | MAC src = servidor, MAC dst = lado posterior del LB (puerta de enlace del servidor); el TTL lo establece el servidor |
| LB → cliente | `10.0.100.10:443` | `10.1.20.50:51000` | LB: restablece el origen a la VIP usando la entrada de sesión | MAC src = lado frontal del LB, MAC dst = siguiente router hacia el cliente; TTL −1 |

### SNAT de un solo brazo (modo de un solo brazo)

El balanceador de carga se conecta a una VLAN del switch L3, en el mismo segmento que los servidores; estos conservan el switch L3 `10.0.200.1` como puerta de enlace. VIP `10.0.200.100:443`, dirección de traducción del balanceador de carga `10.0.200.5`.

| Salto | IP:puerto de origen | IP:puerto de destino | Quién reescribió qué | L2 y TTL |
|---|---|---|---|---|
| Cliente → LB | `10.1.20.50:51000` | `10.0.200.100:443` | Todavía nadie | Enrutado por el switch L3: MAC src = SVI del switch, MAC dst = LB; TTL −1 en el switch |
| LB → servidor | `10.0.200.5:40001` | `10.0.200.11:8443` | LB: destino **y** origen (SNAT a su propia dirección, puerto nuevo) | Misma VLAN: MAC src = LB, MAC dst = servidor; el TTL depende del producto (un reenviador NAT lo reduce; un proxy completo envía un paquete nuevo con su propio TTL) |
| Servidor → LB | `10.0.200.11:8443` | `10.0.200.5:40001` | Nadie; la respuesta va dirigida al LB, así que vuelve a él independientemente de cuál sea la puerta de enlace del servidor | Misma subred, por lo que no se usa la puerta de enlace: MAC src = servidor, MAC dst = LB; el TTL lo establece el servidor |
| LB → cliente | `10.0.200.100:443` | `10.1.20.50:51000` | LB: restablece ambas direcciones según la entrada de sesión | MAC src = LB, MAC dst = SVI del switch (puerta de enlace del LB); TTL como en el salto LB → servidor |

El material de formación de F5 describe SNAT como «un componente esencial en las configuraciones de un solo brazo, que impide que el servidor responda directamente al cliente», y su guía de clústeres indica que, con SNAT Auto Map, «cada respuesta del servidor vuelve a través del dispositivo de origen». El costo es que **el servidor ve `10.0.200.5`, no al cliente**. En L7, el balanceador de carga puede añadir `X-Forwarded-For`; en L4, se pierde la dirección del cliente salvo que el servidor acepte un encabezado de protocolo PROXY (sección 8). La dirección de traducción también es un pool PAT con puertos de 16 bits, así que muchísimas conexiones concurrentes a un único puerto de servidor pueden agotarlo ([sección 5 de la parte 5](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)).

<a id="dsr"></a>

### Retorno directo del servidor (DSR, enrutamiento directo)

El balanceador de carga y los servidores comparten un segmento L2. La VIP `10.0.200.100` está configurada en el balanceador de carga **y** en el loopback (o una interfaz dummy) de cada servidor. El balanceador elige un servidor y, según la descripción de LVS, «simplemente cambia la dirección MAC de la trama de datos por la del servidor elegido y la retransmite en la LAN».

| Salto | IP:puerto de origen | IP:puerto de destino | L2 y TTL |
|---|---|---|---|
| Cliente → LB | `10.1.20.50:51000` | `10.0.200.100:443` | Enrutado por el switch L3: MAC src = SVI del switch, MAC dst = LB; TTL −1 en el switch |
| LB → servidor | `10.1.20.50:51000` | `10.0.200.100:443` (sin cambios) | LB: MAC src = LB, MAC dst = MAC del servidor 1; encabezado IP intacto, así que el TTL no cambia |
| Servidor → cliente (directo, a través de `10.0.200.1`) | `10.0.200.100:443` | `10.1.20.50:51000` | El servidor responde desde la VIP de su loopback: MAC src = servidor, MAC dst = SVI del switch; el TTL lo establece el servidor |

De aquí se desprenden tres requisitos:

- **Supresión de ARP.** Si los servidores respondieran a ARP por la VIP, «los paquetes dirigidos a la VIP podrían enviarse al balanceador de carga en un momento y a un servidor real en otro», y las conexiones fallarían. Solo el balanceador de carga puede responder. En Linux, `arp_ignore=1` responde «solo si la dirección IP de destino es una dirección local configurada en la interfaz de entrada», así que una VIP en `lo` no se anuncia en `eth0`; `arp_announce=2` hace que el host «use siempre la mejor dirección local para este destino» como origen de sus propias solicitudes ARP, de modo que nunca anuncia la VIP ([ip-sysctl del kernel](https://docs.kernel.org/networking/ip-sysctl.html)).
- **Mismo segmento L2.** Solo cambia la MAC, así que la página de LVS exige que el balanceador de carga y cada servidor «estén conectados directamente entre sí mediante un único segmento LAN ininterrumpido». El modo de túnel IPVS (`-i`) elimina esa limitación al encapsular el paquete hacia el servidor.
- **Sin L7.** El balanceador de carga nunca ve la respuesta: LVS señala que, en DR y TUN, «LinuxDirector solo está en la mitad de la conexión de cliente a servidor». El servidor, no el balanceador de carga, completa el enlace TCP, así que el balanceador elige el servidor al recibir el SYN, antes de que exista una solicitud HTTP. Por tanto, no puede enrutar según la solicitud, insertar una cookie o un encabezado, descargar TLS ni ver los códigos de respuesta. La ventaja de DSR es que el tráfico de respuesta, que suele ser la dirección de mayor volumen, evita el balanceador de carga.

<a id="return-symmetry"></a>

### Simetría de la ruta de retorno

| | NAT en línea (solo destino) | SNAT de un solo brazo | DSR |
|---|---|---|---|
| El LB reescribe | IP de destino (y puerto) en la entrada, y el origen en la salida | Origen y destino en ambas direcciones | Solo la MAC de destino |
| La puerta de enlace del servidor debe ser | El balanceador de carga | Cualquiera (la respuesta va dirigida al LB) | Cualquier router; no el LB |
| El servidor ve la IP del cliente | Sí | No (se necesita XFF o el protocolo PROXY) | Sí |
| El LB ve las respuestas | Sí | Sí | No |
| ¿Son posibles las funciones L7? | Sí, si el producto funciona como proxy | Sí, si el producto funciona como proxy | No |

El modo NAT en línea **falla cuando la ruta de retorno es asimétrica**. Supongamos que un servidor obtiene una segunda ruta a la LAN de usuarios a través de otro router (una nueva ruta predeterminada de administración, una ruta estática añadida durante la resolución de problemas o ECMP que evita el balanceador de carga). La respuesta sale entonces con origen `10.0.200.11:8443` y nunca atraviesa el balanceador de carga, así que nadie la reescribe para que vuelva a ser la VIP. La pila TCP del cliente recibe un SYN-ACK de una dirección con la que nunca se comunicó y no lo asocia a su conexión, que se reintenta y falla; mientras tanto, la entrada de sesión del balanceador de carga no recibe respuesta y agota el tiempo de espera. SNAT de un solo brazo evita el problema por diseño, por eso es la opción habitual cuando el balanceador de carga no debe ser la puerta de enlace de los servidores. La misma regla de simetría se aplica a cualquier dispositivo intermediario con estado, incluidos los dispositivos de inspección que hay detrás de un GWLB ([GWLB y GENEVE](../../security/16-gwlb-geneve-inspection.md), sección 3).

<a id="l4-vs-l7"></a>

## 8. L4 frente a L7: división de conexiones, TLS e IP del cliente

Un balanceador de carga **L4** en modo NAT o DSR reenvía los paquetes del cliente: hay una sola conexión TCP, del cliente al servidor, y el balanceador de carga solo reescribe encabezados y mantiene el estado. Un balanceador de carga **L7** es un **proxy**: termina la conexión TCP (y, por lo general, TLS) del cliente y abre una conexión separada al servidor, de modo que hay dos conexiones con números de secuencia, ventanas y tiempos de espera distintos. Muchos productos de switch L4 pueden hacer ambas cosas por VIP; el modo determina qué es posible.

| Función | Reenvío L4 | Proxy L7 |
|---|---|---|
| Datos de decisión | 5-tupla al inicio de la conexión | Host, ruta, encabezados y cookies de cada solicitud |
| Conexiones TCP | Una, de extremo a extremo | Dos (lado del cliente y lado del servidor), posiblemente reutilizadas entre clientes |
| TLS | Pasa sin terminar; el servidor tiene el certificado | Termina (se descarga) en el LB, con opción de volver a cifrar hacia el servidor |
| Persistencia | IP de origen (o hash de origen) | Inserción de cookie o cookie de la aplicación, además de IP de origen |
| IP del cliente en el servidor | Origen del paquete, si el modo lo conserva (NAT en línea, DSR) | Se pierde a nivel de paquete; se transporta en un encabezado |

**Transmisión de la dirección del cliente.** Un proxy puede añadir `X-Forwarded-For`. No es un estándar; [RFC 7239](https://www.rfc-editor.org/rfc/rfc7239.html) estandariza el encabezado `Forwarded` con el mismo fin. La documentación de ALB de AWS advierte que las entradas de `X-Forwarded-For` «solo se pueden considerar fiables si las añaden sistemas debidamente protegidos dentro de la red»: el cliente puede enviar su propio valor, así que el servidor debe leer la entrada añadida por el último proxy de confianza, no la primera.

Para protocolos que no sean HTTP, o para un flujo TLS que el balanceador de carga no descifra, el **protocolo PROXY** transmite la dirección. Su especificación define un encabezado «colocado por el iniciador de la conexión al comienzo de cada conexión» con las direcciones y los puertos de origen y destino; la versión 1 es texto legible y la versión 2 es binaria y «comienza con un bloque constante de 12 bytes que contiene la firma del protocolo». El protocolo es «deliberadamente sin estado»: el emisor no espera al receptor, así que un servidor que no espere el encabezado lo lee como datos de aplicación y la solicitud falla. Ambas partes deben habilitarlo a la vez, incluidas las comprobaciones de estado (sección 10).

<a id="lb-ha"></a>

## 9. Pares de alta disponibilidad: conmutación por error de VIP, sincronización de sesiones y qué sobrevive

Los switches L4 casi siempre se implementan como un **par activo-en espera** que comparte la VIP, la misma idea que un protocolo de redundancia de primer salto ([VRRP en la parte 5](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)). Muchos productos usan el propio VRRP o un protocolo del fabricante a través de un enlace dedicado de heartbeat.

1. **Detección del fallo.** El nodo en espera deja de recibir heartbeats durante el intervalo de detección. En VRRPv3 ([RFC 9568](https://www.rfc-editor.org/rfc/rfc9568.html)), ese intervalo es `Active_Down_Interval`, aproximadamente 3,61 s con los valores predeterminados que se explican en la parte 5.
2. **Toma de control de la dirección.** El nuevo nodo activo pasa a ser propietario de la VIP y, en VRRP, de la MAC virtual. RFC 9568 exige que el router que se convierte en activo «difunda un mensaje ARP gratuito que contenga la dirección MAC del router virtual» para cada dirección IPv4. Con la MAC virtual de VRRP, la asignación IP-MAC no cambia, así que el mensaje sirve sobre todo para que los switches que aprenden vuelvan a aprender la MAC en el nuevo puerto; RFC 9568 pide al protocolo «desencadenar un mensaje inmediatamente después de pasar al estado de router activo para actualizar el aprendizaje de MAC». Los productos que mueven la VIP usando la MAC propia de cada unidad funcionan de otra manera: todas las cachés ARP, incluida la del switch L3, deben aceptar la nueva asignación.
3. **Continuación de las conexiones existentes.** Esto requiere **sincronización de estado**. IPVS tiene un daemon de sincronización en el kernel: «El daemon maestro que se ejecuta en el balanceador de carga principal difunde periódicamente los cambios en las conexiones, y el daemon de respaldo [...] crea las conexiones correspondientes», de modo que, después de tomar el control, el respaldo «tiene el estado de casi todas las conexiones». La página de LVS enumera lo que debe enviarse por conexión: `<Protocol, CIP:CPort, VIP:VPort, RIP:RPort, Flags, State>`.

**Qué sobrevive a una conmutación por error:**

| Tipo de sesión | Con sincronización de conexiones | Sin sincronización |
|---|---|---|
| Conexión L4 a través de NAT en línea o SNAT de un solo brazo | Normalmente continúa: el respaldo tiene la entrada de traducción; las conexiones modificadas desde el último mensaje de sincronización todavía pueden fallar («casi todas») | Falla: el respaldo no tiene traducción para los paquetes de una conexión en curso, así que el cliente debe volver a conectarse |
| Conexión L4 en DSR | Continúa si el respaldo envía los siguientes paquetes al mismo servidor (entrada sincronizada o hash determinista) | Solo puede sobrevivir si el hash del respaldo elige el mismo servidor |
| Conexión L7 o con TLS terminado | El balanceador de carga es en sí mismo un extremo TCP y TLS, así que una entrada de tabla no conserva el estado del socket ni el de TLS; considera estas conexiones interrumpidas salvo que el fabricante documente una duplicación completa (no verificada aquí) | Se interrumpe |
| Registro de persistencia (IP de origen a servidor) | Solo sobrevive si el producto también sincroniza la tabla de persistencia; compruébalo. IPVS lo hace: `sync_persist_mode` 0 (el predeterminado) sincroniza «todos los tipos de conexiones», y el modo 1 omite las conexiones normales de los servicios persistentes y sincroniza «solo las plantillas de persistencia» ([ipvs-sysctl del kernel](https://docs.kernel.org/networking/ipvs-sysctl.html)) | Se pierde: la siguiente conexión podría llegar a otro servidor |
| Persistencia mediante cookie HTTP | Sobrevive: la identidad del servidor está en la cookie del cliente | Sobrevive |

De la tabla se desprenden dos pruebas prácticas: mide la conmutación por error con una conexión de larga duración (una transferencia de archivos o un WebSocket), no solo con solicitudes nuevas; y, en un producto que mueve la VIP usando la MAC propia de cada unidad, comprueba que el ARP gratuito haya actualizado realmente la entrada ARP del switch L3. Una entrada obsoleta ahí es la causa clásica de «el respaldo tomó el control, pero durante varios minutos nada funciona».

<a id="aws-mapping"></a>

## 10. Correspondencia con AWS y EKS

La [sección 7 de la parte 5](../../basics/06-network-fundamentals-part5.md#cloud-mapping) ya relaciona la puerta de enlace predeterminada y la SVI con el router de VPC y las tablas de rutas; FHRP con «no lo configuras tú»; el firewall con estado con los grupos de seguridad, y las ACL de router con las ACL de red. Las filas siguientes añaden los conceptos de switching y balanceo de carga de este cuaderno. Todos los balanceadores de carga de este curso son **internos**: sus nodos «solo tienen direcciones IP privadas». Si los usuarios de Internet deben acceder al servicio, la única entrada pública es CloudFront a través de un origen de VPC hasta un ALB interno ([cuaderno 08](./08-cdn-edge-delivery.md#edge-origin-path)).

| Concepto local | Equivalente en AWS | Qué cambia (según la documentación de AWS) |
|---|---|---|
| SVI como puerta de enlace de subred, FIB de hardware | Router de VPC, tabla de rutas de subred | No hay una puerta de enlace visible mediante ARP que administres; consulta la [sección 7 de la parte 5](../../basics/06-network-fundamentals-part5.md#cloud-mapping) |
| ECMP entre enlaces ascendentes | ECMP de Transit Gateway a través de conexiones VPN | Requiere la opción de compatibilidad con ECMP de VPN y enrutamiento dinámico; «ECMP no se admite entre distintos tipos de conexión» y no se admite la relajación de AS-path. Detalles en el [cuaderno 07](./07-wan-hybrid-connectivity.md) |
| VIP de switch L4 | **NLB** interno | La VIP pasa a ser un nombre DNS; ELB crea «una interfaz de red para cada zona de disponibilidad», cada una con su propia IP privada estática, y el registro DNS tiene un TTL de 60 segundos |
| Planificación L4 | Hash de flujo de NLB | No se puede elegir el algoritmo: hash de flujo sobre «el protocolo», la IP y el puerto de origen, la IP y el puerto de destino y «el número de secuencia TCP»; cada conexión TCP permanece en un destino «durante toda la conexión» |
| Persistencia por IP de origen | `stickiness.type` = `source_ip` de NLB | No se admite en listeners TLS ni QUIC; los clientes detrás de una misma NAT llegan todos a un único destino; el balanceador de carga «podría restablecer las sesiones persistentes» cuando cambien el estado o los miembros de los destinos |
| IP del cliente en el servidor | `preserve_client_ip.enabled` de NLB | Valores predeterminados: habilitado para destinos de instancia; habilitado para destinos IP con UDP; **deshabilitado** para destinos IP con TCP o TLS. No se admite «cuando se llega a los destinos a través de un transit gateway»; no se admite el NAT loopback (un destino que se conecta a su propio NLB) cuando está habilitado |
| Protocolo PROXY en la VIP L4 | `proxy_protocol_v2.enabled` de NLB | El NLB antepone un encabezado de la versión 2 y conserva los encabezados existentes, así que un destino puede recibir más de uno; las conexiones de comprobación de estado también incluyen el encabezado (sin información del cliente) |
| ADC L7 (inserción de cookies, XFF, descarga de TLS) | **ALB** interno | Reglas del listener en orden de prioridad; el modo de procesamiento de `X-Forwarded-For` es `append` de manera predeterminada; multiplexación de conexiones a destinos; cookie `AWSALB` de duración determinada (generada por el balanceador de carga) o cookie basada en la aplicación; las sesiones persistentes requieren el balanceo de carga entre zonas |
| Planificación L7 | `load_balancing.algorithm.type` de ALB | `round_robin` (predeterminado), `least_outstanding_requests`, `weighted_random` |
| Comprobaciones de estado L3, L4 y L7 | Comprobaciones de estado de grupos de destino | NLB: TCP de manera predeterminada, intervalo de 30 s, umbral de estado correcto 5, incorrecto 2, comparador HTTP `200-399`. ALB: HTTP `GET` de manera predeterminada, ruta `/`, tiempo de espera de 5 s, intervalo de 30 s, comparador `200`. No hay opción ICMP. Si fallan todos los destinos, ambos **permiten el paso** y envían tráfico a todos los destinos |
| Drenaje de conexiones | Retardo de anulación del registro | 300 segundos de manera predeterminada (rango de 0 a 3600) |
| Tiempo de espera de la tabla de sesiones | Tiempo de inactividad TCP de NLB | 350 segundos de manera predeterminada (configurable en listeners TCP; fijo en listeners TLS) |
| Cadena de seguridad en línea (firewall, IPS entre el LB y los servidores) | **GWLB** con endpoints de GWLB | Opera en L3, escucha en todos los puertos, mantiene la afinidad del flujo mediante 5-tupla (predeterminada), 3-tupla o 2-tupla y se comunica con los dispositivos mediante «el protocolo GENEVE en el puerto 6081». Consulta [GWLB y GENEVE](../../security/16-gwlb-geneve-inspection.md) |
| Par activo-en espera, conmutación por error de VIP | Nodos de balanceador de carga en varias AZ | No hay ARP gratuito ni movimiento de VIP: en un NLB, la IP de una zona cuyos grupos de destino no tengan destinos en buen estado se elimina del DNS. Un ALB requiere al menos dos AZ. El balanceo entre zonas está activado para ALB y desactivado de manera predeterminada para NLB |
| Sincronización de sesiones durante la conmutación por error | Sin equivalente visible para el cliente | Cuando un destino de NLB deja de estar en buen estado, el NLB «envía un TCP RST» para las conexiones de sus clientes, salvo que permita el paso (el atributo de terminación de conexiones está configurado como `true` de manera predeterminada) |
| DSR | No documentado | En este cuaderno no se encontró un modo de retorno directo del servidor en la documentación de ELB, y las VPC no admiten difusión ([sección 7 de la parte 5](../../basics/06-network-fundamentals-part5.md#cloud-mapping)), por lo que no está disponible el comportamiento ARP de segmento compartido del que depende DSR. Las comprobaciones de origen/destino de EC2, habilitadas de manera predeterminada, implican que una instancia «debe ser el origen o el destino de cualquier tráfico que envíe o reciba», así que una respuesta cuyo origen sea una VIP que no pertenece a su interfaz de red no supera esa comprobación, a menos que se deshabilite. Planifica que las respuestas vuelvan a pasar por el balanceador de carga |

**El lado de EKS.** [AWS Load Balancer Controller](../03-aws-lb-controller.md) convierte un `Ingress` en un ALB y un `Service` de tipo `LoadBalancer` en un NLB, pero solo si reconcilia ese Service. Su guía de NLB indica que, de manera predeterminada, esos Service los reconcilia el controlador integrado de `kube-controller-manager` o `cloud-controller-manager`, y que el controlador se hace cargo cuando `spec.loadBalancerClass` es `service.k8s.aws/nlb`. Este curso instala el controlador con `enableServiceMutatorWebhook: false` ([AWS Load Balancer Controller](../03-aws-lb-controller.md), valores de Helm), así que nada establece esa clase por ti: cada Service NLB debe establecerla. Los nombres de anotación siguientes proceden de la referencia de anotaciones del controlador: `service.beta.kubernetes.io/aws-load-balancer-scheme` (valor predeterminado `internal`), `service.beta.kubernetes.io/aws-load-balancer-nlb-target-type` (`ip` envía directamente a las IP de Pod), `service.beta.kubernetes.io/aws-load-balancer-target-group-attributes` (por ejemplo `stickiness.enabled=true,stickiness.type=source_ip` o `preserve_client_ip.enabled=true`), `service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol` y `-healthcheck-path`; para ALB, `alb.ingress.kubernetes.io/scheme`, `alb.ingress.kubernetes.io/target-type` y `alb.ingress.kubernetes.io/target-group-attributes`.

**Riesgo de seguridad.** La misma referencia documenta que, salvo que se indique lo contrario, el controlador abre el grupo de seguridad frontal del balanceador de carga a `0.0.0.0/0` (valor predeterminado de `service.beta.kubernetes.io/load-balancer-source-ranges` y de `alb.ingress.kubernetes.io/inbound-cidrs`). Un esquema interno limita la posibilidad de llegar al balanceador a las redes con rutas a la VPC, pero este curso nunca acepta una regla de entrada `0.0.0.0/0`. En su lugar, proporciona al controlador tu propio grupo de seguridad. En este fragmento, `sg-0aaaexample` es un grupo de seguridad que creas por separado y cuyas únicas reglas de entrada permiten TCP 443 desde los rangos de clientes locales del escenario de la sección 11, `10.1.0.0/16` y `10.9.0.1/32`:

```yaml
# Fragment of a Service; not a complete manifest. The security group
# sg-0aaaexample admits only TCP 443 from 10.1.0.0/16 and 10.9.0.1/32
# (on-premises clients). The HTTPS health check uses the traffic port (8443).
metadata:
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internal"
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-security-groups: "sg-0aaaexample"
    service.beta.kubernetes.io/aws-load-balancer-manage-backend-security-group-rules: "true"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol: "https"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-path: "/health"
    service.beta.kubernetes.io/aws-load-balancer-target-group-attributes: "preserve_client_ip.enabled=true,stickiness.enabled=true,stickiness.type=source_ip"
spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
```

La referencia del controlador indica que, al especificar `aws-load-balancer-security-groups`, también hay que establecer explícitamente `manage-backend-security-group-rules`; de lo contrario, su valor predeterminado es `false`, y se ignora `load-balancer-source-ranges`. Los rangos de origen también se ignoran cuando no está habilitada la preservación de la IP del cliente (el valor predeterminado para destinos IP), otra razón para confiar en el grupo de seguridad propio. Para un ALB, `alb.ingress.kubernetes.io/security-groups` también reemplaza a `inbound-cidrs`.

<a id="vip-migration-exercise"></a>

## 11. Ejercicio: migrar una VIP de un par de switches L4 a EKS

Ejercicio de escritorio. Prepararás una hoja de correspondencias y un plan de transición; no construirás nada. Marca el resultado como **escenario ilustrativo, no medido**.

**Escenario.** Una aplicación interna de revisión de préstamos se sirve actualmente mediante un par de switches L4:

| Elemento | Valor actual |
|---|---|
| VIP | `10.0.200.100:443`, nombre DNS `loan.corp.example` (TTL de 300 s) |
| Modo | SNAT de un solo brazo; dirección de traducción `10.0.200.5`; TLS pasa a los servidores sin terminarse (sin descarga) |
| Servidores reales | Cuatro máquinas virtuales de `10.0.200.11` a `.14`, puerto `8443` |
| Planificación | Menos conexiones ponderadas |
| Persistencia | IP de origen, tiempo de espera de 30 minutos |
| Comprobación de estado | HTTPS `GET /health` en el puerto `8443` (el puerto de tráfico TLS) cada 5 s; espera `200`; 3 fallos ponen un servidor fuera de servicio |
| Alta disponibilidad | Activo-en espera con sincronización de conexiones |
| Clientes | 1800 empleados en `10.1.0.0/16` (sede central, enrutada); 400 empleados del centro de llamadas detrás de una dirección NAT de sucursal, `10.9.0.1` |
| Registro | Los registros de la aplicación solo muestran `10.0.200.5` como cliente; ahora el equipo de auditoría exige la IP real del cliente |

El objetivo es EKS en la VPC existente, al que se accede desde las instalaciones a través de la conexión híbrida actual, con los Pod como destinos `ip`.

**Tarea 1: completa la hoja de correspondencias.**

| Elemento | Opción A: NLB interno (TCP 443, destinos IP) | Opción B: ALB interno (HTTPS, TLS terminado en el ALB) | Evidencia que lo demuestra |
|---|---|---|---|
| VIP | Nombre DNS, una IP privada por AZ | Nombre DNS, IP de nodos que cambia al escalar | |
| Reenvío | Hash de flujo | Reglas del listener y luego round robin o menos solicitudes pendientes | |
| Persistencia | `source_ip` | Cookie `AWSALB` o cookie de la aplicación | |
| Protocolo y puerto de la comprobación de estado | | | |
| Intervalo y comparador de la comprobación de estado | | | |
| IP del cliente en el Pod | | | |
| Alta disponibilidad y drenaje | | | |
| Control de acceso | | | |

**Tarea 2: predice qué cambia.** Para cada opción, anota qué ocurre con lo siguiente:

- **Visibilidad de la IP del cliente.** Hoy los servidores ven `10.0.200.5`. Con la opción A y `preserve_client_ip.enabled=true`, el Pod ve `10.1.x.x` o `10.9.0.1` en el paquete, porque el NLB y los Pod están en una misma VPC. La restricción documentada se refiere a destinos a los que se llega a través de un transit gateway; no describe a los clientes que llegan por uno, así que confirma la dirección de origen observada con un cliente de prueba antes de confiar en ella. Con la preservación de la IP del cliente activada, los paquetes llegan a los Pod desde las direcciones de los clientes, así que el grupo de seguridad de los Pod debe permitirlas. La página de grupos de seguridad de NLB indica que una regla de destino que haga referencia al grupo de seguridad del propio NLB permite que los destinos acepten tráfico del NLB «incluso si se habilita la preservación de la IP del cliente»; sin un grupo de seguridad para el NLB, habría que enumerar los rangos de clientes en los destinos. Con la opción B, el Pod ve la dirección del ALB y lee `X-Forwarded-For`; decide qué entrada debe considerar de confianza la aplicación.
- **Persistencia.** Los 400 usuarios del centro de llamadas comparten `10.9.0.1`, así que la persistencia por IP de origen los envía hoy a un solo Pod y hará lo mismo en un NLB. Calcula qué proporción de la carga recaerá en ese Pod si hay cuatro Pod. Una cookie de ALB los separa, pero solo cuando se termina TLS en el ALB, lo que traslada el certificado desde los servidores.
- **Comprobaciones de estado.** La comprobación actual (intervalo de 5 s, 3 fallos) detecta un fallo en unos 15 s. Calcula los tiempos de detección de NLB y ALB con los valores predeterminados (intervalo de 30 s, umbral de estado incorrecto 2) y elige valores que respeten tu objetivo de recuperación. Ten en cuenta que el comparador HTTP predeterminado de NLB (`200-399`) acepta redirecciones que la comprobación actual considera fallos.
- **Conmutación por error.** No se mueve ninguna VIP. Se restablecen las conexiones de NLB de un Pod que falla las comprobaciones de estado; una zona de NLB sin destinos en buen estado se elimina del DNS. En ambos casos, los usuarios con una sesión abierta la pierden; anota si eso es aceptable.

**Tarea 3: enumera las evidencias que recopilarás** antes y después de la transición: recuentos máximos actuales de sesiones y entradas de persistencia del switch L4; fallos de comprobaciones de estado durante el último mes; registro de direcciones de cliente de la aplicación (hoy solo `10.0.200.5`); estado de salud de los destinos y códigos de motivo del grupo de destino; vista desde el Pod de la dirección de origen de un cliente de prueba conocido; y carga por Pod para la dirección NAT del centro de llamadas.

**Tarea 4: redacta la transición y el criterio para volver atrás.** La transición consiste en cambiar el DNS de `loan.corp.example` de la VIP al nombre del balanceador de carga; reduce el TTL del registro a 60 s al menos un TTL antiguo (300 s) antes y deja intactos la VIP del switch L4 y sus servidores durante la ventana de observación. El criterio para volver atrás debe incluir un umbral medible, un intervalo de tiempo, un responsable y la acción exacta. Ejemplo: «Si la tasa de HTTP 5xx de `loan.corp.example` permanece más de 1 punto porcentual por encima de la línea de base de 7 días durante 10 minutos consecutivos, o algún grupo de destino muestra menos de dos destinos en buen estado, o falla dos veces seguidas la comprobación sintética de inicio de sesión, el ingeniero de redes de guardia restablece el registro DNS a `10.0.200.100` y registra el cambio». Ten en cuenta que los clientes conservan la respuesta antigua hasta que vence el TTL almacenado en caché.

**Tarea 5: decide.** Elige la opción A o B y explica por qué en dos frases; menciona el requisito de auditoría y la NAT del centro de llamadas.

**Criterios de revisión:**

- Cada comportamiento de AWS de la hoja cita una fila de la sección 10 o una página de AWS.
- La predicción de persistencia incluye el cálculo para la dirección NAT compartida.
- Los grupos de seguridad solo permiten rangos privados locales, nunca `0.0.0.0/0`, y el esquema del balanceador de carga es interno.
- Otra persona puede evaluar el criterio para volver atrás aunque no lo haya redactado.

## 12. Observación de fallos y recuperación

Esta tabla es un ejercicio sobre **qué evidencia confirma cada diagnóstico**. Si más adelante reproduces un escenario en un entorno autorizado, recopila exactamente estas evidencias.

| Fallo | Comportamiento previsto | Evidencia | Lo que esa evidencia no demuestra |
|---|---|---|---|
| Región TCAM llena después de un cambio en una ACL | El cambio se confirma, pero no se implementa (por completo) en el hardware, o el tráfico pasa a la ruta de la CPU | Salida de recursos ACL o TCAM de la plataforma; contadores de descartes de CPU y CoPP | Que la configuración en ejecución coincida con el hardware |
| Polarización de ECMP | Un enlace ascendente con alta utilización y sus pares inactivos | Contadores por miembro de la interfaz en dos niveles | Qué flujos son grandes |
| El servidor obtiene una segunda ruta en modo NAT en línea | Fallan las conexiones nuevas; el LB muestra sesiones sin respuestas | Captura en el cliente: SYN-ACK de `10.0.200.11`, no de la VIP | Que el propio LB esté en buen estado |
| El servidor DSR responde a ARP para la VIP | Restablecimientos intermitentes que varían según el cliente | La tabla ARP del switch L3 muestra la VIP en una MAC de servidor | Qué servidor tiene `arp_ignore` configurado incorrectamente |
| Conmutación por error del LB sin sincronización | Se restablecen las conexiones de larga duración; las nuevas funcionan | Los recuentos de sesiones del nuevo nodo activo empiezan cerca de cero | Que el ARP gratuito haya funcionado (hay que probarlo por separado) |
| Protocolo PROXY habilitado solo en un lado | Fallan las comprobaciones de estado o aparece HTTP 400 en el servidor | Códigos de motivo del estado de destino; registro de errores del servidor que muestra la firma binaria | Que el tráfico del cliente hubiera funcionado |
| La comprobación de estado de NLB acepta una redirección | El destino aparece en buen estado mientras los usuarios reciben errores | La configuración de la comprobación de estado muestra el comparador `200-399`; la aplicación devuelve `302` en `/health` | Que la aplicación esté en buen estado |

## 13. Entregables y criterios para completar el ejercicio

| Entregable | Criterios de finalización |
|---|---|
| Mapa de tablas del switch | Para un switch L3, ubicar en el hardware o la CPU cada tabla (MAC, TCAM, FIB, adyacencia, ARP) y citar el comando o documento que lo demuestra |
| Búsqueda ilustrativa | Rehacer la búsqueda de la sección 3 con direcciones propias, incluidos el TTL y la reescritura de MAC |
| Tablas de modos de reenvío | Origen y destino en cada salto de NAT en línea, SNAT de un solo brazo y DSR, y fallo de la ruta de retorno para NAT en línea |
| Tabla de conmutación por error | Indicar qué sesiones sobreviven en el producto de switch L4 que usas y citar el documento del fabricante |
| Hoja de correspondencias y plan de transición | Completar las tareas de la sección 11, incluidos el criterio para volver atrás y las reglas de grupos de seguridad |

Habrás terminado cuando puedas explicar, citando fuentes, por qué una ACL confirmada quizá no esté en el hardware; cuántos flujos cambian de ruta cuando desaparece un siguiente salto ECMP; qué dirección ve un servidor en cada modo de balanceo de carga; por qué DSR excluye las funciones L7; qué hace un NLB o un ALB en lugar de una conmutación por error de ARP gratuito; y por qué hay que sustituir el rango de origen predeterminado del controlador. Repasa los [fundamentos de dispositivos de la parte 5](../../basics/06-network-fundamentals-part5.md), las anotaciones de [AWS Load Balancer Controller](../03-aws-lb-controller.md) y responde el [cuestionario](../../quizzes/networking/expert/10-l3-l4-switching-load-balancing-quiz.md).

## Referencias

Estándares y especificaciones

- [RFC 2991: Multipath Issues in Unicast and Multicast Next-Hop Selection](https://www.rfc-editor.org/rfc/rfc2991.html) (módulo N, umbral de hash, HRW)
- [RFC 2992: Analysis of an Equal-Cost Multi-Path Algorithm](https://www.rfc-editor.org/rfc/rfc2992.html) (perturbación de 1/4 a 1/2 para el umbral de hash)
- [RFC 9568: Virtual Router Redundancy Protocol (VRRP) Version 3](https://www.rfc-editor.org/rfc/rfc9568.html) (ARP gratuito al pasar al estado activo)
- [RFC 7239: Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html)
- [The PROXY protocol, versions 1 and 2](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt)
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) (direcciones de ejemplo)

Documentación de fabricantes (hardware de switching)

- [Cisco Nexus 9000 NX-OS Security Configuration Guide 9.3(x): Configuring IP ACLs](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x_chapter_01010.html) (regiones ACL TCAM, actualización atómica)
- [Cisco Nexus 9000 NX-OS Security Configuration Guide 9.3(x): Configuring Control Plane Policing](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x_chapter_010111.html) (planos, CoPP, política estricta predeterminada)
- [Cisco Nexus 9000 Layer 2 Switching Configuration Guide 9.2(x): Configuring Switching Modes](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/92x/Layer-2_switching/configuration/guide/b-cisco-nexus-9000-nx-os-layer-2-switching-configuration-guide-92x/b-cisco-nexus-9000-nx-os-layer-2-switching-configuration-guide-92x_chapter_01000.pdf) (cut-through, store-and-forward, conmutación automática)
- [Cisco: Identify and Trace Nexus 9000 Cloud Scale ASIC CRC](https://www.cisco.com/c/en/us/support/docs/switches/nexus-9000-series-switches/216239-nexus-9000-cloud-scale-asic-crc-identifi.html) (CRC alterado, contadores de entrada, seguimiento)
- [Cisco Nexus 9000 NX-OS Interfaces Configuration Guide 10.2(x): Configuring vPCs](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/102x/configuration/interfaces/cisco-nexus-9000-nx-os-interfaces-configuration-guide-102x/b-cisco-nexus-9000-nx-os-interfaces-configuration-guide-93x_chapter_01000.html)
- [Cisco: How to Choose the Best Router Switching Path for Your Network](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/13706-20.html) (tabla CEF, tabla de adyacencia, desvío)
- [Cisco: CEF Polarization](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/116376-technote-cef-00.html)
- [Cisco: ACL and QoS TCAM Exhaustion Avoidance on Catalyst 4500 Switches](https://www.cisco.com/c/en/us/support/docs/switches/catalyst-4000-series-switches/66978-tcam-cat-4500.html)
- [Junos OS Architecture Overview](https://networkingdocs.hpe.com/documentation/us/en/software/junos/junos-overview/topics/concept/junos-software-architecture.html), [Troubleshooting Firewall Filters (QFX)](https://networkingdocs.hpe.com/documentation/us/en/software/junos/routing-policy/topics/topic-map/firewall-filter-troubleshooting-qfx-series.html)

Implementaciones de balanceadores de carga

- [Linux Virtual Server: VS/NAT](http://www.linuxvirtualserver.org/VS-NAT.html), [VS/DR](http://www.linuxvirtualserver.org/VS-DRouting.html), [VS/TUN](http://www.linuxvirtualserver.org/VS-IPTunneling.html), [ARP problem](http://www.linuxvirtualserver.org/docs/arp.html), [persistence](http://www.linuxvirtualserver.org/docs/persistence.html), [connection synchronization](http://www.linuxvirtualserver.org/docs/sync.html)
- [`ipvsadm(8)`](https://git.kernel.org/pub/scm/utils/kernel/ipvsadm/ipvsadm.git/plain/ipvsadm.8) (métodos de reenvío, planificadores, valor predeterminado de `-p` de 300 s, daemon de sincronización)
- [Linux kernel: IP sysctl](https://docs.kernel.org/networking/ip-sysctl.html) (`arp_ignore`, `arp_announce`), [IPVS sysctl](https://docs.kernel.org/networking/ipvs-sysctl.html) (`sync_persist_mode`)
- [DPVS: Client Address Conservation in Fullnat](https://github.com/iqiyi/dpvs/blob/master/doc/client-address-conservation-in-fullnat.md) (FNAT reescribe la dirección del cliente)
- [HAProxy 3.0 configuration manual](https://www.haproxy.org/download/3.0/doc/configuration.txt) (`check`, `option httpchk`, `cookie ... insert`, `send-proxy-v2`)
- [F5 301a certification study guide (community training material): SNAT](https://clouddocs.f5.com/training/community/f5cert/html/class7/modules/module1.html), [BIG-IP 11.6 manual, clustering with ECMP: SNAT Auto Map](https://techdocs.f5.com/kb/en-us/products/big-ip_ltm/manuals/product/bigip-system-ecmp-clustering-11-6-0/3.html)

Documentación de AWS

- [How Elastic Load Balancing works](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html) (nodos de AZ, valores predeterminados del balanceo entre zonas, algoritmos de enrutamiento, hash de flujo de NLB, GENEVE 6081 de GWLB, esquema)
- [Edit target group attributes for your Network Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html) (preservación de la IP del cliente, retardo de anulación del registro, protocolo PROXY versión 2, sesiones persistentes)
- [Health checks for Network Load Balancer target groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/target-group-health-checks.html), [Update the TCP idle timeout](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/update-idle-timeout.html)
- [Edit target group attributes for your Application Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html) (algoritmo de enrutamiento, sesiones persistentes), [Health checks for ALB target groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html), [HTTP headers and Application Load Balancers](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/x-forwarded-headers.html)
- [ELB API reference: TargetGroupAttribute](https://docs.aws.amazon.com/elasticloadbalancing/latest/APIReference/API_TargetGroupAttribute.html) (valores de `stickiness.type`, valores predeterminados)
- [What is a Gateway Load Balancer?](https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/introduction.html)
- [How AWS Transit Gateway works: Equal Cost Multipath routing](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html)
- [Amazon VPC: NAT instances, disable source/destination checks](https://docs.aws.amazon.com/vpc/latest/userguide/work-with-nat-instances.html)
- [Update the security groups for your Network Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-security-groups.html) (reglas de destino que hacen referencia al grupo de seguridad del NLB)
- [AWS Load Balancer Controller: Network Load Balancer](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/service/nlb/) (`loadBalancerClass`), [Service annotations](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/service/annotations/), [Ingress annotations](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/ingress/annotations/) (consultadas en el código fuente de la documentación del repositorio de GitHub del controlador, rama `main`)
