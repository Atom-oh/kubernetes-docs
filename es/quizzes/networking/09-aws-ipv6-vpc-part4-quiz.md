# Cuestionario sobre IPv6 de AWS y conectividad de VPC, parte 4: clústeres EKS con IPv6

> **Última actualización**: 30 de diciembre de 2026

Volver al [capítulo](../../networking/09-aws-ipv6-vpc-part4.md). Elige una respuesta por pregunta.

1. ¿Cómo se migra un clúster EKS IPv4 existente a IPv6?
   - A) Cambiar la configuración de VPC CNI
   - B) Actualizar el complemento
   - C) Crear un clúster nuevo con la familia IPv6 y migrar
   - D) Añadir `ipFamilyPolicy` a los Services

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Crear un clúster nuevo con la familia IPv6 y migrar**

**Explicación:** La familia de IP queda fijada al crear el clúster.

</details>

2. ¿De dónde provienen las direcciones ClusterIP en un clúster IPv6?
   - A) EKS elige un rango de `fc00::/7`
   - B) Tú eliges un rango de la subred `/64`
   - C) De `serviceIpv4Cidr`
   - D) Especificas `2001:db8::/32`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) EKS elige un rango de `fc00::/7`**

**Explicación:** Los Services usan un rango ULA que no puedes especificar.

</details>

3. Un Pod de un clúster IPv6 llama a una API de Internet que solo admite IPv4. ¿Qué ruta sigue?
   - A) DNS64 y NAT64 son obligatorios
   - B) La puerta de enlace de Internet de solo salida
   - C) Una dirección IPv4 pública en el Pod
   - D) IPv4 local al host, SNAT a la IPv4 de la ENI principal del nodo y, después, la ruta IPv4 de la subred

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) IPv4 local al host, SNAT a la IPv4 de la ENI principal del nodo y, después, la ruta IPv4 de la subred**

**Explicación:** El SNAT del nodo hace innecesarios DNS64 y NAT64; la subred del nodo sigue necesitando una ruta IPv4.

</details>

4. ¿Cuál de las siguientes afirmaciones sobre NetworkPolicy en un clúster IPv6 es correcta?
   - A) También se aplica a la interfaz secundaria IPv4
   - B) No se aplica al tráfico de la interfaz secundaria IPv4
   - C) No se pueden usar políticas en clústeres IPv6
   - D) Se aplica a la dirección después del SNAT del nodo

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) No se aplica al tráfico de la interfaz secundaria IPv4**

**Explicación:** Si no la necesitas, establece `ENABLE_V4_EGRESS` o, en Auto Mode, `enableV4Egress` en `false`.

</details>

5. ¿Cómo registra el controlador AWS Load Balancer los Pods IPv6?
   - A) Modo de destino de instancia
   - B) Un NodePort fijo
   - C) Modo de destino IP
   - D) Un Classic Load Balancer

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Modo de destino IP**

**Explicación:** Para los Pods IPv6 solo funciona el modo IP; se requiere la versión 2.3.1 o posterior del controlador.

</details>

6. ¿Qué tamaño tiene el prefijo de Pod que VPC CNI asocia a una ENI en un clúster IPv6?
   - A) `/80`
   - B) `/64`
   - C) `/108`
   - D) `/28`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) `/80`**

**Explicación:** IPv6 usa `/80`; la delegación de prefijos IPv4 usa `/28`.

</details>

7. ¿Cuál de estas opciones no es compatible con un clúster IPv6?
   - A) Fargate
   - B) Grupos de seguridad para Pods
   - C) Nodos Linux basados en Nitro
   - D) Redes personalizadas

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Redes personalizadas**

**Explicación:** Las redes personalizadas y Windows, entre otras opciones, no son compatibles con IPv6.

</details>

8. Las sondas de disponibilidad fallan después del despliegue en un clúster IPv6. ¿Qué compruebas primero?
   - A) El `externalName` del Service
   - B) Si la aplicación escucha en `::`
   - C) DNS64 en el nodo
   - D) Una IPv4 pública en el Pod

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Si la aplicación escucha en `::`**

**Explicación:** Una aplicación enlazada únicamente a `0.0.0.0` no puede responder a las sondas enviadas a la dirección IPv6.

</details>
