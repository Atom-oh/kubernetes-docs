# 09. Seguridad perimetral: defensa con WAF y contra DDoS

> **Última actualización**: 15 de diciembre de 2026
> **Límites del laboratorio**: Solo ejercicio de escritorio. Escribes en papel un plan de reglas en modo Count; este cuaderno no crea ninguna ACL web, distribución, suscripción a Shield, balanceador de carga ni objeto de Kubernetes, y no envía tráfico de ataque ni de carga a ningún sistema.
> **Estado de verificación**: Se revisaron las guías para desarrolladores de AWS WAF, AWS Shield y Amazon CloudFront, la referencia de la API de AWS WAF, el documento técnico de AWS sobre resiliencia frente a DDoS, RFC 4987 y la página de OWASP Top 10 2021; las incorporaciones de diciembre de 2026 se verificaron con las publicaciones de What's New citadas y las páginas de la guía para desarrolladores a las que enlazan (integración automática del SDK, niveles de confianza de bots, versión `LATEST`, control de bots dirigido, monetización del tráfico de IA con una cuenta conectada y análisis de seguridad). No se implementó ninguna regla ni se midió tráfico; las cifras del ejercicio corresponden a un escenario resuelto, no a observaciones.

Al terminar este cuaderno, deberías poder nombrar la capa a la que apunta un ataque, decir **en qué punto de la ruta** se detiene y mediante qué control, elaborar un plan de reglas de AWS WAF que empiece en modo Count con expectativas cuantificadas y un umbral para revertir el cambio, y explicar por qué un origen al que se puede acceder directamente desde Internet vuelve opcionales para el atacante todos los controles perimetrales.

Este capítulo se basa en la ruta del perímetro al origen presentada en [el cuaderno 08](./08-cdn-edge-delivery.md#edge-origin-path) (CloudFront → origen de VPC → ALB interno), y no vuelve a enseñarla. Los firewalls de host en el propio servidor se tratan en [introducción 06](../beginner/06-firewalls-host-security.md). La ubicación del WAF, los errores en el orden de las reglas, los límites de inspección del cuerpo de las solicitudes, las IP de cliente reenviadas y la lista completa de campos de registro se explican en [WAF, seguridad perimetral y de API](../../security/14-waf-edge-api-security.md); este cuaderno enlaza a esas secciones en vez de repetirlas. Las reglas a nivel de Pod están en [Políticas de red](../../security/04-network-policies.md), y la parte de Ingress, en [AWS Load Balancer Controller](../03-aws-lb-controller.md). Los ejemplos del documento del controlador usan `alb.ingress.kubernetes.io/scheme: internet-facing`; **en el diseño perimetral de este curso, el ALB es interno** (`alb.ingress.kubernetes.io/scheme: internal`) y está detrás de un origen de VPC de CloudFront, así que lee esos ejemplos cambiando ese valor. El enrutamiento Anycast con BGP se trata en [el cuaderno 02](./02-routing-policy-convergence.md), y el enlace de tres vías de TCP, en [Fundamentos de redes, parte 2](../../basics/06-network-fundamentals-part2.md).

**Preparación:** un editor de texto y la documentación de AWS. No se necesita una cuenta de AWS. Crear el diseño por tu cuenta genera cargos de AWS WAF (por ACL web, por regla y por millón de solicitudes, más cargos adicionales por Bot Control, prevención de apropiación de cuentas, el grupo de reglas Anti-DDoS —salvo que esté cubierto por Shield Advanced—, CAPTCHA y Challenge, capacidad por encima de 1.500 WCU y registro), de CloudFront y del balanceador de carga y, si te suscribes, de AWS Shield Advanced (la página de precios indica una tarifa mensual inicial de 3.000 USD con un plazo de un año). **Ese costo y la limpieza posterior son responsabilidad del alumno.** Nunca hagas pruebas con tráfico de ataque, ni siquiera contra tus propios recursos, fuera de un plan de pruebas escrito y aprobado.

## 1. Lee con una pregunta que responder

El temario del examen solo determina qué leer. Las cifras y el comportamiento provienen de las páginas oficiales de la primera columna.

| Lectura | Temario del examen relacionado | Pregunta para responder con tus propias palabras |
|---|---|---|
| [Descripción general de AWS Shield Standard](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html), [Lógica de mitigación de Shield para CloudFront y Route 53](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-event-mitigation-logic-continuous-inspection.html) | ANS-C01, dominio 4: Seguridad, cumplimiento y gobernanza de redes, tarea 4.1 (protección de los flujos de tráfico entrante con AWS WAF y AWS Shield) | ¿Por qué un ataque de inundación SYN dirigido a una distribución de CloudFront no se convierte en una inundación SYN en el origen? |
| [Uso de las acciones de las reglas](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html), [Configuración de reglas basadas en tasa](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html), [Etiquetado de solicitudes web](https://docs.aws.amazon.com/waf/latest/developerguide/waf-labels.html) | Dominio 4, tarea 4.1 (modelos de amenazas, estrategias de mitigación) | ¿Qué acciones ponen fin a la evaluación de una solicitud y cuáles permiten que las reglas posteriores la evalúen? |
| [Capacidades de AWS Shield Advanced](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-capabilities.html), [Grupo de reglas administradas Anti-DDoS](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-anti-ddos.html) | Dominio 4, tarea 4.1 | ¿Qué ofrece Shield Advanced que no ofrece Shield Standard, y qué se necesita primero? |
| [Pruebas y ajuste de las protecciones](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html), [Registro del tráfico de ACL web](https://docs.aws.amazon.com/waf/latest/developerguide/logging.html), [Visualización de solicitudes de muestra](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-view-sample.html) | Dominio 4, tarea 4.2 (validar y auditar la seguridad mediante la supervisión y el registro) | ¿Qué campo del registro indica que una regla en modo Count habría coincidido? |
| [OWASP Top 10 2021](https://owasp.org/Top10/2021/) | Dominio 4, tarea 4.1 (amenazas de seguridad comunes) | ¿Cuáles de las diez categorías puede reducir un WAF perimetral y cuáles solo puede corregir la aplicación? |

Después de leer, dibuja la ruta del cliente al Pod e indica dónde se detiene cada ataque de la sección 2. Una revisión de diseño que no pueda señalar el punto donde se detiene un ataque no ha cubierto ese ataque.

## 2. Capas de amenazas: qué agota cada ataque

Es más fácil ubicar los ataques si preguntas qué recurso intentan agotar: el ancho de banda del enlace, el estado de las conexiones, la CPU para TLS o el trabajo de la aplicación.

| Capa | Ataque | Mecanismo | Qué agota |
|---|---|---|---|
| L3 | **Reflexión UDP** | El atacante falsifica la dirección de la víctima como origen de pequeñas solicitudes UDP a servidores de terceros (DNS, NTP, SSDP, CLDAP, Memcached, CharGen, QOTD), que envían a la víctima respuestas mucho más grandes. Para DNS, el documento técnico de AWS indica un factor de amplificación de 28 a 54 veces | Capacidad del enlace y de la red |
| L4 | **Inundación SYN** | Muchos SYN que nunca completan el enlace de tres vías ([parte 2](../../basics/06-network-fundamentals-part2.md)) | La cola de conexiones semiabiertas del listener ([RFC 4987](https://www.rfc-editor.org/rfc/rfc4987.html), §2.2); el ataque no necesita llenar el enlace |
| L6 | **Abuso de TLS** | Datos ilegibles presentados como un enlace, renegociación interminable o apertura y cierre rápido de sesiones | CPU del lado que termina TLS |
| L7 | **Inundación HTTP** | Solicitudes que parecen las de un usuario legítimo, a veces imitando la navegación humana | Capacidad de la aplicación; bastan volúmenes bajos |
| L7 | **Evasión de caché** | Una inundación HTTP que varía la cadena de consulta para obligar a la CDN a reenviar cada solicitud ([cuaderno 08](./08-cdn-edge-delivery.md), sección 5) | Capacidad del origen detrás de la caché |
| L7 | **Intentos de explotación** | Cargas útiles dirigidas a clases de vulnerabilidades conocidas (sección 4) | Confidencialidad e integridad, no capacidad |
| L7 | **Bots, rastreadores, relleno de credenciales** | Robo automatizado de contenido e intentos de inicio de sesión con pares filtrados de nombres de usuario y contraseñas | Lógica de negocio y cuentas; el documento técnico señala que no son estrictamente ataques DDoS, aunque lo parezcan |

De esto se desprenden dos consecuencias. Primero, un ataque de reflexión necesita la capacidad de falsificar direcciones de origen, y las redes que aplican validación de direcciones de origen ([BCP 38](https://www.rfc-editor.org/info/bcp38)) la eliminan. Segundo, un ataque L7 es tráfico bien formado, así que nada que solo compruebe la validez de los paquetes puede detenerlo: hace falta un control que lea la solicitud.

## 3. Dónde se detiene cada ataque

| Ataque | Se detiene en | Mecanismo | Responsable |
|---|---|---|---|
| Reflexión UDP | Perímetro de CloudFront | Las mitigaciones de Shield solo permiten el tráfico válido para aplicaciones web; CloudFront acepta únicamente conexiones bien formadas | AWS (automático) |
| Inundación SYN | Perímetro de CloudFront | El proxy SYN de TCP de Shield verifica el enlace (cookies SYN sin estado) antes de que una conexión llegue al servicio | AWS (automático) |
| Abuso de TLS | Perímetro de CloudFront | TLS termina en el perímetro, de modo que el origen solo ve solicitudes bien formadas ([cuaderno 08](./08-cdn-edge-delivery.md), sección 7) | AWS (automático) |
| Inundación HTTP, evasión de caché | ACL web de WAF en el perímetro | Reglas basadas en tasa, grupo de reglas administradas Anti-DDoS, Challenge | Tú |
| Intentos de explotación | ACL web de WAF y luego la aplicación | Grupos de reglas administradas como primer filtro; validación de entradas y autorización en la aplicación | Tú |
| Relleno de credenciales | WAF (prevención de apropiación de cuentas) y luego la aplicación | Comprobaciones de credenciales robadas y límites del volumen de inicio de sesión; MFA y política de bloqueo en la aplicación | Tú |
| Cualquier ataque dirigido directamente al origen | **En ningún sitio**, salvo que el origen no tenga una ruta pública | Ocultación del origen (sección 8) | Tú |

Las **cookies SYN** permiten que un listener no mantenga estado de una conexión en SYN-RECEIVED: el servidor codifica lo que necesita en el número de secuencia de su SYN-ACK y reconstruye el estado cuando vuelve un ACK válido ([RFC 4987](https://www.rfc-editor.org/rfc/rfc4987.html), §3.6). El documento técnico de AWS describe la mitigación sin estado de inundaciones SYN de los servicios perimetrales como una verificación de las conexiones entrantes mediante cookies SYN antes de reenviarlas, y señala que los sistemas operativos modernos habilitan las cookies SYN de forma predeterminada. CloudFront también mantiene conexiones persistentes con el origen, por lo que una conexión nueva del viewer no es una conexión nueva al origen. Ni AWS WAF ni un grupo de seguridad sustituyen este mecanismo: AWS WAF inspecciona solicitudes HTTP, así que actúa solo cuando ya existe una conexión, y un grupo de seguridad permite o deniega el tráfico según el origen, el protocolo y el puerto, sin limitar la tasa.

La **absorción** requiere una capacidad mayor que la inundación. La página de AWS sobre la mitigación de Shield para CloudFront indica que CloudFront combina la dirección del tráfico DNS y el enrutamiento Anycast para mitigar los ataques cerca del origen y aislar los fallos. Esto concuerda con el cuaderno 08: DNS dirige cada viewer a un POP, y el tráfico de ataque llega a muchos POP en vez de a un único origen. La mitigación de Shield está integrada con los servicios perimetrales, y el documento técnico afirma que esto reduce el tiempo de mitigación de minutos a menos de un segundo.

**Costo del tráfico rechazado:** el documento técnico indica que no se cobra por las solicitudes HTTP ni por la transferencia de datos salientes de las solicitudes que CloudFront o AWS WAF rechazan. Una solicitud bloqueada por WAF genera un costo de inspección de solicitudes de WAF, no de capacidad del origen.

**Punto práctico:** el perímetro detiene el volumen; no decide quién puede hacer qué. AWS WAF reduce la superficie de explotación y abuso, pero [la autorización sigue estando en la aplicación](../../security/14-waf-edge-api-security.md) (sección 1 de ese capítulo). Un diseño en el que WAF sea el único control de una acción de negocio tiene un punto único de fallo.

## 4. OWASP Top 10 2021 y lo que puede hacer un WAF perimetral

[OWASP Top 10 2021](https://owasp.org/Top10/2021/) incluye diez categorías de riesgos para aplicaciones web, de A01 a A10. Desde entonces, OWASP publicó una edición de 2025; este cuaderno usa la lista de 2021. AWS describe su conjunto de reglas principales como una protección contra «algunas de las vulnerabilidades de alto riesgo y frecuentes» descritas en publicaciones de OWASP como Top 10. Considera las reglas administradas un filtro para patrones de solicitud conocidos, no una cobertura completa de una categoría.

| Categoría de 2021 | Aporte del WAF perimetral (ejemplos de grupos de reglas administradas de AWS) | Qué solo puede hacer la aplicación o la plataforma |
|---|---|---|
| A01 Control de acceso defectuoso | Poco: la solicitud parece legítima | Autorización a nivel de objeto en cada solicitud |
| A02 Fallos criptográficos | Ninguno en WAF | TLS en cada tramo ([cuaderno 08](./08-cdn-edge-delivery.md), sección 7), gestión de claves y datos |
| A03 Inyección | Reglas de inyección SQL (`AWSManagedRulesSQLiRuleSet`, 200 WCU), reglas de scripting entre sitios en el conjunto de reglas principales | Consultas parametrizadas, codificación de salida |
| A04 Diseño inseguro | Ninguno | Modelado de amenazas, límites de negocio |
| A05 Configuración incorrecta de seguridad | Indirecto | Revisión de la configuración; un origen accesible públicamente es una configuración incorrecta del diseño perimetral (sección 8) |
| A06 Componentes vulnerables y obsoletos | Entradas maliciosas conocidas (`AWSManagedRulesKnownBadInputsRuleSet`, 200 WCU), por ejemplo, patrones de Log4j y deserialización de Java | Aplicar parches; una regla de WAF solo gana tiempo |
| A07 Fallos de identificación y autenticación | Prevención de apropiación de cuentas (`AWSManagedRulesATPRuleSet`, 50 WCU, de pago) | MFA, bloqueo, gestión de sesiones |
| A08 Fallos de integridad del software y los datos | Ninguno | Artefactos firmados, controles de la cadena de suministro |
| A09 Fallos de registro y supervisión de seguridad | Los registros y las métricas de WAF son una fuente de información (sección 9) | Correlación y alertas entre capas |
| A10 Falsificación de solicitudes del lado del servidor (SSRF) | Reglas del conjunto de reglas principales que buscan intentos de exfiltrar metadatos de EC2 (`EC2MetaDataSSRF_*`) | Control de salida y validación de URL en la aplicación |

El conjunto de reglas principales (`AWSManagedRulesCommonRuleSet`) cuesta 700 WCU. También impone límites de tamaño; por ejemplo, `SizeRestrictions_BODY` bloquea cuerpos de solicitud de más de 8 KB, una causa común de falsos positivos en las rutas de carga (sección 10).

## 5. El modelo de AWS WAF

**ACL web.** Ahora la consola de AWS WAF llama a una ACL web **paquete de protección (ACL web)**; este cuaderno usa «ACL web». Una ACL web contiene reglas y grupos de reglas, además de una **acción predeterminada** (Allow o Block) para cualquier solicitud a la que ninguna regla ponga fin. Cada recurso puede estar asociado a un máximo de una ACL web, y una ACL web puede proteger muchos recursos.

**Ámbito.** Una ACL web para CloudFront es **global**: tiene fija la región US East (N. Virginia). Con la CLI se pasan `--scope=CLOUDFRONT --region=us-east-1`, y con la API y los SDK se usa el endpoint `us-east-1`. Una ACL web asociada a una distribución de CloudFront no puede asociarse también a otro tipo de recurso; un recurso regional como un ALB necesita una ACL web `REGIONAL` distinta en su propia región. Las aplicaciones de Amplify son la excepción a este patrón: la guía las enumera como regionales, pero su ACL web debe crearse en el ámbito global de CloudFront (la lista completa de recursos está en [security/14, sección 1](../../security/14-waf-edge-api-security.md)).

**Reglas, grupos de reglas y orden.** Una regla es una declaración más una acción. Un grupo de reglas es un conjunto reutilizable de reglas, ya sean propias o de un **grupo de reglas administradas** (AWS Managed Rules o vendedores de AWS Marketplace). AWS WAF evalúa las reglas desde la prioridad numérica más baja hasta que una regla termina la evaluación o se agotan las reglas; dentro de un grupo de reglas, usa las prioridades propias de ese grupo. Los errores de orden (un Allow general al principio, eximir un grupo completo) se tratan en [security/14, sección 3](../../security/14-waf-edge-api-security.md).

**Acciones:**

| Acción | ¿Termina la evaluación? | Comportamiento |
|---|---|---|
| Allow | Sí | Reenvía la solicitud al recurso protegido; tus propias reglas pueden insertar encabezados de solicitud personalizados |
| Block | Sí | El recurso protegido responde `403 (Forbidden)` de forma predeterminada; tus propias reglas pueden definir una respuesta personalizada |
| Count | No | Cuenta la coincidencia y continúa con la siguiente regla; puede añadir etiquetas y encabezados de solicitud personalizados |
| CAPTCHA | Depende del token | Token válido y no caducado: se comporta como Count. Token ausente, no válido o caducado: bloquea y envía un rompecabezas CAPTCHA cuando el cliente puede mostrarlo |
| Challenge | Depende del token | La misma lógica del token, pero con un desafío silencioso del navegador en lugar de un rompecabezas |

CAPTCHA y Challenge solo se ejecutan cuando los navegadores acceden a endpoints HTTPS en un contexto seguro, y ambos tienen cargos adicionales. Un cliente de API que no sea un navegador no puede responderlos, así que prueba las API de máquina por separado; AWS WAF también ofrece SDK de integración de aplicaciones que añaden tokens a las solicitudes de las aplicaciones. AWS también añadió la acción **Monetize** (HTTP `402 Payment Required`, solo para ACL web de CloudFront; termina la evaluación y no está permitida en reglas basadas en tasa); queda fuera del ejercicio de este cuaderno, y el cambio de pagos de noviembre de 2026 se explica al final de esta sección.

**Reglas basadas en tasa.** Una regla basada en tasa cuenta las solicitudes de cada **instancia de agregación** (por ejemplo, cada IP de origen) durante una **ventana de evaluación** de 60, 120, 300 o 600 segundos (300 de forma predeterminada), y aplica su acción a las solicitudes coincidentes posteriores de una instancia que supere el **límite** (mínimo 10). La acción puede ser cualquiera salvo Allow. Una **declaración de reducción del ámbito** limita qué solicitudes se cuentan y reciben la acción; por ejemplo, solo `POST` a `/login`. Hay que diseñar teniendo en cuenta este comportamiento:

- AWS WAF calcula una tasa estimada con un algoritmo que pondera más las solicitudes recientes, así que limita cerca del valor configurado, pero no exactamente en ese valor.
- La guía indica que la tasa se comprueba con frecuencia e independientemente de la ventana; la referencia de la API indica que se comprueba aproximadamente cada 10 segundos. Las solicitudes pueden llegar demasiado rápido durante varios minutos antes de que empiece la limitación, que puede continuar después de que baje la tasa, normalmente durante menos de 30 segundos.
- Cambiar el límite, la ventana, la agregación, la configuración de IP reenviada o el ámbito **restablece los contadores** y puede pausar la limitación de tasa hasta un minuto.
- Una declaración basada en tasa no puede anidarse dentro de otra declaración (por ejemplo, una `NotStatement`), pero su declaración de reducción del ámbito sí puede contener una.
- Cuando la agregación se basa solo en IP, `GetRateBasedStatementManagedKeys` muestra las direcciones que se están limitando en ese momento.

En [security/14, sección 5](../../security/14-waf-edge-api-security.md) se explica qué dirección de cliente usar para agregar solicitudes en la ruta CloudFront → ALB → Ingress.

**Etiquetas.** Una etiqueta es metadato que una regla coincidente añade a la solicitud; permanece durante el resto de la evaluación de esa ACL web, y las reglas posteriores la leen con una **declaración de coincidencia de etiqueta**. Tus etiquetas tienen el formato `awswaf:<account id>:<rulegroup or webacl>:<name>:<namespace>:...:<label name>`, y las etiquetas de los grupos de reglas administradas tienen el formato `awswaf:managed:<vendor>:<rule group name>:...`; por ejemplo, `awswaf:managed:aws:core-rule-set:NoUserAgent_Header`. Todos los grupos de reglas de AWS Managed Rules añaden etiquetas. El patrón principal es: configurar una regla en Count para que solo etiquete y, después, añadir una regla que decida según la combinación de etiquetas. Las etiquetas también generan métricas de etiquetas de CloudWatch y, desde 2026, una regla puede copiar sus valores a encabezados de solicitud personalizados destinados al origen mediante interpolación dinámica de etiquetas ([cuaderno 11, sección 7](./11-waf-rule-engineering.md#label-interpolation)).

**Anulaciones de reglas administradas.** Hay dos opciones distintas:

| Anulación | Qué ocurre | ¿Sirve para probar? |
|---|---|---|
| **Anulación de acción de regla** (`RuleActionOverrides`, por regla dentro del grupo) | Las solicitudes coincidentes se gestionan exactamente como si la acción de esa regla fuera la acción anulada, por ejemplo, Count; el grupo sigue evaluando las demás reglas | Sí, es la forma documentada de probar un grupo de reglas |
| **Anulación de la acción devuelta por el grupo de reglas a Count** | El grupo evalúa normalmente y se detiene en su primera coincidencia que termina la evaluación; solo el resultado que devuelve a la ACL web pasa a ser Count | No: la guía indica que no cambia la evaluación del grupo, por lo que las reglas posteriores del grupo nunca se ejecutan para esa solicitud |

`RuleActionOverrides` reemplazó la configuración anterior `ExcludedRules` en octubre de 2022.

**Capacidad (WCU).** Las unidades de capacidad de ACL web miden los recursos operativos que necesitan las reglas; no cambian cómo se inspecciona el tráfico. Las declaraciones simples cuestan menos que, por ejemplo, los conjuntos de patrones regex o la inspección de cuerpos JSON. Un grupo de reglas tiene una **capacidad inmutable** establecida al crearlo (máximo de 5.000 WCU), y usar un grupo en una ACL web cuesta esa capacidad, no la de su contenido actual. Una ACL web puede usar hasta 5.000 WCU; el precio base incluye 1.500, y la capacidad que supere esa cantidad genera cargos adicionales escalonados. La API `CheckCapacity` devuelve la capacidad de una lista de reglas antes de implementarla.

**Propagación.** Los cambios tardan desde unos segundos hasta varios minutos en llegar a todas las ubicaciones, así que durante un breve período una ubicación puede aplicar la nueva acción mientras otra sigue aplicando la anterior.

### Actualización de noviembre de 2026: se anuncia una estructura de precios simplificada para WAF

Según el [anuncio del 23 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/), a partir del **1 de febrero de 2027**, los precios de AWS WAF se simplificarán en tres dimensiones: los recursos que proteges, el tráfico que inspecciona WAF y el nivel de protección que aplicas. Desaparecerán los cargos separados por ACL web, por regla, por suscripción a grupos de reglas y por niveles de capacidad, y añadir o cambiar reglas ya no modificará la tarifa. Las descripciones de precios de este cuaderno (la lista de cargos de la nota de preparación y los cargos escalonados por encima de 1.500 WCU descritos arriba) reflejan el modelo vigente hasta el cambio; recalcula las estimaciones de costos posteriores a febrero de 2027 con la [nueva página de precios](https://aws.amazon.com/waf/pricing/). El anuncio también indica que cada ACL web incluirá hasta 2.500 WCU sin cargo adicional (en lugar de 1.500), que las protecciones comunes de Bot Control y el grupo de reglas Anti-DDoS podrán añadirse sin cargos adicionales, y que el cargo por solicitud premium se aplicará solo al tráfico evaluado por protecciones avanzadas como las protecciones dirigidas de Bot Control, Fraud Control, API Security y AI Security. Seúl está entre las regiones enumeradas.

### Actualización de octubre y noviembre de 2026: incorporación de Targeted Bot Control e integración automática del SDK

Targeted Bot Control y los grupos de Fraud Control dependen de señales del navegador procedentes del SDK de JavaScript de AWS WAF. Dos anuncios cambian la forma de obtenerlas.

**Integración automática del SDK** ([30 de octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-waf-automatic-sdk-integration-amazon-cloudfront/)). Para una ACL web con ámbito de CloudFront que incluya Bot Control en el nivel dirigido, prevención de apropiación de cuentas (ATP) o prevención del fraude en la creación de cuentas (ACFP), CloudFront inserta la etiqueta de script del SDK en el HTML que sirve, sin cambios en la aplicación ni cargos adicionales. En la API, se configura con `ChallengeJavascriptSdkInjection` en `AssociationConfig` de la ACL web, bajo la clave `CLOUDFRONT`. La guía para desarrolladores enumera efectos secundarios que hay que tener en cuenta:

- **Estado predeterminado.** Está habilitado de forma predeterminada en una ACL web nueva creada en la consola con un grupo compatible; está deshabilitado si la ACL web se crea mediante la API y también si se añade un grupo compatible a una ACL web existente. Una solicitud `UpdateWebACL` que no incluya la configuración la desactiva, aunque estuviera habilitada en la consola.
- **Cambian todos los objetos permitidos.** CloudFront solicita objetos al origen sin comprimir (activa la compresión en el comportamiento de caché para seguir entregando contenido comprimido) y elimina `Range` e `If-Range`, devolviendo el objeto completo con `200` para todos los tipos de contenido. La configuración se aplica a toda la ACL web y no se puede limitar a rutas; una página puede excluirse con `Cache-Control: no-transform`.
- **Páginas que no reciben la etiqueta.** Solo se modifican las respuestas `200` de `text/html` que tengan un elemento `head` cerca del principio. Origin Shield no es compatible, y las solicitudes sin caché con tasas altas, algunos casos de Lambda@Edge y los POP integrados pueden no recibir la etiqueta. Una política de seguridad de contenido debe permitir `https://*.awswaf.com`, y no se admite `'strict-dynamic'` con nonces o hashes.
- **No es un SDK para móviles.** Solo se inserta el SDK de JavaScript, no la API de JavaScript de CAPTCHA ni los SDK móviles. Si la inserción falla, se permite el tráfico, y ningún campo de métricas o registros indica si una respuesta recibió la etiqueta, por lo que las reglas que actúen ante la ausencia de un token deben empezar en Count.

**Niveles de confianza de bots, `LATEST` y configuración de Targeted Bot Control** ([17 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-bot-control-onboarding/)). La versión 8.0 de `AWSManagedRulesBotControlRuleSet` combina las detecciones dirigidas de una solicitud en una sola etiqueta: `awswaf:managed:aws:bot-control:targeted:signal:bot_signal:high`, `:medium` o `:low`, que se identifican con `TGT_SignalBotHigh`, `TGT_SignalBotMedium` y `TGT_SignalBotLow`, configuradas en Count de forma predeterminada; AWS recomienda CAPTCHA para High y Medium, y Challenge para Low. La nueva versión `LATEST` siempre apunta a la versión estática más reciente de Bot Control. La configuración de consola **Targeted bot control**, disponible solo para paquetes de protección con ámbito de CloudFront y no en los planes de tarifa plana de CloudFront, añade el grupo después de las reglas existentes, en el nivel dirigido con aprendizaje automático; aplica la acción recomendada para cada nivel, establece `LATEST` y ofrece integración automática del SDK. En una ACL web regional, se añade el grupo y se anulan manualmente las reglas de nivel.

Consecuencias para el diseño de este cuaderno:

- `LATEST` no ofrece aviso anticipado ni una fase de candidato a versión, a diferencia de la versión predeterminada, por lo que las detecciones cambian sin un registro de cambio. Decide si Bot Control puede actualizarse automáticamente y observa las métricas de etiquetas de los niveles de confianza después de cada versión. Si más adelante fijas otra versión, la configuración de consola se desactiva y deja de gestionar las acciones de nivel.
- Las acciones CAPTCHA y Challenge recomendadas solo funcionan con navegadores. El tráfico móvil `/api/*` de la sección 10 sigue sin poder responderlas, y la integración automática no inserta los SDK móviles: integra el SDK móvil o excluye esa ruta con una declaración de reducción del ámbito, como también recomienda la guía para clientes automatizados legítimos, y mantén las reglas de nivel en Count mientras las revisas.

### Actualización de noviembre de 2026: pagos de Stripe por la monetización del tráfico de IA

Según el [anuncio del 5 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-stripe-fiat-payouts/), los pagos de Monetize ahora pueden liquidarse mediante Stripe, además de en una cartera de stablecoin autogestionada. Los agentes siguen pagando con credenciales de stablecoin después de la respuesta `402`; con Stripe, el pago se liquida en moneda local en el saldo de Stripe, así que no tienes que conservar stablecoins ni gestionar una cartera. En `MonetizationConfig` de la ACL web, esto se representa con una entrada `ConnectedAccountConfigs` que hace referencia al ARN de una cuenta conectada, que se crea en la consola de Billing and Cost Management, en **Payment preferences**, no directamente con el proveedor de pagos; para hacer referencia a ella se necesita `payments:GetConnectedAccount`. El anuncio describe cómo conectar la cuenta de Stripe mediante Stripe Connect en la consola de AWS WAF, mientras que la guía para desarrolladores describe esta ruta por la consola de Billing. Las cuentas conectadas solo están disponibles en la partición comercial; no se admite el modo de moneda `TEST` con ellas, y una cadena de red de pago puede usarse con `CryptoConfig` o con una cuenta conectada, pero no con ambas. La integración está disponible para clientes de AWS WAF que usan CloudFront sin cargo adicional; se aplican las tarifas estándar de procesamiento de AWS WAF y Stripe. Monetize sigue fuera del ejercicio de este cuaderno.

## 6. AWS Shield Standard y Shield Advanced

| | Shield Standard | Shield Advanced |
|---|---|---|
| Costo y activación | Automático para todos los clientes de AWS, sin cargo adicional | Suscripción; la página de precios indica una tarifa mensual inicial de 3.000 USD con un plazo de un año que se renueva automáticamente. Protege solo los recursos que añadas explícitamente (o mediante una política de AWS Firewall Manager Shield Advanced) |
| Cobertura | Los ataques de capa de red y transporte más comunes y frecuentes; las distribuciones de CloudFront, las zonas alojadas de Route 53 y los aceleradores estándar de Global Accelerator reciben protección contra todos los ataques conocidos de capa de red y transporte | CloudFront, zonas alojadas de Route 53, aceleradores estándar de Global Accelerator, direcciones IP elásticas (y las instancias de EC2 y los NLB que hay detrás), ALB y Classic Load Balancers |
| Capa de aplicación (L7) | Ninguna por sí sola; L7 es responsabilidad de WAF | Usa ACL web de AWS WAF; se cubren los cargos estándar de WAF para los recursos protegidos hasta 1.500 WCU y el tamaño predeterminado del cuerpo. Bot Control, CAPTCHA, la capacidad superior a 1.500 WCU y la inspección de cuerpos más grandes no están cubiertos. La suscripción también incluye el grupo de reglas Anti-DDoS sin costo adicional y cubre los cargos por solicitudes de AWS WAF hasta 50.000 millones de solicitudes al mes por pagador (después, 0,15 USD por millón) |
| Mitigación automática de L7 | Ninguna | Consulta el párrafo siguiente |
| Equipo de respuesta | Ninguno | **Shield Response Team (SRT)** para ayudar durante un ataque y aplicar mitigaciones personalizadas; requiere un plan de Business Support o Enterprise Support (el documento técnico de resiliencia frente a DDoS lo denomina Business Support+ o Enterprise Support) |
| Detección | Automática | Detección basada en el estado con comprobaciones de estado de Route 53, necesarias para la **intervención proactiva** (el SRT se pone en contacto contigo) |
| Protección de costos | Ninguna | Créditos de servicio de Shield Advanced para algunos cargos de escalado causados por un ataque |
| Visibilidad | Ninguna más allá de las métricas del servicio | Detalles de eventos mediante la consola, la API y métricas de CloudWatch; grupos de protección |

**Mitigación automática de L7 en 2026.** Desde el 26 de marzo de 2026, el **grupo de reglas administradas Anti-DDoS** (`AWSManagedRulesAntiDDoSRuleSet`, 50 WCU; tiene cargos adicionales con AWS WAF estándar, pero está incluido sin costo adicional en una suscripción a Shield Advanced) es la solución predeterminada de AWS para las inundaciones de solicitudes HTTP y sustituye la mitigación automática de capa 7 de Shield Advanced, que los clientes actuales pueden seguir usando. El grupo de reglas compara el tráfico con la línea base del recurso, etiqueta todas las solicitudes durante un evento (`awswaf:managed:aws:anti-ddos:event-detected`) y las fuentes sospechosas según su nivel de confianza (`low-`, `medium-`, `high-suspicion-ddos-request`), envía un Challenge silencioso como mitigación suave (solo las solicitudes `GET` pueden etiquetarse como aptas para el desafío) y bloquea como mitigación estricta. La función heredada de Shield Advanced añade un grupo de reglas de 150 WCU, necesita de 24 horas a 30 días para aprender una línea base, puede contar o bloquear y funciona peor en un ALB detrás de una CDN porque esta quizá no reenvíe los atributos originales del cliente; AWS recomienda habilitarla en la distribución de CloudFront.

## 7. Defensa en profundidad en la ruta de referencia

![Animación de seguridad perimetral. ① Una botnet envía una inundación L3/L4 (reflexión UDP e inundación SYN) al perímetro de CloudFront; Shield la absorbe allí y nada llega al origen. ② Un bot envía una inundación HTTPS bien formada a /login; supera las comprobaciones L3/L4, pero una regla basada en tasa de la ACL web de WAF, por ejemplo, rate-login, la bloquea y el cliente recibe 403 Forbidden. ③ Una solicitud GET legítima supera Shield y, como ninguna regla de WAF termina su evaluación, la acción predeterminada de la ACL web Allow la reenvía. ④ CloudFront se conecta a través de un origen de VPC: una ENI administrada por el servicio en una subred privada, 10.0.11.25, abre una conexión a un ALB interno, 10.0.12.40, cuyo grupo de seguridad solo permite CloudFront-VPCOrigins-Service-SG o la lista de prefijos orientada al origen. ⑤ El ALB, creado a partir de un Ingress con el esquema internal, reenvía la solicitud a una IP de Pod, 10.0.13.31, cuya NetworkPolicy solo admite la subred del ALB, y el Pod devuelve 200. No hay ningún balanceador de carga orientado a Internet ni ninguna regla de entrada que permita un CIDR público.](../../.gitbook/assets/en-networking-expert-09-edge-security-waf-ddos-anim-0.svg)

| Capa | Control | Qué permite | Evidencia de que funcionó |
|---|---|---|---|
| Red perimetral | Shield Standard, CloudFront (direccionamiento DNS, Anycast, proxy SYN, TLS en el perímetro) | Conexiones HTTP(S) bien formadas | Carga del origen sin cambios durante un evento de capa de red; datos del evento de Shield Advanced si hay suscripción |
| Aplicación perimetral | ACL web global (ámbito `CLOUDFRONT`, us-east-1) | Solicitudes a las que ninguna regla pone fin, que luego reciben la acción predeterminada | Registros de WAF: `terminatingRuleId`, `action`, etiquetas |
| Ruta al origen | Origen de VPC a un ALB interno ([cuaderno 08](./08-cdn-edge-delivery.md#edge-origin-path)) | Solo CloudFront; el ALB solo tiene direcciones privadas | No hay una ruta a Internet contra la cual probar |
| Grupo de seguridad del ALB | Solo tráfico entrante de `CloudFront-VPCOrigins-Service-SG` (tu distribución) o de la lista de prefijos administrada `com.amazonaws.global.cloudfront.origin-facing` (cualquier distribución) | ENI del origen de VPC de CloudFront | Reglas del grupo de seguridad; se espera que los registros de acceso del ALB muestren solo direcciones de la subred del origen de VPC |
| Ingress | AWS Load Balancer Controller con `alb.ingress.kubernetes.io/scheme: internal` y `target-type: ip` ([AWS Load Balancer Controller](../03-aws-lb-controller.md)) | Reglas de listener definidas por ti | Eventos de Ingress, estado de los destinos |
| Pod | Ingress de NetworkPolicy desde un `ipBlock` con las subredes del ALB ([Políticas de red](../../security/04-network-policies.md#kubernetes-networkpolicy-spec)) | Conexiones desde los nodos del ALB | Conexiones denegadas en los registros de políticas del CNI, si están habilitados |
| Host | Firewall de host ([introducción 06](../beginner/06-firewalls-host-security.md)) | Puertos que el nodo debe ofrecer | Contadores del firewall |
| Aplicación | Autenticación y autorización | Acciones permitidas al usuario | Registro de auditoría de la aplicación |

**Qué dirección de origen ve el Pod.** Un ALB es un proxy: la guía de ELB indica que los registros de acceso del servidor contienen solo la dirección IP del balanceador de carga, y que la dirección del cliente llega en `X-Forwarded-For`, que solo es confiable cuando la añaden sistemas debidamente protegidos. Por eso, un destino con IP de Pod ve la dirección privada del nodo del ALB, motivo por el que la NetworkPolicy anterior especifica las subredes del ALB. La documentación de Kubernetes advierte que el hecho de que la reescritura de direcciones ocurra antes o después del procesamiento de NetworkPolicy depende del complemento de red, el proveedor de la nube y la implementación del Service; por eso, confirma el origen observado en tu CNI antes de confiar en la regla, y recuerda que NetworkPolicy no tiene efecto sin un complemento que la aplique.

**¿Una ACL web o dos?** La ACL web de CloudFront no puede asociarse también al ALB. Si añades una ACL web regional al ALB, será una segunda inspección independiente, con sus propios registros y costos; [security/14, sección 2](../../security/14-waf-edge-api-security.md) analiza en qué casos merece la pena.

## 8. Ocultación del origen: por qué un origen accesible evita el perímetro

Todos los controles de las filas perimetrales de la tabla anterior se aplican **solo a las solicitudes que pasan por la distribución**. Si un atacante descubre una dirección o un nombre DNS al que responde el origen desde Internet, envía allí las solicitudes y evita de una vez la absorción perimetral de Shield, la ACL web global, las reglas basadas en tasa y la terminación de TLS de CloudFront. El origen queda entonces expuesto a inundaciones SYN sin filtrar e inundaciones HTTP con solo su propia capacidad, y los registros de WAF no muestran nada.

**Ocultación** significa que el origen no tiene ninguna ruta a Internet. En el diseño de referencia, se trata de una propiedad de enrutamiento, no de un filtro: el ALB interno solo tiene direcciones privadas, por lo que un grupo de seguridad más permisivo en el futuro tampoco lo hace accesible desde Internet ([cuaderno 08](./08-cdn-edge-delivery.md#edge-origin-path)). Compáralo con el diseño más débil que describe [security/14, opción A](../../security/14-waf-edge-api-security.md): un ALB público que permite la lista de prefijos de CloudFront y comprueba un encabezado secreto. La lista de prefijos permite el acceso desde **cualquier** distribución de CloudFront, incluso una que cree un atacante, y el encabezado es un secreto compartido que deja de servir cuando se divulga. Este curso no usa ese diseño.

**Inventario de rutas de omisión para una revisión:** registros DNS antiguos que aún apuntan a un origen público anterior, otros balanceadores de carga o Services de tipo `LoadBalancer` en el mismo clúster, NodePorts, endpoints de administración y entornos de prueba que sirven la misma aplicación. Una etiqueta de origen privado en una ruta no demuestra que no exista ninguna otra.

## 9. Registros y métricas: qué demuestra cada señal

| Señal | Ubicación | Qué te indica | Límite |
|---|---|---|---|
| Registros de WAF | Grupo de registros de CloudWatch, bucket de S3 o flujo de Amazon Data Firehose cuyo nombre comienza por `aws-waf-logs-` | Por solicitud: `terminatingRuleId` y `action`, coincidencias Count en `nonTerminatingMatchingRules`, `ruleGroupId`, `labels` | Se cobran por separado; puedes filtrar qué solicitudes conservar y enmascarar campos (que se muestran como `xxx`) |
| Métricas de CloudWatch | Métricas de AWS WAF | Coincidencias agrupadas por acción (las coincidencias de una regla Count aparecen como métricas Count), métricas para cada etiqueta | Las reglas de acción Count dentro de grupos de reglas no emiten métricas con dimensiones de ACL web, sino solo dimensiones Rule, RuleGroup y Region |
| Solicitudes de muestra | Pestaña de la ACL web en la consola o `GetSampledRequests` | Hasta 100 solicitudes que coincidieron con una regla y 100 que recibieron la acción predeterminada, de las tres horas anteriores, con la regla, la acción y el URI | Necesita que el muestreo esté habilitado; las muestras de reglas Count dentro de grupos de reglas no se muestran en la vista de ACL web; el enmascaramiento de los registros no se aplica al muestreo |
| Paneles de información general del tráfico | Consola de WAF | Resúmenes casi en tiempo real de las métricas de CloudWatch | Son resúmenes, no evidencia de solicitudes |
| Panel de análisis de seguridad (noviembre de 2026) | Consola de WAF, **Security analytics** | Datos de registros de solicitudes de paquetes de protección de varias regiones y de CloudFront en una sola vista, con búsqueda de solicitudes y filtros de etiquetas que muestran qué bloquearían las reglas Count | Historial de 7 a 30 días según el plan de precios, sin exportación; desactivado de forma predeterminada para los paquetes de protección regionales, y al habilitarlo se almacenan registros completos de solicitudes fuera de la región ([security/14, sección 6](../../security/14-waf-edge-api-security.md)) |
| Eventos de Shield Advanced | Consola de Shield, API, CloudWatch | Eventos detectados y mitigaciones en los recursos protegidos | Solo con suscripción |
| Registros de CloudFront | [cuaderno 08, sección 10](./08-cdn-edge-delivery.md) | Códigos de estado y tipos de resultado por solicitud en el perímetro | La regla coincidente aparece en los registros de WAF, así que hay que correlacionar ambos |

La lista completa de campos de los registros de WAF está en [security/14, sección 6](../../security/14-waf-edge-api-security.md). Para las reglas en Count, **los registros y las métricas de etiquetas** son la evidencia fiable, porque las solicitudes de muestra y las métricas de ACL web pueden ocultar coincidencias Count dentro de grupos de reglas administradas.

## 10. Ejercicio: plan de reglas en modo Count con un umbral para revertir el cambio

Ejercicio de escritorio. Escribe un plan que alguien podría ejecutar más adelante en una cuenta aprobada; no lo implementes. Marca el resultado como **escenario resuelto, no medido**.

**Escenario.** Una tienda sirve `/assets/*`, `/login` (`POST`, formulario de navegador), `/api/*` (una aplicación móvil, no un navegador) y `/api/upload` (imágenes de hasta 5 MB) mediante la ruta de referencia de la sección 7. Siete días de registros de CloudFront proporcionan esta línea base:

| Ruta | Volumen | Pico por IP en cualquier intervalo de 5 minutos | Notas |
|---|---|---|---|
| `POST /login` | 1,2 millones al día, tasa de éxito del 96% | p99 de 18 solicitudes; una dirección, `198.51.100.20`, alcanza un pico de 640 | `198.51.100.20` es la NAT de la oficina de un socio que comparten muchos empleados |
| `/api/upload` | 40.000 al día | p99 de 6 | El cuerpo de cada solicitud supera los 8 KB |
| `/api/*` (resto) | 9 millones al día | p99 de 120 | Aplicación móvil que no puede ejecutar Challenge ni CAPTCHA |

La acción predeterminada de la ACL web es Allow.

**Plan (completa o revisa cada fila):**

| Prioridad | Regla | Acción de prueba | Coincidencias previstas durante la prueba | Decisión antes de Block |
|---|---|---|---|---|
| 10 | `AWSManagedRulesCommonRuleSet` con todas las reglas anuladas a Count mediante `RuleActionOverrides` | Count (por regla) | `SizeRestrictions_BODY` en prácticamente todas las 40.000 solicitudes diarias a `/api/upload` (cuerpos de más de 8 KB); el resto de las reglas, casi nunca para usuarios reales | Excluir `/api/upload` del grupo mediante una declaración de reducción del ámbito, o mantener `SizeRestrictions_BODY` en Count y añadir una regla de coincidencia de etiqueta para otras rutas |
| 20 | `AWSManagedRulesSQLiRuleSet`, reglas anuladas a Count | Count (por regla) | Casi ninguna de usuarios reales | Investigar todas las coincidencias de un cliente conocido antes de pasar a producción |
| 30 | `rate-login`: basada en tasa, agregación por IP, ventana de 300 s, límite de 100, reducción del ámbito para `POST` y rutas que comienzan por `/login` | Count | Los usuarios normales nunca coinciden (el p99 de 18 está muy por debajo de 100); `198.51.100.20` coincide siempre que supere 100: para una única ráfaga de 5 minutos después de un período de calma, se cuentan aproximadamente 540 solicitudes (las que superan el límite); si permanece por encima de 100 durante más tiempo, se cuentan prácticamente todas sus solicitudes posteriores, porque la regla sigue actuando hasta que la tasa estimada baja del límite | Falso positivo: añadir `NOT` (conjunto de IP que contiene `198.51.100.20`) dentro de la reducción del ámbito, o establecer un límite superior separado para esa dirección |

A continuación se muestra un fragmento para la fila 30. Muestra la regla **después** de la decisión ante falsos positivos, con la exclusión `PartnerNat` añadida; durante la prueba descrita en la tabla, no se incluye `NotStatement`. Es **una regla dentro de una ACL web**, no una ACL web completa ni un comando de implementación; `PartnerNat` es un conjunto de IP que habría que crear.

```json
{
  "Name": "rate-login",
  "Priority": 30,
  "Statement": {
    "RateBasedStatement": {
      "Limit": 100,
      "EvaluationWindowSec": 300,
      "AggregateKeyType": "IP",
      "ScopeDownStatement": {
        "AndStatement": {
          "Statements": [
            { "ByteMatchStatement": { "SearchString": "POST", "FieldToMatch": { "Method": {} },
                "TextTransformations": [{ "Priority": 0, "Type": "NONE" }], "PositionalConstraint": "EXACTLY" } },
            { "ByteMatchStatement": { "SearchString": "/login", "FieldToMatch": { "UriPath": {} },
                "TextTransformations": [{ "Priority": 0, "Type": "NONE" }], "PositionalConstraint": "STARTS_WITH" } },
            { "NotStatement": { "Statement": { "IPSetReferenceStatement": {
                "ARN": "arn:aws:wafv2:us-east-1:111122223333:global/ipset/PartnerNat/<id>" } } } }
          ]
        }
      }
    }
  },
  "Action": { "Count": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "rate-login" }
}
```

**Tareas:**

1. Completa el plan: para cada fila, escribe qué evidencia vas a consultar (campo de registro, métrica o etiqueta), cuánto durará la prueba y quién tomará la decisión.
2. Explica por qué la fila 10 usa anulaciones `RuleActionOverrides` por regla y no la anulación de la acción devuelta por el grupo de reglas (sección 5).
3. Calcula las coincidencias Count previstas para `rate-login` con y sin la exclusión `PartnerNat`, tanto para una ráfaga aislada como para un pico sostenido, y explica por qué la cifra real será distinta (recuento aproximado, demora en la detección y limitación que continúa brevemente después de que baje la tasa).
4. Escribe un **umbral para revertir el cambio** para cada regla que pases a Block. Debe incluir un umbral medible, un período, un responsable y la acción exacta. Ejemplo: «Después de que `rate-login` pase a Block, si la tasa de éxito de `/login` se mantiene más de 2 puntos porcentuales por debajo de la línea base del 96% durante 10 minutos consecutivos, o si se bloquea alguna solicitud de la comprobación sintética de inicio de sesión, el ingeniero de guardia vuelve a configurar `rate-login` en Count y registra el cambio». Ten en cuenta que la reversión también tarda de segundos a minutos en propagarse y que, en una regla basada en tasa, restablece sus contadores.
5. Decide qué se aplicará al tráfico móvil `/api/*` en lugar de Challenge o CAPTCHA, y por qué.
6. Decide si el grupo de reglas administradas Anti-DDoS debe formar parte del plan y en qué posición va con respecto a la fila 30.

**Criterios de revisión:**

- Cada cifra prevista se deriva de la tabla de línea base y se muestran los cálculos.
- Cada cambio a Block tiene una fuente de evidencia capaz de mostrar las coincidencias Count dentro de grupos de reglas administradas (registros o etiquetas, no solo solicitudes de muestra).
- El plan cambia una regla a la vez y deja tiempo para la propagación antes de evaluar el resultado.
- Nada en el plan expone el origen, añade un balanceador de carga orientado a Internet ni permite un CIDR público.

## 11. Observación del fallo y la recuperación

Esta tabla es un ejercicio para determinar **qué evidencia confirma cada diagnóstico**. Si más adelante reproduces un escenario en un entorno aprobado, recoge exactamente esta evidencia.

| Fallo | Comportamiento esperado | Evidencia | Lo que esa evidencia no demuestra |
|---|---|---|---|
| Una regla administrada bloquea cargas legítimas | `403` en `/api/upload` justo después de pasar a producción | En los registros de WAF, `terminatingRuleId` = grupo y regla `SizeRestrictions_BODY`; aumenta la tasa de `403` de CloudFront | Que las demás reglas del grupo sean seguras |
| Se cambió un límite de tasa durante un ataque | La limitación se pausa hasta un minuto | Registro del cambio; las métricas Count o Block bajan y luego vuelven a subir | Que el nuevo límite sea correcto |
| Reversión de Block a Count | Algunas ubicaciones siguen bloqueando durante un breve período | La métrica Block baja durante unos segundos o minutos | Que todas las ubicaciones tengan la nueva configuración en un instante dado |
| Solicitudes directas a un origen expuesto | El origen se sobrecarga mientras las métricas de WAF permanecen planas | Los registros de acceso del origen muestran fuentes distintas de las ENI de CloudFront | Qué ruta encontró el atacante (consulta el inventario de la sección 8) |
| Inundación L3/L4 en la distribución | El origen no se ve afectado | Métricas del origen planas; evento de Shield Advanced, si hay suscripción | Que la capa de aplicación sea segura |
| Evento Anti-DDoS | Todas las solicitudes, legítimas o no, reciben la etiqueta `event-detected` | Métricas de etiquetas | Que una solicitud etiquetada sea maliciosa (solo las etiquetas de sospecha lo indican) |
| Se aplica Challenge a la API móvil | Fallan las solicitudes de la aplicación | Los registros de WAF muestran la regla Challenge como la regla que termina la evaluación del tráfico de la aplicación; aumenta la tasa de errores de la aplicación | Que los clientes sean bots |

**La recuperación también es un cambio.** Cada reversión es una actualización de la ACL web con el mismo comportamiento de propagación que el cambio que causó el incidente. Anota el comando de reversión y quién lo ejecutará en el plan antes de hacer el cambio a Block, no durante el incidente.

## 12. Entregables y criterios de finalización

| Entregable | Criterios de finalización |
|---|---|
| Mapa de amenazas | Cada ataque de la sección 2 se sitúa en la ruta, con su control de detención y responsable |
| Decisión sobre Shield | Solo Standard, o Advanced con las funciones que usarás, sus requisitos previos (plan de soporte, comprobaciones de estado) y el costo |
| Plan de reglas | Prioridades, acciones de prueba, coincidencias previstas con cálculos, decisiones ante falsos positivos y umbrales de reversión por regla |
| Revisión de la ruta al origen | Se confirma la ocultación en la ruta de referencia, se comprueba el inventario de rutas de omisión y no hay ningún balanceador de carga orientado a Internet ni ingress de CIDR público |
| Plan de evidencias | Para cada regla, el campo del registro o la métrica que demuestre la coincidencia y sus puntos ciegos conocidos |

Terminas cuando puedes explicar, con fuentes, a qué capa apunta cada ataque y dónde se detiene, cómo evalúa AWS WAF las reglas y las acciones, por qué las pruebas en modo Count usan anulaciones por regla, qué aporta Shield Advanced frente a Standard y por qué el origen no debe tener una ruta pública. Revisa la ubicación de WAF en [WAF, seguridad perimetral y de API](../../security/14-waf-edge-api-security.md), vuelve a consultar la ruta al origen en [el cuaderno 08](./08-cdn-edge-delivery.md#edge-origin-path) y responde el [cuestionario](../../quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md).

## Referencias

Guía para desarrolladores de AWS WAF

- [Uso de las acciones de las reglas en AWS WAF](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html) (Allow, Block y su valor predeterminado `403`, Count, CAPTCHA, Challenge, Monetize)
- [Configuración de la prioridad de las reglas](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-processing-order.html)
- [Configuración general de reglas basadas en tasa](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html), [Limitaciones de las reglas basadas en tasa](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-caveats.html)
- [Etiquetado de solicitudes web](https://docs.aws.amazon.com/waf/latest/developerguide/waf-labels.html), [Sintaxis de etiquetas y requisitos de nomenclatura](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-label-requirements.html)
- [Anulación de acciones de grupos de reglas](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-rule-group-override-options.html)
- [Unidades de capacidad de ACL web (WCU)](https://docs.aws.amazon.com/waf/latest/developerguide/aws-waf-capacity-units.html)
- [Asociación o desasociación de protecciones con un recurso de AWS](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html) (ACL web global en US East (N. Virginia), una ACL web por recurso)
- [Grupos de reglas de referencia](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-baseline.html) (conjunto de reglas principales, entradas maliciosas conocidas), [Grupos de reglas para casos de uso específicos](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-use-case.html) (base de datos SQL), [Grupo de reglas de prevención de apropiación de cuentas](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-atp.html), [Grupo de reglas Anti-DDoS](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-anti-ddos.html)
- [Prueba y ajuste de las protecciones de AWS WAF](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html), [Supervisión y ajuste](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html) (modo Count, mitigación de falsos positivos, propagación)
- [Registro del tráfico de ACL web](https://docs.aws.amazon.com/waf/latest/developerguide/logging.html), [Destinos de registro](https://docs.aws.amazon.com/waf/latest/developerguide/logging-destinations.html), [Configuración del registro](https://docs.aws.amazon.com/waf/latest/developerguide/logging-management-configure.html) (prefijo `aws-waf-logs-`, enmascaramiento, filtros)
- [Visualización de una muestra de solicitudes web](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-view-sample.html)
- [Recursos que puedes proteger con AWS WAF](https://docs.aws.amazon.com/waf/latest/developerguide/how-aws-waf-works-resources.html) (ACL web de Amplify en el ámbito global de CloudFront)
- [Integración automática del SDK para distribuciones de CloudFront](https://docs.aws.amazon.com/waf/latest/developerguide/waf-challenge-javascript-sdk-injection.html), [Niveles de confianza de bots](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-bot-confidence.html), [Versión LATEST del grupo de reglas administradas Bot Control](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-latest.html), [Activación de Targeted Bot Control en la consola](https://docs.aws.amazon.com/waf/latest/developerguide/waf-bot-control-targeted-console.html)
- [Introducción a la monetización del tráfico de IA](https://docs.aws.amazon.com/waf/latest/developerguide/waf-ai-traffic-monetization-getting-started.html) (`MonetizationConfig`, cuentas conectadas)
- [Análisis de seguridad de paquetes de protección (ACL web)](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-security-analytics.html)

AWS Shield (en la misma guía)

- [AWS Shield](https://docs.aws.amazon.com/waf/latest/developerguide/shield-chapter.html), [Descripción general de Shield Standard](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html)
- [Lógica de mitigación de Shield para CloudFront y Route 53](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-event-mitigation-logic-continuous-inspection.html) (solo tráfico web válido, proxy SYN de TCP, TLS en el perímetro, DNS y Anycast)
- [Descripción general de Shield Advanced](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary.html), [capacidades y opciones](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-capabilities.html), [recursos protegidos](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-protected-resources.html)
- [Automatización de la mitigación de DDoS en la capa de aplicación con Shield Advanced](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-automatic-app-layer-response.html) (grupo de reglas Anti-DDoS predeterminado desde el 26 de marzo de 2026; 150 WCU; línea base de 24 horas a 30 días; ALB detrás de una CDN)
- [Precios de AWS Shield](https://aws.amazon.com/shield/pricing/)

Otras fuentes de AWS

- [Referencia de la API de AWS WAF: CreateWebACL](https://docs.aws.amazon.com/waf/latest/APIReference/API_CreateWebACL.html) (ámbito `CLOUDFRONT` y `us-east-1`, acción predeterminada), [RateBasedStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_RateBasedStatement.html) (rango del límite, ventana, comprobación de tasa aproximadamente cada 10 segundos, anidamiento)
- [Prácticas recomendadas de AWS para la resiliencia frente a DDoS: ataques a la capa de infraestructura](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/infrastructure-layer-attacks.html), [Ataques de reflexión UDP](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/udp-reflection-attacks.html), [Ataques de inundación SYN](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/syn-flood-attacks.html), [Ataques a la capa de aplicación](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/application-layer-attacks.html), [Técnicas de mitigación](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/mitigation-techniques.html), [Entrega de aplicaciones web en el perímetro (BP1)](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/web-application-delivery-at-the-edge-bp1.html)
- [Guía para desarrolladores de Amazon CloudFront: uso de las protecciones de AWS WAF](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/distribution-web-awswaf.html), [Restricción del acceso con orígenes de VPC](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)
- [Elastic Load Balancing: encabezados HTTP y Application Load Balancers](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/x-forwarded-headers.html) (dirección del balanceador de carga en los registros del servidor, `X-Forwarded-For`)

Estándares y otras fuentes primarias

- [RFC 4987: ataques de inundación TCP SYN y mitigaciones comunes](https://www.rfc-editor.org/rfc/rfc4987.html) (§2.2, §3.6)
- [BCP 38](https://www.rfc-editor.org/info/bcp38) (validación de direcciones de origen)
- [OWASP Top 10 2021](https://owasp.org/Top10/2021/)
- [Kubernetes: políticas de red](https://kubernetes.io/docs/concepts/services-networking/network-policies/) (`ipBlock`, reescritura del origen, requisito del complemento)
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html), [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html) (direcciones de ejemplo)

Temario del examen (se usa solo para seleccionar los temas)

- [AWS Certified Advanced Networking - Specialty (ANS-C01): dominio 4](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01-domain4.html)
