# 08. Diseño de entrega mediante CDN y edge

> **Última actualización**: 15 de diciembre de 2026
> **Límites del laboratorio**: Observación de solo lectura. El ejercicio envía unas pocas solicitudes `curl` a un recurso público servido mediante CloudFront; este cuaderno no crea ninguna distribución, origen, VPC ni balanceador de carga.
> **Estado de verificación**: Se consultaron la Guía para desarrolladores de Amazon CloudFront, las páginas del Centro de conocimiento de AWS y las RFC 9111/5861. Durante la redacción, se observaron los encabezados de un recurso público servido mediante CloudFront y **solo se vieron respuestas Hit** (no se capturó ningún Miss); no se **configuró ni midió** ninguna distribución. Para las actualizaciones de diciembre de 2026, se consultaron las páginas sobre la configuración del origen (Origin HTTP version), TLS mutuo del origen, OAC para Lambda Web Function, llamadas de red de CloudFront Functions y registros estándar; el contenido de los encabezados del viewer se resume únicamente a partir de su publicación en What's New.

Al terminar este cuaderno, deberías poder predecir **dónde se responde una solicitud** (POP de edge, caché de edge regional, Origin Shield o el origen), explicar a partir de los encabezados de respuesta por qué se respondió allí y dibujar la ruta desde el edge hasta el origen de modo que solo se pueda acceder al origen a través de CloudFront.

Este capítulo da por conocidos los conceptos básicos. El almacenamiento en caché de DNS y el comportamiento de TTL se explican en [Fundamentos de redes, parte 3](../../basics/06-network-fundamentals-part3.md), incluida [la estructura de un mensaje HTTP/1.1](../../basics/06-network-fundamentals-part3.md#http11-message-structure); el protocolo de enlace TLS, SNI y los puntos de terminación se explican en la [parte 2](../../basics/06-network-fundamentals-part2.md); y las funciones de CloudFront, ALB y ACM se describen en la [parte 4](../../basics/06-network-fundamentals-part4.md). La parte 3 trata el almacenamiento en caché de DNS, pero no el almacenamiento en caché de HTTP, por lo que la sección 6 define los términos de caché HTTP que necesita este capítulo. El enrutamiento Anycast con BGP se basa en el [cuaderno 02](02-routing-policy-convergence.md), y la conectividad privada detrás de un origen, en el [cuaderno 07](07-wan-hybrid-connectivity.md).

**Preparación:** una shell con `curl` y conexión a Internet. No se necesita una cuenta de AWS. Si creas por tu cuenta el diseño de referencia, incurrirás en costos por las solicitudes y la transferencia de datos de CloudFront, las rutas de invalidación que superen la asignación gratuita, las solicitudes de Origin Shield, las horas del balanceador de carga y las horas de instancia; **es responsabilidad del alumno asumir esos costos y realizar la limpieza**. No crees recursos fuera de una cuenta de laboratorio existente y aprobada.

## 1. Lee con una pregunta que responder

El temario del examen solo determina qué leer. Las cifras y los comportamientos provienen de los documentos oficiales de la primera columna.

| Lectura | Temario del examen relacionado | Pregunta que debes responder con tus propias palabras |
|---|---|---|
| [Cómo entrega contenido CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/HowCloudFrontWorks.html), [Origin Shield](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html) | ANS-C01, dominio 1: diseño de redes, tarea 1.1 (servicios de edge network) | ¿Qué solicitudes omiten la caché de edge regional y cuáles omiten Origin Shield? |
| [Comprender la clave de caché](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/understanding-the-cache-key.html), [Controlar las solicitudes al origen con una política](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/controlling-origin-requests.html) | ANS-C01, dominios 1 y 2 (implementación de redes) | ¿Qué debería recibir el origen que **no debe** formar parte de la clave de caché? |
| [Administrar cuánto tiempo permanece el contenido en la caché](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Expiration.html), [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111.html), [RFC 5861](https://www.rfc-editor.org/rfc/rfc5861.html) | ANS-C01, dominio 2; principios de protocolo | ¿Qué prevalece si no coinciden `s-maxage` del origen y el TTL máximo de la política de caché? |
| [Restringir el acceso con VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html), [Restringir el acceso a un origen de Amazon S3](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html) | ANS-C01, dominio 4: seguridad, cumplimiento y gobernanza de redes | ¿Qué impide que se acceda al origen por otra vía que no sea CloudFront? |
| [Ver las métricas de CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/viewing-cloudfront-metrics.html), [Campos de registros estándar](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logs-reference.html) | ANS-C01, dominio 3: administración y operación de redes | ¿Qué campo permite distinguir un hit en el POP de un hit en Origin Shield? |

Después de leer, dibuja el viewer, el POP, la caché de edge regional, Origin Shield (si se usa) y el origen, con **líneas de estilo distinto** para los **niveles de caché** y los **tramos de conexión**. Cada tramo tiene su propia conexión TCP o QUIC y su propia sesión TLS; por tanto, «HTTPS de extremo a extremo» es una afirmación sobre cada tramo, no sobre uno solo.

## 2. Para qué sirve una CDN

Una CDN cambia tres cosas, y un diseño debería indicar cuál de ellas se busca.

| Objetivo | Mecanismo | Límite que se debe indicar en el diseño |
|---|---|---|
| **Menor latencia (RTT)** | El protocolo de enlace TCP/QUIC y TLS del viewer termina en un POP cercano en vez de en un origen distante; un hit de caché elimina por completo el viaje de ida y vuelta al origen | Un miss sigue teniendo que recorrer la ruta del POP al origen. En la parte 2 se mostró que un protocolo de enlace TLS 1.3 completo cuesta aproximadamente 1 RTT; ahora ese RTT es el tramo corto del viewer al POP |
| **Descarga del origen** | Los hits nunca llegan al origen; las cachés de edge regionales, Origin Shield y la agrupación de solicitudes reducen los misses que sí llegan | La tasa de hits depende de la clave de caché y de los TTL que elijas (secciones 5 y 6), no de la CDN por sí sola |
| **Absorción de tráfico** | El tráfico llega a un edge distribuido de gran tamaño en vez de a un único origen | La absorción protege el origen solo si no se puede acceder a él por otra vía que no sea la CDN (sección 9). La defensa contra ataques volumétricos y de L7 es el tema del siguiente cuaderno: [seguridad de edge](./09-edge-security-waf-ddos.md) |

CloudFront dirige cada solicitud a la ubicación de edge que mejor pueda atenderla, normalmente la que tenga la menor latencia, y transporta el tráfico hacia el origen a través de la red de AWS.

## 3. Dirección de solicitudes: basada en DNS y Anycast

Algo debe decidir **con qué POP se comunica** un viewer. Hay dos métodos habituales.

| Método | Cómo se elige el POP | Conmutación por error y granularidad | Dónde aparece |
|---|---|---|---|
| **Basado en DNS** | El DNS autoritativo de la CDN responde al resolvedor del viewer con la dirección de un POP adecuado | Los cambios surten efecto cuando los resolvedores vuelven a consultar, sujetos a las respuestas almacenadas en caché (parte 3: reducir un TTL ahora no acorta una respuesta que ya está almacenada en caché). El servidor autoritativo ve la dirección del **resolvedor**, no la del viewer, a menos que el resolvedor transmita información de la subred del cliente ([RFC 7871](https://www.rfc-editor.org/rfc/rfc7871.html)) | Valor predeterminado de CloudFront: «DNS dirige la solicitud al POP de CloudFront (ubicación de edge) que mejor pueda atenderla» |
| **Anycast** | Muchos sitios anuncian el **mismo** prefijo mediante BGP; el enrutamiento habitual entrega cada paquete al anunciante topológicamente más cercano ([RFC 4786](https://www.rfc-editor.org/rfc/rfc4786.html)) | La conmutación por error se produce mediante la retirada de rutas BGP y la convergencia (cuaderno 02). La RFC 4786 advierte que la selección del nodo debe mantenerse estable durante más tiempo que una transacción, porque un cambio de ruta puede enviar el resto de una sesión a otro nodo | **Direcciones IP estáticas Anycast** de CloudFront: una lista opcional de direcciones IPv4 estáticas dedicadas (o direcciones IPv4 e IPv6), para incluirlas en listas de permitidos o para apuntar a un dominio apex con registros A; funciona con SNI |

**En la práctica:** con el direccionamiento mediante DNS, un viewer que esté detrás de un resolvedor distante puede terminar en un POP alejado del viewer. Con Anycast, «más cercano» significa la menor cantidad de saltos BGP o los más preferidos, no la menor latencia. Ninguno de los dos métodos garantiza que dos solicitudes consecutivas lleguen al mismo POP o al mismo servidor, algo importante para el ejercicio de la sección 11.

## 4. Jerarquía de caché: POP, caché de edge regional, Origin Shield y origen

**Cómo se atiende una solicitud GET:**

1. DNS dirige al viewer a un POP. Si el objeto está almacenado en caché y sigue siendo válido allí, el POP lo devuelve.
2. Si hay un miss en el POP, este **normalmente** consulta la **caché de edge regional** más cercana. Las cachés de edge regionales tienen una caché más grande que la de cada POP, por lo que los objetos que ya no son lo bastante populares como para seguir en un POP permanecen almacenados en caché aquí durante más tiempo.
3. Si hay un miss en la caché regional, CloudFront reenvía la solicitud al origen (a través de Origin Shield, si está habilitado). La respuesta vuelve por la caché de edge regional hasta el POP, y **ambos** guardan una copia. CloudFront empieza a reenviar la respuesta en cuanto llega el primer byte.

![Animación de MISS y luego HIT en la caché de CDN. ① El cliente A resuelve el nombre de la distribución; DNS responde con el POP de edge que tiene la latencia más baja, y A envía GET /img/logo.png. ② El POP de edge no tiene ningún objeto para esa clave de caché, así que se produce un MISS; consulta la caché de edge regional, que también tiene un miss. ③ El origen, un ALB interno al que se llega mediante un CloudFront VPC origin, devuelve 200 con Cache-Control: max-age=3600. ④ Al volver, la caché de edge regional y el POP guardan una copia cada uno, y el cliente A recibe x-cache: Miss from cloudfront. ⑤ El cliente B solicita el mismo objeto al mismo POP: se produce un HIT, el POP responde desde su caché con Age: 42 y x-cache: Hit from cloudfront, y ninguna solicitud llega al origen.](../../.gitbook/assets/en-networking-expert-08-cdn-edge-delivery-anim-0.svg)

**Solicitudes que omiten la caché de edge regional** (Guía para desarrolladores):

- Los métodos HTTP de proxy `PUT`, `POST`, `PATCH`, `OPTIONS` y `DELETE` van directamente del POP al origen.
- Las solicitudes dinámicas, según se determina en el momento de la solicitud, van directamente al origen.
- Si el origen es un bucket de S3 y la caché de edge regional óptima para la solicitud está en la misma Región que el bucket, el POP va directamente al bucket.

Las cachés de edge regionales tienen las mismas funciones que los POP: una invalidación elimina el objeto de ambos.

**Origin Shield** es una capa adicional opcional entre las cachés de edge regionales y el origen. Todas las solicitudes de todas las capas de caché de CloudFront al origen pasan por ella, de modo que cada objeto puede obtenerse con tan solo una solicitud al origen; las solicitudes realizadas en la misma Región que el origen la omiten. Elige la Región de Origin Shield que tenga la menor latencia respecto al origen (solo se ofrece donde CloudFront tiene una caché de edge regional). Se cobra por solicitud que llega a Origin Shield como capa **incremental**: las solicitudes dinámicas (`PUT`, `POST`, `PATCH`, `DELETE` y `GET`/`HEAD` con un TTL inferior a 3600 segundos o con el almacenamiento en caché deshabilitado) siempre cuentan, mientras que las solicitudes que se pueden almacenar en caché solo cuentan cuando llegan desde una caché de edge regional situada en otra Región. AWS indica que el contenido dinámico con proxy, la baja capacidad de almacenamiento en caché y el contenido solicitado con poca frecuencia no son buenos candidatos.

**Agrupación de solicitudes:** si llegan más solicitudes para la misma clave de caché mientras la primera sigue esperando al origen por un miss, CloudFront las pausa y las responde a todas con la primera respuesta. Solo se agrupan las solicitudes que tienen la misma clave de caché. En los registros, la primera aparece como `Miss` y las agrupadas como `Hit`.

## 5. Diseño de la clave de caché y tasa de hits

La **clave de caché** es el identificador único de un objeto en la caché. Se produce un hit cuando una solicitud genera la misma clave de caché que una solicitud anterior y el objeto está almacenado en caché y sigue siendo válido. La RFC 9111 define la clave mínima como el método de la solicitud y el URI de destino; `Vary` añade los encabezados de la solicitud.

**Valor predeterminado de CloudFront:** el nombre de dominio de la distribución y la ruta de la URL. Las cadenas de consulta, los encabezados y las cookies **no** forman parte de la clave de manera predeterminada. La Guía para desarrolladores muestra dos solicitudes a `/content/stories/example-story.html` con diferentes cadenas de consulta, `User-Agent`, `Referer` y la cookie `session_id`: la segunda sigue siendo un hit. Las respuestas a `OPTIONS` se almacenan en caché por separado de `GET` y `HEAD`.

**Dos políticas, dos funciones:**

| Política | Controla | Regla |
|---|---|---|
| **Política de caché** | Qué se incluye en la clave de caché, además de los TTL mínimo, predeterminado y máximo | Incluye un valor solo si cambia la respuesta |
| **Política de solicitud al origen** | Qué recibe el origen cuando hay un miss, **sin** añadirlo a la clave | Todo lo que está en la clave de caché se reenvía automáticamente; usa esta política para los valores que necesita el origen, pero que no deben crear divisiones en la caché (analítica, telemetría) |

Una solicitud al origen siempre incluye la ruta de la URL, cualquier cuerpo y los encabezados que CloudFront añade automáticamente, como `Host`, `User-Agent` y `X-Amz-Cf-Id`.

**Qué divide la clave y qué hacer en su lugar:**

| Candidato | Problema | Alternativa |
|---|---|---|
| `Accept-Language` | `en-US,en`, `en,en-US`, `en-US, en` y `en-US` significan inglés, pero crean objetos distintos | Incluye el idioma en la URL (`/en-US/...`) |
| `User-Agent` | Miles de variantes | Exclúyelo de la clave |
| Cookies de sesión | Son únicas por usuario, por lo que cada usuario obtiene una copia privada | Exclúyelas de la clave o marca la respuesta como no almacenable en caché |
| Cadenas de consulta que el origen ignora | Objetos duplicados | Exclúyelas o incluye solo los parámetros con nombre |

La **tasa de hits** es la proporción de solicitudes de viewers que son hits. Auméntala incluyendo solo los valores estrictamente necesarios en la clave, con TTL más largos cuando la frescura lo permita y con Origin Shield cuando los viewers estén repartidos entre varias Regiones.

## 6. TTL, Cache-Control e invalidación

**Términos de caché HTTP que se usan aquí** (RFC 9111): una respuesta almacenada es **fresca** hasta que transcurre su tiempo de vida de frescura; después queda **obsoleta**. Una caché compartida (una CDN) calcula el tiempo de vida usando primero `s-maxage`, luego `max-age` y, por último, `Expires` menos `Date`. Normalmente, para usar una respuesta obsoleta hay que **validarla** con el origen (una solicitud condicional que puede devolver `304 Not Modified`). El encabezado `Age` es el cálculo del emisor de los segundos transcurridos desde que la respuesta se generó o validó en el origen; si está presente, implica que el origen no generó la respuesta para esta solicitud. Una respuesta sigue siendo fresca mientras su tiempo de vida de frescura sea superior a su antigüedad actual, por lo que el tiempo restante es el tiempo de vida menos `Age`. `no-cache` significa que no se debe reutilizar una respuesta almacenada sin validarla correctamente; `no-store` significa que no se debe almacenar.

**Cómo combina CloudFront los encabezados del origen con los TTL de la política de caché:**

| El origen envía | TTL mínimo = 0 | TTL mínimo > 0 |
|---|---|---|
| `Cache-Control: max-age` | CloudFront almacena en caché durante el menor valor entre `max-age` y el TTL máximo | Se limita: los valores inferiores al TTL mínimo usan el mínimo; los valores superiores al máximo usan el máximo |
| `max-age` **y** `s-maxage` | CloudFront usa `s-maxage` (con límite del TTL máximo); los navegadores usan `max-age` | `s-maxage` queda limitado entre los TTL mínimo y máximo |
| Sin `max-age` | TTL predeterminado | El mayor valor entre el TTL mínimo y el predeterminado |
| `Expires` | Hasta esa fecha o hasta el TTL máximo, lo que ocurra primero | Se limita entre los TTL mínimo y máximo |
| `no-cache`, `no-store` o `private` | CloudFront y los navegadores respetan los encabezados | CloudFront almacena en caché de todos modos durante el **TTL mínimo** |

Otras reglas:

- Si están presentes tanto `max-age` como `Expires`, CloudFront solo usa `max-age`.
- Un viewer no puede forzar a CloudFront a volver al origen con `Cache-Control` o `Pragma` en un GET; CloudFront los ignora.
- Sin una política de caché (configuración heredada), el TTL predeterminado es de 24 horas.
- **Trampa:** si el TTL mínimo es superior a 0, una respuesta del origen que envíe `no-cache` se seguirá almacenando en caché durante el TTL mínimo. Si el origen deja de estar disponible más adelante y el TTL mínimo **o** el máximo es superior a 0, CloudFront sirve el objeto obtenido anteriormente, por lo que reducir solo el TTL mínimo no lo impide. Añade `Cache-Control: stale-if-error=0` a la respuesta del origen para que CloudFront devuelva un error en su lugar.

**Servir intencionadamente contenido obsoleto:** CloudFront admite las extensiones de [RFC 5861](https://www.rfc-editor.org/rfc/rfc5861.html).

- `max-age=3600, stale-while-revalidate=600`: después de una hora, CloudFront sirve la copia obsoleta durante un máximo de 10 minutos mientras obtiene otra actualizada en segundo plano.
- `max-age=3600, stale-if-error=86400`: si el origen no está disponible o devuelve un error 5xx después de una hora, CloudFront sigue sirviendo la copia obsoleta durante un máximo de 24 horas.
- En ambos casos, el contenido obsoleto solo se sirve durante el menor de los valores entre la directiva y el **TTL máximo**.

**Invalidación frente a nombres de archivo versionados:**

| | Invalidación | Nombres versionados (`app.3f9c.js`) |
|---|---|---|
| Efecto | Elimina el objeto de los POP y de las cachés de edge regionales; la siguiente solicitud va al origen | Una URL nueva es una nueva clave de caché; las versiones antigua y nueva coexisten |
| Cachés de navegador y proxies corporativos | No se ven afectadas: los usuarios pueden conservar la copia antigua hasta que venza allí | La página hace referencia al nombre nuevo, por lo que cada caché lo obtiene |
| Costo | Las primeras 1.000 rutas de invalidación al mes son gratuitas por cuenta; después se cobra por ruta. Una ruta comodín `*` cuenta como una ruta, independientemente de cuántos archivos elimine | No hay cargo por invalidación; aun así, pagas por transferir las nuevas versiones al edge |
| Cuotas de velocidad | 150 rutas o etiquetas por segundo y 1 invalidación con comodín por segundo (página de cuotas de la Guía para desarrolladores) | Ninguna |
| Reversión | Vuelve a invalidar | Haz que la página vuelva a apuntar al nombre anterior |

AWS recomienda nombres de archivo versionados para los archivos que se actualizan con frecuencia. Las preguntas frecuentes de CloudFront y un artículo del Centro de conocimiento todavía describen los límites antiguos de «en curso al mismo tiempo» (3.000 archivos individuales y 15 rutas con comodín por distribución); la página de cuotas de la Guía para desarrolladores es la fuente actual, así que consúltala el día que diseñes la solución.

## 7. TLS en el edge y hacia el origen

El tramo del viewer y el tramo del origen son dos sesiones TLS distintas (parte 2: terminar TLS no cifra el siguiente salto).

**Del viewer a CloudFront:**

- La política de protocolo del viewer puede permitir HTTP y HTTPS, redirigir HTTP a HTTPS o exigir solo HTTPS.
- Un certificado de ACM para una distribución de CloudFront se debe solicitar o importar en **US East (N. Virginia)**; CloudFront lo distribuye a sus ubicaciones.
- HTTP/2 requiere que el viewer admita TLS 1.2 o posterior y SNI; HTTP/3 requiere TLS 1.3 y SNI.

**De CloudFront al origen:**

- La política de protocolo del origen puede ser solo HTTP, solo HTTPS o coincidir con la del viewer (elige esta última únicamente cuando la política del viewer redirige a HTTPS o exige solo HTTPS).
- El certificado del origen debe coincidir con el nombre de dominio del origen en la distribución o, si lo reenvías, con el encabezado `Host`. CloudFront también envía ese nombre como SNI. Si el certificado no coincide, no procede de una CA de confianza, tiene una cadena incorrecta o ha caducado, CloudFront interrumpe la conexión y devuelve `502` al viewer.
- Para un origen ALB, el certificado del ALB se encuentra en **la Región del ALB**, aparte del certificado del viewer en us-east-1.
- Con un **VPC origin**, CloudFront llega al ALB interno mediante su ARN, no mediante una búsqueda DNS pública; el nombre de host que configuras se usa solo para SNI y para comprobar la coincidencia del certificado, así que no hace falta que ningún registro DNS público apunte al ALB interno (blog de AWS Networking, 2026).

**En la práctica:** registra, para cada tramo, el protocolo, el certificado y su Región, la versión TLS mínima y quién renueva el certificado. En una revisión de diseño, decir «HTTPS» significa que se han completado ambas filas.

### Actualización de diciembre de 2026: TLS mTLS del origen para WebSocket y gRPC, y detalles de TLS del viewer

**TLS mutuo del origen.** Con [TLS mTLS del origen](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-mtls-authentication.html), CloudFront presenta un certificado de cliente (importado en ACM) durante el protocolo de enlace TLS con el origen, y el origen lo valida con su propio almacén de confianza. CloudFront solo presenta el certificado; el origen es responsable de verificar su validez, caducidad y revocación (CRL u OCSP). Según el [anuncio del 18 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-cloudfront-origin-mtls-websockets-grpc/), el TLS mTLS del origen ahora también cubre el tráfico de **WebSocket y gRPC**, de modo que una verificación basada en certificados puede sustituir a los encabezados con secretos compartidos y las listas de permitidos de IP para HTTP, WebSocket y gRPC. No tiene un cargo adicional y funciona con los precios de pago por uso y los planes de tarifa plana Business y Premium.

Aplicación en el diseño de referencia de este capítulo: AWS indica que [no se puede usar TLS mTLS del origen con VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-enable-mtls-distributions.html) (ni en POP integrados ni con los disparadores de solicitud al origen y respuesta del origen de Lambda@Edge). Por tanto, en la ruta de referencia de CloudFront a un ALB interno a través de un VPC origin, el control sigue siendo el propio VPC origin: solo CloudFront puede llegar al ALB interno. Usa TLS mTLS del origen únicamente para orígenes personalizados a los que CloudFront llega por su propia ruta, como servidores locales o ajenos a AWS (el [anuncio del 18 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-cloudfront-origin-mtls-websockets-grpc/) también menciona los orígenes de ALB y API Gateway a los que se llega mediante sus propios endpoints; este curso no usa ningún ALB expuesto a Internet, por lo que esa opción no se aplica aquí). La página de VPC origins también sigue indicando que **gRPC no es compatible con VPC origins** (sección 9), así que gRPC con TLS mTLS del origen también corresponde a esos orígenes personalizados.

**Encabezado con detalles de TLS del viewer.** Según el [anuncio del 30 de octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-viewer-isp-post-quantum-visbility/), una política de solicitud al origen puede reenviar `CloudFront-Viewer-TLS-Details`, que describe el intercambio de claves, el esquema de firma y el tipo de clave pública de firma de cada conexión del viewer, para que el origen pueda medir cuántos viewers negocian realmente un intercambio de claves poscuántico. Esto solo aporta información sobre el **tramo del viewer**; el tramo del origen de la fila anterior es una sesión TLS distinta, con su propia negociación.

## 8. Aceleración dinámica, HTTP/2 y HTTP/3

No todo se puede almacenar en caché, pero una CDN también ayuda con el tráfico que no se puede almacenar en caché:

- **Protocolos de enlace breves con el viewer:** los protocolos de enlace TCP/QUIC y TLS se realizan con un POP cercano.
- **Conexiones persistentes con el origen:** después de una respuesta, CloudFront mantiene abierta la conexión con el origen durante varios segundos (el tiempo de espera de mantenimiento de conexión se puede configurar para orígenes personalizados y VPC) para que la siguiente solicitud no tenga que iniciar otro protocolo de enlace TCP y TLS.
- **Red de AWS:** el tráfico entre el edge y un origen en una Región de AWS permanece en la red de AWS.
- **Las solicitudes dinámicas omiten la caché de edge regional** (sección 4), por lo que no se ralentizan por una consulta adicional a la caché.

**Versiones de protocolo por tramo:**

| Tramo | Versiones | Notas |
|---|---|---|
| Viewer ↔ CloudFront | HTTP/1.0 y 1.1 están habilitados de manera predeterminada; HTTP/2 y HTTP/3 se pueden habilitar | HTTP/3 se ejecuta sobre QUIC mediante UDP, y CloudFront admite la migración de conexiones, para que el viewer pueda cambiar de red sin perder la conexión |
| CloudFront → origen personalizado o VPC | HTTP/1.1 de manera predeterminada; HTTP/2 cuando **Origin HTTP version** se configura en HTTP/2 (desde noviembre de 2026) | Con HTTP/1.1, la multiplexación HTTP/2 del lado del viewer no llega al origen, por lo que hay que planificar la capacidad de conexiones del origen; con HTTP/2, el origen gestiona menos conexiones y protocolos de enlace TLS |

HTTP/2 y HTTP/3 mantienen la semántica HTTP y cambian el enmarcado (parte 3), así que la clave de caché y el TTL se comportan igual con todas las versiones.

**HTTP/2 hacia el origen** (según el [anuncio del 23 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/01/amazon-cloudfront-http2-origins/) y [Origin HTTP version](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesOrigin.html#DownloadDistValuesOriginHttpVersion)): esto sustituye el comportamiento anterior en el que el tramo al origen admitía «solo HTTP/1.1». La configuración es `OriginHttpVersion` (`http1.1` o `http2`) en `CustomOriginConfig` y `VpcOriginConfig`; se elige por distribución, aunque varias distribuciones compartan un VPC origin. HTTP/1.1 sigue siendo el valor predeterminado, y una actualización que omita el campo vuelve a HTTP/1.1. CloudFront ofrece HTTP/2 únicamente a través de HTTPS con un protocolo SSL mínimo del origen de TLSv1.2 o posterior; usa HTTP/1.1 cuando el protocolo es solo HTTP, cuando una solicitud HTTP del viewer coincide con la opción «coincidir con el viewer», cuando el protocolo mínimo del origen es anterior a TLSv1.2 y, posiblemente, en comportamientos de caché con funciones de solicitud al origen o respuesta del origen de Lambda@Edge. Si un origen no acepta HTTP/2, se usa HTTP/1.1 automáticamente. WebSocket sobre HTTP/2 requiere compatibilidad con CONNECT extendido. No hay ningún cargo adicional.

## 9. Correspondencias de CloudFront y ruta del edge al origen

| Concepto | Función de CloudFront | Nota de diseño |
|---|---|---|
| Clave de caché y TTL | Política de caché | Valores mínimos en la clave; TTL por comportamiento |
| Reenviar sin dividir la caché | Política de solicitud al origen | Valores que necesita el origen, pero que no deben crear variantes en la caché |
| Comportamiento por ruta | Comportamientos de caché (patrones de ruta) | Por ejemplo, TTL largo con nombres versionados para `/assets/*` y almacenamiento en caché deshabilitado para `/api/*` |
| Origen privado de S3 | Control de acceso al origen (OAC) | Se recomienda frente al OAI heredado |
| Origen privado de ALB, NLB o EC2 | VPC origin | El diseño de referencia del curso que se muestra a continuación |
| Origen de Lambda Web Function (desde octubre de 2026) | OAC con tipo de origen `lambda` | Aquí solo se permite con `IamAuth`, OAC y una política limitada por `aws:SourceArn`; consulta la actualización al final de esta sección |

**OAC para S3:** CloudFront firma las solicitudes al origen y la política del bucket permite únicamente esa distribución. AWS recomienda OAC en vez de OAI porque es compatible con buckets de S3 de todas las Regiones (incluidas las Regiones de suscripción opcional lanzadas después de diciembre de 2022), SSE-KMS y solicitudes dinámicas (`PUT`, `DELETE`). Con OAC, la propiedad de objetos de S3 debe ser **Bucket owner enforced** (el valor predeterminado para los buckets nuevos). Un **endpoint de sitio web** de S3 es un origen personalizado y no puede usar OAC.

<a id="edge-origin-path"></a>

### Ruta del edge al origen: VPC origin a un ALB interno

**Diseño de referencia:** CloudFront → **VPC origin** → ALB **interno** en subredes privadas → grupo de destino. El origen no tiene dirección pública y CloudFront es el único punto de entrada. No coloques un balanceador de carga expuesto a Internet detrás de CloudFront ni añadas jamás una regla de entrada que permita un CIDR público al origen.

![Animación de la ruta del edge al origen. ① Un viewer envía un GET almacenable en caché, /menu.json, mediante HTTPS; TLS termina en el POP de edge y la solicitud no se encuentra ni en el POP ni en la caché de edge regional. ② CloudFront se conecta al origen a través del VPC origin: una ENI administrada por el servicio en una subred privada (por ejemplo, 10.0.11.25) abre la conexión al ALB interno (10.0.12.40). ③ El grupo de seguridad del ALB solo permite tráfico de CloudFront-VPCOrigins-Service-SG (o de la lista de prefijos administrada para el tráfico hacia el origen de CloudFront). ④ El listener del ALB reenvía al grupo de destino, cuyos destinos solo aceptan tráfico del grupo de seguridad del ALB. ⑤ Un cliente de Internet intenta llegar directamente al ALB y no lo consigue: un ALB interno solo tiene direcciones privadas, así que nada en Internet enruta tráfico hasta él y el intento nunca llega a la VPC. La VPC tiene una gateway de Internet conectada, pero no se utiliza para enrutar este tramo.](../../.gitbook/assets/en-networking-expert-08-cdn-edge-delivery-anim-1.svg)

**Requisitos de VPC origins** (Guía para desarrolladores):

- **Tipos de origen:** un ALB, un NLB o una instancia EC2 en una subred privada, completamente implementados y activos. Los Gateway Load Balancers no pueden ser orígenes, y un NLB debe tener un grupo de seguridad asociado. Al principio, los NLB con listeners TLS no podían ser orígenes, pero ahora son compatibles según el [anuncio del 10 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-cloudfront-vpc-origins-nlb-tls/); el NLB termina TLS y permanece en una subred privada.
- **VPC:** la VPC debe tener una **gateway de Internet conectada**; esto indica que la VPC puede recibir tráfico de Internet, pero **no se utiliza para enrutarlo** hacia el origen y no es necesario cambiar ninguna tabla de rutas.
- **Subred:** CloudFront crea una ENI administrada por el servicio en la subred privada, que necesita al menos una dirección IPv4 libre (y una dirección IPv6 para doble pila).
- **Grupo de seguridad:** el origen debe tener uno. Permite tráfico entrante de la **lista de prefijos administrada por CloudFront** (`com.amazonaws.global.cloudfront.origin-facing`, además de la lista IPv6 para doble pila), que se puede añadir de antemano, o del **`CloudFront-VPCOrigins-Service-SG`** administrado por el servicio, disponible después de crear el VPC origin y más restrictivo porque solo admite tus distribuciones. No edites ese grupo ni crees otro con ese prefijo de nombre.
- **No compatible:** gRPC, los disparadores de solicitud al origen y respuesta del origen de Lambda@Edge. Las reglas NACL de entrada no se evalúan para el tráfico de CloudFront al origen, pero las reglas NACL **de salida** sí se evalúan en la ruta de retorno y deben permitir los puertos TCP efímeros 1024–65535 hacia los rangos de tráfico hacia el origen de CloudFront.
- **Cuotas:** 25 VPC origins por cuenta (ajustable) y 50 distribuciones por VPC origin.

**Por qué no se puede acceder a un ALB interno por otra vía que no sea CloudFront:** los nodos de un balanceador de carga interno solo tienen direcciones IP privadas. Su nombre DNS se resuelve públicamente, pero resuelve a esas direcciones privadas, por lo que solo los clientes que tienen acceso a la VPC pueden llegar a él. Esta es una propiedad del enrutamiento, no un filtro, y sigue siendo válida aunque más adelante se flexibilice una regla de grupo de seguridad. Si el ALB procede de un Ingress de Kubernetes, el [AWS Load Balancer Controller](../03-aws-lb-controller.md) lo configura con `alb.ingress.kubernetes.io/scheme: internal`.

**Lista de prefijos o grupo de seguridad del servicio:** la lista de prefijos administrada contiene todos los servidores de CloudFront que se conectan a los orígenes, por lo que admite **cualquier** distribución; el grupo de servicio del VPC origin solo admite las tuyas. Como regla de entrada, la lista de prefijos cuenta con un peso de 55 reglas para la cuota de reglas del grupo de seguridad. [Seguridad de WAF, Edge y API](../../security/14-waf-edge-api-security.md) trata la ubicación de WAF y compara este diseño con el origen más débil de un ALB público (lista de prefijos más un encabezado secreto), que no se utiliza en el diseño de referencia del curso; el siguiente cuaderno, [seguridad de edge](./09-edge-security-waf-ddos.md), desarrolla la perspectiva de ataque a partir de esta ruta.

### Actualización de diciembre de 2026: orígenes de Lambda Web Function y llamadas de red de CloudFront Functions

**Lambda Web Functions como origen.** Según el [anuncio del 12 de octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-lambda-web-functions-origin/), una Lambda Web Function puede ser un origen de CloudFront (en todo el mundo, excepto en la Región de CloudFront de China, sin cargo adicional). Una Lambda Web Function tiene su propio endpoint HTTPS administrado por AWS, por lo que es el único tipo de origen de este capítulo que no está detrás de un VPC origin. El curso solo lo permite de la forma que exige la [guía de OAC](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-lambda-web.html):

- **Tipo de autenticación del endpoint `IamAuth`.** CloudFront firma cada solicitud (SigV4 para un endpoint regional terminado en `.lambda-web.<Region>.on.aws`, SigV4a para un endpoint global terminado en `.lambda-web.global.on.aws`), y el endpoint valida la firma. Un endpoint sin autenticación IAM no es un origen aceptable en este curso.
- **OAC** con tipo de origen `lambda` y comportamiento de firma `always-amz-auth` («Firmar siempre, conservar la autorización del viewer», el único comportamiento compatible con este tipo de origen).
- **Una política basada en recursos** que permite a `cloudfront.amazonaws.com` realizar la acción `lambda:InvokeWebFunctionEndpoint` sobre el ARN del endpoint, con una condición `StringEquals` en `aws:SourceArn` cuyo valor sea **el ARN de tu distribución**.
- Se mantiene la **autenticación a nivel de aplicación**: OAC transmite sin cambios las credenciales originales del viewer, y la política de caché debe incluir el encabezado `Authorization` si la función lo utiliza.

Otras restricciones de la misma guía: usa una política de solicitud al origen que excluya el encabezado `Host` del viewer (por ejemplo, `AllViewerExceptHostHeader`; de lo contrario, el endpoint devuelve 404); se rechazan los disparadores de solicitud al origen y respuesta del origen de Lambda@Edge para estos comportamientos de caché; y OAC no admite endpoints globales que incluyan Regiones de suscripción opcional (CloudFront no puede firmar para ellas y el origen devuelve 403).

**Llamadas de red de CloudFront Functions.** Según el [anuncio del 18 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/cloudfront-functions-network-calls/), las funciones de solicitud del viewer y respuesta del viewer (runtime de JavaScript 2.0) pueden llamar a `cf.fetch()` y leer la respuesta, o enviar un evento en segundo plano con `cf.beacon()`. Según la [página de ayuda para llamadas de red](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/helper-functions-network-calls.html):

- El destino debe ser un **origen ya configurado en la misma distribución**, identificado por su ID de origen; no se acepta una URL con un nombre de host. Por tanto, la llamada reutiliza la configuración de ese origen: firma OAC, ruta de VPC origin (para que una función pueda llegar a un servicio en una subred privada sin un endpoint público), encabezados de origen personalizados o TLS mTLS del origen en un origen personalizado.
- **Una llamada de red por invocación** (`fetch()` y `beacon()` cuentan en conjunto), y la llamada agota el tiempo de espera después de **1 segundo**, independientemente del tiempo de espera de respuesta del origen.
- No es compatible con distribuciones del plan gratuito de tarifa plana, distribuciones que usan **implementación continua**, distribuciones multiusuario ni sus tenants, ni en Connection Functions. Las llamadas deben realizarse dentro del controlador, no desde el ámbito global.
- No está disponible en `TestFunction` ni en la pestaña Test de la consola: allí la llamada genera un `TypeError`, así que debes incluirla en un bloque `try`/`catch` si el resto de la función debe seguir siendo comprobable.
- **AWS WAF no inspecciona las llamadas de red** (la web ACL evalúa las solicitudes del viewer, no las solicitudes que realiza la función), y **CloudFront no almacena en caché sus respuestas**: cada invocación que llega a la llamada realiza una.
- Precio: $0.10 por millón de llamadas, además de los cargos por invocación de la función; incluido en el plan Pro de tarifa plana y los superiores.

Consecuencia para el diseño: una comprobación de autorización en el edge que dependa de una llamada de red debe decidir qué ocurre cuando se produce un tiempo de espera o un error (el ejemplo de la guía falla de forma segura). Registra esa decisión junto al comportamiento de caché, porque el límite de 1 segundo forma parte de cada solicitud del viewer en la que se ejecuta. Como las distribuciones que usan implementación continua no admiten llamadas de red, una función que llame a `cf.fetch()` no se puede implementar mediante una distribución de ensayo, y el campo de registro `primary-distribution-id` de la sección 10 no se aplicará a ella; pruébala en una distribución no productiva aparte.

## 10. Observabilidad: qué demuestra cada señal

| Señal | Dónde | Qué indica |
|---|---|---|
| Encabezado de respuesta `x-cache` | Respuesta al viewer | `Hit from cloudfront`, `RefreshHit from cloudfront` (copia caducada validada de nuevo con el origen) o `Miss from cloudfront` |
| `Age` | Respuesta al viewer | Segundos desde que la copia se generó o se validó en el origen; en un hit, `Date` más `Age` da aproximadamente la hora actual |
| `x-amz-cf-pop` | Respuesta al viewer | El POP que respondió; compáralo entre solicitudes antes de sacar conclusiones de un segundo Miss |
| `Via` | Respuesta al viewer | Los intermediarios que gestionaron el mensaje ([RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html)); el identificador del servidor puede ser distinto entre dos solicitudes al mismo POP |
| `x-edge-result-type` | Registros estándar | `Hit`, `RefreshHit`, `Miss`, `LimitExceeded`, `CapacityExceeded`, `Error`, `Redirect`; WebSocket y gRPC siempre son `Miss` |
| `x-edge-detailed-result-type` | Registros estándar | El mismo valor que `x-edge-result-type`, salvo en los casos indicados; `OriginShieldHit` cuando Origin Shield atendió la solicitud (una solicitud dirigida a la caché de edge regional que actúa como Origin Shield se registra como `Hit`) |
| `time-to-first-byte` | Registros estándar | Segundos desde que se recibe la solicitud hasta que se escribe el primer byte, según la medición del servidor |
| Tasa de hits de caché, latencia del origen | Métricas adicionales de CloudWatch (de pago, hasta 8 por distribución, publicadas en us-east-1) | La tasa de hits solo cuenta las solicitudes que se pueden almacenar en caché (se excluyen `POST`, `PUT` y los errores); la latencia del origen es la latencia hasta el primer byte de las solicitudes atendidas por el origen |

**Por qué una segunda solicitud todavía puede ser un Miss** (Centro de conocimiento de AWS): cada ubicación de edge solo almacena en caché lo que ha recibido, así que una solicitud que llega a otro POP tiene un miss; un objeto solicitado con poca frecuencia puede expulsarse antes de que caduque; los encabezados, las cookies o las cadenas de consulta en la clave de caché dividen las solicitudes; y `Cache-Control` o `Expires` del origen pueden acortar su tiempo de vida.

### Actualización de diciembre de 2026: nuevos campos de registro estándar y encabezados del viewer

Según el [anuncio del 18 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/cloudfront-standard-logging-cmcd-fields/), los registros estándar (que se entregan a S3, CloudWatch Logs o Data Firehose) ahora ofrecen campos que antes solo estaban disponibles en los registros en tiempo real. La [página de registros estándar](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logging.html) los enumera:

| Campo | Qué añade a la tabla anterior |
|---|---|
| `s-ip` | La dirección IP del servidor de CloudFront que atendió la solicitud; es más preciso que `x-amz-cf-pop` cuando dos solicitudes a un mismo POP se comportan de manera distinta |
| `primary-distribution-id`, `primary-distribution-dns-name` | Con la implementación continua, indica qué distribución es la principal para poder separar el tráfico de ensayo del de producción |
| `x-edge-mqcs` | Media Quality Confidence Score (de 0 a 100) para los segmentos recuperados con encabezados CMSD desde MediaPackage v2 en un grupo de orígenes con MQAR habilitado |
| `cmcd-*` (por ejemplo, `cmcd-session-id`, `cmcd-buffer-length`, `cmcd-encoded-bitrate`) | Common Media Client Data (CTA-5004) que envía el reproductor de video, para poder relacionar los problemas de almacenamiento en búfer del viewer con los datos de entrega de CloudFront |

Se aplican los precios de los registros estándar. Según el [anuncio del 30 de octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-viewer-isp-post-quantum-visbility/), también se pueden reenviar al origen dos encabezados opcionales mediante una política de solicitud al origen: `CloudFront-Viewer-ISP` (el proveedor de servicios de Internet del viewer, para desglosar el tráfico y el rendimiento por red) y `CloudFront-Viewer-TLS-Details` (sección 7). Reenviar un encabezado mediante una política de solicitud al origen no lo añade a la clave de caché, por lo que no reduce la tasa de hits.

## 11. Ejercicio: interpreta un miss y un hit a partir de los encabezados de respuesta

Esta es una observación de solo lectura. Etiqueta los resultados como **observación de una distribución de terceros**: no puedes ver su política de caché, así que todas las conclusiones se infieren a partir de los encabezados.

**Elige un objetivo:** cualquier recurso estático público (una imagen o un archivo CSS o JavaScript) cuya respuesta incluya `x-cache: ... from cloudfront` y `x-amz-cf-pop`. No des por sentado que un sitio determinado se comporta de cierta manera; comprueba primero los encabezados. Si tienes tu propia distribución aprobada, úsala, ya que podrás compararla con su política conocida.

```bash
URL='https://<cloudfront-served-host>/<path-to-static-asset>'
curl -sI "$URL" | grep -iE '^(HTTP|date|age|cache-control|x-cache|via|x-amz-cf-pop)'
sleep 5
curl -sI "$URL" | grep -iE '^(HTTP|date|age|cache-control|x-cache|via|x-amz-cf-pop)'
```

`curl -I` envía `HEAD`. La Guía para desarrolladores indica que solo las respuestas `OPTIONS` se almacenan en caché por separado de `GET` y `HEAD`, así que los encabezados describen el mismo objeto almacenado en caché que usaría un `GET`. Para repetir la prueba con un `GET` real que descarte el cuerpo, usa `curl -s -o /dev/null -D - "$URL"`.

**Salida ilustrativa** (solo a modo de ejemplo; no se capturó de un sitio concreto y los valores serán distintos):

```text
HTTP/2 200
date: Thu, 19 Nov 2026 09:00:00 GMT
cache-control: max-age=86400
x-cache: Miss from cloudfront
via: 1.1 <edge-server-id-1>.cloudfront.net (CloudFront)
x-amz-cf-pop: <POP-code>

HTTP/2 200
date: Thu, 19 Nov 2026 09:00:00 GMT
cache-control: max-age=86400
x-cache: Hit from cloudfront
via: 1.1 <edge-server-id-2>.cloudfront.net (CloudFront)
x-amz-cf-pop: <POP-code>
age: 5
```

**Reglas de interpretación:**

| Lo que ves | Conclusión | Qué comprobar a continuación |
|---|---|---|
| Miss y luego Hit, con el mismo `x-amz-cf-pop` | La primera solicitud llenó la caché de este POP (o una caché regional que luego consultó); la segunda se atendió sin llegar al origen | `age` es aproximadamente el intervalo entre solicitudes; `date` no cambia |
| Hit en la **primera** solicitud | Otro viewer ya había llenado la caché | `date` + `age` ≈ ahora; si `age` está cerca de `max-age`, pronto caducará |
| Miss y luego Miss | Otro POP, una expulsión de la caché, una clave de caché que incluye algún valor distinto o una respuesta que no se puede almacenar en caché | Compara `x-amz-cf-pop`; comprueba si `cache-control` contiene `no-store`, `private` o `max-age=0` |
| `RefreshHit` | La copia había caducado y se volvió a validar con el origen | Cabe esperar que `age` vuelva a empezar cerca de 0 |
| Cambia el identificador del servidor de `via`, pero el POP es el mismo | Respondió otro servidor del mismo POP; aun así, se encontró el objeto almacenado en caché | No hay nada que corregir |

**Tareas:**

1. Ejecuta las dos solicitudes y registra `x-amz-cf-pop`, `x-cache`, `age`, `date` y `cache-control` para cada una.
2. Calcula `date` + `age` y compáralo con tu reloj. Explica la diferencia.
3. A partir de `cache-control`, indica durante cuánto tiempo puede una caché compartida tratar la copia como fresca y qué valor (`s-maxage` o `max-age`) usaría una CDN. Indica cómo podrían cambiarlo los TTL mínimo y máximo de la distribución, con referencia a la tabla de la sección 6.
4. Si la primera solicitud ya era un Hit, explica por qué. Una cadena de consulta para evitar la caché no fuerza un Miss de forma fiable: cuando la política de caché deja fuera las cadenas de consulta (valor predeterminado de CloudFront), `?x=1` devuelve el mismo objeto almacenado en caché. Si lo pruebas, envía como máximo una solicitud de este tipo al sitio de otra persona y explica el resultado mediante la clave de caché.
5. **Parte de diseño (revisión teórica):** para un sitio con `/assets/*` (nombres de archivo versionados), `/index.html` y `/api/*`, escribe la tabla de comportamientos de caché: contenido de la clave de caché, TTL, política de solicitud al origen, plan de invalidación y si Origin Shield merece su costo por solicitud. Después, dibuja la ruta al origen siguiendo la sección 9 y enumera sus reglas de grupo de seguridad.

**Criterios de revisión:**

- Cada conclusión cita un encabezado y una regla de las secciones 4–6 o 10.
- No se indica que hay «un fallo del almacenamiento en caché» después de un segundo Miss sin antes comparar los códigos de POP.
- La parte de diseño no incluye ningún balanceador de carga expuesto a Internet ni ningún CIDR público en una regla de entrada; además, `/api/*` no almacena nada en caché o tiene una clave de caché que incluye todos los valores que cambian la respuesta.

## 12. Observación de fallos y recuperación

Usa esta tabla para decidir **qué evidencia bastaría para confirmar cada veredicto**. Si más adelante reproduces un escenario en un entorno existente y aprobado, recopila esa evidencia.

| Fallo | Comportamiento esperado | Evidencia | Qué no demuestra por sí sola esa evidencia |
|---|---|---|---|
| Origen caído, objeto todavía fresco | Los hits continúan; los misses fallan | `x-cache: Hit` con `age` creciente; resultados `Error` en los registros para los misses | Que todos los objetos estén almacenados en caché |
| Origen caído, objeto obsoleto, `stale-if-error` configurado | Se sirve la copia obsoleta hasta el menor de los valores entre la directiva y el TTL máximo | `age` superior a `max-age`; errores del origen en los registros | Cuánto duró la interrupción |
| Origen caído, TTL mínimo o máximo > 0, `no-cache` sin `stale-if-error=0` | Se puede servir una copia obtenida anteriormente (trampa de la sección 6) | Respuestas en las que esperabas errores | Que esto sea aceptable para ese contenido |
| Aumenta la clave de caché (se añade un encabezado o una cookie) | Baja la tasa de hits y aumentan la latencia y la carga del origen | Tasa de hits de caché de CloudWatch, cantidad de solicitudes al origen | Qué valor dividió la clave (compara las políticas) |
| Certificado del origen no coincide o ha caducado | `502` para los viewers en los misses | `502` del viewer; errores TLS del origen | Si los hits se vieron afectados (no se vieron) |
| Se cambia el grupo de seguridad y se elimina el origen de tráfico de CloudFront | Los misses no pueden conectarse; los hits continúan | `504` en los misses (un cortafuegos del origen o una regla de seguridad que bloquea el tráfico de CloudFront devuelve 504); historial de reglas del grupo de seguridad | Que el ALB interno haya pasado a ser accesible desde Internet (no puede: no tiene dirección pública) |
| Una invalidación corrige una implementación incorrecta | Los edges vuelven a obtener el objeto; los navegadores y proxies pueden conservar la copia antigua | Estado de la invalidación; `x-cache: Miss` y luego `Hit` | Que se hayan actualizado los navegadores de los usuarios (solo lo hacen los nombres versionados) |

**La recuperación genera una carga.** Después de una invalidación o de una interrupción del origen, muchos POP tienen un miss a la vez. Las cachés de edge regionales, Origin Shield y la agrupación de solicitudes reducen la cantidad de solicitudes al origen, pero debes planificar la capacidad del origen para volver a llenar las cachés. Que no se hayan observado errores solo significa que el muestreo no detectó ninguno.

## 13. Entregables y criterios de finalización

| Entregable | Se considera terminado cuando |
|---|---|
| Diagrama de rutas | Se han dibujado el viewer, el POP, la caché de edge regional, Origin Shield (si se usa) y el origen, diferenciando los niveles de caché y los tramos de conexión, y se han marcado las solicitudes que omiten la caché de edge regional |
| Observación de encabezados | Se han registrado dos solicitudes con el POP, `x-cache`, `age`, `date` y `cache-control`, y cada conclusión está relacionada con una regla |
| Tabla de comportamientos de caché | Se han indicado la clave de caché, los TTL, la política de solicitud al origen y el plan de invalidación o versionado para cada ruta, y se ha justificado la decisión sobre Origin Shield |
| Ruta al origen y reglas | Se ha indicado la ruta desde el VPC origin hasta un ALB interno, el origen de la regla del grupo de seguridad (grupo de servicio o lista de prefijos) y la tabla TLS por tramo |
| Tabla de fallos | Cada fila tiene el comportamiento esperado, la evidencia y sus límites |

Has terminado cuando puedas explicar, con fuentes, cómo se dirige una solicitud a un POP, qué nivel la atiende y por qué, cómo determinan la clave de caché y las reglas de TTL la tasa de hits, en qué se diferencian la invalidación y los nombres versionados, y por qué no se puede acceder al origen por otra vía que no sea CloudFront. Continúa con el siguiente cuaderno, [seguridad de edge](./09-edge-security-waf-ddos.md), para estudiar el lado del ataque de la misma ruta; repasa la ubicación de WAF en [Seguridad de WAF, Edge y API](../../security/14-waf-edge-api-security.md) y responde el [cuestionario](../../quizzes/networking/expert/08-cdn-edge-delivery-quiz.md).

## Referencias

Guía para desarrolladores de Amazon CloudFront

- [¿Qué es Amazon CloudFront?](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Introduction.html) (enrutamiento de menor latencia, red de AWS)
- [Cómo entrega contenido CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/HowCloudFrontWorks.html) (enrutamiento por DNS al POP, cachés de edge regionales y solicitudes que las omiten)
- [Usar Amazon CloudFront Origin Shield](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html) (cuándo se omite, Regiones, base del costo, `OriginShieldHit`)
- [Comprender la clave de caché](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/understanding-the-cache-key.html), [Controlar las solicitudes al origen con una política](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/controlling-origin-requests.html)
- [Administrar cuánto tiempo permanece el contenido en la caché (caducidad)](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Expiration.html) (tabla de TTL, `stale-while-revalidate`, `stale-if-error`, advertencia sobre el TTL mínimo)
- [Invalidar archivos para eliminar contenido](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Invalidation.html), [Pagar por la invalidación de archivos](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/PayingForInvalidation.html)
- [Cuotas](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cloudfront-limits.html) (tasas de invalidación, VPC origins, controles de acceso al origen)
- [Comportamiento de solicitudes y respuestas para orígenes personalizados](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/RequestAndResponseBehaviorCustomOrigin.html) (conexiones persistentes, agrupación de solicitudes, `Via`, protocolo del origen; la afirmación de que solo se admite HTTP/1.1 es anterior a la configuración Origin HTTP version de noviembre de 2026)
- [Referencia de la configuración de la distribución](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesGeneral.html) (versiones HTTP compatibles, requisitos de HTTP/2 y HTTP/3)
- [Exigir HTTPS entre CloudFront y tu origen personalizado](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-https-cloudfront-to-custom-origin.html) (política de protocolo del origen, nombres del certificado del origen)
- [Restringir el acceso a un origen de Amazon S3](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html) (OAC)
- [Restringir el acceso con VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) (requisitos, grupos de seguridad, restricciones)
- [Configuración del origen: Origin HTTP version](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesOrigin.html#DownloadDistValuesOriginHttpVersion) (`OriginHttpVersion`, casos en que se recurre a HTTP/1.1)
- [TLS mutuo del origen con CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-mtls-authentication.html), [Habilitar TLS mutuo del origen](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-enable-mtls-distributions.html) (no se puede usar con VPC origins)
- [Restringir el acceso a un origen de AWS Lambda Web Function](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-lambda-web.html) (`IamAuth`, OAC, política `aws:SourceArn`)
- [Métodos auxiliares para llamadas de red](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/helper-functions-network-calls.html) (`cf.fetch()`, `cf.beacon()`, una llamada por invocación, tiempo de espera de 1 segundo)
- [Registro estándar](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logging.html) (`s-ip`, campos de implementación continua, `x-edge-mqcs`, campos CMCD), [Añadir encabezados de solicitud de CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/adding-cloudfront-headers.html)
- [Ubicaciones y rangos de direcciones IP de los servidores de edge de CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/LocationsOfEdgeServers.html) (lista de prefijos administrada)
- [Solicitar direcciones IP estáticas Anycast](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/request-static-ips.html)
- [Ver métricas de CloudFront y de las funciones de edge](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/viewing-cloudfront-metrics.html) (tasa de hits de caché, latencia del origen), [Campos de los archivos de registro estándar](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logs-reference.html)
- [Restringir el acceso a los Application Load Balancers](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/restrict-access-to-load-balancer.html) (Región del certificado del ALB frente al certificado del viewer de us-east-1)
- [Código de estado HTTP 504 (tiempo de espera agotado en la gateway)](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/http-504-gateway-timeout.html) (cortafuegos del origen que bloquea CloudFront)

Otras fuentes de AWS

- [Cómo funciona Elastic Load Balancing](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html) (esquema del balanceador de carga interno)
- [Informe técnico de AWS: configuración de HTTPS del origen](https://docs.aws.amazon.com/whitepapers/latest/secure-content-delivery-amazon-cloudfront/origin-https-configuration.html) (condiciones del certificado del origen, SNI, `502`)
- [Centro de conocimiento de AWS: ¿Qué protocolos admite CloudFront?](https://repost.aws/knowledge-center/cloudfront-supported-protocols) (HTTP/1.0 y 1.1 habilitados de manera predeterminada; la afirmación sobre HTTP/1.1 hacia el origen es anterior a la configuración Origin HTTP version)
- [Centro de conocimiento de AWS: X-Cache: Miss from CloudFront](https://repost.aws/knowledge-center/cloudfront-x-cachemiss-error), [Almacenamiento en caché de objetos personalizados y encabezados del origen](https://repost.aws/knowledge-center/cloudfront-custom-object-caching) (valores de `x-cache`, `x-amz-cf-pop`)
- [Centro de conocimiento de AWS: Asociar un certificado en US East (N. Virginia)](https://repost.aws/knowledge-center/migrate-ssl-cert-us-east)
- [Preguntas frecuentes de Amazon CloudFront](https://aws.amazon.com/cloudfront/faqs/) (límites anteriores de invalidaciones simultáneas), [Precios de Amazon CloudFront](https://aws.amazon.com/cloudfront/pricing/)
- [Blog de AWS Networking: agente privado de IA mediante CloudFront VPC Origins](https://aws.amazon.com/blogs/networking-and-content-delivery/private-ai-agent-with-websocket-streaming-over-cloudfront-vpc-origins-and-the-next-generation-of-opensearch-serverless-for-knowledge-retrieval/) (enrutamiento de VPC origin por ARN, certificado del origen)
- [Blog de AWS Networking: lista de prefijos administrada para CloudFront](https://aws.amazon.com/blogs/networking-and-content-delivery/limit-access-to-your-origins-using-the-aws-managed-prefix-list-for-amazon-cloudfront/) (peso de regla 55)

Estándares

- [RFC 9111: almacenamiento en caché HTTP](https://www.rfc-editor.org/rfc/rfc9111.html) (clave de caché, frescura, `Age`, `no-cache`, `s-maxage`)
- [RFC 5861: extensiones de HTTP Cache-Control para contenido obsoleto](https://www.rfc-editor.org/rfc/rfc5861.html)
- [RFC 9110: semántica HTTP](https://www.rfc-editor.org/rfc/rfc9110.html) (`Via`)
- [RFC 4786: funcionamiento de servicios Anycast](https://www.rfc-editor.org/rfc/rfc4786.html), [RFC 7871: subred del cliente en consultas DNS](https://www.rfc-editor.org/rfc/rfc7871.html)
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) (direcciones de ejemplo)

Temario del examen (usado únicamente para elegir los temas)

- [Guía del examen AWS Certified Advanced Networking - Specialty (ANS-C01)](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01.html)
