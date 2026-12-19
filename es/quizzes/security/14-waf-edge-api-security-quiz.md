# Cuestionario sobre WAF y protección del origen

> **Última actualización**: 15 de diciembre de 2026

[Lee el capítulo y las fuentes principales](../../security/14-waf-edge-api-security.md)

### 1. ¿Qué recurso de API Gateway admite la asociación directa con WAF documentada?

- A) REST API
- B) Todas las HTTP API
- C) Todas las WebSocket API
- D) Cualquier listener de NLB

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) REST API**

**Explicación:** Usa la lista de recursos admitidos. La protección de CloudFront situada delante de un recurso es distinta de la asociación directa.

</details>

### 2. ¿Qué sucede después de que coincide una regla Allow amplia al principio?

- A) Las reglas posteriores siempre se siguen evaluando
- B) La evaluación termina y posiblemente se omite la protección posterior
- C) Solo las reglas Count detienen la evaluación
- D) El Block predeterminado siempre la anula

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La evaluación termina y posiblemente se omite la protección posterior**

**Explicación:** Allow y Block terminan la evaluación; Count la continúa. Revisa la prioridad de las reglas y las excepciones de alcance limitado.

</details>

### 3. ¿Qué comparación de límites del cuerpo de la solicitud es correcta?

- A) ALB siempre inspecciona 64 KB
- B) Todos los recursos tienen límites idénticos
- C) ALB tiene un valor predeterminado de 8 KB y AppSync está fijado en 8 KB; CloudFront tiene un valor predeterminado de 16 KB; tanto ALB como CloudFront pueden ampliarse a 64 KB
- D) Los límites del cuerpo equivalen a los límites de carga

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) ALB tiene un valor predeterminado de 8 KB y AppSync está fijado en 8 KB; CloudFront tiene un valor predeterminado de 16 KB; tanto ALB como CloudFront pueden ampliarse a 64 KB**

**Explicación:** Según la página de AWS WAF sobre la inspección del cuerpo, ALB tiene un valor predeterminado de 8 KB y admite ajustes de 16, 32, 48 o 64 KB, mientras que AppSync permanece fijo en 8 KB. Los tamaños de inspección son distintos de los límites de carga de la aplicación; la documentación de AWS también excluye la inspección del cuerpo de gRPC.

</details>

### 4. ¿La opción MATCH para cuerpos sobredimensionados siempre bloquea la solicitud?

- A) Sí, independientemente de la acción
- B) Sí, incluso dentro de NOT
- C) Sí, incluso después de un Allow anterior
- D) No; coincide con la instrucción y el comportamiento final depende de la acción y la composición

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) No; coincide con la instrucción y el comportamiento final depende de la acción y la composición**

**Explicación:** Comprueba la acción, la composición lógica y las reglas de terminación anteriores. MATCH no es una acción Block independiente.

</details>

### 5. ¿Por qué el rango de direcciones de CloudFront no basta para identificar tu distribución?

- A) Otras rutas de CloudFront pueden usar la misma infraestructura
- B) CloudFront no puede usar HTTPS
- C) ALB no tiene reglas de listener
- D) Todas las cabeceras de origen son firmas criptográficas

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Otras rutas de CloudFront pueden usar la misma infraestructura**

**Explicación:** Combina las restricciones de red con una condición protegida para la cabecera de origen o el listener, o con un diseño compatible de origen de VPC, y prueba las vías para eludir la protección.

</details>

### 6. ¿Qué ocurre con una instrucción directa de IP reenviada si falta su cabecera y no está dentro de NOT?

- A) La alternativa siempre bloquea
- B) La instrucción no coincide; la ausencia no equivale a una alternativa por formato no válido
- C) La cabecera se autentica automáticamente
- D) Siempre usa la última dirección

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La instrucción no coincide; la ausencia no equivale a una alternativa por formato no válido**

**Explicación:** Las cabeceras ausentes no activan la alternativa para formatos no válidos. Una expresión NOT envolvente podría invertir un resultado de no coincidencia y convertirlo en coincidencia. Geo/ASN/tasa usan la primera dirección; los conjuntos de IP usan la selección FIRST/LAST/ANY configurada.

</details>

### 7. ¿Qué afirmación sobre las reglas de tasa es correcta?

- A) Son cuotas exactas por segundo
- B) Cambiar la ventana conserva todos los contadores
- C) El seguimiento es aproximado y los cambios en ajustes pertinentes reinician los contadores
- D) Las claves de agregación controladas por el cliente impiden la evasión

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) El seguimiento es aproximado y los cambios en ajustes pertinentes reinician los contadores**

**Explicación:** Prueba la ventana, la agregación, los reinicios, el NAT compartido y las variaciones de claves controladas por atacantes; aplica las cuotas de negocio en la aplicación.

</details>

### 8. ¿Qué garantiza automáticamente el enmascaramiento de registros de WAF?

- A) Todas las solicitudes muestreadas quedan enmascaradas
- B) No puede aparecer ningún dato sensible en ningún lugar
- C) No es posible perder registros
- D) Solo se gestiona la configuración de los campos de registro; el muestreo y la protección de datos requieren una revisión aparte

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Solo se gestiona la configuración de los campos de registro; el muestreo y la protección de datos requieren una revisión aparte**

**Explicación:** Inspecciona los datos recopilados reales. El enmascaramiento de registros no protege automáticamente el muestreo de solicitudes ni la recopilación de Security Lake.

</details>
