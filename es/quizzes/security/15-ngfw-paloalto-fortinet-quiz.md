# Cuestionario sobre los NGFW de Palo Alto y Fortinet

> **Última actualización**: 19 de diciembre de 2026

[Lee el capítulo y las fuentes principales](../../security/15-ngfw-paloalto-fortinet.md)

### 1. ¿El soporte genérico de GENEVE demuestra la compatibilidad con AWS GWLB?

- A) Sí, UDP 6081 es suficiente
- B) No; verifica la integración compatible del proveedor y los metadatos de AWS necesarios
- C) Sí, cualquier IP de administración sirve como par
- D) Solo importa el logotipo del producto

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) No; verifica la integración compatible del proveedor y los metadatos de AWS necesarios**

**Explicación:** Asegúrate de que la versión, las interfaces, la política y el procesamiento de metadatos coincidan con el modo de implementación oficial.

</details>

### 2. ¿Qué demuestra una comprobación de estado correcta del dispositivo?

- A) Que todas las firmas de IPS están activas
- B) Que el descifrado TLS funciona para todos los clientes
- C) Que respondió el endpoint de estado configurado, no que la inspección sea completa
- D) Que la capacidad empresarial N-1 es suficiente

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Que respondió el endpoint de estado configurado, no que la inspección sea completa**

**Explicación:** Además del estado, usa pruebas canario de inspección, comprobaciones de políticas y licencias, y mediciones de aplicaciones.

</details>

### 3. ¿Cómo deben utilizarse los ejemplos de comprobación de estado del proveedor?

- A) HTTP 80 es universal
- B) Cualquier puerto de respuesta es intercambiable
- C) Los datos GENEVE y el estado deben usar el mismo protocolo
- D) Deben coincidir con la plantilla real, el grupo de destino y la respuesta del dispositivo

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Deben coincidir con la plantilla real, el grupo de destino y la respuesta del dispositivo**

**Explicación:** La guía manual contiene indicaciones contradictorias sobre la prohibición de HTTP y el perfil. Verifica la compatibilidad con TCP/HTTPS y las respuestas reales en la versión y la plantilla seleccionadas, en lugar de automatizar la ambigüedad.

</details>

### 4. ¿Qué se necesita para inspeccionar contenido cifrado?

- A) Descifrado/terminación compatibles y una política de confianza/compatibilidad probada
- B) Solo una implementación de GWLB
- C) Solo un VNI de GENEVE
- D) Solo un destino en buen estado

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Descifrado/terminación compatibles y una política de confianza/compatibilidad probada**

**Explicación:** GENEVE no es cifrado ni terminación TLS. Valida mTLS, la fijación de certificados, la confianza en las CA, la compatibilidad con los protocolos y las excepciones.

</details>

### 5. ¿Un grupo de destino HTTPS de ALB valida el certificado del backend?

- A) Siempre
- B) No; AWS documenta que ALB no valida los certificados de destino
- C) Solo cuando GWLB está habilitado
- D) Solo cuando la acción de WAF es Block

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) No; AWS documenta que ALB no valida los certificados de destino**

**Explicación:** El cifrado del transporte y la validación obligatoria de la identidad del backend son propiedades de diseño distintas.

</details>

### 6. ¿Qué dirección puede observar un dispositivo después del SNAT del nodo?

- A) Una identidad inmutable de la carga de trabajo
- B) Siempre la dirección original del Pod
- C) La dirección del nodo, por lo que se necesita correlación con CNI/IPAM para atribuirla al Pod
- D) Siempre la dirección del navegador del usuario

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) La dirección del nodo, por lo que se necesita correlación con CNI/IPAM para atribuirla al Pod**

**Explicación:** Registra los puntos de traducción y las marcas de tiempo. Incluso las direcciones de Pod conservadas no son identidades permanentes.

</details>

### 7. ¿Añadir destinos independientes de GWLB replica el estado de sesión del firewall?

- A) Siempre
- B) Solo porque GENEVE usa UDP
- C) Solo porque los destinos comparten una AZ
- D) No; compartir el estado requiere un diseño compatible del proveedor y pruebas

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) No; compartir el estado requiere un diseño compatible del proveedor y pruebas**

**Explicación:** La reasignación de flujos y la replicación del estado son cosas distintas. Prueba las sesiones existentes y nuevas durante fallos, el escalado y las actualizaciones.

</details>

### 8. ¿Qué prueba comparativa permite comparar de forma justa los diseños de dispositivos?

- A) Tráfico empresarial medido con perfiles reales de seguridad/descifrado, capacidad N-1 y latencia/errores
- B) Solo el rendimiento máximo de la ficha técnica
- C) Solo el precio de la instancia EC2
- D) Solo las comprobaciones de estado correctas

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Tráfico empresarial medido con perfiles reales de seguridad/descifrado, capacidad N-1 y latencia/errores**

**Explicación:** Controla la combinación de tráfico, las licencias, las funciones, las rutas entre AZ y las condiciones de las sesiones. En esta actualización de la documentación no se midió ningún resultado de rendimiento.

</details>

### 9. Una cuenta nueva debe enviar el tráfico de VPC a VPC a través del firewall central de inspección. ¿Qué conexión lo permite?

- A) Emparejamiento de VPC con la VPC de inspección, con rutas que apuntan al firewall
- B) Una conexión de Transit Gateway, con tablas de rutas de TGW que envían el flujo a través de la VPC de inspección
- C) Una puerta de enlace de Direct Connect independiente asociada a la puerta de enlace privada virtual de la VPC nueva
- D) Endpoints de interfaz de AWS PrivateLink a un servicio de endpoint de NLB en cada VPC de destino

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Una conexión de Transit Gateway, con tablas de rutas de TGW que envían el flujo a través de la VPC de inspección**

**Explicación:** El emparejamiento no es transitivo y no admite enrutamiento de extremo a extremo, por lo que el tráfico no puede pasar en bucle por la VPC de inspección. Con un TGW, las tablas de rutas de TGW determinan si se inspecciona el flujo. PrivateLink (servicio de endpoint de NLB) expone un único servicio, y el salto del endpoint al servicio no pasa por la inspección central.

</details>

### 10. Un TGW está asociado a una puerta de enlace de Direct Connect. ¿Qué aprende el centro de datos sobre una VPC recién conectada?

- A) El CIDR de la VPC nueva, que el TGW anuncia automáticamente
- B) Nada hasta que se añada una conexión de Site-to-Site VPN
- C) Solo los prefijos permitidos configurados en esa asociación
- D) Todos los CIDR de las VPC conectadas al TGW compartido

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Solo los prefijos permitidos configurados en esa asociación**

**Explicación:** El anuncio de rutas es distinto de la inspección: un prefijo resumido existente `/8` o `/16` puede abarcar ya el nuevo rango y permitir que se enrute desde el primer día; además, la asociación y la propagación de la tabla de rutas de TGW determinan si llega el tráfico. Usa una tabla de rutas dedicada para mantener separado el rango.

</details>

### 11. Una puerta de enlace de Direct Connect ya está asociada al TGW compartido. La VPC nueva debe llegar al centro de datos a través de su propia puerta de enlace privada virtual. ¿Qué necesita?

- A) Una asociación entre su puerta de enlace privada virtual y la puerta de enlace de Direct Connect existente
- B) Solo un cambio en los prefijos permitidos de la asociación de TGW existente
- C) Nada más, siempre que su CIDR no se solape con el de las otras VPC
- D) Una puerta de enlace de Direct Connect independiente para su puerta de enlace privada virtual

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Una puerta de enlace de Direct Connect independiente para su puerta de enlace privada virtual**

**Explicación:** Una puerta de enlace de Direct Connect que ya está asociada a un TGW no puede aceptar también una puerta de enlace privada virtual, y las VPC conectadas a una misma puerta de enlace de Direct Connect no pueden tener CIDR solapados. Por esa ruta, el tráfico local entra directamente en la VPC a través de la interfaz virtual privada y evita la inspección basada en TGW, así que el firewall del centro de datos o los controles dentro de la VPC deben inspeccionar el flujo.

</details>

### 12. Una cuenta ofrece una API interna mediante AWS PrivateLink. ¿Qué salto nunca pasa por la inspección central?

- A) El salto del endpoint de interfaz al servicio
- B) El salto del cliente al endpoint de interfaz a través del TGW
- C) Ningún salto; todos los flujos de PrivateLink pasan por la VPC de inspección
- D) Todos los saltos, porque el tráfico de PrivateLink no puede atravesar el TGW

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) El salto del endpoint de interfaz al servicio**

**Explicación:** El salto del endpoint al servicio no pasa por la inspección central, pero los clientes que llegan al endpoint de interfaz a través del TGW aún pueden pasar por la VPC de inspección en su camino hacia él. Solo se exponen los puertos del listener del servicio, las conexiones solo se inician desde el lado del consumidor y los CIDR pueden solaparse. En el plan de PoC, registra qué salto cubren los registros del firewall.

</details>
