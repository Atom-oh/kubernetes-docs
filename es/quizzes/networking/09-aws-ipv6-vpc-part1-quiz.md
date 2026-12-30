# Cuestionario sobre IPv6 de AWS y conectividad de VPC, parte 1: direccionamiento y protocolos IPv6

> **Última actualización**: 30 de diciembre de 2026

Volver al [capítulo](../../networking/09-aws-ipv6-vpc-part1.md). Elige una respuesta por pregunta.

1. ¿Cuál es la forma canónica según la RFC 5952 de `2001:0db8:0000:0000:0001:0000:0000:0001`?
   - A) `2001:db8::1::1`
   - B) `2001:db8::1:0:0:1`
   - C) `2001:db8:0:0:1::1`
   - D) `2001:DB8::1:0000:0000:1`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) `2001:db8::1:0:0:1`**

**Explicación:** `::` solo puede aparecer una vez; cuando dos secuencias de ceros tienen la misma longitud, se acorta la primera. Los dígitos hexadecimales van en minúscula.

</details>

2. ¿Qué es cierto acerca de las direcciones `fe80::/10`?
   - A) Se enrutan por Internet
   - B) Se enrutan a través de un sitio privado
   - C) Solo son válidas en un enlace y los routers no las reenvían
   - D) Solo existen cuando hay un servidor DHCPv6

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Solo son válidas en un enlace y los routers no las reenvían**

**Explicación:** Todas las interfaces IPv6 tienen una dirección local de enlace; un identificador de zona como `%eth0` selecciona la interfaz.

</details>

3. ¿Cuántas subredes `/64` caben en un prefijo `/56`?
   - A) 256
   - B) 64
   - C) 4,096
   - D) 65,536

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) 256**

**Explicación:** `2^(64-56) = 256`.

</details>

4. ¿Qué operación de IPv6 realiza la función de ARP de IPv4?
   - A) Solicitud de router
   - B) Informe MLD
   - C) Solicitud DHCPv6
   - D) Solicitud de vecino enviada a la dirección multicast de nodo solicitado

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Solicitud de vecino enviada a la dirección multicast de nodo solicitado**

**Explicación:** La NS se envía al grupo multicast de nodo solicitado y la NA devuelve la dirección de la capa de enlace. IPv6 no tiene difusión de broadcast.

</details>

5. ¿Qué afirmación sobre DHCPv6 es correcta?
   - A) Proporciona el router predeterminado como una opción
   - B) La ruta predeterminada proviene de los anuncios de router
   - C) Usa UDP 67/68
   - D) Encuentra servidores mediante broadcast

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La ruta predeterminada proviene de los anuncios de router**

**Explicación:** DHCPv6 no tiene una opción de router predeterminado. Usa los puertos 546/547 y el grupo multicast `ff02::1:2`.

</details>

6. Las solicitudes pequeñas se procesan correctamente, pero la conexión se bloquea con respuestas grandes. ¿Qué compruebas primero?
   - A) El intervalo de los anuncios de router
   - B) Los registros de fallos de DAD
   - C) Si se bloquea ICMPv6 Packet Too Big (tipo 2)
   - D) El TTL del registro AAAA

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Si se bloquea ICMPv6 Packet Too Big (tipo 2)**

**Explicación:** Los routers IPv6 nunca fragmentan paquetes, por lo que bloquear Packet Too Big crea un agujero negro de PMTUD.

</details>

7. Según la RFC 4890, ¿qué mensaje ICMPv6 no debe descartar un firewall de tránsito?
   - A) Packet Too Big
   - B) Todos los anuncios de router
   - C) Redirecciones reenviadas fuera del enlace
   - D) Consulta de información del nodo

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Packet Too Big**

**Explicación:** No se deben descartar Destination Unreachable, Packet Too Big, Time Exceeded con código 0 ni Parameter Problem con los códigos 1 y 2. Los mensajes NDP permanecen en el enlace.

</details>

8. Según la documentación de AWS, ¿cómo recibe una instancia de una VPC su dirección IPv6?
   - A) La instancia genera una dirección mediante SLAAC
   - B) La negocia mediante PPP
   - C) Solo se escribe en los datos de usuario
   - D) DHCPv6 entrega la dirección asignada a la ENI

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) DHCPv6 entrega la dirección asignada a la ENI**

**Explicación:** DHCPv6 entrega la dirección de la ENI. No se encontró documentación de AWS que describa la compatibilidad con SLAAC en una VPC.

</details>
