# 10. Conmutadores L3 y conmutadores L4: hardware de reenvío y cuestionario sobre balanceo de carga

> **Última actualización**: 15 de diciembre de 2026

Volver al [cuaderno](../../../networking/expert/10-l3-l4-switching-load-balancing.md).
Elige una respuesta por pregunta y explica qué regla del cuaderno la respalda.
Estos son ejercicios de razonamiento de diseño, no afirmaciones de que se haya configurado un conmutador o un balanceador de carga.

1. En un conmutador Junos QFX, añades un filtro de firewall grande y la confirmación de la configuración se completa correctamente. El tráfico que el filtro debería descartar sigue pasando. ¿Cuál es la explicación más probable y cuál es la evidencia adecuada?
   - A) La confirmación programa el hardware de forma síncrona, así que una confirmación satisfactoria demuestra que el filtro está instalado; busca un error en el orden de los términos de la configuración.
   - B) El filtro superó la capacidad disponible de TCAM; Junos completa la confirmación, pero no aplica el filtro, así que comprueba el registro del sistema y la salida de recursos de hardware, no la configuración.
   - C) Los filtros de firewall en QFX solo se aplican al tráfico dirigido al propio conmutador, por lo que el tráfico en tránsito nunca se filtra.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) El filtro superó la capacidad disponible de TCAM; Junos completa la confirmación, pero no aplica el filtro, así que comprueba el registro del sistema y la salida de recursos de hardware, no la configuración.**

**Explicación:** La página de resolución de problemas de Junos indica que, cuando un filtro supera la capacidad disponible de TCAM, «El filtro no se aplica, pero la operación de confirmación de la configuración del filtro de firewall se completa en el módulo CLI». Otras plataformas fallan de otra manera (NX-OS rechaza una actualización atómica y Catalyst 4500 puede recurrir a la ruta de la CPU), así que una configuración confirmada nunca demuestra que esté en el hardware.

</details>

2. El host `10.0.10.5` de la VLAN 10 envía un paquete a `10.0.20.7` de la VLAN 20 a través de las SVI de un mismo conmutador L3. ¿Qué campos modifica el conmutador?
   - A) La MAC de destino, la MAC de origen, la VLAN, el TTL (que se reduce en 1) y la suma de comprobación de la cabecera IP; las direcciones IP no cambian.
   - B) Las direcciones IP de origen y de destino, porque el enrutamiento entre subredes las traduce al rango de la nueva subred, además del TTL y la suma de comprobación que dependen de ellas.
   - C) Nada: un conmutador L3 puentea entre VLAN en el hardware, así que la trama conserva ambas direcciones MAC y solo cambia la etiqueta 802.1Q al salir.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) La MAC de destino, la MAC de origen, la VLAN, el TTL (que se reduce en 1) y la suma de comprobación de la cabecera IP; las direcciones IP no cambian.**

**Explicación:** La consulta a la FIB selecciona la adyacencia para `10.0.20.7`, cuya cadena de reescritura contiene la nueva cabecera MAC (host B como destino y la MAC del router del conmutador como origen) y la interfaz de salida. El enrutamiento reduce el TTL y vuelve a calcular la suma de comprobación. Solo NAT cambia las direcciones IP; esa es la función del balanceador de carga en la sección 7 del cuaderno.

</details>

3. Un conmutador distribuye flujos entre 4 siguientes saltos de igual costo y uno de ellos falla. Según RFC 2991 y RFC 2992, ¿qué proporción de los flujos cambia de ruta con el hash módulo N y qué método minimiza la interrupción?
   - A) 1/4 con el módulo N, porque solo se mueven los flujos del siguiente salto que falló; el módulo N es el método que menos interrumpe.
   - B) Ninguno; ECMP mantiene cada flujo en su ruta y solo descarta los flujos del siguiente salto que falló.
   - C) 3/4 con el módulo N; el peso aleatorio más alto (HRW) solo mueve 1/N, con un costo de búsqueda aproximadamente N veces mayor que el de un hash módulo N.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) 3/4 con el módulo N; el peso aleatorio más alto (HRW) solo mueve 1/N, con un costo de búsqueda aproximadamente N veces mayor que el de un hash módulo N.**

**Explicación:** El módulo N interrumpe (N−1)/N de los flujos, es decir, 3/4 cuando N = 4. El umbral de hash interrumpe entre 1/4 y 1/2, y HRW interrumpe 1/N, pero es «aproximadamente N veces más costoso que un hash módulo N». Con cualquier método, los flujos que usaban el siguiente salto que falló tienen que cambiar de ruta.

</details>

4. En una estructura de dos niveles, un enlace ascendente de cada conmutador de nivel 2 tiene mucha carga mientras que los enlaces vecinos apenas se usan. Ambos niveles emplean el mismo algoritmo de hash con las mismas entradas. ¿Qué ocurre y qué remedio propone Cisco?
   - A) Una tormenta de difusión causada por un bucle entre los niveles; habilita STP en los enlaces ascendentes y confírmalo con los contadores de difusión de cada conmutador de nivel 2.
   - B) Polarización de ECMP (CEF); varía la entrada del hash en cada nivel, alterna cantidades pares e impares de enlaces ECMP o añade un ID universal por router al hash.
   - C) Una micro ráfaga; aumenta el búfer de salida.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Polarización de ECMP (CEF); varía la entrada del hash en cada nivel, alterna cantidades pares e impares de enlaces ECMP o añade un ID universal por router al hash.**

**Explicación:** Cisco define la polarización como «el efecto cuando un algoritmo de hash elige una ruta determinada», provocado por usar el «mismo algoritmo de hash y la misma entrada de hash» en niveles sucesivos. El nivel 2 recibe un conjunto de flujos que el nivel 1 ya ha distribuido, y un hash idéntico los envía todos por la misma ruta. Un bucle cargaría todos los enlaces, no un único enlace ascendente por conmutador.

</details>

5. En un Cisco Nexus 9000 con su modo de conmutación predeterminado, una NIC defectuosa envía tramas con un FCS incorrecto. También aumenta el contador de errores FCS en los conmutadores posteriores, así que el conmutador que informa de los errores no es necesariamente el origen. ¿Por qué ocurre esto y cómo encuentras el origen?
   - A) El modo predeterminado es cut-through: reenvía la trama antes de que llegue el FCS y altera el CRC; rastrea la ruta salto a salto hasta el primer puerto de entrada con errores no alterados.
   - B) En esa plataforma, el modo predeterminado es store-and-forward y escribe un FCS nuevo y válido en cada trama reenviada, así que los errores deben proceder del cableado del conmutador posterior que los informa; cambia primero su transceptor.
   - C) Cada conmutador vuelve a calcular el FCS, así que los errores solo aparecen en los conmutadores posteriores.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) El modo predeterminado es cut-through: reenvía la trama antes de que llegue el FCS y altera el CRC; rastrea la ruta salto a salto hasta el primer puerto de entrada con errores no alterados.**

**Explicación:** La guía de Nexus 9000 indica que cut-through está habilitado de forma predeterminada; store-and-forward «comprueba cada trama para detectar errores de comprobación de redundancia cíclica (CRC) antes de reenviarla» y descarta los paquetes con errores FCS. La nota de Cisco sobre el rastreo de CRC añade que un conmutador cut-through «altera» el CRC de una trama dañada, la reenvía e incrementa el contador de errores de entrada o CRC en su interfaz de entrada; por eso cada salto cut-through de la ruta cuenta la trama. Desde NX-OS 10.2(1), un contador de CRC alterados separa los errores reenviados de los errores recibidos en el enlace: rastrea la ruta salto a salto hasta el primer puerto de entrada donde empiezan los errores y no están alterados, y comprueba ese enlace.

</details>

6. Durante un pico de tráfico ARP, las sesiones BGP de un conmutador se interrumpen aunque no falle ningún enlace. ¿A qué apunta el cuaderno?
   - A) Agotamiento de TCAM en la FIB: el pico ARP instala tantas rutas de host que los siguientes saltos de BGP salen del hardware y las sesiones se reinician cuando desaparecen sus rutas.
   - B) La conmutación cut-through corrompe los paquetes BGP.
   - C) CoPP demasiado restrictivo o una CPU sobrecargada con tráfico enviado a la CPU que descarta tráfico de control legítimo dirigido a esta.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) CoPP demasiado restrictivo o una CPU sobrecargada con tráfico enviado a la CPU que descarta tráfico de control legítimo dirigido a esta.**

**Explicación:** El tráfico dirigido al conmutador y las excepciones que el ASIC no puede manejar se envían a la CPU. CoPP aplica políticas y limita la velocidad de ese tráfico «para evitar que el módulo supervisor se vea sobrecargado», pero una clase demasiado restrictiva descarta tráfico ARP o BGP legítimo y parece una interrupción del protocolo. Comprueba los contadores de descartes de CoPP y la carga de la CPU.

</details>

7. En un par Cisco vPC, falla el enlace de peer mientras el enlace peer-keepalive sigue indicando que el otro conmutador está activo. ¿Qué hace el dispositivo vPC secundario y por qué?
   - A) Deshabilita todos sus puertos vPC para evitar bucles y tráfico perdido o inundado (split brain).
   - B) También pasa a ser primario y ambos conmutadores siguen reenviando por todos los puertos vPC mientras el enlace keepalive transporta el tráfico de sincronización que antes transportaba el enlace peer.
   - C) Sigue reenviando por todos los puertos vPC para no perder capacidad.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Deshabilita todos sus puertos vPC para evitar bucles y tráfico perdido o inundado (split brain).**

**Explicación:** La guía de NX-OS indica que, si el dispositivo vPC peer está activo, «el dispositivo vPC secundario deshabilita todos los puertos vPC de su dispositivo». El enlace keepalive no transporta tráfico de datos ni de sincronización; solo informa al secundario de que el peer está activo, así que uno de los lados debe detenerse.

</details>

8. Un conmutador L4 en modo SNAT de un solo brazo tiene la VIP `10.0.200.100:443` y la dirección de traducción `10.0.200.5`. La puerta de enlace predeterminada de los servidores es el conmutador L3, no el balanceador de carga. ¿Qué dirección de origen ve un servidor y por qué su respuesta vuelve a pasar por el balanceador de carga?
   - A) La dirección del cliente; el conmutador L3 entrega la respuesta al balanceador de carga porque este anuncia una ruta de host para cada cliente.
   - B) La VIP `10.0.200.100`; el servidor responde desde la VIP en su loopback.
   - C) `10.0.200.5`; la respuesta va dirigida a la dirección de traducción del balanceador de carga, así que vuelve a este independientemente de cuál sea la puerta de enlace del servidor.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) `10.0.200.5`; la respuesta va dirigida a la dirección de traducción del balanceador de carga, así que vuelve a este independientemente de cuál sea la puerta de enlace del servidor.**

**Explicación:** En el modo de un solo brazo, el balanceador de carga reescribe tanto el origen como el destino. F5 describe SNAT como «un componente crítico en las configuraciones de un solo brazo, que impide que el servidor responda directamente al cliente». El costo es que se pierde la IP del cliente, a menos que una cabecera L7 (`X-Forwarded-For`) o una cabecera del protocolo PROXY la transporte.

</details>

9. En modo NAT en línea (solo NAT de destino; el balanceador de carga es la puerta de enlace de los servidores), alguien añade en un servidor real una ruta estática hacia la LAN de usuarios a través de otro router. Las nuevas conexiones a la VIP empiezan a fallar. ¿Qué muestra una captura en el cliente?
   - A) Un SYN-ACK de la VIP con un número de secuencia incorrecto, porque el balanceador de carga reescribió los números de secuencia al entrar y la respuesta omitió la reescritura inversa.
   - B) Un SYN-ACK de la dirección del servidor real (por ejemplo, `10.0.200.11`), no de la VIP, que el cliente no puede asociar a la conexión.
   - C) Ningún SYN, porque el balanceador de carga lo descarta.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Un SYN-ACK de la dirección del servidor real (por ejemplo, `10.0.200.11`), no de la VIP, que el cliente no puede asociar a la conexión.**

**Explicación:** NAT en línea reescribe el origen de la respuesta de nuevo a la VIP solo si la respuesta pasa por el balanceador de carga; por eso la página de LVS exige que la ruta predeterminada de los servidores reales sea el balanceador de carga. Una ruta de retorno asimétrica evita esa reescritura y la entrada de sesión del balanceador de carga nunca recibe una respuesta. Este modo solo traduce direcciones; no reescribe los números de secuencia.

</details>

10. ¿Por qué un balanceador de carga en modo DSR (enrutamiento directo) no puede insertar una cookie ni descargar el procesamiento de TLS?
    - A) El servidor completa el handshake TCP, así que el servidor se elige al recibir el SYN, antes de que exista una solicitud HTTP; las respuestas evitan el balanceador de carga.
    - B) DSR reescribe la IP de destino a la dirección del servidor, lo que invalida las claves de sesión TLS vinculadas a la VIP, y cualquier cookie insertada se pierde cuando se reescribe la respuesta.
    - C) DSR solo funciona con UDP.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) El servidor completa el handshake TCP, así que el servidor se elige al recibir el SYN, antes de que exista una solicitud HTTP; las respuestas evitan el balanceador de carga.**

**Explicación:** LVS señala que, en DR y TUN, «LinuxDirector solo está en la mitad de la conexión entre el cliente y el servidor». El balanceador de carga solo reescribe la MAC de destino y deja intacta la cabecera IP, así que el servidor es el extremo TCP. DSR también requiere la VIP en el loopback de cada servidor y la supresión de ARP (por ejemplo, `arp_ignore=1`, `arp_announce=2` en Linux), para que solo el balanceador de carga responda a ARP por la VIP.

</details>

11. Después de habilitar `proxy_protocol_v2.enabled=true` en un grupo de destino de NLB, todos los destinos pasan a estar en estado no saludable y el registro del servidor muestra errores HTTP 400. No se probó el tráfico de clientes. ¿Qué ocurrió?
    - A) Proxy Protocol v2 no se admite en oyentes TCP, así que el NLB cerró las conexiones de comprobación de estado.
    - B) El NLB también antepone la cabecera del protocolo PROXY a las conexiones de comprobación de estado; los servidores no estaban configurados para analizarla, así que interpretaron la cabecera binaria como una solicitud incorrecta.
    - C) El NLB dejó de enviar comprobaciones de estado.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) El NLB también antepone la cabecera del protocolo PROXY a las conexiones de comprobación de estado; los servidores no estaban configurados para analizarla, así que interpretaron la cabecera binaria como una solicitud incorrecta.**

**Explicación:** La documentación de NLB dice que, después de habilitar el protocolo PROXY, «la cabecera del protocolo PROXY también se incluye en las conexiones de comprobación de estado», y que los destinos que no pueden analizarla pueden fallar las comprobaciones de estado, por ejemplo, con «HTTP 400: Solicitud incorrecta». El protocolo PROXY no tiene estado: el emisor no espera, así que ambas partes deben activarlo a la vez.

</details>

12. Se expone un `Service` a través de un NLB interno con `nlb-target-type: ip` y un oyente TCP, sin configurar atributos del grupo de destino. ¿Qué dirección de origen ve el Pod?
    - A) La dirección IP del cliente, porque un NLB conserva la IP del cliente para todos los tipos de destino y protocolos; solo un ALB la sustituye por su propia dirección y una cabecera `X-Forwarded-For`.
    - B) La dirección del nodo que aloja el Pod, porque kube-proxy aplica SNAT.
    - C) La IP privada del nodo del NLB, porque la conservación de la IP del cliente está desactivada de forma predeterminada para destinos IP con TCP o TLS.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) La IP privada del nodo del NLB, porque la conservación de la IP del cliente está desactivada de forma predeterminada para destinos IP con TCP o TLS.**

**Explicación:** Los valores predeterminados de NLB son: activado para destinos de tipo instancia, activado para destinos IP con UDP y desactivado para destinos IP con TCP o TLS. Establece `preserve_client_ip.enabled=true` (los destinos deben estar en la misma VPC o en una VPC conectada mediante peering, y no deben alcanzarse a través de una puerta de enlace de tránsito) o usa el protocolo PROXY v2. Con destinos IP, el NLB envía el tráfico directamente a la IP del Pod, así que kube-proxy no interviene.

</details>

13. En el ejercicio del cuaderno, 400 usuarios de un centro de atención al cliente acceden al servicio desde una única dirección NAT de sucursal, `10.9.0.1`, y el conmutador L4 usa persistencia por IP de origen. Con un NLB que tiene `stickiness.type=source_ip` y cuatro Pods, ¿qué ocurre y cómo se evita?
    - A) Los 400 usuarios quedan asignados a un mismo Pod, como ocurre actualmente; un ALB con una cookie (`AWSALB` o una cookie de la aplicación) puede separarlos, pero solo si TLS termina en el ALB.
    - B) El NLB los distribuye de manera uniforme porque su hash de flujo incluye el número de secuencia TCP.
    - C) La persistencia por IP de origen no está disponible en los NLB, así que los usuarios se distribuyen entre los Pods.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Los 400 usuarios quedan asignados a un mismo Pod, como ocurre actualmente; un ALB con una cookie (`AWSALB` o una cookie de la aplicación) puede separarlos, pero solo si TLS termina en el ALB.**

**Explicación:** La documentación de NLB advierte que «todos los clientes que están detrás del mismo dispositivo NAT tienen la misma dirección IP de origen» y, por lo tanto, se dirigen al mismo destino. La persistencia prevalece sobre el hash de flujo. Una cookie identifica cada navegador, pero el ALB solo puede leer las cookies después de descifrar TLS.

</details>

14. Creas un NLB interno mediante AWS Load Balancer Controller (`spec.loadBalancerClass: service.k8s.aws/nlb`) y solo estableces `aws-load-balancer-scheme: internal`. ¿Por qué este curso considera que el resultado no cumple los requisitos y cuál es la solución?
    - A) Sí los cumple: un esquema interno no crea ninguna regla de entrada.
    - B) Si no especificas otra cosa, el rango de origen predeterminado documentado por el controlador es `0.0.0.0/0`, algo que este curso nunca acepta; proporciona tu propio grupo de seguridad que solo permita rangos privados locales (y establece explícitamente `manage-backend-security-group-rules`).
    - C) Los NLB internos no pueden tener grupos de seguridad, así que el esquema debe ser de acceso público.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Si no especificas otra cosa, el rango de origen predeterminado documentado por el controlador es `0.0.0.0/0`, algo que este curso nunca acepta; proporciona tu propio grupo de seguridad que solo permita rangos privados locales (y establece explícitamente `manage-backend-security-group-rules`).**

**Explicación:** La referencia del controlador indica `0.0.0.0/0` como valor predeterminado de `load-balancer-source-ranges` (y de `inbound-cidrs` para ALB). Un esquema interno limita la accesibilidad a las redes con rutas hacia la VPC, pero la regla del grupo de seguridad seguiría teniendo un CIDR público. La misma referencia dice que los rangos de origen se ignoran cuando la conservación de la IP del cliente está desactivada (el valor predeterminado para los destinos IP) o cuando se establece `aws-load-balancer-security-groups`; por tanto, usar tu propio grupo de seguridad es el control fiable. En ese caso, también hay que establecer explícitamente la gestión de las reglas del grupo de seguridad del backend. La clase aparece en la pregunta porque este curso instala el controlador con `enableServiceMutatorWebhook: false`: sin `service.k8s.aws/nlb`, el Service lo reconciliaría el controlador integrado, no AWS Load Balancer Controller.

</details>

Criterios de finalización: explica cada respuesta con una regla del cuaderno y marca el plan de migración como un **escenario desarrollado, no medido**.
