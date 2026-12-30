# Cuestionario sobre IPv6 y conectividad de VPC en AWS, parte 3: VPC, conectividad híbrida y conectividad de servicios

> **Última actualización**: 30 de diciembre de 2026

Volver al [capítulo](../../networking/09-aws-ipv6-vpc-part3.md). Elige una respuesta por pregunta.

1. Dos VPC tienen bloques CIDR IPv4 superpuestos, pero bloques CIDR IPv6 distintos. ¿Puedes establecer una conexión de peering entre ellas solo para IPv6?
   - A) Sí, agrega solo rutas IPv6
   - B) No, no se puede crear la conexión de peering, así que se necesita otra opción
   - C) Sí, después de habilitar DNS64
   - D) Sí, si es entre regiones

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) No, no se puede crear la conexión de peering, así que se necesita otra opción**

**Explicación:** Cualquier bloque CIDR superpuesto impide establecer una conexión de peering, incluso si solo tienes la intención de usar IPv6.

</details>

2. ¿Qué ocurre cuando la compatibilidad con IPv6 está configurada como `disable` en una conexión de VPC de Transit Gateway?
   - A) Se bloquean todos los paquetes IPv6
   - B) No se pueden crear rutas IPv6 estáticas
   - C) IPv4 también deja de funcionar
   - D) No hay dirección IPv6 ni propagación para la ENI, pero no se trata de un filtro de paquetes

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) No hay dirección IPv6 ni propagación para la ENI, pero no se trata de un filtro de paquetes**

**Explicación:** Esta configuración solo controla el direccionamiento de la ENI y la propagación. Bloquea el tráfico mediante rutas, NACL y grupos de seguridad.

</details>

3. ¿Qué afirmación sobre Site-to-Site VPN con paquetes internos IPv6 es correcta?
   - A) Debe terminar en una Transit Gateway o en Cloud WAN
   - B) Funciona en una gateway privada virtual
   - C) Una conexión transporta paquetes internos IPv4 e IPv6 al mismo tiempo
   - D) Basta con modificar la conexión IPv4 existente

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Debe terminar en una Transit Gateway o en Cloud WAN**

**Explicación:** Las gateways privadas virtuales no admiten IPv6 y se necesitan dos conexiones para las dos familias de direcciones.

</details>

4. ¿Cuáles son las direcciones de pares BGP IPv6 en una VIF de Direct Connect?
   - A) El cliente elige una ULA
   - B) Se derivan de las direcciones de pares IPv4
   - C) AWS asigna automáticamente un `/125`
   - D) El cliente configura direcciones link-local

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) AWS asigna automáticamente un `/125`**

**Explicación:** No puedes especificar las direcciones de pares IPv6. IPv4 e IPv6 usan sesiones BGP separadas.

</details>

5. ¿Cuándo puedes elegir el tipo de dirección IP `ipv6` para un endpoint de interfaz?
   - A) Siempre que la VPC tenga un bloque CIDR IPv6
   - B) Cuando todas las subredes seleccionadas sean solo IPv6
   - C) Cuando exista una subred de doble pila
   - D) Independientemente de la compatibilidad del servicio

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Cuando todas las subredes seleccionadas sean solo IPv6**

**Explicación:** `ipv6` requiere subredes solo IPv6, `dualstack` requiere subredes con ambas familias y el servicio debe admitir IPv6.

</details>

6. ¿Cuál es la configuración más sencilla de ELB que ofrece IPv6 a los clientes y mantiene IPv4 en los backends?
   - A) Cambiar un Classic Load Balancer a doble pila
   - B) Asociar un grupo de destino IPv6 a un balanceador de carga `ipv4`
   - C) Aplicar DNS64 al balanceador de carga
   - D) Un ALB de doble pila, o un NLB con un listener TCP/TLS, con un grupo de destino IPv4

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Un ALB de doble pila, o un NLB con un listener TCP/TLS, con un grupo de destino IPv4**

**Explicación:** El tipo de IP del lado del cliente y el tipo de IP del grupo de destino son independientes. Un listener UDP en un NLB de doble pila no puede usar un grupo de destino IPv4. Un grupo de destino `ipv6` requiere un balanceador de carga de doble pila.

</details>

7. ¿Para cuáles conexiones de entrada genera Packet Too Big una Transit Gateway?
   - A) Conexiones de VPC y Connect
   - B) Conexiones de VPN
   - C) Conexiones de Direct Connect
   - D) Conexiones de peering

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Conexiones de VPC y Connect**

**Explicación:** PMTUD no es compatible con las conexiones de VPN, Direct Connect ni peering.

</details>

8. ¿Cómo publicas un ELB mediante Route 53 para que también puedan acceder clientes IPv6?
   - A) Crea un registro CNAME en el vértice de la zona
   - B) Agrega un registro `PTR`
   - C) Crea tanto un registro de alias `A` como uno de alias `AAAA`
   - D) Pon la dirección IPv4 en un registro `AAAA`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Crea tanto un registro de alias `A` como uno de alias `AAAA`**

**Explicación:** Aunque el balanceador de carga sea de doble pila, los clientes IPv6 necesitan el registro `AAAA`.

</details>
