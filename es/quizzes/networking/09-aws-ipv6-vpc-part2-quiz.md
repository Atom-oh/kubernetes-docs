# Cuestionario sobre IPv6 y conectividad de VPC en AWS, parte 2: IPv6 en una VPC

> **Última actualización**: 30 de diciembre de 2026

Volver al [capítulo](../../networking/09-aws-ipv6-vpc-part2.md). Elige una respuesta por pregunta.

1. ¿Qué afirmación sobre las VPC y IPv6 es correcta?
   - A) Una VPC puede ser solo IPv6
   - B) Asociar un CIDR de IPv6 hace que las rutas de IPv4 se apliquen a IPv6
   - C) Una VPC debe tener un CIDR de IPv4, pero una subred puede ser solo IPv6
   - D) Todas las subredes deben ser de pila doble

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Una VPC debe tener un CIDR de IPv4, pero una subred puede ser solo IPv6**

**Explicación:** No se puede deshabilitar IPv4 en una VPC, pero cada subred puede ser solo IPv4, de pila doble o solo IPv6.

</details>

2. Para el acceso saliente a Internet solo por IPv6 desde una subred privada, ¿cuál es el destino de `::/0`?
   - A) Gateway de Internet de solo salida
   - B) Gateway de Internet
   - C) Gateway NAT
   - D) Gateway privado virtual

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Gateway de Internet de solo salida**

**Explicación:** El gateway de Internet de solo salida tiene estado y bloquea las conexiones iniciadas desde Internet. El gateway NAT sirve a `64:ff9b::/96` (NAT64).

</details>

3. ¿Cómo llega una carga de trabajo en una subred solo IPv6 a un destino que solo tiene un registro A?
   - A) Añadir únicamente un gateway de Internet de solo salida
   - B) DNS64 de la subred más una ruta `64:ff9b::/96` a un gateway NAT
   - C) Añadir una ruta IPv4 al gateway de Internet
   - D) Asignar una IPv6 privada (ULA)

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) DNS64 de la subred más una ruta `64:ff9b::/96` a un gateway NAT**

**Explicación:** DNS64 sintetiza el registro AAAA y el gateway NAT realiza NAT64. Se necesitan ambos.

</details>

4. ¿Qué afirmación sobre las direcciones IPv6 privadas (ULA o GUA privada) es correcta?
   - A) Llegan a Internet a través de un gateway de Internet de solo salida
   - B) El `/56` proporcionado por Amazon es una de ellas
   - C) Se pueden escribir libremente al crear la VPC
   - D) Provienen de IPAM y se descartan en el límite del IGW; nunca se enrutan a Internet

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Provienen de IPAM y se descartan en el límite del IGW; nunca se enrutan a Internet**

**Explicación:** IPv6 privada solo está disponible a través de IPAM y AWS no la anuncia.

</details>

5. Asocias un CIDR de IPv6 a una VPC cuyas reglas predeterminadas de NACL se modificaron. ¿Qué ocurre?
   - A) Siempre se añade una regla IPv6 de permitir todo
   - B) Las reglas de IPv4 se aplican a IPv6
   - C) Es posible que no se añada la regla de permitir IPv6, así que debes comprobarlo
   - D) Se elimina la NACL

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Es posible que no se añada la regla de permitir IPv6, así que debes comprobarlo**

**Explicación:** Si se modificaron las reglas de entrada (o de salida) de la NACL predeterminada, no se añade la regla de permitir IPv6 para esa dirección.

</details>

6. ¿Qué valor de `protocol` identifica los registros ICMPv6 en VPC Flow Logs?
   - A) 1
   - B) 58
   - C) 41
   - D) 6

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) 58**

**Explicación:** ICMPv6 es el protocolo número 58; 1 corresponde a ICMPv4.

</details>

7. ¿Qué campo de formato personalizado registra el destino original del tráfico enviado a una dirección secundaria?
   - A) `pkt-dstaddr`
   - B) `dstport`
   - C) `az-id`
   - D) `log-status`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) `pkt-dstaddr`**

**Explicación:** `pkt-dstaddr` es el destino del paquete original. `dstaddr` en el formato predeterminado puede mostrar la dirección principal (la documentación actual lo describe para IPv4).

</details>

8. Una consulta de auditoría de grupos de seguridad comprueba solo `0.0.0.0/0`. ¿Cuál es el problema?
   - A) Cuenta dos veces las reglas de IPv4
   - B) Solo comprueba las reglas de salida
   - C) Los grupos de seguridad no tienen CIDR de IPv6
   - D) No detecta las reglas de entrada `::/0`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) No detecta las reglas de entrada `::/0`**

**Explicación:** Las reglas de IPv4 e IPv6 son entradas independientes, así que también se debe comprobar `CidrIpv6`.

</details>
