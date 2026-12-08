# 09. Seguridad perimetral: WAF y defensa contra DDoS

> **Última actualización**: 30 de noviembre de 2026
> **Límites del laboratorio**: Solo ejercicio de escritorio. Escribirás en papel un plan de reglas en modo Count; este cuaderno no crea ninguna web ACL, distribución, suscripción a Shield, balanceador de carga ni objeto de Kubernetes, y no envía tráfico de ataque ni de carga a ningún sistema.
> **Estado de verificación**: Se consultaron las guías para desarrolladores de AWS WAF, AWS Shield y Amazon CloudFront, la referencia de la API de AWS WAF, el documento técnico de AWS sobre resiliencia frente a DDoS, el RFC 4987 y la página OWASP Top 10 2021. No se implementó ninguna regla ni se midió tráfico; las cifras del ejercicio son un escenario resuelto, no observaciones.

Al terminar este cuaderno, deberías poder nombrar la capa a la que apunta un ataque, decir **dónde en la ruta** se detiene y mediante qué control, elaborar un plan de reglas de AWS WAF que empiece en modo Count con expectativas medidas y un desencadenante de reversión, y explicar por qué un origen al que se puede acceder desde Internet por sus propios medios hace que todos los controles perimetrales sean opcionales para el atacante.

Este capítulo se basa en la ruta del borde al origen de [workbook 08](./08-cdn-edge-delivery.md#edge-origin-path) (CloudFront → VPC origin → ALB interno) y no vuelve a enseñarla. Los firewalls del propio servidor se tratan en [beginner 06](../beginner/06-firewalls-host-security.md). La ubicación de WAF, los errores habituales al ordenar reglas, los límites de inspección del cuerpo de las solicitudes, las IP de cliente reenviadas y la lista completa de campos de registro se describen en [WAF, Edge and API Security](../../security/14-waf-edge-api-security.md); este cuaderno enlaza esas secciones en vez de repetirlas. Las reglas a nivel de Pod se describen en [Network Policies](../../security/04-network-policies.md), y el lado de Ingress se trata en [AWS Load Balancer Controller](../03-aws-lb-controller.md). Los ejemplos del documento del controlador usan `alb.ingress.kubernetes.io/scheme: internet-facing`; **en el diseño perimetral de este curso, el ALB es interno** (`alb.ingress.kubernetes.io/scheme: internal`) y está detrás de un VPC origin de CloudFront, así que lee esos ejemplos cambiando ese único valor. El enrutamiento anycast con BGP se trata en [workbook 02](./02-routing-policy-convergence.md), y el protocolo de enlace TCP en [Network Fundamentals Part 2](../../basics/06-network-fundamentals-part2.md).

**Preparación:** un editor de texto y la documentación de AWS. No hace falta una cuenta de AWS. Si construyes el diseño por tu cuenta, incurrirás en cargos de AWS WAF (por cada web ACL, por cada regla y por cada millón de solicitudes, además de cargos adicionales por Bot Control, prevención de la apropiación de cuentas, el grupo de reglas Anti-DDoS —salvo que lo cubra Shield Advanced—, CAPTCHA y Challenge, capacidad por encima de 1.500 WCU y registro), así como cargos de CloudFront y del balanceador de carga y, si te suscribes, de AWS Shield Advanced (la página de precios indica una tarifa mensual a partir de $3.000 con un plazo de un año). **Esas tarifas y la limpieza corren por cuenta del alumno.** Nunca hagas pruebas con tráfico de ataque, ni siquiera contra tus propios recursos, fuera de un plan de pruebas escrito y aprobado.

## 1. Lee con una pregunta que responder

El alcance del examen solo determina qué leer. Las cifras y el comportamiento proceden de las páginas oficiales de la primera columna.

| Lee | Tema del examen al que corresponde | Pregunta que debes responder con tus propias palabras |
|---|---|---|
| [AWS Shield Standard overview](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html), [Shield mitigation logic for CloudFront and Route 53](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-event-mitigation-logic-continuous-inspection.html) | ANS-C01 Dominio 4 Seguridad de red, cumplimiento y gobernanza, Tarea 4.1 (protección de los flujos de tráfico entrante con AWS WAF y AWS Shield) | ¿Por qué un ataque SYN flood dirigido a una distribución de CloudFront no se convierte en un SYN flood en el origen? |
| [Using rule actions](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html), [Rate-based rule settings](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html), [Web request labeling](https://docs.aws.amazon.com/waf/latest/developerguide/waf-labels.html) | Dominio 4, Tarea 4.1 (modelos de amenazas, estrategias de mitigación) | ¿Qué acciones terminan la evaluación de una solicitud y cuáles permiten que las reglas posteriores la evalúen? |
| [AWS Shield Advanced capabilities](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-capabilities.html), [Anti-DDoS managed rule group](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-anti-ddos.html) | Dominio 4, Tarea 4.1 | ¿Qué añade Shield Advanced que Shield Standard no ofrece y qué requisito previo exige? |
| [Testing and tuning protections](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html), [Logging web ACL traffic](https://docs.aws.amazon.com/waf/latest/developerguide/logging.html), [Viewing sampled requests](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-view-sample.html) | Dominio 4, Tarea 4.2 (validar y auditar la seguridad mediante supervisión y registro) | ¿Qué campo del registro indica que una regla en modo Count habría coincidido? |
| [OWASP Top 10 2021](https://owasp.org/Top10/2021/) | Dominio 4, Tarea 4.1 (amenazas de seguridad comunes) | ¿Cuáles de las diez categorías puede mitigar un WAF perimetral y cuáles solo puede corregir la aplicación? |

Después de leer, dibuja la ruta desde el cliente hasta el Pod y marca en ella dónde se detiene cada ataque de la sección 2. Una revisión de diseño que no pueda señalar el punto donde se detiene un ataque no ha cubierto ese ataque.

## 2. Capas de amenazas: qué agota cada ataque

Es más fácil ubicar los ataques si te preguntas qué recurso intentan agotar: el ancho de banda del enlace, el estado de las conexiones, la CPU para TLS o el trabajo de la aplicación.

| Capa | Ataque | Mecanismo | Qué agota |
|---|---|---|---|
| L3 | **Reflexión UDP** | El atacante falsifica la dirección de la víctima como origen de solicitudes UDP pequeñas a servidores de terceros (DNS, NTP, SSDP, CLDAP, Memcached, CharGen, QOTD), que envían respuestas mucho más grandes a la víctima. Para DNS, el documento técnico de AWS indica un factor de amplificación de entre 28 y 54 veces | Capacidad del enlace y de la red |
| L4 | **SYN flood** | Muchos SYN que nunca completan el protocolo de enlace de tres vías ([Part 2](../../basics/06-network-fundamentals-part2.md)) | La cola de conexiones semiabiertas del listener ([RFC 4987](https://www.rfc-editor.org/rfc/rfc4987.html) §2.2); no es necesario que el ataque sature el enlace |
| L6 | **Abuso de TLS** | Datos ilegibles presentados como un protocolo de enlace, renegociación interminable o apertura y cierre rápido de sesiones | CPU en el lado que termina TLS |
| L7 | **HTTP flood** | Solicitudes que parecen las de un usuario legítimo y, a veces, imitan la navegación humana | Capacidad de la aplicación; pueden bastar volúmenes bajos |
| L7 | **Elusión de caché** | Un HTTP flood que varía la cadena de consulta para que la CDN tenga que reenviar cada solicitud ([workbook 08](./08-cdn-edge-delivery.md) sección 5) | Capacidad del origen detrás de la caché |
| L7 | **Intentos de explotación** | Cargas útiles dirigidas a clases de vulnerabilidades conocidas (sección 4) | Confidencialidad e integridad, no capacidad |
| L7 | **Bots, raspadores, relleno de credenciales** | Robo automatizado de contenido e intentos de inicio de sesión con pares de nombres de usuario y contraseñas filtrados | Lógica de negocio y cuentas; el documento técnico señala que no son estrictamente DDoS, aunque se parecen |

De esto se desprenden dos consecuencias. Primero, un ataque de reflexión requiere la capacidad de falsificar direcciones de origen, y las redes que aplican la validación de direcciones de origen ([BCP 38](https://www.rfc-editor.org/info/bcp38)) la eliminan. Segundo, un ataque L7 es tráfico bien formado, así que nada que compruebe únicamente la validez de los paquetes puede detenerlo: hace falta un control que lea la solicitud.

## 3. Dónde se detiene cada ataque

| Ataque | Se detiene en | Mecanismo | Responsable |
|---|---|---|---|
| Reflexión UDP | Borde de CloudFront | Las mitigaciones de Shield solo dejan pasar tráfico válido para aplicaciones web; CloudFront acepta únicamente conexiones bien formadas | AWS (automático) |
| SYN flood | Borde de CloudFront | El proxy TCP SYN de Shield verifica el protocolo de enlace (cookies SYN sin estado) antes de que la conexión llegue al servicio | AWS (automático) |
| Abuso de TLS | Borde de CloudFront | TLS termina en el borde, así que el origen solo recibe solicitudes bien formadas ([workbook 08](./08-cdn-edge-delivery.md) sección 7) | AWS (automático) |
| HTTP flood, elusión de caché | Web ACL de WAF en el borde | Reglas basadas en tasa, grupo de reglas administrado Anti-DDoS, Challenge | Tú |
| Intentos de explotación | Web ACL de WAF y después la aplicación | Grupos de reglas administrados como primer filtro; validación de entradas y autorización en la aplicación | Tú |
| Relleno de credenciales | WAF (prevención de la apropiación de cuentas) y después la aplicación | Comprobaciones de credenciales robadas y límites al volumen de inicios de sesión; MFA y política de bloqueo en la aplicación | Tú |
| Cualquier ataque dirigido directamente al origen | **En ninguna parte**, salvo que el origen no tenga una ruta pública | Ocultación del origen (sección 8) | Tú |

Las **cookies SYN** permiten que un listener no mantenga estado para una conexión en SYN-RECEIVED: el servidor codifica lo necesario en el número de secuencia de su SYN-ACK y reconstruye el estado cuando recibe un ACK válido ([RFC 4987](https://www.rfc-editor.org/rfc/rfc4987.html) §3.6). El documento técnico de AWS describe la mitigación sin estado de los SYN flood por parte de los servicios perimetrales como la verificación de las conexiones entrantes mediante cookies SYN antes de reenviarlas, y señala que los sistemas operativos modernos las habilitan de forma predeterminada. CloudFront también mantiene conexiones persistentes con el origen, así que una nueva conexión del usuario no se convierte en una nueva conexión al origen. Ni AWS WAF ni un grupo de seguridad sustituyen este mecanismo: AWS WAF inspecciona solicitudes HTTP, por lo que actúa solo después de que exista una conexión; un grupo de seguridad permite o deniega el tráfico según su origen, protocolo y puerto, sin limitar la tasa.

**La absorción** requiere una capacidad superior a la del ataque. La página de AWS sobre la mitigación de Shield para CloudFront indica que CloudFront combina la dirección del tráfico DNS con el enrutamiento anycast para mitigar los ataques cerca de su origen y aislar los fallos. Esto concuerda con el workbook 08: el DNS dirige a cada usuario a un POP y el tráfico del ataque llega a muchos POP en vez de a un único origen. La mitigación de Shield está integrada con los servicios perimetrales, y el documento técnico afirma que esto reduce el tiempo de mitigación de minutos a menos de un segundo.

**Costo del tráfico rechazado:** el documento técnico indica que no se cobran las solicitudes HTTP ni la transferencia de datos saliente correspondientes a solicitudes que CloudFront o AWS WAF rechazan. Una solicitud bloqueada por WAF genera un cargo por inspección de solicitudes de WAF, pero no consume capacidad del origen.

**Punto práctico:** el borde detiene el volumen; no decide quién puede hacer qué. AWS WAF reduce la superficie de explotación y abuso, pero [la autorización sigue correspondiendo a la aplicación](../../security/14-waf-edge-api-security.md) (sección 1 de ese capítulo). Un diseño en el que WAF sea la única comprobación para una acción de negocio tiene un único punto de fallo.

## 4. OWASP Top 10 2021 y lo que puede hacer un WAF perimetral

[OWASP Top 10 2021](https://owasp.org/Top10/2021/) incluye diez categorías de riesgos de aplicaciones web, de A01 a A10. Desde entonces, OWASP ha publicado una edición de 2025; este cuaderno usa la lista de 2021. AWS describe su conjunto de reglas básicas como una protección contra «algunas de las vulnerabilidades de alto riesgo y más frecuentes» descritas en publicaciones de OWASP, como Top 10. Considera las reglas administradas un filtro para patrones de solicitudes conocidos, no una cobertura de toda una categoría.

| Categoría de 2021 | Contribución del WAF perimetral (ejemplos de grupos de reglas administrados de AWS) | Qué solo puede hacer la aplicación o la plataforma |
|---|---|---|
| A01 Control de acceso defectuoso | Escasa: la solicitud parece legítima | Autorización a nivel de objeto en cada solicitud |
| A02 Fallos criptográficos | Ninguna desde WAF | TLS en cada tramo ([workbook 08](./08-cdn-edge-delivery.md) sección 7), gestión de claves y datos |
| A03 Inyección | Reglas de inyección SQL (`AWSManagedRulesSQLiRuleSet`, 200 WCU), reglas de secuencias de comandos en sitios cruzados del conjunto de reglas básicas | Consultas parametrizadas, codificación de salida |
| A04 Diseño inseguro | Ninguna | Modelado de amenazas, límites de negocio |
| A05 Configuración incorrecta de seguridad | Indirecta | Revisión de la configuración; que se pueda acceder públicamente al origen es una configuración incorrecta del diseño perimetral (sección 8) |
| A06 Componentes vulnerables y obsoletos | Entradas maliciosas conocidas (`AWSManagedRulesKnownBadInputsRuleSet`, 200 WCU), por ejemplo, patrones de Log4j y de deserialización de Java | Aplicación de parches; una regla de WAF solo gana tiempo |
| A07 Fallos de identificación y autenticación | Prevención de la apropiación de cuentas (`AWSManagedRulesATPRuleSet`, 50 WCU, de pago) | MFA, bloqueo, gestión de sesiones |
| A08 Fallos de integridad de software y datos | Ninguna | Artefactos firmados, controles de la cadena de suministro |
| A09 Fallos de registro y supervisión de la seguridad | Los registros y las métricas de WAF son una fuente de datos (sección 9) | Correlación y alertas entre capas |
| A10 Falsificación de solicitudes del lado del servidor (SSRF) | Reglas del conjunto básico que buscan intentos de extraer metadatos de EC2 (`EC2MetaDataSSRF_*`) | Control de salida y validación de URL en la aplicación |

El conjunto de reglas básicas (`AWSManagedRulesCommonRuleSet`) cuesta 700 WCU. También aplica límites de tamaño; por ejemplo, `SizeRestrictions_BODY` bloquea cuerpos de solicitudes de más de 8 KB, una causa frecuente de falsos positivos en rutas de carga (sección 10).

## 5. El modelo de AWS WAF

**Web ACL.** Ahora la consola de AWS WAF denomina una web ACL **paquete de protección (web ACL)**; este cuaderno usa «web ACL». Una web ACL contiene reglas y grupos de reglas, así como una **acción predeterminada** (Allow o Block) para toda solicitud que ninguna regla termine de evaluar. Cada recurso puede asociarse, como máximo, a una web ACL, y una web ACL puede proteger muchos recursos.

**Ámbito.** Una web ACL para CloudFront es **global**: tiene fijada la Región US East (N. Virginia). Con la CLI se pasa `--scope=CLOUDFRONT --region=us-east-1`, y con la API y los SDK se usa el endpoint `us-east-1`. Una web ACL asociada a una distribución de CloudFront no puede asociarse también a otro tipo de recurso; un recurso regional como un ALB necesita una web ACL `REGIONAL` aparte en su propia Región.

**Reglas, grupos de reglas y orden.** Una regla consta de una declaración y una acción. Un grupo de reglas es un conjunto reutilizable de reglas, propio o un **grupo de reglas administrado** (AWS Managed Rules, vendedores de AWS Marketplace). AWS WAF evalúa las reglas empezando por la prioridad numérica más baja y continúa hasta que una regla termina la evaluación o se agotan las reglas; dentro de un grupo de reglas usa las prioridades de ese grupo. Los errores habituales de ordenación (un Allow general al principio, eximir un grupo entero) se explican en [security/14 section 3](../../security/14-waf-edge-api-security.md).

**Acciones:**

| Acción | ¿Termina la evaluación? | Comportamiento |
|---|---|---|
| Allow | Sí | Reenvía la solicitud al recurso protegido; tus propias reglas pueden insertar encabezados de solicitud personalizados |
| Block | Sí | De forma predeterminada, el recurso protegido responde `403 (Forbidden)`; tus propias reglas pueden definir una respuesta personalizada |
| Count | No | Cuenta la coincidencia y continúa con la siguiente regla; puede añadir etiquetas y encabezados de solicitud personalizados |
| CAPTCHA | Depende del token | Token válido y no caducado: se comporta como Count. Si falta el token, no es válido o ha caducado: bloquea y envía un CAPTCHA cuando el cliente pueda mostrarlo |
| Challenge | Depende del token | La misma lógica del token, pero con un desafío silencioso al navegador en lugar de un acertijo |

CAPTCHA y Challenge solo funcionan cuando los navegadores acceden a endpoints HTTPS en un contexto seguro, y ambos conllevan cargos adicionales. Un cliente de API que no sea un navegador no puede responderlos, así que prueba las API de máquina por separado; AWS WAF también ofrece SDK de integración de aplicaciones que añaden tokens a las solicitudes de las aplicaciones. AWS también ha añadido la acción **Monetize** (`402 Payment Required` de HTTP, solo para web ACL de CloudFront, termina la evaluación y no se permite en reglas basadas en tasa); queda fuera del ámbito de este cuaderno.

**Reglas basadas en tasa.** Una regla basada en tasa cuenta las solicitudes de cada **instancia de agregación** (por ejemplo, cada IP de origen) durante una **ventana de evaluación** de 60, 120, 300 o 600 segundos (300 de forma predeterminada) y aplica su acción a las solicitudes coincidentes posteriores de una instancia que supere el **límite** (mínimo: 10). La acción puede ser cualquiera excepto Allow. Una **declaración de reducción del ámbito** limita las solicitudes que se cuentan y a las que se aplica la acción; por ejemplo, solo `POST` a `/login`. Aspectos que debes tener en cuenta al diseñar:

- AWS WAF estima la tasa con un algoritmo que da más peso a las solicitudes recientes, por lo que la limita cerca del valor configurado, pero no exactamente en ese valor.
- La guía indica que la tasa se comprueba con frecuencia e independientemente de la ventana; la referencia de la API dice que se comprueba aproximadamente cada 10 segundos. Pueden llegar solicitudes demasiado rápido durante hasta varios minutos antes de que empiece la limitación, y esta puede continuar después de que baje la tasa, normalmente durante menos de 30 segundos.
- Cambiar el límite, la ventana, la agregación, la configuración de IP reenviada o el ámbito **restablece los recuentos** y puede pausar la limitación de tasa hasta un minuto.
- Una declaración basada en tasa no se puede anidar dentro de otra declaración (por ejemplo, una `NotStatement`), pero la declaración de reducción del ámbito sí puede contener una.
- Si solo se agrega por IP, `GetRateBasedStatementManagedKeys` muestra las direcciones que se están limitando en ese momento.

La elección de la dirección del cliente por la que agregar en la ruta CloudFront → ALB → Ingress se trata en [security/14 section 5](../../security/14-waf-edge-api-security.md).

**Etiquetas.** Una etiqueta es metadato que una regla coincidente añade a la solicitud; permanece durante el resto de la evaluación de esa web ACL, y las reglas posteriores la leen con una **declaración de coincidencia de etiquetas**. Tus etiquetas tienen la forma `awswaf:<account id>:<rulegroup or webacl>:<name>:<namespace>:...:<label name>`, y las etiquetas de los grupos de reglas administrados tienen la forma `awswaf:managed:<vendor>:<rule group name>:...`, por ejemplo, `awswaf:managed:aws:core-rule-set:NoUserAgent_Header`. Todos los grupos de reglas de AWS Managed Rules añaden etiquetas. El patrón principal es el siguiente: configura una regla en Count para que solo etiquete y luego añade una regla posterior que decida según la combinación de etiquetas. Las etiquetas también generan métricas de etiquetas de CloudWatch.

**Anulación de reglas administradas.** Hay dos opciones distintas:

| Anulación | Qué ocurre | ¿Sirve para probar? |
|---|---|---|
| **Anulación de acción de regla** (`RuleActionOverrides`, para cada regla dentro del grupo) | Las solicitudes coincidentes se gestionan exactamente como si la acción de esa regla fuera la anulada, por ejemplo Count; el grupo sigue evaluando sus demás reglas | Sí, esta es la forma documentada de probar un grupo de reglas |
| **Anulación de la acción de retorno del grupo de reglas a Count** | El grupo evalúa normalmente y se detiene en la primera coincidencia que termina la evaluación; solo el resultado que devuelve a la web ACL pasa a ser Count | No: la guía indica que no cambia la forma en que evalúa el grupo, así que las reglas posteriores del grupo nunca se ejecutan para esa solicitud |

`RuleActionOverrides` sustituyó la configuración anterior `ExcludedRules` en octubre de 2022.

**Capacidad (WCU).** Las unidades de capacidad de web ACL miden los recursos operativos que necesitan las reglas; no cambian la forma en que se inspecciona el tráfico. Las declaraciones simples cuestan menos que, por ejemplo, los conjuntos de patrones regex o la inspección del cuerpo JSON. La capacidad de un grupo de reglas es **inmutable** y se fija al crearlo (máximo: 5.000 WCU); usar un grupo en una web ACL consume esa capacidad, no la de su contenido actual. Una web ACL puede usar hasta 5.000 WCU; el precio base incluye 1.500, y la capacidad que supere esa cifra conlleva cargos adicionales escalonados. La API `CheckCapacity` devuelve la capacidad de una lista de reglas antes de implementarla.

**Propagación.** Los cambios tardan desde unos segundos hasta varios minutos en llegar a todas las ubicaciones, así que durante un breve intervalo una ubicación puede aplicar la acción nueva mientras otra sigue aplicando la antigua.

### Actualización de noviembre de 2026: se anuncia una simplificación de los precios de WAF

Según el [anuncio del 23 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/), a partir del **1 de febrero de 2027**, los precios de AWS WAF se simplificarán en tres dimensiones: los recursos que proteges, el tráfico que inspecciona WAF y el nivel de protección que aplicas. Desaparecerán los cargos separados por web ACL, por regla, por suscripción a grupos de reglas y por tramos de capacidad, y añadir o cambiar reglas ya no modificará la tarifa. Las descripciones de precios de este cuaderno (la lista de cargos de la nota de preparación y los cargos escalonados por encima de 1.500 WCU mencionados arriba) reflejan el modelo vigente, que se aplica hasta el cambio; vuelve a calcular las estimaciones de costos posteriores a febrero de 2027 con la [nueva página de precios](https://aws.amazon.com/waf/pricing/).

## 6. AWS Shield Standard y Shield Advanced

| | Shield Standard | Shield Advanced |
|---|---|---|
| Costo y activación | Automático para todos los clientes de AWS, sin cargo adicional | Suscripción; la página de precios indica una tarifa mensual a partir de $3.000 con un plazo de un año que se renueva automáticamente. Protege solo los recursos que añadas explícitamente (o mediante una política de Shield Advanced de AWS Firewall Manager) |
| Cobertura | Los ataques más comunes y frecuentes de las capas de red y transporte; las distribuciones de CloudFront, las zonas alojadas de Route 53 y los aceleradores estándar de Global Accelerator están protegidos contra todos los ataques conocidos de las capas de red y transporte | CloudFront, zonas alojadas de Route 53, aceleradores estándar de Global Accelerator, direcciones IP elásticas (y las instancias EC2 y los NLB que hay detrás de ellas), ALB y Classic Load Balancers |
| Capa de aplicación (L7) | Ninguna por sí solo; la capa L7 corresponde a WAF | Usa las web ACL de AWS WAF; se cubren los cargos estándar de WAF para los recursos protegidos hasta 1.500 WCU y el tamaño predeterminado del cuerpo. Bot Control, CAPTCHA, la capacidad por encima de 1.500 WCU y la inspección de cuerpos más grandes no están cubiertos. La suscripción también incluye el grupo de reglas Anti-DDoS sin costo adicional y cubre hasta 50.000 millones de solicitudes de AWS WAF al mes por pagador (después, $0,15 por millón) |
| Mitigación automática de L7 | Ninguna | Consulta el párrafo siguiente |
| Equipo de respuesta | Ninguno | **Shield Response Team (SRT)**, que ayuda durante un ataque y aplica mitigaciones personalizadas; requiere un plan Business Support o Enterprise Support (el documento técnico sobre resiliencia frente a DDoS lo denomina Business Support+ o Enterprise Support) |
| Detección | Automática | Detección basada en el estado de salud con comprobaciones de estado de Route 53; se necesitan para la **participación proactiva** (el SRT se pone en contacto contigo) |
| Protección de costos | Ninguna | Créditos de servicio de Shield Advanced para algunos cargos de escalado causados por un ataque |
| Visibilidad | Ninguna aparte de las métricas del servicio | Detalles de eventos mediante la consola, la API y las métricas de CloudWatch; grupos de protección |

**Mitigación automática de L7 en 2026.** Desde el 26 de marzo de 2026, el **grupo de reglas administrado Anti-DDoS** (`AWSManagedRulesAntiDDoSRuleSet`, 50 WCU; con cargos adicionales con AWS WAF básico, incluido sin costo adicional con la suscripción a Shield Advanced) es la solución predeterminada de AWS para los HTTP flood, y sustituye a la mitigación automática de la capa 7 de Shield Advanced, que los clientes actuales pueden seguir usando. El grupo de reglas compara el tráfico con la línea base del recurso, etiqueta cada solicitud durante un evento (`awswaf:managed:aws:anti-ddos:event-detected`) y las fuentes sospechosas según el nivel de confianza (`low-`, `medium-`, `high-suspicion-ddos-request`), aplica un Challenge silencioso como mitigación suave (solo las solicitudes `GET` pueden etiquetarse como aptas para Challenge) y bloquea como mitigación fuerte. La función heredada de Shield Advanced añade un grupo de reglas de 150 WCU, necesita entre 24 horas y 30 días para aprender una línea base, puede contar o bloquear y funciona peor en un ALB detrás de una CDN porque es posible que esta no reenvíe los atributos originales del cliente; AWS recomienda habilitarla en la distribución de CloudFront.

## 7. Defensa en profundidad en la ruta de referencia

![Animación de seguridad perimetral. ① Una botnet envía un flood L3/L4 (reflexión UDP y SYN flood) al borde de CloudFront; Shield lo absorbe allí y nada llega al origen. ② Un bot envía un flood HTTPS bien formado a /login; supera las comprobaciones L3/L4, pero una regla basada en tasa de la web ACL de WAF, llamada como ejemplo rate-login, lo bloquea y el cliente recibe 403 Forbidden. ③ Un GET legítimo supera Shield y, como ninguna regla de WAF termina su evaluación, la acción predeterminada de la web ACL lo permite y lo reenvía. ④ CloudFront se conecta a través de un VPC origin: una ENI administrada por el servicio en una subred privada, 10.0.11.25, abre una conexión a un ALB interno, 10.0.12.40, cuyo grupo de seguridad solo permite CloudFront-VPCOrigins-Service-SG o la lista de prefijos orientada al origen. ⑤ El ALB, creado a partir de un Ingress con el esquema internal, reenvía el tráfico a una IP de Pod, 10.0.13.31, cuya NetworkPolicy solo permite la subred del ALB; el Pod devuelve 200. No hay ningún balanceador de carga orientado a Internet ni ninguna regla de entrada que permita un CIDR público.](../../.gitbook/assets/en-networking-expert-09-edge-security-waf-ddos-anim-0.svg)

| Capa | Control | Permite | Evidencia de que funcionó |
|---|---|---|---|
| Red perimetral | Shield Standard, CloudFront (dirección DNS, anycast, proxy SYN, TLS en el borde) | Conexiones HTTP(S) bien formadas | La carga del origen no cambia durante un evento de capa de red; datos del evento de Shield Advanced, si hay una suscripción |
| Aplicación perimetral | Web ACL global (ámbito `CLOUDFRONT`, us-east-1) | Solicitudes que ninguna regla termina de evaluar y, después, la acción predeterminada | Los registros de WAF: `terminatingRuleId`, `action`, etiquetas |
| Ruta al origen | VPC origin a un ALB interno ([workbook 08](./08-cdn-edge-delivery.md#edge-origin-path)) | Solo CloudFront; el ALB solo tiene direcciones privadas | No existe una ruta de Internet contra la que probar |
| Grupo de seguridad del ALB | Solo permite la entrada desde `CloudFront-VPCOrigins-Service-SG` (tu distribución) o desde la lista de prefijos administrada `com.amazonaws.global.cloudfront.origin-facing` (cualquier distribución) | ENI de los VPC origin de CloudFront | Reglas del grupo de seguridad; se espera que los registros de acceso del ALB solo muestren direcciones de la subred del VPC origin |
| Ingress | AWS Load Balancer Controller con `alb.ingress.kubernetes.io/scheme: internal` y `target-type: ip` ([AWS Load Balancer Controller](../03-aws-lb-controller.md)) | Reglas del listener que definiste | Eventos de Ingress, estado de los destinos |
| Pod | Ingress de NetworkPolicy desde un `ipBlock` con las subredes del ALB ([Network Policies](../../security/04-network-policies.md#kubernetes-networkpolicy-spec)) | Conexiones desde los nodos del ALB | Conexiones denegadas en los registros de políticas del CNI, si están habilitados |
| Host | Firewall del host ([beginner 06](../beginner/06-firewalls-host-security.md)) | Puertos que debe atender el nodo | Contadores del firewall |
| Aplicación | Autenticación y autorización | Acciones que el usuario tiene permiso para realizar | Registro de auditoría de la aplicación |

**Qué dirección de origen ve el Pod.** Un ALB es un proxy: la guía de ELB indica que los registros de acceso del servidor solo contienen la dirección IP del balanceador de carga, y que la dirección del cliente llega en `X-Forwarded-For`, que solo es fiable si la añaden sistemas protegidos adecuadamente. Por lo tanto, un destino Pod IP ve la dirección privada del nodo del ALB, razón por la que la NetworkPolicy anterior especifica las subredes del ALB. La documentación de Kubernetes advierte que la reescritura de direcciones se realice antes o después del procesamiento de NetworkPolicy depende del complemento de red, el proveedor de nube y la implementación de Service; por eso, confirma cuál es la dirección de origen observada en tu CNI antes de confiar en la regla y recuerda que NetworkPolicy no tiene efecto si no hay un complemento que la aplique.

**Una o dos web ACL.** La web ACL de CloudFront no puede asociarse también al ALB. Si añades una web ACL regional al ALB, será una inspección aparte, con sus propios registros y costos; [security/14 section 2](../../security/14-waf-edge-api-security.md) explica cuándo vale la pena.

## 8. Ocultación del origen: por qué un origen accesible elude el borde

Todos los controles de las filas perimetrales de la tabla anterior se aplican **solo a las solicitudes que pasan por la distribución**. Si un atacante averigua una dirección o un nombre DNS al que el origen responde desde Internet, envía las solicitudes allí y elude de una sola vez la absorción perimetral de Shield, la web ACL global, las reglas basadas en tasa y la terminación de TLS de CloudFront. El origen queda entonces expuesto a SYN flood y HTTP flood sin más protección que su propia capacidad, y los registros de WAF no muestran nada.

**Ocultar el origen** significa que el origen no tiene ninguna ruta desde Internet. En el diseño de referencia, es una propiedad del enrutamiento, no un filtro: el ALB interno solo tiene direcciones privadas, así que ni siquiera un grupo de seguridad más permisivo lo hace accesible desde Internet ([workbook 08](./08-cdn-edge-delivery.md#edge-origin-path)). Compáralo con el diseño menos seguro que describe [security/14 opción A](../../security/14-waf-edge-api-security.md): un ALB público que permite la lista de prefijos de CloudFront y comprueba un encabezado secreto. La lista de prefijos permite el acceso desde **cualquier** distribución de CloudFront, incluida una creada por un atacante, y el encabezado es un secreto compartido que deja de funcionar si se divulga. Este curso no usa ese diseño.

**Inventario de vías de elusión para una revisión:** registros DNS antiguos que aún apuntan a un origen público anterior, otros balanceadores de carga o Services de tipo `LoadBalancer` en el mismo clúster, NodePorts, endpoints de administración y entornos de prueba que sirven la misma aplicación. Que una ruta tenga una etiqueta de origen privado no demuestra que no exista ninguna otra.

## 9. Registros y métricas: qué demuestra cada señal

| Señal | Dónde | Qué te indica | Límite |
|---|---|---|---|
| Registros de WAF | Grupo de registros de CloudWatch Logs, bucket de S3 o secuencia de Amazon Data Firehose cuyo nombre comienza por `aws-waf-logs-` | Por solicitud: `terminatingRuleId` y `action`, coincidencias de Count en `nonTerminatingMatchingRules`, `ruleGroupId`, `labels` | Se cobran aparte; puedes filtrar qué solicitudes conservar y enmascarar campos (que aparecen como `xxx`) |
| Métricas de CloudWatch | Métricas de AWS WAF | Coincidencias agrupadas por acción (las coincidencias de una regla Count aparecen como métricas Count), métricas de etiquetas para cada etiqueta | Las reglas con acción Count dentro de grupos de reglas no emiten métricas con dimensiones de web ACL, solo dimensiones de regla, grupo de reglas y Región |
| Solicitudes muestreadas | Pestaña de la consola de web ACL o `GetSampledRequests` | Hasta 100 solicitudes que coincidieron con una regla y 100 que recibieron la acción predeterminada, de las tres horas anteriores, con la regla, la acción y el URI | Requiere que el muestreo esté habilitado; la vista de web ACL no muestra muestras de reglas Count dentro de grupos de reglas; el enmascaramiento de los registros no se aplica al muestreo |
| Paneles de resumen del tráfico | Consola de WAF | Resúmenes casi en tiempo real de las métricas de CloudWatch | Son resúmenes, no pruebas de solicitudes |
| Eventos de Shield Advanced | Consola de Shield, API, CloudWatch | Eventos detectados y mitigaciones en recursos protegidos | Solo con suscripción |
| Registros de CloudFront | [workbook 08 sección 10](./08-cdn-edge-delivery.md) | Códigos de estado y tipos de resultado por solicitud en el borde | La regla coincidente aparece en los registros de WAF; correlaciona ambos |

La lista completa de campos de registro de WAF está en [security/14 section 6](../../security/14-waf-edge-api-security.md). Para las reglas en modo Count, **los registros y las métricas de etiquetas** son las pruebas fiables, porque las solicitudes muestreadas y las métricas de web ACL pueden ocultar coincidencias de Count dentro de grupos de reglas administrados.

## 10. Ejercicio: plan de reglas en modo Count con un desencadenante de reversión

Ejercicio de escritorio. Escribe un plan que alguien pueda ejecutar más adelante en una cuenta aprobada; no lo implementes. Marca el resultado como **escenario resuelto, no medido**.

**Escenario.** Una tienda sirve `/assets/*`, `/login` (`POST`, formulario del navegador), `/api/*` (una aplicación móvil, no un navegador) y `/api/upload` (imágenes de hasta 5 MB) a través de la ruta de referencia de la sección 7. Los registros de CloudFront de siete días muestran esta línea base:

| Ruta | Volumen | Pico por IP en cualquier período de 5 minutos | Notas |
|---|---|---|---|
| `POST /login` | 1,2 millones al día, tasa de éxito del 96 % | p99 de 18 solicitudes; una dirección, `198.51.100.20`, llega a un pico de 640 | `198.51.100.20` es la NAT de la oficina de un socio, compartida por muchos empleados |
| `/api/upload` | 40.000 al día | p99 de 6 | El cuerpo de cada solicitud supera los 8 KB |
| `/api/*` (otras) | 9 millones al día | p99 de 120 | La aplicación móvil no puede usar Challenge ni CAPTCHA |

La acción predeterminada de la web ACL es Allow.

**Plan (completa o verifica cada fila):**

| Prioridad | Regla | Acción de prueba | Coincidencias previstas durante la prueba | Decisión antes de Block |
|---|---|---|---|---|
| 10 | `AWSManagedRulesCommonRuleSet` con todas las reglas anuladas a Count mediante `RuleActionOverrides` | Count (por regla) | `SizeRestrictions_BODY` en prácticamente todas las 40.000 solicitudes diarias de `/api/upload` (cuerpos de más de 8 KB); las otras reglas, casi nunca para usuarios reales | Excluir `/api/upload` del grupo con una declaración de reducción del ámbito, o mantener `SizeRestrictions_BODY` en Count y añadir una regla de coincidencia de etiquetas para las demás rutas |
| 20 | `AWSManagedRulesSQLiRuleSet`, con las reglas anuladas a Count | Count (por regla) | Casi ninguna para usuarios reales | Investigar cada coincidencia de un cliente conocido antes de promoverla |
| 30 | `rate-login`: basada en tasa, agregación por IP, ventana de 300 s, límite de 100, reducción del ámbito a `POST` y rutas que empiezan por `/login` | Count | Los usuarios habituales nunca coinciden (p99 de 18 está muy por debajo de 100); `198.51.100.20` coincide siempre que supere 100: en un único pico aislado de 5 minutos con 640 solicitudes después de un período tranquilo, se contarían unas 540 solicitudes (las que exceden el límite); si se mantiene por encima de 100 durante más tiempo, se cuentan casi todas sus solicitudes posteriores, porque la regla sigue actuando hasta que la tasa estimada baja del límite | Falso positivo: añade `NOT` (un conjunto de IP que contenga `198.51.100.20`) dentro de la reducción del ámbito, o un límite más alto aparte para esa dirección |

A continuación se muestra un fragmento para la fila 30. Muestra la regla **después** de decidir cómo tratar el falso positivo, con la exclusión `PartnerNat` añadida; durante la prueba descrita en la tabla no se incluye la `NotStatement`. Es **una regla dentro de una web ACL**, no una web ACL completa ni un comando de implementación; `PartnerNat` es un conjunto de IP que tendrías que crear.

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

1. Completa el plan: para cada fila, indica qué pruebas consultarás (campo del registro, métrica o etiqueta), cuánto durará la prueba y quién tomará la decisión.
2. Explica por qué la fila 10 usa anulaciones de `RuleActionOverrides` para cada regla y no la anulación de la acción de retorno del grupo de reglas (sección 5).
3. Calcula las coincidencias esperadas de Count para `rate-login`, con y sin la exclusión `PartnerNat`, tanto para un pico aislado como para uno sostenido, e indica por qué el número real será diferente (recuento aproximado, demora en la detección y limitación que continúa brevemente después de que baja la tasa).
4. Escribe un **desencadenante de reversión** para cada regla que promuevas a Block. Debe incluir un umbral medible, una ventana de tiempo, un responsable y la acción exacta. Ejemplo: «Después de que `rate-login` pase a Block, si la tasa de éxito de `/login` se mantiene más de 2 puntos porcentuales por debajo de la línea base del 96 % durante 10 minutos consecutivos, o se bloquea cualquier solicitud de la comprobación de inicio de sesión sintética, el ingeniero de guardia devuelve `rate-login` a Count y registra el cambio». Ten en cuenta que la reversión también tarda de segundos a minutos en propagarse y, para una regla basada en tasa, restablece los recuentos.
5. Decide qué recibirá el tráfico móvil de `/api/*` en lugar de Challenge o CAPTCHA, y por qué.
6. Decide si el grupo de reglas administrado Anti-DDoS debe incluirse en el plan y en qué posición con respecto a la fila 30.

**Criterios de revisión:**

- Cada cifra prevista se deriva de la tabla de referencia y muestra el cálculo.
- Cada promoción a Block incluye una fuente de pruebas que permite ver coincidencias de Count dentro de grupos de reglas administrados (registros o etiquetas, no solo solicitudes muestreadas).
- El plan cambia una sola regla a la vez y deja tiempo para la propagación antes de evaluar el resultado.
- Nada en el plan expone el origen, añade un balanceador de carga orientado a Internet ni permite un CIDR público.

## 11. Observación de fallos y recuperación

Esta tabla es un ejercicio sobre **qué pruebas confirman cada diagnóstico**. Si más adelante reproduces un escenario en un entorno aprobado, recopila exactamente estas pruebas.

| Fallo | Comportamiento previsto | Prueba | Qué no demuestra esa prueba |
|---|---|---|---|
| Una regla administrada bloquea cargas legítimas | `403` en `/api/upload` justo después de la promoción | En los registros de WAF, `terminatingRuleId` = el grupo, regla `SizeRestrictions_BODY`; aumenta la tasa de `403` de CloudFront | Que las demás reglas del grupo sean seguras |
| Se cambió un límite de tasa durante un ataque | La limitación se pausa hasta un minuto | Registro del cambio; las métricas Count o Block bajan y luego vuelven a subir | Que el nuevo límite sea correcto |
| Reversión de Block a Count | Algunas ubicaciones siguen bloqueando durante un breve período | La métrica Block disminuye a lo largo de segundos o minutos | Que todas las ubicaciones tengan la configuración nueva en un momento dado |
| Solicitudes directas a un origen expuesto | El origen se sobrecarga mientras las métricas de WAF se mantienen estables | Los registros de acceso del origen muestran fuentes que no son ENI de CloudFront | Qué ruta encontró el atacante (inventario de la sección 8) |
| Flood L3/L4 contra la distribución | El origen no se ve afectado | Las métricas del origen se mantienen estables; evento de Shield Advanced si hay una suscripción | Que la capa de aplicación sea segura |
| Evento Anti-DDoS | Todas las solicitudes, legítimas o no, reciben la etiqueta `event-detected` | Métricas de etiquetas | Que una solicitud etiquetada sea maliciosa (solo las etiquetas de sospecha lo indican) |
| Se aplica Challenge a la API móvil | Fallan las solicitudes de la aplicación | Los registros de WAF muestran la regla Challenge como la regla que termina la evaluación del tráfico de la aplicación; aumenta la tasa de errores de la aplicación | Que los clientes sean bots |

**La recuperación también es un cambio.** Cada reversión es una actualización de web ACL con el mismo comportamiento de propagación que el cambio que causó el incidente. Escribe el comando de reversión y quién es responsable en el plan antes del cambio a Block, no durante el incidente.

## 12. Entregables y criterios de finalización

| Entregable | Criterios de finalización |
|---|---|
| Mapa de amenazas | Todos los ataques de la sección 2 están ubicados en la ruta, con el control que los detiene y su responsable |
| Decisión sobre Shield | Solo Standard o Advanced, con las funciones que usarás, sus requisitos previos (plan de soporte, comprobaciones de estado de salud) y el costo |
| Plan de reglas | Prioridades, acciones de prueba, coincidencias previstas con los cálculos, decisiones sobre falsos positivos y desencadenantes de reversión por regla |
| Revisión de la ruta al origen | Se confirma la ocultación del origen en la ruta de referencia, se comprueba el inventario de vías de elusión y no hay ningún balanceador de carga orientado a Internet ni entrada desde un CIDR público |
| Plan de pruebas | Para cada regla, el campo del registro o la métrica que demuestra que hubo una coincidencia y sus puntos ciegos conocidos |

Habrás terminado cuando puedas explicar, con fuentes, a qué capa apunta cada ataque y dónde se detiene, cómo evalúa AWS WAF las reglas y las acciones, por qué las pruebas en modo Count usan anulaciones por regla, qué añade Shield Advanced frente a Standard y por qué el origen no debe tener una ruta pública. Repasa la ubicación de WAF en [WAF, Edge and API Security](../../security/14-waf-edge-api-security.md), vuelve a consultar la ruta al origen en [workbook 08](./08-cdn-edge-delivery.md#edge-origin-path) y responde al [quiz](../../quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md).

## Referencias

Guía para desarrolladores de AWS WAF

- [Using rule actions in AWS WAF](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html) (Allow, Block y su respuesta predeterminada `403`, Count, CAPTCHA, Challenge, Monetize)
- [Setting rule priority](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-processing-order.html)
- [Rate-based rule high-level settings](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html), [Rate-based rule caveats](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-caveats.html)
- [Web request labeling](https://docs.aws.amazon.com/waf/latest/developerguide/waf-labels.html), [Label syntax and naming requirements](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-label-requirements.html)
- [Overriding rule group actions](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-rule-group-override-options.html)
- [Web ACL capacity units (WCUs)](https://docs.aws.amazon.com/waf/latest/developerguide/aws-waf-capacity-units.html)
- [Associating or disassociating protection with an AWS resource](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html) (web ACL global en US East (N. Virginia), una web ACL por recurso)
- [Baseline rule groups](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-baseline.html) (conjunto de reglas básicas, entradas maliciosas conocidas), [Use-case specific rule groups](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-use-case.html) (base de datos SQL), [Account takeover prevention rule group](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-atp.html), [Anti-DDoS rule group](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-anti-ddos.html)
- [Testing and tuning your AWS WAF protections](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html), [Monitoring and tuning](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html) (modo Count, mitigación de falsos positivos, propagación)
- [Logging web ACL traffic](https://docs.aws.amazon.com/waf/latest/developerguide/logging.html), [Logging destinations](https://docs.aws.amazon.com/waf/latest/developerguide/logging-destinations.html), [Configuring logging](https://docs.aws.amazon.com/waf/latest/developerguide/logging-management-configure.html) (prefijo `aws-waf-logs-`, enmascaramiento, filtros)
- [Viewing a sample of web requests](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-view-sample.html)

AWS Shield (en la misma guía)

- [AWS Shield](https://docs.aws.amazon.com/waf/latest/developerguide/shield-chapter.html), [Shield Standard overview](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-standard-summary.html)
- [Shield mitigation logic for CloudFront and Route 53](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-event-mitigation-logic-continuous-inspection.html) (solo tráfico web válido, proxy TCP SYN, TLS en el borde, DNS y anycast)
- [Shield Advanced overview](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary.html), [capabilities and options](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-capabilities.html), [protected resources](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-advanced-summary-protected-resources.html)
- [Automating application layer DDoS mitigation with Shield Advanced](https://docs.aws.amazon.com/waf/latest/developerguide/ddos-automatic-app-layer-response.html) (grupo de reglas Anti-DDoS predeterminado desde el 26 de marzo de 2026; 150 WCU; línea base de 24 horas a 30 días; ALB detrás de una CDN)
- [AWS Shield pricing](https://aws.amazon.com/shield/pricing/)

Otras fuentes de AWS

- [AWS WAF API Reference: CreateWebACL](https://docs.aws.amazon.com/waf/latest/APIReference/API_CreateWebACL.html) (ámbito `CLOUDFRONT` y `us-east-1`, acción predeterminada), [RateBasedStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_RateBasedStatement.html) (rango del límite, ventana, comprobación de tasa aproximadamente cada 10 segundos, anidamiento)
- [AWS Best Practices for DDoS Resiliency: infrastructure layer attacks](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/infrastructure-layer-attacks.html), [UDP reflection attacks](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/udp-reflection-attacks.html), [SYN flood attacks](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/syn-flood-attacks.html), [application layer attacks](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/application-layer-attacks.html), [mitigation techniques](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/mitigation-techniques.html), [web application delivery at the edge (BP1)](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/web-application-delivery-at-the-edge-bp1.html)
- [Amazon CloudFront Developer Guide: Use AWS WAF protections](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/distribution-web-awswaf.html), [Restrict access with VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)
- [Elastic Load Balancing: HTTP headers and Application Load Balancers](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/x-forwarded-headers.html) (dirección del balanceador de carga en los registros del servidor, `X-Forwarded-For`)

Normas y otras fuentes primarias

- [RFC 4987: TCP SYN Flooding Attacks and Common Mitigations](https://www.rfc-editor.org/rfc/rfc4987.html) (§2.2, §3.6)
- [BCP 38](https://www.rfc-editor.org/info/bcp38) (validación de direcciones de origen)
- [OWASP Top 10 2021](https://owasp.org/Top10/2021/)
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) (`ipBlock`, reescritura del origen, requisito del complemento)
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html), [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html) (direcciones de ejemplo)

Alcance del examen (se usa solo para seleccionar los temas)

- [AWS Certified Advanced Networking - Specialty (ANS-C01): Domain 4](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01-domain4.html)
