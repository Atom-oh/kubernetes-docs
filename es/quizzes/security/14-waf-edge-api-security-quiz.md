# Cuestionario sobre WAF y protección del origen

> **Última actualización**: 19 de diciembre de 2026

[Lee el capítulo y las fuentes principales](../../security/14-waf-edge-api-security.md)

### 1. ¿Qué recurso de API Gateway admite la asociación directa de WAF documentada?

- A) REST API
- B) Todas las HTTP API
- C) Todas las WebSocket API
- D) Cualquier listener de NLB

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) REST API**

**Explicación:** Usa la lista de recursos admitidos. La protección de CloudFront delante de un recurso es distinta de la asociación directa.

</details>

### 2. ¿Qué ocurre después de que coincide una regla Allow amplia al principio?

- A) Las reglas posteriores siempre continúan
- B) La evaluación termina y puede omitir protecciones posteriores
- C) Solo las reglas Count detienen la evaluación
- D) Block predeterminado siempre la invalida

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La evaluación termina y puede omitir protecciones posteriores**

**Explicación:** Allow y Block terminan la evaluación; Count la continúa. Revisa la prioridad de las reglas y las excepciones de alcance limitado.

</details>

### 3. ¿Qué comparación de límites del cuerpo es correcta?

- A) ALB siempre inspecciona 64 KB
- B) Todos los recursos tienen límites idénticos
- C) ALB tiene un valor predeterminado de 8 KB y AppSync está fijado en 8 KB; CloudFront tiene un valor predeterminado de 16 KB; tanto ALB como CloudFront pueden aumentarse a 64 KB
- D) Los límites del cuerpo son iguales a los límites de carga

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) ALB tiene un valor predeterminado de 8 KB y AppSync está fijado en 8 KB; CloudFront tiene un valor predeterminado de 16 KB; tanto ALB como CloudFront pueden aumentarse a 64 KB**

**Explicación:** Según la página de inspección del cuerpo de AWS WAF, ALB tiene un valor predeterminado de 8 KB y permite establecer 16, 32, 48 o 64 KB, mientras que AppSync permanece fijado en 8 KB. Los tamaños de inspección son distintos de los límites de carga de la aplicación; la documentación de AWS también excluye la inspección del cuerpo de gRPC.

</details>

### 4. ¿Una coincidencia de MATCH para un tamaño excesivo siempre bloquea la solicitud?

- A) Sí, independientemente de la acción
- B) Sí, incluso dentro de NOT
- C) Sí, incluso después de un Allow anterior
- D) No; coincide con la instrucción y el comportamiento final depende de la acción y la composición

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) No; coincide con la instrucción y el comportamiento final depende de la acción y la composición**

**Explicación:** Comprueba la acción, la composición lógica y las reglas anteriores que terminan la evaluación. MATCH no es una acción Block independiente.

</details>

### 5. ¿Por qué el rango de direcciones de CloudFront no basta para identificar tu distribución?

- A) Otras rutas de CloudFront pueden usar la misma infraestructura
- B) CloudFront no puede usar HTTPS
- C) ALB no tiene reglas de listener
- D) Todos los encabezados del origen son firmas criptográficas

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Otras rutas de CloudFront pueden usar la misma infraestructura**

**Explicación:** Combina las restricciones de red con una condición protegida basada en un encabezado del origen o en el listener, o con un diseño admitido de VPC origin, y prueba las vías de elusión.

</details>

### 6. ¿Qué ocurre con una instrucción directa de IP reenviada cuando falta su encabezado, si no está dentro de NOT?

- A) La alternativa siempre bloquea
- B) La instrucción no coincide; la ausencia no es lo mismo que una alternativa para un valor mal formado
- C) El encabezado se autentica automáticamente
- D) Siempre se usa la última dirección

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La instrucción no coincide; la ausencia no es lo mismo que una alternativa para un valor mal formado**

**Explicación:** Si faltan encabezados, no se activa la alternativa para valores mal formados. Un NOT envolvente podría invertir un resultado de no coincidencia y convertirlo en una coincidencia. Geo/ASN/rate usan la primera dirección; los conjuntos de IP usan la selección FIRST/LAST/ANY configurada.

</details>

### 7. ¿Qué afirmación sobre las reglas de tasa es correcta?

- A) Son cuotas exactas por segundo
- B) Cambiar la ventana conserva todos los contadores
- C) El seguimiento es aproximado y los cambios pertinentes en la configuración restablecen los contadores
- D) Las claves de agregación controladas por el cliente impiden la evasión

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) El seguimiento es aproximado y los cambios pertinentes en la configuración restablecen los contadores**

**Explicación:** Prueba la ventana, la agregación, los restablecimientos, las NAT compartidas y la variación de claves controlada por el atacante; aplica las cuotas de negocio en la aplicación.

</details>

### 8. ¿Qué garantiza automáticamente el enmascaramiento de registros de WAF?

- A) Se enmascaran todas las solicitudes muestreadas
- B) No puede aparecer ningún dato sensible en ningún lugar
- C) No es posible que se pierdan registros
- D) Solo el tratamiento de los campos de registro configurados; el muestreo y la protección de datos requieren una revisión aparte

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Solo el tratamiento de los campos de registro configurados; el muestreo y la protección de datos requieren una revisión aparte**

**Explicación:** Inspecciona los datos recopilados reales. El enmascaramiento de registros no protege automáticamente el muestreo de solicitudes ni la recopilación de Security Lake.

</details>

### 9. Un origen en un centro de datos está detrás de CloudFront. ¿Cómo debe crear su lista de permitidos el firewall perimetral?

- A) Hacer referencia directamente a la lista de prefijos administrada `com.amazonaws.global.cloudfront.origin-facing`
- B) Permitir todos los rangos de `ip-ranges.json` cuyo servicio sea `CLOUDFRONT`, tanto IPv4 como IPv6
- C) Crear un objeto de direcciones a partir de las entradas `CLOUDFRONT_ORIGIN_FACING` de `ip-ranges.json` y actualizarlo automáticamente
- D) Permitir solo las IP de cliente en `X-Forwarded-For`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Crear un objeto de direcciones a partir de las entradas `CLOUDFRONT_ORIGIN_FACING` de `ip-ranges.json` y actualizarlo automáticamente**

**Explicación:** La lista de prefijos administrada es un recurso de VPC al que un firewall local no puede hacer referencia. Toma tanto `prefixes` como `ipv6_prefixes`; el tema SNS `AmazonIpSpaceChanged` se activa con cualquier cambio en los rangos de AWS, por lo que la automatización debe filtrar este servicio y comparar las diferencias antes de cambiar el firewall. Combínalo con un encabezado secreto del origen o mTLS de origen, porque los rangos permiten el acceso a todas las distribuciones (sección 2, opción C).

</details>

### 10. Una llamada de AI Security a Amazon Bedrock falla con las acciones predeterminadas de las reglas. ¿Qué ocurre con el mensaje?

- A) Se bloquea, porque `Guardrails_CallFailed` bloquea de forma predeterminada (fail-closed)
- B) Pasa sin evaluar y se etiqueta como `guardrails:call_failed` (fail-open)
- C) AWS WAF retiene el mensaje y vuelve a intentarlo hasta que Amazon Bedrock responda
- D) AWS WAF pone el mensaje en cola hasta que se restablezca la cuota de Bedrock

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Pasa sin evaluar y se etiqueta como `guardrails:call_failed` (fail-open)**

**Explicación:** Una llamada fallida añade `guardrails:call_failed` más una etiqueta con el motivo, y `Guardrails_CallFailed` cuenta de forma predeterminada, por lo que el mensaje pasa. Si se sobrescribe para que sea Block, se bloquean los mensajes mientras fallen las llamadas, incluidos los casos de limitación de solicitudes y las pausas de hasta un minuto tras fallos repetidos. En cualquiera de los dos casos, configura alertas para las métricas de la etiqueta `call_failed` (sección 8).

</details>

### 11. Una regla administrada bloquea un enlace de WebSocket con `403`. ¿Qué solución mantiene todas las demás reglas, incluido el resto de ese grupo de reglas, inspeccionando el enlace?

- A) Añadir una regla Allow para `Upgrade: websocket` antes de los grupos de reglas administradas, como en el ejemplo de AWS
- B) Eliminar el grupo de reglas administradas que contiene la regla de bloqueo
- C) Aumentar el límite de tamaño de inspección del cuerpo de la web ACL para que quepa el enlace
- D) Sobrescribir solo la regla de bloqueo para que sea Count y, después del grupo, bloquear las solicitudes que lleven su etiqueta y no sean el enlace

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Sobrescribir solo la regla de bloqueo para que sea Count y, después del grupo, bloquear las solicitudes que lleven su etiqueta y no sean el enlace**

**Explicación:** Identifica la regla de bloqueo a partir de `terminatingRuleId` en los registros. La regla añadida bloquea las solicitudes que llevan esa etiqueta, salvo que coincidan con la ruta de WebSocket, `GET` y `Upgrade: websocket`, de modo que ninguna regla termine la evaluación de un enlace legítimo y las demás reglas administradas y basadas en tasa sigan inspeccionándolo. El encabezado de actualización lo controla el cliente y Allow termina la evaluación, por lo que A omite todas las reglas administradas y basadas en tasa posteriores para cualquier solicitud que lo lleve (sección 8).

</details>

### 12. Las nuevas reglas KnownBadInputs para una CVE reciente se publican en una nueva versión estática. ¿Cuál es la forma segura de aplicar Block?

- A) Usar la versión predeterminada, porque las reglas de emergencia se publican con la acción Block
- B) Fijar la última versión estática que incluya todas las reglas para la CVE, revisarlas con Count, sobrescribir la acción para que sea Block y aplicar el parche
- C) Fijar la primera versión estática que añada una regla para la CVE y después sobrescribirla para que sea Block
- D) Sustituir las reglas administradas por una única regla regex amplia en Block para la CVE

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Fijar la última versión estática que incluya todas las reglas para la CVE, revisarlas con Count, sobrescribir la acción para que sea Block y aplicar el parche**

**Explicación:** Las reglas recientes para una CVE nueva se publican en una nueva versión estática con la acción Count, a veces a lo largo de varias versiones: la versión 1.28 añadió tres reglas para CVE-2026-114938 y la 1.29 añadió una cuarta, así que fija la última versión estática que contenga todas las reglas según el registro de cambios. El boletín indica que estas reglas solo ofrecen cobertura parcial, por lo que aplicar el parche es la solución completa (sección 8).

</details>
