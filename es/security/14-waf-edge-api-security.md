# Seguridad de WAF, perímetro y API con protección del origen

> **Base de la revisión**: Documentación oficial de AWS WAF, CloudFront y ALB. Las funciones y los límites de inspección se distinguen según el recurso asociado.
> **Última actualización**: 30 de noviembre de 2026

El objetivo es demostrar que las solicitudes protegidas pasan por WAF, que se comprenden los límites y las excepciones de inspección, y que la aplicación procesa las solicitudes de forma segura. Los criterios de aplicación, origen y operación que se indican a continuación son propuestas de diseño.

## 1. Separar WAF, NGFW y autorización de la aplicación

AWS WAF inspecciona solicitudes a recursos compatibles asociados, incluidos CloudFront, ALB y las **API REST** de API Gateway. No suponga que la misma asociación directa funciona para las API HTTP/WebSocket de API Gateway o NLB. Las ACL de CloudFront usan el ámbito `CLOUDFRONT` y el punto de conexión de API `us-east-1`; ALB y otros recursos regionales usan el ámbito `REGIONAL` en la Región del recurso. [S09]

Distinga las capacidades de NGFW de VM-Series/FortiGate de las ofertas independientes de WAF de Palo Alto/Fortinet. La autorización de la aplicación sigue siendo otra capa. Compruebe en la aplicación el acceso entre clientes a los objetos, los límites comerciales, el procesamiento de pagos duplicados y los permisos de las herramientas de LLM.

| Flujo | Control principal | Verificación pendiente |
|---|---|---|
| HTTP(S) público | WAF asociado a CloudFront/ALB | Origen directo, límites del cuerpo, excepciones y autorización de la aplicación |
| Sesión IP que conserva TLS | Ruta NGFW y descifrado seleccionado | Visibilidad real de la carga útil y exenciones |
| Webhook de admisión interno | Restricciones de acceso, admisión y RBAC | Alcance de red de Pod y privilegios del controlador |
| Carga/WebSocket/gRPC | Ruta compatible y gestión específica de la aplicación | Cobertura más allá de la solicitud inicial y procesamiento de archivos |

La CVE de admisión de ingress-nginx afecta a un webhook accesible desde la red de Pod; pruébelo por separado de la cobertura de WAF para URL públicas. [S01]

### Actualización de noviembre de 2026: precios simplificados de AWS WAF

Según el [anuncio del 23 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/), se están simplificando los precios de AWS WAF para que dependan de lo que protege y no de cómo lo configura (antes se aplicaban cargos separados por cada ACL web, regla, suscripción a grupos de reglas y nivel de capacidad). La nueva factura se basa en tres dimensiones: los recursos que protege, el tráfico que inspecciona WAF y el nivel de protección que aplica; agregar o cambiar reglas ya no modificará la tarifa. Entrará en vigor el **1 de febrero de 2027** en las Regiones comerciales, además de GovCloud y las Regiones de China; hasta entonces se aplicará el modelo de precios actual. Revise las estimaciones de costos basadas en la cantidad de reglas una vez que se aplique el cambio.

### Actualización de noviembre de 2026: detección y protección automatizadas para puntos de conexión de IA (LLM, MCP, A2A)

Según el [anuncio del 23 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/waf-ai-endpoint-discovery-protection/), AWS WAF incorpora un grupo de reglas administradas **AI Security** que protege los puntos de conexión de LLM, MCP y A2A. Reconoce protocolos y comprueba el cumplimiento para bloquear mensajes MCP y A2A malformados; con la inspección de contenido habilitada, llama a Amazon Bedrock Guardrails para inspeccionar las solicitudes y respuestas (se aplican cargos adicionales, y Bedrock cobra por separado las llamadas de inspección). La detección se realiza a través del nuevo [API Gateway API Portal](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/), que reconoce automáticamente los puntos de conexión de IA a partir de los registros de tráfico y la configuración del servicio; un servidor MCP público no documentado aparece como una API oculta. AI Security está disponible en US East (N. Virginia, Ohio), US West (Oregon), Europe (London, Stockholm) y Asia Pacific (Tokyo, Sydney). Esto añade una capa de inspección de protocolos de IA en el perímetro, distinta de los permisos de las herramientas de LLM que se mantienen en la capa de aplicación, en la sección 1.

## 2. Diseñar la protección del origen teniendo en cuenta la ruta de las solicitudes

```mermaid
flowchart LR
    U["User"] --> C["CloudFront + Web ACL"]
    C --> O["Restricted ALB origin"]
    O --> K["Ingress / Gateway"]
    K --> A["Application authentication / authorization"]
    D["Direct-origin test"] -. "Verify rejection" .-> O
```

Este es un diseño lógico. Documente si se usa solo CloudFront WAF o si ALB también recibe una ACL regional. Evalúe el registro, los falsos positivos y los costos antes de optar por una inspección doble.

### Opción A: origen ALB público

Combine controles basándose en el ejemplo de restricción de CloudFront a ALB de AWS. [S16]

1. Revise la lista de prefijos administrada de CloudFront que mira al origen en el grupo de seguridad de ALB.
2. Combine un encabezado personalizado del origen de CloudFront con una condición de encabezado del listener de ALB.
3. Diseñe la acción predeterminada del listener para rechazar las solicitudes que no sigan la ruta aprobada.
4. Gestione HTTPS del origen, la rotación del secreto del encabezado y los permisos de lectura de la configuración.
5. Pruebe los nombres DNS de ALB, los dominios alternativos, las direcciones, los listeners, otros balanceadores de carga y los NodePort.

**Los rangos de direcciones de CloudFront no identifican su distribución.** El encabezado permite distinguirla de otras rutas de CloudFront, pero su valor es un secreto compartido cuya eficacia disminuye cuando se divulga. No incluya valores reales en el código fuente, las capturas de pantalla ni los registros ordinarios. Que una aplicación confíe en un encabezado reenviado no equivale a que un listener restrinja el acceso al origen. [S16]

### Opción B: origen VPC de CloudFront

Los orígenes VPC de CloudFront pueden enviar tráfico a orígenes compatibles en subredes VPC privadas. El requisito de asociar un Internet Gateway no exige que el origen tenga una IP pública. Compruebe las restricciones actuales de Región, recursos y protocolos, las direcciones de subred y la configuración del grupo de seguridad administrado por el servicio. La compatibilidad con orígenes NLB es independiente de la asociación directa de WAF con NLB. [S17]

#### Actualización de octubre de 2026: compatibilidad con doble pila para orígenes VPC

Según el [anuncio del 15 de octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-vpc-origin-dualstack/), los orígenes VPC de CloudFront ahora admiten doble pila. Antes, la conexión del origen VPC solo admitía IPv4, lo que obligaba a trasladar el origen a una subred pública para ofrecer servicio mediante IPv6; ahora se puede mantener el origen en una subred privada y configurar la entrega IPv6 hacia él. Está disponible en las Regiones comerciales donde se admiten los orígenes VPC, y las comprobaciones de acceso directo al origen indicadas arriba siguen aplicándose después de migrar a doble pila.

Para cualquiera de las dos opciones, revise los servicios públicos adicionales, los NodePort y los puntos de conexión de administración que expongan la misma aplicación. La etiqueta de origen privado no completa el inventario de rutas de entrada.

## 3. Orden de las reglas y acciones terminantes

AWS WAF evalúa primero las prioridades con valores numéricos más bajos. `Allow` y `Block` terminan la evaluación; `Count` continúa. `CAPTCHA` y `Challenge` no son terminantes cuando hay tokens válidos, pero sí lo son si no hay un token aceptable. La acción predeterminada de la ACL se aplica cuando ninguna regla terminante decide qué hacer con la solicitud. [S10]

| Error habitual | Consecuencia | Propuesta de diseño |
|---|---|---|
| `Allow` amplio al principio | No se evalúan las reglas administradas ni las de tasa posteriores | Restrinja la autorización y revise el orden |
| Eximir un grupo entero | Se pueden eliminar otras protecciones | Registre la regla, la ruta, el método, el responsable y la fecha de vencimiento de cada excepción |
| Tratar `Count` como si bloqueara | Solo se supervisan las solicitudes | Inspeccione la acción, las anulaciones y los resultados efectivos |
| Aplicar Challenge a todas las API | Problemas de compatibilidad con clientes automatizados | Pruebe por separado las API de navegador y las de máquina |

La selección y las actualizaciones de reglas administradas requieren control de cambios. Evalúe los grupos de referencia pertinentes, los de entradas maliciosas conocidas y los de SQLi frente al tráfico legítimo, y compruebe las opciones admitidas para fijar versiones y recibir notificaciones de cambios. El nombre de un grupo no garantiza una detección completa de ataques.

## 4. Límites del cuerpo de la solicitud y del tamaño excesivo

| Recurso asociado | Tamaño de inspección del cuerpo de AWS WAF |
|---|---|
| ALB, AppSync | Fijo: 8 KB |
| CloudFront, API Gateway, Cognito, App Runner, Verified Access, Bedrock AgentCore Gateway | 16 KB de forma predeterminada; configurable hasta 64 KB donde se admita |
| Solicitudes gRPC | AWS documenta que las reglas de inspección del cuerpo no se aplican |

Estos son límites de inspección, no límites de carga ni del tamaño total de la solicitud. Para aumentar el límite, hay que revisar la compatibilidad y el costo. La condición de tamaño propia de una regla administrada es distinta de la configuración del tamaño de inspección de la ACL. [S11]

Cuando los cuerpos, encabezados o cookies superan los límites de inspección, es importante cómo se gestiona el exceso de tamaño en la instrucción. [S12]

- `CONTINUE`: Evalúa la parte disponible que se ha inspeccionado.
- `MATCH`: Trata el exceso de tamaño como una coincidencia para esa instrucción.
- `NO_MATCH`: Trata el exceso de tamaño como una no coincidencia para esa instrucción.

**`MATCH` no es una orden de Block.** El comportamiento final depende de la acción y de las instrucciones circundantes, como `NOT`. Una autorización terminante anterior también puede impedir que se ejecute una regla posterior que bloquee el exceso de tamaño. [S10] [S12]

Valide en la aplicación el tamaño completo del cuerpo, el esquema, el tipo de contenido, la descompresión, la gestión de archivos y la autorización. Considere rutas independientes para cargas grandes y una inspección posterior basada en almacenamiento. Compare solicitudes JSON/multipart benignas alrededor del umbral y los datos posteriores al prefijo inspeccionado. No hacen falta cargas útiles de ataque para establecer los límites y las rutas.

## 5. IP del cliente y reglas basadas en tasa

Las direcciones del par de conexión y del cliente reenviadas pueden diferir a lo largo de CloudFront→ALB→Ingress→aplicación. Defina los proxies de confianza y las rutas del origen antes de usar la configuración de IP reenviada. Las instrucciones de coincidencia geográfica, coincidencia de ASN y basadas en tasa usan la primera dirección. La coincidencia con un conjunto de IP usa la posición configurada `FIRST`, `LAST` o `ANY`; `ANY` comprueba hasta 10 direcciones y, si hay más, usa las 10 últimas. [S13]

Si falta un encabezado, la instrucción directa no coincide y no se usa la alternativa para valores malformados. Una expresión `NOT` envolvente puede invertir el resultado de no coincidencia y convertirlo en una coincidencia; por tanto, pruebe el árbol completo de instrucciones y también la configuración de IP reenviada. [S13]

Controles propuestos contra el abuso de API:

| Solicitud | Comprobaciones de agregación/aplicación | Casos de prueba |
|---|---|---|
| Inicio de sesión/restablecimiento de contraseña | IP del cliente, política de cuentas de la aplicación, alcance de ruta/método | NAT compartida, reintentos legítimos y cuentas desconocidas |
| Búsqueda/API de alto costo | Agregación personalizada compatible y cuotas de la aplicación | Costo de la consulta, emisión/rotación de tokens y tipos de clientes |
| Rastreo/bots | Tokens de navegador, reglas de bots compatibles y comprobaciones de la aplicación | SDK, clientes móviles y de accesibilidad |
| Carga/pago | Autorización, tamaño, idempotencia y límites comerciales | Envío duplicado y reintento tras un fallo |

Las reglas de tasa usan un seguimiento aproximado, no cuotas exactas de solicitudes por segundo. Los intervalos de evaluación admitidos son de 60, 120, 300 y 600 segundos. Cambiar los límites, los intervalos, la agregación o el alcance restablece los contadores y puede pausar la aplicación de las reglas hasta un minuto. Si se usan tokens o encabezados arbitrarios como claves, pruebe la variación de claves controlada por atacantes y los valores ausentes. [S14] [S37] [S43]

## 6. Validar el registro y la política ante fallos

Revise `terminatingRuleId`, `action`, `nonTerminatingMatchingRules`, los resultados internos de las reglas administradas, las etiquetas, `ruleMatchDetails`, `oversizeFields`, la ruta, el método y el ID de solicitud. Las coincidencias de Count no se detectan únicamente con la regla terminante. Use las [definiciones oficiales de los campos][S36].

Limite los datos personales, los tokens y los encabezados de autenticación. **El enmascaramiento de registros no protege automáticamente el muestreo de solicitudes ni la recopilación de Security Lake.** Revise por separado el muestreo y la protección de datos, e inspeccione los datos recopilados. Supervisar los retrasos o la ausencia de eventos junto con los registros de la aplicación es una propuesta operativa. [S15]

`waf.fail_open.enabled` de ALB controla si se reenvían las solicitudes a los destinos cuando no se pueden enviar a WAF; su valor predeterminado es `false`. Lea los atributos efectivos y documente el comportamiento esperado de autorización y denegación. La asociación por sí sola no demuestra que todos los fallos de WAF bloqueen las solicitudes. Antes de usar otras configuraciones propuestas para gestionar fallos, verifíquelas primero con los atributos oficiales actuales del recurso. [S18]

## 7. Verificación y despliegue seguros

Este JSON es **una regla dentro de una ACL web**, no una ACL completa, una asociación ni un comando de despliegue. Cuenta un encabezado único en solicitudes de prueba aprobadas para verificar la ruta y el registro.

```json
{
  "Name": "DocumentedCanaryCount",
  "Priority": 0,
  "Statement": {
    "ByteMatchStatement": {
      "SearchString": "security-review",
      "FieldToMatch": { "SingleHeader": { "Name": "x-doc-waf-canary" } },
      "TextTransformations": [{ "Priority": 0, "Type": "NONE" }],
      "PositionalConstraint": "EXACTLY"
    }
  },
  "Action": { "Count": {} },
  "VisibilityConfig": {
    "SampledRequestsEnabled": false,
    "CloudWatchMetricsEnabled": true,
    "MetricName": "DocumentedCanaryCount"
  }
}
```

Coordine la prioridad y los nombres de las métricas con la ACL existente. Esto no valida la detección de solicitudes maliciosas ni los falsos positivos. En el entorno de pruebas, continúe con una regla Canary Block de alcance limitado y benigno, y verifique que la solicitud no llegue a la aplicación; evalúe las reglas de protección reales reproduciendo tráfico comercial. Registre los cambios de Count a Block, el vencimiento de las excepciones y quiénes son responsables de la reversión.

| Verificación | Resultado esperado y evidencia conservada |
|---|---|
| Clientes legítimos de API comerciales/automatizados | Éxito, tasa de errores, p95 y resultados de Token/Challenge |
| Regla Canary Count/Block | Resultado no terminante frente a terminante; correlación entre WAF y la aplicación |
| Origen directo/otra distribución | Rechazo en el límite del origen configurado |
| Solicitudes alrededor del umbral del cuerpo/cargas grandes | Comportamiento ante exceso de tamaño y validación de la entrada completa en la aplicación |
| Encabezado reenviado ausente/falsificado | Límite de confianza y aplicabilidad de las reglas |
| NAT compartida/claves distribuidas/actualizaciones de reglas de tasa | Impacto en usuarios legítimos, límites aproximados y restablecimiento |
| Eliminación de ACL/excepciones/fallo de WAF | Detección de cambios y comportamiento documentado ante fallos |

Esta actualización de la documentación no desplegó WAF ni dispositivos, no reprodujo ataques ni midió el rendimiento del tráfico.

## Seguir aprendiendo

- [Defensa en profundidad y respuesta a incidentes](./13-defense-in-depth-incident-response.md)
- [NGFW de Palo Alto y Fortinet](./15-ngfw-paloalto-fortinet.md)
- [GWLB y GENEVE](./16-gwlb-geneve-inspection.md)
- [Cuestionario del capítulo](../quizzes/security/14-waf-edge-api-security-quiz.md)

## Referencias y base de la investigación

Fuentes primarias consultadas el 15 de octubre de 2026. Antes de hacer cambios, vuelva a comprobar los avisos y las restricciones del producto o la rama seleccionados.

- [S01: Kubernetes: CVE-2025-1974][S01]
- [S09: AWS WAF: asociación de una ACL web][S09]
- [S10: AWS WAF: acción de regla][S10]
- [S11: AWS WAF: tamaños de inspección del cuerpo][S11]
- [S12: AWS WAF: componentes de solicitud con tamaño excesivo][S12]
- [S13: AWS WAF: direcciones IP reenviadas][S13]
- [S14: AWS WAF: reglas basadas en tasa][S14]
- [S15: AWS WAF: registro][S15]
- [S16: CloudFront: restricción del acceso a orígenes ALB][S16]
- [S17: CloudFront: orígenes VPC][S17]
- [S18: ALB: atributos][S18]
- [S36: AWS WAF: campos de registro][S36]
- [S37: AWS WAF: intervalo de evaluación de tasa][S37]
- [S43: AWS WAF: advertencias sobre las reglas de tasa][S43]

[S01]: https://kubernetes.io/blog/2025/03/24/ingress-nginx-cve-2025-1974/
[S09]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html
[S10]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html
[S11]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html
[S12]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-oversize-request-components.html
[S13]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-forwarded-ip-address.html
[S14]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based.html
[S15]: https://docs.aws.amazon.com/waf/latest/developerguide/logging.html
[S16]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/restrict-access-to-load-balancer.html
[S17]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html
[S18]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/application-load-balancers.html
[S36]: https://docs.aws.amazon.com/waf/latest/developerguide/logging-fields.html
[S37]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html
[S43]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-caveats.html
