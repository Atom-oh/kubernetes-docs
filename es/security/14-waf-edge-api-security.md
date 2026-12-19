# Seguridad de WAF, Edge y API con protección del origen

> **Base de la revisión**: Documentación oficial de AWS WAF, CloudFront y ALB. Las funciones y los límites de inspección se distinguen según el recurso asociado.
> **Última actualización**: 16 de diciembre de 2026

El objetivo es demostrar que las solicitudes protegidas atraviesan WAF, que se comprenden los límites y las excepciones de inspección, y que la aplicación procesa las solicitudes de forma segura. Los criterios de aplicación, origen y operaciones que aparecen a continuación son propuestas de diseño.

## 1. Separar WAF, NGFW y autorización de la aplicación

AWS WAF inspecciona las solicitudes únicamente de los recursos asociados a una web ACL (la consola ahora la denomina paquete de protección). La Guía para desarrolladores enumera las distribuciones de Amazon CloudFront y estos tipos de recursos regionales: API **REST** de API Gateway, ALB, Elastic Load Balancing para proxies Envoy, API GraphQL de AppSync, grupos de usuarios de Cognito, servicios de App Runner, Bedrock AgentCore Gateways, instancias de Verified Access, aplicaciones de AWS Amplify Hosting y aplicaciones de AWS Amplify Gen 3. No des por sentado que la misma asociación directa funciona con las API HTTP/WebSocket de API Gateway o con NLB. Las ACL de CloudFront usan el ámbito `CLOUDFRONT` y el punto de conexión de API `us-east-1`; ALB y los demás recursos regionales usan el ámbito `REGIONAL` en la Región del recurso. **Amplify es la excepción:** aunque aparece en la lista de recursos regionales, la web ACL de una aplicación de Amplify Hosting o Amplify Gen 3 debe crearse en el ámbito Global (CloudFront), y una web ACL regional existente no es compatible. [S09] [S44]

Distingue las capacidades de NGFW de VM-Series/FortiGate de las ofertas independientes de WAF de Palo Alto/Fortinet. La autorización de la aplicación sigue siendo otra capa. Comprueba en la aplicación el acceso a objetos de otros clientes, los límites de negocio, el procesamiento duplicado de pagos y los permisos de herramientas de LLM.

| Flujo | Control principal | Verificación pendiente |
|---|---|---|
| HTTP(S) público | WAF asociado a CloudFront/ALB | Origen directo, límites del cuerpo, excepciones y autorización de la aplicación |
| Sesión IP que conserva TLS | Ruta del NGFW y descifrado seleccionado | Visibilidad real de la carga útil y excepciones |
| Webhook de admisión interno | Restricciones de acceso, admisión y RBAC | Alcance de red a los Pod y privilegios del controlador |
| Carga/ gRPC/WebSocket | Ruta compatible y gestión específica de la aplicación | Cobertura más allá de la solicitud inicial y procesamiento de archivos |

El CVE de admisión de ingress-nginx afecta a un webhook al que se puede acceder desde la red de Pod; pruébalo por separado de la cobertura de WAF para URL públicas. [S01]

### Actualización de noviembre de 2026: Precios simplificados de AWS WAF

Según el [anuncio del 23 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/), se están simplificando los precios de AWS WAF para que dependan de lo que proteges y no de cómo lo configuras (antes se cobraban por separado cada web ACL, regla, suscripción a grupos de reglas y nivel de capacidad). La nueva factura se basa en tres dimensiones: los recursos que proteges, el tráfico que inspecciona WAF y el nivel de protección que aplicas; añadir o cambiar reglas ya no modificará la tarifa. Entrará en vigor el **1 de febrero de 2027** en las Regiones comerciales (el anuncio incluye Seúl), además de GovCloud, China y las Regiones aisladas de AWS; hasta entonces se aplicará el modelo de precios vigente. Vuelve a evaluar las estimaciones de costos basadas en el número de reglas después de la transición.

### Actualización de noviembre de 2026: Detección y protección automatizadas para puntos de conexión de IA (LLM, MCP, A2A)

Según el [anuncio del 23 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/waf-ai-endpoint-discovery-protection/), AWS WAF añade un grupo de reglas administrado **AI Security** que protege puntos de conexión LLM, MCP y A2A. Reconoce protocolos y comprueba su cumplimiento para bloquear mensajes MCP y A2A malformados y, si se habilita la inspección de contenido, llama a Amazon Bedrock Guardrails para inspeccionar las solicitudes y respuestas (se aplican cargos adicionales, y Bedrock cobra por separado las llamadas de inspección). La detección se realiza mediante el nuevo [API Gateway API Portal](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/), que reconoce automáticamente los puntos de conexión de IA a partir de los registros de tráfico y la configuración del servicio; un servidor MCP público no documentado aparece como una API oculta. AI Security está disponible en EE. UU. Este (Norte de Virginia, Ohio), EE. UU. Oeste (Oregón), Europa (Londres, Estocolmo) y Asia Pacífico (Tokio, Sídney); **Asia Pacífico (Seúl) no aparece en la lista**. Esto añade una capa de inspección de protocolos de IA en el edge, distinta de los permisos de herramientas de LLM que se mantienen en la capa de aplicación de la sección 1. El grupo de reglas complementario API Security del mismo día se trata en la sección 5.

### Actualización de noviembre de 2026: Aplicaciones Amplify y distribuciones Lightsail

Las dos entradas de Amplify en la lista de recursos corresponden a dos productos con modelos de propiedad distintos.

- **Amplify Hosting** ofreció firewall de forma general el [26 de marzo de 2025](https://aws.amazon.com/about-aws/whats-new/2025/03/aws-amplify-hosting-web-application-firewall-protection/). Puedes asociar una web ACL desde la consola de Amplify (protección con un clic) o una que hayas creado en AWS WAF; debe estar en el ámbito Global (CloudFront). Amplify Hosting cobra 15,00 USD por aplicación al mes, prorrateados por hora, además del uso de AWS WAF. [S48] [S53]
- **El nuevo AWS Amplify** se [volvió a presentar el 30 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/reintroducing-aws-amplify-for-web-apps/) con alojamiento, PostgreSQL e inicio de sesión en un solo servicio; la guía de WAF lo denomina aplicación Amplify Gen 3 y añadió la asociación en la misma fecha. Se lanzó en nueve Regiones (Norte de Virginia, Ohio, Oregón, Irlanda, Londres, Estocolmo, Bombay, Sídney y Tokio); **Asia Pacífico (Seúl) no aparece en la lista**. Todas las aplicaciones están protegidas por un **firewall administrado de Amplify** sin costo adicional: `AWSManagedRulesKnownBadInputsRuleSet`, `AWSManagedRulesAmazonIpReputationList` y `AWSManagedRulesCommonRuleSet`, además de Shield Standard. Aplica hash a los encabezados `authorization`, `cookie`, `x-api-key`, `apikey` y `x-amplifygen3-session`, y sustituye la cadena de consulta en sus registros y muestras. [S45]
- Para las reglas que no incluye el firewall administrado (inyección SQL, restricciones de IP o país, CAPTCHA, límites de velocidad personalizados), añade un **firewall personalizado**: un paquete de protección de tu propiedad, en el ámbito `CLOUDFRONT` de `us-east-1`, cualquiera que sea la Región de la aplicación, aplicado a toda la aplicación, incluidos todos los entornos y dominios personalizados. Necesita el plan Pro o superior; Pro permite hasta 5 web ACL con un máximo de 10 reglas cada una y Pro Plus, hasta 10 con un máximo de 20; la coincidencia con expresiones regulares, el desafío de JavaScript y el control de bots requieren Pro Plus o superior. Un paquete de protección cubierto por un plan se dedica a una sola aplicación. Los grupos prémium, como Targeted Bot Control y la prevención de toma de control de cuentas, se cobran aparte mediante AWS WAF; si se quita un paquete de protección de la aplicación, vuelve a aplicarse el precio estándar de AWS WAF y la aplicación vuelve al firewall administrado. Despliega primero las reglas en modo Count, como se indica en la sección 7. [S46] [S47]

**Las distribuciones CDN de Lightsail no están en la lista de recursos de AWS WAF.** Según el [anuncio del 22 de octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/lightsail-cdn-waf-support/), se habilita WAF directamente en la distribución, en su pestaña Security o mediante la API de Lightsail (`enableWaf` [S54]), y allí se alternan los grupos de reglas administrados. Es compatible con los planes de distribución de 10,00 y 35,00 USD al mes; los grupos de reglas personalizados (prevención de toma de control de cuentas, prevención de fraude en la creación de cuentas y Bot Control) solo están disponibles en el plan de 35,00 USD. Puedes supervisar las solicitudes permitidas y bloqueadas mediante las métricas de la distribución. Trátalo como una función administrada por Lightsail, no como una asociación de web ACL que tú administras: la guía de Lightsail no describe una web ACL que puedas editar, por lo que los pasos de orden de reglas, registro y verificación de este capítulo no se aplican directamente. [S49]

## 2. Diseñar la protección del origen según la ruta de la solicitud

```mermaid
flowchart LR
    U["User"] --> C["CloudFront + Web ACL"]
    C --> O["Restricted ALB origin"]
    O --> K["Ingress / Gateway"]
    K --> A["Application authentication / authorization"]
    D["Direct-origin test"] -. "Verify rejection" .-> O
```

Este es un diseño lógico. Documenta si se usa solo CloudFront WAF o si el ALB también recibe una ACL regional. Evalúa los registros, los falsos positivos y los costos antes de elegir una inspección doble.

### Opción A: Origen ALB público

Combina controles basados en el ejemplo de AWS para restringir el acceso de CloudFront al ALB. [S16]

1. Revisa la lista de prefijos administrada orientada al origen de CloudFront en el grupo de seguridad del ALB.
2. Combina un encabezado personalizado de origen de CloudFront con una condición de encabezado del listener del ALB.
3. Diseña la acción predeterminada del listener para rechazar las solicitudes que no sigan la ruta aprobada.
4. Administra HTTPS hacia el origen, la rotación del secreto del encabezado y los permisos de lectura de la configuración.
5. Prueba los nombres DNS del ALB, los dominios alternativos, las direcciones, los listeners, otros balanceadores de carga y los NodePort.

**Los rangos de direcciones de CloudFront no identifican tu distribución.** El encabezado permite distinguirla de otras rutas de CloudFront, pero su valor es un secreto compartido que pierde eficacia si se divulga. No incluyas valores reales en el código fuente, las capturas de pantalla ni los registros comunes. Una aplicación que confía en un encabezado reenviado no es lo mismo que un listener que restringe el acceso al origen. [S16]

### Opción B: Origen VPC de CloudFront

Los orígenes VPC de CloudFront pueden entregar contenido a orígenes compatibles en subredes privadas de una VPC. El requisito de asociar un Internet Gateway no implica que el origen necesite una IP pública. Comprueba las restricciones vigentes de Región, recursos y protocolos, las direcciones de las subredes y la configuración del grupo de seguridad administrado por el servicio. La compatibilidad de NLB como origen es independiente de la asociación directa de WAF con NLB. [S17]

#### Actualización de octubre de 2026: Compatibilidad con doble pila para orígenes VPC

Según el [anuncio del 15 de octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-vpc-origin-dualstack/), los orígenes VPC de CloudFront ahora admiten doble pila. Antes, la conexión del origen VPC solo admitía IPv4, lo que obligaba a trasladar el origen a una subred pública para servir IPv6; ahora puedes mantenerlo en una subred privada y configurar la entrega IPv6 hacia él. Está disponible en las Regiones comerciales compatibles con los orígenes VPC, y las comprobaciones anteriores para evitar el acceso directo al origen siguen siendo aplicables después de una migración a doble pila.

#### Actualización de diciembre de 2026: Compatibilidad con NLB que tienen listeners TLS

Según el [anuncio del 10 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-cloudfront-vpc-origins-nlb-tls/), los orígenes VPC de CloudFront ahora admiten NLB con listeners TLS. Antes, los orígenes VPC solo admitían NLB con listeners TCP, por lo que terminar TLS en el NLB implicaba colocarlo en una subred pública y restringir el acceso por tu cuenta mediante grupos de seguridad, ACL y controles similares. Ahora puedes mantener un NLB con listeners TLS en una subred privada y hacer de CloudFront el único punto de entrada; el NLB se encarga de administrar los certificados y descifrar el tráfico, en lugar de los destinos de backend. Está disponible en todas las Regiones comerciales compatibles con los orígenes VPC, sin costo adicional.

### Opción C: Origen fuera de AWS (centro de datos u otra nube)

Los orígenes VPC solo llegan a orígenes dentro de una VPC. Para una aplicación que se ejecuta en un centro de datos, el estado final preferido sigue siendo la Opción B: publicar el punto de conexión desde una VPC (CloudFront a un ALB interno a través de un origen VPC) y llegar al centro de datos desde esa VPC mediante Direct Connect o Site-to-Site VPN, de modo que el firewall del centro de datos no acepte tráfico web procedente de Internet. Mientras tanto, un origen en tu propio centro de datos es un **origen personalizado** al que CloudFront llega por Internet, y el firewall perimetral que lo protege cumple la función del grupo de seguridad del ALB de la Opción A. Considera las siguientes capas como controles provisionales: [S55] [S56]

1. **Permite solo las direcciones orientadas al origen de CloudFront.** La lista de prefijos administrada `com.amazonaws.global.cloudfront.origin-facing` (y `com.amazonaws.global.ipv6.cloudfront.origin-facing` para IPv6) es un recurso de VPC al que haces referencia desde grupos de seguridad o tablas de enrutamiento; un firewall local no puede hacer referencia a ella. En su lugar, crea un objeto de direcciones a partir de `ip-ranges.json`: las entradas cuyo campo `service` sea `CLOUDFRONT_ORIGIN_FACING`, tanto en `prefixes` (IPv4) como en `ipv6_prefixes`. La lista cambia, así que actualiza el objeto automáticamente. El tema SNS `AmazonIpSpaceChanged` de EE. UU. Este (Norte de Virginia) se activa con **cualquier** cambio en los rangos de AWS, por lo que la automatización debe filtrar este servicio y comparar los cambios antes de modificar el firewall. [S56] [S66]
2. **Identifica tu distribución, no solo CloudFront.** Esos rangos permiten el acceso desde todas las distribuciones de CloudFront, incluidas las de otras personas. Añade un encabezado secreto de origen personalizado y rechaza en el origen (proxy inverso, WAF del origen o aplicación) las solicitudes que no lo incluyan; usa HTTPS hacia el origen para que el encabezado permanezca cifrado y rota el valor siguiendo el procedimiento de transición gradual de la guía de CloudFront. La autenticación mutua TLS en el origen, donde CloudFront presenta un certificado de cliente, es una alternativa más sólida para orígenes personalizados; no está disponible con los orígenes VPC. [S55] [S69]
3. **Mantén en el edge las reglas basadas en la IP del cliente.** Detrás de CloudFront, el firewall del centro de datos y cualquier IPS en línea ven las direcciones de CloudFront como origen, por lo que los límites de velocidad por cliente o las reglas geográficas agrupan a usuarios no relacionados. Colócalos en la web ACL de CloudFront (sección 5) y trata los encabezados reenviados con la dirección del cliente como datos, no como un límite de confianza.
4. **Demuestra que el acceso directo está cerrado.** Desde fuera de CloudFront, solicita la dirección pública del origen, todos los nombres DNS que resuelven a ella y cualquier puerto alternativo. El firewall debe rechazar cada solicitud y el DNS no debe publicar la dirección del origen. Repite la prueba después de cada actualización del objeto del firewall.

Para cualquier opción, revisa otros Service públicos, NodePort y puntos de conexión de administración que expongan la misma aplicación. Etiquetar un origen como privado no completa el inventario de rutas de entrada.

## 3. Orden de reglas y acciones de terminación

AWS WAF evalúa primero las prioridades numéricas más bajas. `Allow` y `Block` terminan la evaluación; `Count` continúa. `CAPTCHA` y `Challenge` no terminan la evaluación cuando el token es válido, pero sí cuando no hay un token aceptable. La acción predeterminada de la ACL se aplica cuando ninguna regla de terminación decide sobre la solicitud. [S10]

| Riesgo | Consecuencia | Propuesta de diseño |
|---|---|---|
| `Allow` general al principio | No se evalúan las reglas administradas ni las de velocidad posteriores | Limita el alcance de la autorización y revisa el orden |
| Exención de todo un grupo | Se pueden eliminar otras protecciones | Registra la regla individual, la ruta, el método, el responsable y la fecha de vencimiento |
| Tratar `Count` como si bloqueara | Solo se supervisan las solicitudes | Inspecciona la acción, las anulaciones y los resultados efectivos |
| Usar Challenge en todas las API | Problemas de compatibilidad con clientes automatizados | Prueba por separado las API de navegador y las de máquina |

La selección y actualización de reglas administradas requieren control de cambios. Evalúa los grupos pertinentes de referencia, de entradas maliciosas conocidas y de SQLi con tráfico legítimo, y comprueba si se admiten versiones fijadas y notificaciones de cambios. El nombre de un grupo no garantiza una detección completa de ataques.

## 4. Límites del cuerpo de la solicitud y contenido que supera el límite

| Recurso asociado | Tamaño de inspección del cuerpo de AWS WAF |
|---|---|
| AppSync | Fijo: 8 KB |
| ALB | Predeterminado: 8 KB; configurable a 16, 32, 48 o 64 KB |
| CloudFront, API Gateway, Cognito, App Runner, Verified Access, Bedrock AgentCore Gateway, Elastic Load Balancing para Envoy | Predeterminado: 16 KB; configurable a 32, 48 o 64 KB |
| Solicitudes gRPC | AWS indica que las reglas de inspección del cuerpo no se aplican |

Estos son límites de inspección, no permisos de carga ni límites de la solicitud completa. Aumentar el límite requiere revisar la compatibilidad y el costo: AWS WAF cobra un importe adicional por inspeccionar cuerpos de solicitud que superen el valor predeterminado para el tipo de recurso. La condición de tamaño propia de una regla administrada es distinta de la configuración del tamaño de inspección de la ACL. [S11]

Amplify se omite deliberadamente de la tabla: la página de límites del cuerpo de WAF no lo incluye. La nueva guía de Amplify indica que su firewall administrado inspecciona el cuerpo de la solicitud hasta el valor predeterminado de AWS WAF para CloudFront, 16 KB, y recomienda enviar las cargas grandes directamente a Amazon S3 mediante URL prefirmadas. [S45] La guía anterior de Amplify Hosting sigue describiendo las reglas del cuerpo como limitadas a los primeros 8 KB, así que confirma el límite efectivo de una asociación de Amplify Hosting en lugar de dar por sentado uno u otro valor. [S48]

**HTTP/2 hacia destinos de ALB.** Cuando un grupo de destino de ALB usa la versión de protocolo HTTP/2, el atributo del grupo de destino **WAF HTTP/2 traffic inspection behavior** (`waf.http2.traffic_inspection_behavior`) determina cuándo AWS WAF inspecciona el cuerpo de la solicitud. **Inspect immediately**, el valor predeterminado, inspecciona cada solicitud con los datos disponibles hasta ese momento; es adecuado para la transmisión bidireccional cuando el servidor responde antes de que el cliente termine de enviar. **Inspect after sufficient data** (valor `inspect_after_sufficient_data`) espera a que haya suficientes tramas de datos HTTP/2; la guía de ELB indica que esto ayuda a evitar eludir la inspección dividiendo una carga útil entre varias tramas, y la guía de WAF lo recomienda para la mayoría de las aplicaciones de solicitud-respuesta. Por lo tanto, el valor predeterminado no es la configuración recomendada para las API comunes: lee el atributo en cada grupo de destino HTTP/2 que haya detrás de un ALB protegido. [S11] [S50]

Cuando los cuerpos, encabezados o cookies superan los límites de inspección, es importante cómo se gestionan los datos que exceden el límite en la instrucción. [S12]

- `CONTINUE`: Evalúa la parte disponible que se ha inspeccionado.
- `MATCH`: Considera que lo que supera el límite coincide con esa instrucción.
- `NO_MATCH`: Considera que lo que supera el límite no coincide con esa instrucción.

**`MATCH` no equivale a una orden Block.** El comportamiento final depende de la acción y de las instrucciones que la rodean, como `NOT`. Una regla de autorización de terminación anterior también puede impedir que se ejecute una regla posterior que bloquee lo que supera el límite. [S10] [S12]

Valida en la aplicación el tamaño completo del cuerpo, el esquema, el tipo de contenido, la descompresión, el tratamiento de archivos y la autorización. Considera rutas separadas para cargas grandes e inspecciones posteriores basadas en el almacenamiento. Compara solicitudes JSON/multipart benignas que estén cerca del umbral y los datos posteriores al prefijo inspeccionado. No se necesitan cargas maliciosas para establecer los límites y las rutas.

## 5. IP del cliente y reglas basadas en velocidad

Las direcciones del par de conexión y del cliente reenviadas pueden diferir a lo largo de CloudFront→ALB→Ingress→aplicación. Define los proxies de confianza y las rutas al origen antes de usar la configuración de IP reenviada. Las instrucciones de coincidencia geográfica, coincidencia ASN y basadas en velocidad usan la primera dirección. La instrucción de coincidencia con conjuntos de IP usa la posición configurada `FIRST`, `LAST` o `ANY`; `ANY` comprueba hasta 10 direcciones y, si hay más, usa las últimas 10. [S13]

Si falta un encabezado, la instrucción directa no coincide y no se recurre a la alternativa para valores malformados. Una instrucción `NOT` envolvente puede invertir la ausencia de coincidencia y convertirla en una coincidencia; por tanto, prueba el árbol completo de instrucciones, además de la configuración de IP reenviada. [S13]

Controles propuestos contra el abuso de las API:

| Solicitud | Comprobaciones de agregación/aplicación | Casos de prueba |
|---|---|---|
| Inicio de sesión/restablecimiento de contraseña | IP del cliente, política de cuentas de la aplicación, ámbito de ruta/método | NAT compartida, reintentos legítimos y cuentas desconocidas |
| Búsquedas/API costosas | Agregación personalizada compatible y cuotas de la aplicación | Costo de consultas, emisión/rotación de tokens y tipos de cliente |
| Rastreo/bots | Tokens de navegador, reglas de bots compatibles y comprobaciones de la aplicación | SDK, móviles y clientes de accesibilidad |
| Carga/pago | Autorización, tamaño, idempotencia y límites de negocio | Envíos duplicados y reintentos tras un fallo |

Las reglas basadas en velocidad usan un seguimiento aproximado, no cuotas exactas de solicitudes por segundo. Los intervalos de evaluación compatibles son 60, 120, 300 y 600 segundos. Cambiar los límites, intervalos, agregación o ámbito reinicia los contadores y puede pausar la aplicación de las reglas hasta un minuto. Si usas tokens o encabezados arbitrarios como claves, prueba las variaciones de claves controladas por un atacante y los valores ausentes. [S14] [S37] [S43]

### Actualización de noviembre de 2026: Detección de API y grupo de reglas administrado API Security

Según el [anuncio del 23 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/), el **API Portal** de API Gateway detecta API detrás de API Gateway, ALB y CloudFront en toda una Organización de AWS a partir de registros de tráfico y registros de configuración de servicios, las clasifica, identifica API zombi y ocultas, e informa cuáles carecen de protección WAF. El nuevo grupo de reglas administrado **API Security** (`AWSManagedRulesAPISecurityRuleSet`) se centra en tres categorías de ataques contra las API que parecen llamadas legítimas y que se solapan con las filas de inicio de sesión y búsqueda anteriores: abuso de la autorización a nivel de objeto (BOLA), autenticación deficiente y relleno de credenciales, y reconocimiento y enumeración. Puntos de diseño de la Guía para desarrolladores: [S52]

- **Dos tipos de detección.** Las reglas deterministas comprueban la estructura JWT del encabezado `Authorization` (tokens sin firma, firmas vacías, claves o cadenas de certificados incrustadas, URL de claves remotas, recorrido de rutas o inyección en el identificador de clave) y funcionan desde la primera solicitud, pero **no verifican las firmas**. Las detecciones de comportamiento puntúan la actividad de un cliente a lo largo de varias solicitudes en relación con una línea de base por recurso: calcula alrededor de un día de tráfico antes de obtener la primera línea de base y entre una y dos semanas para que la precisión se estabilice.
- **Niveles de confianza.** De forma predeterminada, High usa Block; Medium y Low usan Count. Un cliente identificado solo por su dirección IP (sin credenciales que aplicarles hash) nunca recibe una clasificación High, así que, con las acciones predeterminadas, las reglas de comportamiento nunca bloquearán a clientes no autenticados.
- **Qué sigue siendo responsabilidad de la aplicación.** La detección de relleno de credenciales solo lee el encabezado `Authorization`; para credenciales en un cuerpo, usa la prevención de toma de control de cuentas de Fraud Control. Una solicitud aislada para obtener el registro de otro usuario no se detecta por sí sola, así que las comprobaciones de propiedad por solicitud siguen siendo responsabilidad de la aplicación (sección 1). No se inspeccionan las respuestas.
- **Ámbito.** Solo es compatible con web ACL de CloudFront, ALB y API REST de API Gateway, y solo con API REST (no con WebSocket ni con el modo de transmisión); AWS WAF rechaza la asociación de una web ACL que lo incluya con cualquier otro tipo de recurso. Las políticas de AWS WAF de Firewall Manager no lo admiten.
- **Costo.** Se aplican cargos adicionales por cada solicitud evaluada. Una instrucción de reducción de ámbito disminuye el costo, pero también excluye ese tráfico de la línea de base; por tanto, limita el ámbito a los puntos de conexión que proteges, no a una muestra.

API Security está disponible en todas las Regiones donde se ofrece AWS WAF, excepto las Regiones AWS GovCloud (EE. UU.), las Regiones de China y la nube soberana europea de AWS. API Portal está disponible en 32 Regiones enumeradas en las [preguntas frecuentes de API Gateway](https://aws.amazon.com/api-gateway/faqs/), incluida Asia Pacífico (Seúl); sus recursos son regionales y las API que tienen CloudFront delante solo se detectan en EE. UU. Este (Norte de Virginia). Empieza con las reglas de comportamiento en modo Count y compara sus etiquetas con los casos de prueba de la tabla anterior antes de aplicarlas.

## 6. Validar los registros y la política ante fallos

Revisa `terminatingRuleId`, `action`, `nonTerminatingMatchingRules`, los resultados internos de reglas administradas, las etiquetas, `ruleMatchDetails`, `oversizeFields`, la ruta, el método y el ID de solicitud. Las coincidencias en modo Count no se detectan únicamente mediante la regla de terminación. Usa las [definiciones oficiales de los campos][S36].

Limita los datos personales, los tokens y los encabezados de autenticación. **El enmascaramiento de los registros no protege automáticamente las muestras de solicitudes ni los datos recogidos por Security Lake.** Revisa por separado las muestras y la protección de datos, e inspecciona los datos recogidos. La supervisión de retrasos o eventos ausentes junto con los registros de la aplicación es una propuesta operativa. [S15]

El atributo de ALB `waf.fail_open.enabled` controla si se reenvían las solicitudes a los destinos cuando no se pueden enviar a WAF; su valor predeterminado es `false`. Lee los atributos efectivos y documenta el comportamiento esperado de autorización/denegación. La asociación por sí sola no demuestra que cada fallo de WAF bloquee las solicitudes. Antes, verifica cualquier otra configuración propuesta para gestionar fallos con los atributos oficiales vigentes del recurso. [S18]

<!-- news-dashboard:start -->
### Actualización de noviembre de 2026: Panel de análisis de seguridad

Según el [anuncio del 19 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/02/aws-waf-security-analytics-dashboard/) (la publicación tiene fecha del 19 de noviembre de 2026, aunque la ruta de su URL indica `2026/02`), la consola de AWS WAF incluye una página **Security analytics** que muestra en una sola vista los datos de los registros de solicitudes de paquetes de protección en varias Regiones y de CloudFront. Agrupa las solicitudes por acción y desglosa el tráfico por país, Región, web ACL, recurso, regla, etiqueta, IP del cliente, ASN, huella JA4, ruta y host; también permite buscar solicitudes y no requiere configurar la entrega de registros. Puedes bloquear una dirección IP o un país directamente desde la página. Puntos que debes considerar al recopilar pruebas para este capítulo: [S51]

- **El período de consulta depende del precio:** 21 días en el modelo de pago por uso; 7 días, campos de filtro limitados y sin búsqueda de solicitudes en el plan de tarifa plana gratuito de CloudFront; 30 días en el plan de tarifa plana Pro o superior. Los datos de los registros no se pueden exportar.
- **Ubicación de los datos:** el análisis de seguridad está desactivado de forma predeterminada para los paquetes de protección regionales y, al activarlo, se transfieren y almacenan los registros completos de solicitudes fuera de la Región de AWS para agregarlos. Revísalo con las mismas preguntas de protección de datos que se aplican a las muestras y a Security Lake mencionadas anteriormente, y decide antes de habilitarlo en una carga de trabajo regulada.
- **Uso y límites:** filtrar por las etiquetas que añaden las reglas Count permite ver qué bloquearía una regla antes de aplicarla. No sustituye la entrega de registros cuando necesitas conservarlos más allá del período de consulta, exportarlos o correlacionarlos con los registros de la aplicación; además, un bloqueo que se añada desde la página es un cambio en la web ACL y debe incluirse en el registro de cambios de la sección 7.

Está disponible sin costo adicional en todas las Regiones comerciales donde se ofrece AWS WAF, pero no en las Regiones AWS GovCloud (EE. UU.) ni en las Regiones de China.
<!-- news-dashboard:end -->

## 7. Verificación y despliegue seguros

Este JSON es **una regla dentro de una Web ACL**, no una ACL completa, una asociación ni un comando de despliegue. Cuenta un encabezado único en las solicitudes de prueba aprobadas para confirmar la ruta y el registro.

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

Coordina las prioridades y los nombres de métricas con la ACL existente. Esto no valida la detección de solicitudes maliciosas ni los falsos positivos. En preproducción, continúa con una regla canary Block de alcance limitado y benigna, y verifica que la solicitud no llegue a la aplicación; evalúa las reglas de protección reales reproduciendo tráfico de negocio. Registra los cambios de Count a Block, la fecha de vencimiento de las excepciones y quién es responsable de la reversión.

| Verificación | Resultado esperado y pruebas conservadas |
|---|---|
| Clientes legítimos de API, tanto de negocio como automatizados | Éxito, tasa de errores, p95 y resultados de token/Challenge |
| Regla canary Count/Block | Resultado no terminal frente a terminal; correlación de WAF y la aplicación |
| Origen directo/otra distribución | Rechazo en el límite del origen configurado |
| Solicitudes alrededor del umbral del cuerpo/cargas grandes | Comportamiento para lo que supera el límite y validación de toda la entrada por la aplicación |
| Encabezado reenviado ausente o falsificado | Límite de confianza y aplicabilidad de la regla |
| NAT compartida/claves distribuidas/actualizaciones de reglas de velocidad | Impacto en usuarios legítimos, límites aproximados y reinicios |
| Eliminación de ACL/excepciones/fallo de WAF | Detección de cambios y comportamiento documentado ante fallos |

Esta actualización de la documentación no desplegó WAF ni dispositivos, no reprodujo ataques ni midió el rendimiento del tráfico.

## 8. Antes de evaluar WAF: preguntas que debes resolver con el equipo

Los equipos que comparan AWS WAF con otros proveedores de edge suelen plantear las mismas preguntas antes de una prueba de concepto (PoC). Resuélvelas antes de empezar las pruebas, porque cada respuesta cambia lo que estas pueden demostrar. El texto marcado como *Propuesta* es orientación de diseño; el resto procede de las fuentes de AWS citadas.

| Pregunta | Qué decidir | Base |
|---|---|---|
| ¿Cómo se colocan los proveedores para una prueba comparativa? | *Propuesta:* asigna a cada proveedor su propio dominio de prueba y envía los mismos escenarios de ataque a cada uno, en vez de encadenar proveedores, porque los bloqueos del primero ocultan tráfico al siguiente. Envía los resultados de todos los proveedores al mismo SIEM y puntúa cada escenario como detectado o no detectado, con una ponderación. | Propuesta |
| ¿Puede la prueba bloquear sin afectar a otros usuarios? | Un dominio de prueba que comparte una distribución o web ACL con un entorno activo o de preproducción comparte sus bloqueos; *Propuesta:* usa una distribución y una web ACL independientes para las pruebas Block. Para comparar la detección sin bloquear, anula las acciones de las reglas para que usen Count: Count sigue añadiendo etiquetas y entradas de registro (secciones 3 y 6). | [S10] |
| ¿La prueba dura lo suficiente para las reglas basadas en aprendizaje? | Las reglas de patrones de API Security (estructura JWT) funcionan desde la primera solicitud; las detecciones de comportamiento necesitan alrededor de un día para obtener una primera línea de base y entre una y dos semanas para estabilizarse. Una PoC de dos semanas o menos evalúa por completo las primeras y solo en parte las segundas. Los clientes identificados solo por su dirección IP nunca reciben una clasificación High, así que los scripts de ataque que no envíen ningún encabezado de credenciales no pueden mostrar el bloqueo predeterminado (sección 5). | [S52] |
| ¿Cómo obtiene un token cada tipo de cliente? | Páginas HTML: inserción automática del SDK de CloudFront, solo para web ACL de CloudFront con Targeted Bot Control, ATP o ACFP, y nunca en respuestas que solo contienen JSON. También hace que CloudFront obtenga los objetos sin comprimir y elimine los encabezados `Range`, lo que distorsiona las comparaciones de latencia o transferencia de datos. Aplicaciones de una sola página y API en otros dominios: integra el SDK de JavaScript, añade los dominios que llaman a la lista de **dominios de token** de la web ACL (`TokenDomains`) y envía el token en el encabezado `x-aws-waf-token`; si falta un dominio, aparecerá la etiqueta `awswaf:managed:token:rejected:domain_mismatch`. Aplicaciones nativas: usa el SDK móvil. *Propuesta:* excluye las llamadas de servidor a servidor de Targeted Bot Control mediante una instrucción de reducción de ámbito y protégelas con API Security y reglas basadas en velocidad. | [S70] [S57] [S58] [workbook 09](../networking/expert/09-edge-security-waf-ddos.md) |
| ¿Qué ocurre con WebSocket? | El protocolo de enlace es una solicitud HTTP `GET` con `Upgrade: websocket`, que AWS WAF inspecciona como cualquier solicitud; los grupos administrados pueden bloquearlo (`403` durante el protocolo de enlace). El ejemplo de AWS coloca una regla Allow para el encabezado de actualización antes de los grupos administrados, pero ese encabezado lo controla el cliente y Allow termina la evaluación, por lo que se omiten todas las reglas administradas y basadas en velocidad posteriores para cualquier solicitud que lo incluya (el riesgo de un `Allow` general al principio descrito en la sección 3). *Propuesta:* busca en los registros la regla que bloqueó la solicitud mediante `terminatingRuleId` y anula solo esa regla para que use Count. Después del grupo de reglas, añade una regla que bloquee las solicitudes con la etiqueta de esa regla, salvo que coincidan con la ruta WebSocket, `GET` y `Upgrade: websocket` (una coincidencia de etiqueta combinada con `NOT`), siguiendo el patrón que [workbook 09](../networking/expert/09-edge-security-waf-ddos.md) usa para `SizeRestrictions_BODY`. Ninguna regla termina la evaluación antes de tiempo, por lo que las demás reglas administradas y basadas en velocidad siguen inspeccionando el protocolo de enlace. Mantén la validación de mensajes en la aplicación. | [S65] |
| ¿Qué hace AI Security si Amazon Bedrock falla? | Si falla una llamada a Guardrails, se añade `guardrails:call_failed` junto con una etiqueta que indica el motivo; de forma predeterminada, la regla `Guardrails_CallFailed` cuenta la solicitud y el mensaje **pasa sin evaluar** (apertura ante fallos). Con una anulación a Block (cierre ante fallos), AWS WAF bloquea los mensajes mientras las llamadas sigan fallando, incluidos los casos de limitación de Bedrock y las pausas de hasta un minuto que aplica AWS WAF después de varios fallos. Las llamadas que AWS WAF retiene por su propio límite de velocidad por web ACL no cuentan para la cuota de Bedrock; por tanto, una cuota mayor cubre la limitación de Bedrock, pero no ese límite. Si se habilita la inspección de respuestas, un fallo interno en la ruta de respuesta devuelve un error a los clientes, independientemente de las anulaciones. En cualquier caso, configura la alarma de CloudWatch para las métricas de la etiqueta `call_failed`. El rol necesita `bedrock:InvokeGuardrailChecks`, y quien actualice la web ACL necesita `iam:PassRole` en ese rol. | [S59] [S68] [S60] [S61] |
| ¿Dónde se evalúa el contenido de IA? | En una web ACL de CloudFront no se puede elegir la Región: cada ubicación de edge envía el contenido a la Región más cercana donde esté disponible el grupo de reglas, incluidas Regiones fuera del país de los usuarios o del origen. Asia Pacífico (Seúl) no está en esa lista (sección 1), así que el contenido de usuarios de Corea se evalúa fuera de Corea y una web ACL de un ALB o API Gateway en Seúl no puede usar el grupo de reglas. Las web ACL de ALB y API Gateway en Regiones compatibles evalúan el contenido en su propia Región. Revísalo antes de habilitar la inspección de contenido para datos regulados. | [S67] [S61] |
| ¿Con qué rapidez se aplican en modo Block las reglas administradas de emergencia? | Las reglas recientes para un CVE nuevo se publican en una nueva versión estática con la acción **Count**, a veces a lo largo de varias versiones: para CVE-2026-114938, KnownBadInputs 1.28 (17-11-2026) añadió tres reglas `Java4Shell` y 1.29 (19-11-2026) añadió `Java4Shell_AUTHORIZATION_HEADER`. El boletín de seguridad 2026-189 recomendó a los clientes fijar la versión, revisar las coincidencias en Count y anular la acción para usar Block; también indica que estas reglas solo ofrecen cobertura parcial y que aplicar el parche es la solución completa. Fija la última versión estática que, según el registro de cambios, incluya todas las reglas para el CVE. *Propuesta:* mantén un procedimiento que contemple el tema SNS de reglas administradas, el registro de cambios, la fijación de versiones, la revisión en Count, la anulación para usar Block y el registro de cambios (sección 7). | [S62] [S63] [workbook 11](../networking/expert/11-waf-rule-engineering.md) |
| ¿Adónde van los resultados para compararlos? | El análisis de seguridad solo está disponible en la consola y no se puede exportar. Para compararlos en un SIEM, entrega los registros mediante Firehose, S3 o CloudWatch Logs (sección 6). | [S51] [S15] |
| ¿Qué cubre Shield Advanced? | Para los recursos protegidos, Shield Advanced cubre los cargos de AWS WAF hasta 1.500 WCU y el tamaño predeterminado de inspección del cuerpo, **sin incluir los conjuntos de reglas prémium**, como Bot Control y Fraud Control. Calcúlalos por separado, junto con el cambio de precios de febrero de 2027 (sección 1). | [S64] |

Registra las respuestas en el plan de la PoC junto a la tabla de verificación de la sección 7. Una respuesta que solo consta en las notas de una reunión o en una conversación no es una prueba.

## Sigue aprendiendo

- [Defensa en profundidad y respuesta a incidentes](./13-defense-in-depth-incident-response.md)
- [NGFW de Palo Alto y Fortinet](./15-ngfw-paloalto-fortinet.md)
- [GWLB y GENEVE](./16-gwlb-geneve-inspection.md)
- [Cuestionario del capítulo](../quizzes/security/14-waf-edge-api-security-quiz.md)

## Referencias y base de la investigación

Fuentes principales consultadas el 15-10-2026; S44 a S54 y los enlaces a actualizaciones fechadas, consultados el 15-12-2026; S55 a S70, consultados el 16-12-2026. Vuelve a comprobar los avisos y las restricciones del producto o la rama seleccionados antes de realizar cambios.

- [S01: Kubernetes: CVE-2025-1974][S01]
- [S09: AWS WAF: Asociar una web ACL][S09]
- [S10: AWS WAF: Acción de una regla][S10]
- [S11: AWS WAF: Tamaños de inspección del cuerpo][S11]
- [S12: AWS WAF: Componentes de la solicitud que superan el límite][S12]
- [S13: AWS WAF: Direcciones IP reenviadas][S13]
- [S14: AWS WAF: Reglas basadas en velocidad][S14]
- [S15: AWS WAF: Registro][S15]
- [S16: CloudFront: Restringir el acceso a orígenes ALB][S16]
- [S17: CloudFront: Orígenes VPC][S17]
- [S18: ALB: Atributos][S18]
- [S36: AWS WAF: Campos de registro][S36]
- [S37: AWS WAF: Intervalo de evaluación de velocidad][S37]
- [S43: AWS WAF: Consideraciones sobre las reglas de velocidad][S43]
- [S44: AWS WAF: Recursos que puedes proteger][S44]
- [S45: AWS Amplify: Firewall (firewall administrado de Amplify)][S45]
- [S46: AWS Amplify: Añadir un firewall personalizado a la aplicación][S46]
- [S47: AWS Amplify: Precios y límites de gasto][S47]
- [S48: Amplify Hosting: Compatibilidad con firewall para sitios alojados][S48]
- [S49: Amazon Lightsail: Controles de seguridad de distribución][S49]
- [S50: ALB: WAF HTTP/2 traffic inspection behavior (atributos del grupo de destino)][S50]
- [S51: AWS WAF: Análisis de seguridad para paquetes de protección][S51]
- [S52: AWS WAF: API Security][S52]
- [S53: Amplify Hosting: Precios del firewall][S53]
- [S54: API de Amazon Lightsail: UpdateDistribution][S54]
- [S55: CloudFront: Restringir el acceso a archivos en orígenes personalizados][S55]
- [S56: Blog de AWS: Seguridad de orígenes de CloudFront para servidores web locales con firewalls de terceros][S56]
- [S57: Blog de AWS: Integraciones de JavaScript de AWS WAF y dominios de token][S57]
- [S58: Centro de conocimiento de AWS: Desajuste de dominio del token del SDK móvil de AWS WAF][S58]
- [S59: AWS WAF: Componentes de AI Security (fallos en las llamadas a Amazon Bedrock)][S59]
- [S60: AWS WAF: El rol de IAM para AI Security][S60]
- [S61: AWS WAF: Añadir el grupo de reglas AI Security][S61]
- [S62: Boletín de seguridad de AWS 2026-189][S62]
- [S63: AWS WAF: Registro de cambios de AWS Managed Rules][S63]
- [S64: Blog de AWS: Estimar los costos combinados de AWS WAF y Shield Advanced][S64]
- [S65: Blog de AWS: Transmisión WebSocket a través de orígenes VPC de CloudFront][S65]
- [S66: Amazon VPC: Notificaciones de rangos de direcciones IP de AWS][S66]
- [S67: AWS WAF: AI Security][S67]
- [S68: AWS WAF: Probar y desplegar AI Security][S68]
- [S69: CloudFront: Habilitar la autenticación mutua TLS en el origen][S69]
- [S70: AWS WAF: Integración automática del SDK con CloudFront][S70]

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
[S44]: https://docs.aws.amazon.com/waf/latest/developerguide/how-aws-waf-works-resources.html
[S45]: https://docs.aws.amazon.com/amplify/latest/userguide/WAF-integration.html
[S46]: https://docs.aws.amazon.com/amplify/latest/userguide/customize-your-app-firewall-custom.html
[S47]: https://docs.aws.amazon.com/amplify/latest/userguide/pricing.html
[S48]: https://docs.aws.amazon.com/amplify/hosting/userguide/WAF-integration.html
[S49]: https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-distribution-security.html
[S50]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html
[S51]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-security-analytics.html
[S52]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-api-security.html
[S53]: https://docs.aws.amazon.com/amplify/hosting/userguide/waf-pricing.html
[S54]: https://docs.aws.amazon.com/lightsail/2016-11-28/api-reference/API_UpdateDistribution.html
[S55]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-overview.html
[S56]: https://aws.amazon.com/blogs/networking-and-content-delivery/how-to-enhance-cloudfront-origin-security-of-on-premise-web-servers-using-third-party-firewalls/
[S57]: https://aws.amazon.com/blogs/networking-and-content-delivery/optimizing-web-application-user-experiences-with-aws-waf-javascript-integrations/
[S58]: https://repost.aws/knowledge-center/waf-mobile-sdk-troubleshoot
[S59]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-components.html
[S60]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-role.html
[S61]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-rg-using.html
[S62]: https://aws.amazon.com/security/security-bulletins/2026-189-aws/
[S63]: https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-changelog.html
[S64]: https://aws.amazon.com/blogs/aws-cloud-financial-management/how-to-estimate-your-aws-waf-and-aws-shield-advanced-costs/
[S65]: https://aws.amazon.com/blogs/networking-and-content-delivery/private-ai-agent-with-websocket-streaming-over-cloudfront-vpc-origins-and-the-next-generation-of-opensearch-serverless-for-knowledge-retrieval/
[S66]: https://docs.aws.amazon.com/vpc/latest/userguide/subscribe-notifications.html
[S67]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security.html
[S68]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-security-deploying.html
[S69]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-enable-mtls-distributions.html
[S70]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-challenge-javascript-sdk-injection.html
