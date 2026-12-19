# 11. Ingeniería de reglas WAF: anatomía de las reglas, OWASP CRS y ajuste de AWS WAF

> **Última actualización**: 15 de diciembre de 2026
> **Límites del laboratorio**: Solo ejercicio de escritorio. Leerás un extracto ficticio de registros y escribirás exclusiones, reglas y casos de prueba en papel; este cuaderno no crea ninguna ACL web, grupo de reglas, motor WAF, balanceador de carga ni objeto de Kubernetes, y no envía solicitudes, pruebas ni tráfico de ataque a ningún sistema.
> **Estado de verificación**: Se comprobaron la documentación de OWASP CRS (puntuación de anomalías, niveles de paranoia, falsos positivos y ajuste, ID de reglas, complementos, integración con motores y pruebas); los archivos del repositorio de CRS `crs-setup.conf.example`, `REQUEST-942-APPLICATION-ATTACK-SQLI.conf`, `REQUEST-949-BLOCKING-EVALUATION.conf`, `REQUEST-901-INITIALIZATION.conf` y una prueba de regresión (consultados en la etiqueta de lanzamiento `v4.31.0`, la versión más reciente publicada en GitHub, publicada el 23 de noviembre de 2026; las reglas citadas no han cambiado en `main`, que se identifica como `4.32.0-dev`. La página de instalación de CRS todavía menciona v4.25.0; la serie 4.25.x, ahora en v4.25.2, es la serie LTS); el archivo README de go-ftw; la documentación de SecLang y el código fuente del procesador de cuerpos JSON de Coraza; las páginas wiki del manual de referencia de ModSecurity v2 y v3 (marcadas como obsoletas por el proyecto) y `modsecurity.conf-recommended`; la Guía para desarrolladores de AWS WAF (incluidas las páginas del 29 de julio de 2026 sobre transformaciones de texto y de análisis previo, la página de interpolación dinámica de etiquetas y la página de la versión `LATEST`); y la Referencia de la API de AWS WAF. Los nombres de los diez tipos de transformación de texto del 29 de julio de 2026 provienen de la [página `TextTransformation` de la Referencia de la API de AWS WAF](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html), que enumera todos los valores válidos de `Type`; el anuncio y el historial de documentos de la guía solo indican la cantidad y algunos nombres. El modelo `wafv2` del SDK de AWS para Python (botocore) confirma la división: su enumeración `TextTransformationType` tiene 21 valores en la versión 1.42.97 y 31 en la 1.43.126. **No verificado:** qué motor de detección usa AWS WAF para las instrucciones de inyección SQL y XSS (AWS no lo especifica), si la frase de búsqueda del ejercicio realmente activa libinjection o la regla de AWS (es un hecho del escenario), cómo ModSecurity nombra los argumentos JSON (los nombres mostrados provienen del código fuente de Coraza) y si una transformación de texto `NONE` suma WCUs. No se implementó ninguna regla ni se envió ninguna solicitud; todas las líneas de registro de este cuaderno son ficticias.

Después de completar este cuaderno, deberías poder leer cualquier regla WAF como cuatro decisiones (dónde buscar, cómo normalizar, cómo buscar coincidencias y qué hacer), escribir y leer una regla SecLang pequeña, explicar cómo OWASP Core Rule Set (CRS) convierte muchas señales débiles en una sola decisión de bloqueo, expresar la misma intención con instrucciones y etiquetas de AWS WAF, y eliminar un falso positivo con la exclusión más acotada posible y una prueba de regresión que demuestre que no abriste una brecha.

**Lo que ya cubren los dos capítulos anteriores (no se repite aquí):**

- [Cuaderno 09](./09-edge-security-waf-ddos.md): capas de amenazas y dónde se detiene cada ataque, la correspondencia de OWASP Top 10 2021 con los grupos de reglas administradas, el modelo de AWS WAF (ACL web, ámbito, prioridad, acciones, reglas basadas en tasa, etiquetas, los dos conmutadores de anulación, WCU y propagación), Shield Standard y Advanced, ocultación del origen, señales de registro y un plan de reglas en modo de recuento con un criterio de reversión.
- [Seguridad de WAF, perímetro y API](../../security/14-waf-edge-api-security.md): WAF frente a NGFW y autorización de aplicaciones, opciones de protección del origen, orden de reglas y acciones de terminación, límites del cuerpo de las solicitudes y de tamaño excesivo, IP de cliente y reglas basadas en tasa, campos de registro y política de fallos, y despliegue seguro con una regla canario.

**Lo que añade este cuaderno:** anatomía de las reglas, componentes de las solicitudes y transformaciones de texto, operadores y bibliotecas de detección, sintaxis y fases de SecLang, puntuación de anomalías y niveles de paranoia de CRS, exclusiones de reglas de CRS, tipos de instrucciones de AWS WAF, instrucciones de reducción de ámbito y etiquetas como herramientas de composición, anulaciones y versiones de grupos de reglas administradas, planificación de WCU, correspondencia de CRS con AWS WAF y sus límites, método para ajustar falsos positivos y pruebas de regresión de reglas.

Material relacionado: el balanceador de carga administrado de Envoy, que AWS WAF también puede proteger, está en [Balanceo de carga elástico para Envoy](../08-elb-for-envoy.md), y los aspectos internos de la conmutación L3/L4 y del balanceo de carga de servidores están en el [cuaderno 10](./10-l3-l4-switching-load-balancing.md). La ruta de referencia del perímetro (CloudFront, origen de VPC, ALB **interno**) está en el [cuaderno 08](./08-cdn-edge-delivery.md#edge-origin-path); nada de este capítulo la modifica.

**Preparación:** un editor de texto y la documentación enlazada a continuación. No se necesita una cuenta de AWS, un motor WAF ni un servidor de pruebas. Si más adelante implementas algo de esto, el costo, la limpieza y la aprobación de un plan de pruebas corren por cuenta del alumno, y las pruebas de regresión que contengan cadenas de ataque solo se ejecutan en una instancia de pruebas aislada que te pertenezca.

## 1. Lee con una pregunta que responder

El alcance del examen solo determina qué leer. Las cifras y el comportamiento provienen de las páginas oficiales de la primera columna.

| Lectura | Tema del examen al que corresponde | Pregunta que debes responder con tus propias palabras |
|---|---|---|
| [CRS: puntuación de anomalías](https://coreruleset.org/docs/2-how-crs-works/2-1-anomaly_scoring/index.html), [CRS: niveles de paranoia](https://coreruleset.org/docs/2-how-crs-works/2-2-paranoia_levels/index.html) | ANS-C01 Dominio 4, Tarea 4.1 (amenazas comunes y estrategias de mitigación) | ¿Por qué una regla de detección de CRS cuya acción es `block` no bloquea por sí sola la solicitud? |
| [CRS: falsos positivos y ajuste](https://coreruleset.org/docs/2-how-crs-works/2-3-false-positives-and-tuning/index.html) | Dominio 4, Tarea 4.1 | ¿Cuál de los cuatro tipos de exclusión elimina menos protección y en qué archivo se coloca? |
| [Coraza: acciones de SecLang](https://coraza.io/docs/seclang/actions/), [Coraza: transformaciones](https://coraza.io/docs/seclang/transformations/), [Coraza: flujo de ejecución](https://coraza.io/docs/seclang/execution-flow/) | Dominio 4, Tarea 4.1 | ¿Por qué el orden de las transformaciones `t:` cambia lo que puede detectar una regla? |
| [AWS WAF: transformaciones de texto](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-transformation.html), [Instrucción de regla de ataque de inyección SQL](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-sqli-match.html), [Instrucciones de reducción de ámbito](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-scope-down-statements.html) | Dominio 4, Tarea 4.1 | ¿Qué hace una instrucción de reducción de ámbito de un grupo de reglas administradas con una solicitud que no coincide con ella? |
| [AWS WAF: supervisión y ajuste](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html), [Grupos de reglas administradas con versiones](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning.html) | Dominio 4, Tarea 4.2 (supervisión, registro, auditoría) | ¿Qué mitigación de falsos positivos mantiene la regla administrada en ejecución y conserva su etiqueta para las reglas posteriores? |

Después de leer, toma una regla que ya ejecutes (de cualquier motor) y escribe en una línea cada una de sus cuatro decisiones de la sección 2. Si no puedes nombrar la cadena de transformaciones, no puedes decir qué se le escapa a la regla.

<a id="rule-anatomy"></a>

## 2. Anatomía de una regla WAF

Todas las reglas WAF, en todos los productos, toman cuatro decisiones. Escribirlas por separado es la forma más rápida de encontrar tanto evasiones como falsos positivos.

```mermaid
flowchart LR
    R["HTTP request"] --> C["1. Component<br/>where to look"]
    C --> T["2. Transformations<br/>how to normalise"]
    T --> O["3. Operator<br/>how to match"]
    O --> A["4. Action<br/>what to do, log, label"]
```

**1. Componente de la solicitud (dónde buscar).** La regla inspecciona una parte de la solicitud: la ruta URI, la cadena de consulta o argumentos individuales de la consulta, un encabezado con nombre o todos los encabezados, cookies, el cuerpo sin procesar o el cuerpo analizado como JSON (o campos de formulario o XML). La elección determina tanto la cobertura como el costo. Una regla sobre `ARGS` (todos los argumentos) en SecLang, o `AllQueryArguments` en AWS WAF, ve todos los argumentos, pero cuesta más y produce más falsos positivos que una regla sobre un argumento con nombre. Una regla del cuerpo solo ve lo que reenvía el motor: AWS WAF inspecciona el cuerpo únicamente hasta el límite del tipo de recurso ([sección 4 de security/14](../../security/14-waf-edge-api-security.md)), y los campos JSON solo existen si el motor analizó el cuerpo como JSON (sección 3).

**2. Transformaciones (cómo normalizar).** Los atacantes codifican las cargas para que no coincidan con un patrón literal, aunque la aplicación las decodifique. Las transformaciones revierten esa codificación antes de buscar coincidencias:

| Propósito | SecLang (`t:`) | AWS WAF (`Type`) |
|---|---|---|
| Decodificación porcentual | `urlDecode`, `urlDecodeUni` | `URL_DECODE`, `URL_DECODE_UNI` |
| Conversión de mayúsculas y minúsculas | `lowercase`, `uppercase` | `LOWERCASE`, `UPPERCASE` |
| Entidades HTML (`&lt;`, `&#x3c;`) | `htmlEntityDecode` | `HTML_ENTITY_DECODE` |
| Secuencias de espacios en blanco a un espacio | `compressWhitespace` | `COMPRESS_WHITE_SPACE` |
| Eliminar todos los espacios en blanco o recortar los extremos | `removeWhitespace`, `trim`, `trimLeft`, `trimRight` | `REMOVE_WHITESPACE`, `TRIM`, `TRIM_LEFT`, `TRIM_RIGHT` |
| Bytes nulos | `removeNulls` | `REMOVE_NULLS` |
| Base64 | `base64Decode` | `BASE64_DECODE`, `BASE64_DECODE_EXT` |
| Ofuscación de línea de comandos | `cmdLine` | `CMD_LINE`, `CMD_LINE_UNIX`, `CMD_LINE_WIN` |
| Escapes de JavaScript | `jsDecode` | `JS_DECODE`, `JS_DECODE_EXT` |
| Secuencias de comentarios (`/* */`, `--`, `#`) | `replaceComments`, `removeCommentsChar` | `REPLACE_COMMENTS`, `REMOVE_COMMENTS_CHAR` |
| Hash del valor | `md5`, `sha1` | `MD5`, `SHA256` |
| Normalización de rutas (`/a/./b/../c`) | `normalizePath` | `NORMALIZE_PATH`, `NORMALIZE_PATH_WIN` |
| Sin transformación | `t:none` (borra las transformaciones heredadas) | `NONE` |

Según el [anuncio del 29 de julio de 2026](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-waf/), AWS WAF añadió diez transformaciones de texto, entre ellas Uppercase, Trim, Remove Whitespace y SHA256, además de decodificación de línea de comandos y de JavaScript adaptada al sistema operativo; cada una cuesta 10 WCU, como cualquier otra transformación de texto. En la API son `UPPERCASE`, `TRIM`, `TRIM_LEFT`, `TRIM_RIGHT`, `REMOVE_WHITESPACE`, `REMOVE_COMMENTS_CHAR`, `SHA256`, `CMD_LINE_UNIX`, `CMD_LINE_WIN` y `JS_DECODE_EXT` (todas aparecen como valores válidos de `Type` en la [Referencia de la API](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html); el modelo `wafv2` del SDK de AWS en botocore 1.43.126 incluye estas diez y la versión 1.42.97 no, lo que concuerda con la cantidad y los ejemplos mencionados en el anuncio). Las variantes no son intercambiables:

- **Línea de comandos.** `CMD_LINE` elimina por igual `\`, `"`, `'` y `^`. `CMD_LINE_UNIX` elimina `\`, `"` y `'`, pero conserva `^` y también recorta los extremos. `CMD_LINE_WIN` elimina `"`, `'`, `^` y la tilde invertida, elimina como una unidad las continuaciones de línea con acento circunflejo y conserva las barras invertidas individuales, por lo que `c:\windows\system32\cmd.exe` permanece intacto. Elige la variante correspondiente al shell que ejecutaría el comando.
- **JavaScript.** `JS_DECODE_EXT` decodifica `\\`, `\/`, `\'` y `\"`, pero conserva los escapes no reconocidos como `\d` o `\w`, por lo que las rutas de Windows como `\windows` no se modifican.
- **Hashes.** Coraza ofrece `md5` y `sha1`, no SHA-256, así que una regla SecLang que compara un valor con hash no se puede migrar sin cambios a `SHA256`, ni viceversa.

**El orden importa.** Coraza aplica las transformaciones «en el orden en que aparecen en la regla» y advierte que hacerlas en otro orden «permitiría a un atacante hábil evadir la detección». AWS WAF las aplica desde el valor más bajo de `Priority` hasta el más alto. Dos ejemplos de por qué:

- **Doble codificación.** Una comilla simple `'` se codifica una vez como `%27` y dos veces como `%2527` (`%25` es el propio signo de porcentaje). Cuenta cada decodificación de la ruta, **incluida la del propio motor**. La descripción de `urlDecode` de Coraza dice que «no debería usarse con variables que ya se hayan decodificado con URL (como los parámetros de solicitud), a menos que se pretenda decodificar la URL dos veces». Así que, en SecLang, `ARGS` ya llega decodificado una vez, y aplicar `t:urlDecode` supone una segunda decodificación. Si la aplicación decodifica más veces que el total que decodifica el WAF (por ejemplo, primero un proxy y luego el framework), el WAF ve `%27` mientras la aplicación ve `'`, y la regla se evade. Decodificar más veces que la aplicación tiene el efecto contrario: datos legítimos que contienen un `%25` literal se convierten en algo que la aplicación nunca recibe, lo cual puede generar falsos positivos. Haz coincidir la cantidad de decodificaciones de la aplicación.
- **Codificaciones en capas.** `%26lt%3B` es la codificación URL de la entidad HTML `&lt;`, que equivale a `<`. Si primero se decodifica la URL y luego la entidad HTML, la regla ve `<`. En el orden inverso, el decodificador de entidades no encuentra ninguna entidad; después, el decodificador de URL produce `&lt;`, y una regla que busca `<` no la detecta. Regla general: deshaz primero la codificación externa, en el mismo orden que la aplicación; luego convierte las mayúsculas y los espacios en blanco; por último, busca coincidencias.

<a id="parser-differentials"></a>

**Diferencias entre analizadores y transformaciones previas al análisis.** La decodificación no es la única discrepancia. Existe una *diferencia entre analizadores* cuando el WAF y la aplicación dividen la misma cadena de consulta en argumentos distintos. AWS describe los ataques por diferencias entre analizadores y la *contaminación de parámetros HTTP* (HPP) como técnicas en las que los atacantes codifican o manipulan delimitadores de la cadena de consulta para evadir las reglas de inspección. AWS WAF documenta dos comportamientos de delimitación que difieren de una división simple por `&`: backends que combinan claves duplicadas en matrices (menciona .NET, API Gateway y Express.js) y servicios que tratan `;` como delimitador igual que `&` (menciona las API REST de API Gateway).

Desde el [anuncio del 29 de julio de 2026](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-waf/), `PreParseTextTransformations` normaliza la cadena de consulta sin procesar **antes** de que AWS WAF la analice y la divida en argumentos. Solo se aplican con `SingleQueryArgument` o `AllQueryArguments`, hasta 10 por instrucción; cada una suma 10 WCU y se ejecutan antes de las `TextTransformations` estándar. El valor predeterminado, `NONE`, pasa la cadena sin procesar al analizador sin modificarla. Opciones disponibles:

| Tipo de análisis previo | Efecto | Úsalo cuando el backend |
|---|---|---|
| `URL_DECODE`, `URL_DECODE_UNI` | Decodifica primero `%HH` (y `%uHHHH`), de modo que `%26` y `%3D` pueden convertirse en nuevos límites `&` y `=` | Decodifica antes de dividir |
| `COMBINE_DUPLICATE_QUERY_ARGS_BY_COMMA` | Combina los valores de las claves duplicadas en un solo valor separado por comas, en la primera posición: `a=1&b=2&a=3` se convierte en `a=1,3&b=2` | Combina las claves duplicadas en matrices |
| `REPLACE_SEMICOLONS_WITH_AMPERSANDS` | Reemplaza cada `;` por `&` antes del análisis | Trata `;` como delimitador |

Aquí también se aplica la regla de la cantidad de decodificaciones: haz coincidir el backend, no el peor caso. A partir de las descripciones anteriores, una transformación previa al análisis `URL_DECODE` delante de un backend que primero divide y luego decodifica haría que el WAF viera límites que la aplicación nunca ve, lo que crearía una diferencia en vez de cerrarla. Para un cuerpo JSON, AWS WAF aplica las transformaciones después de analizar el JSON y extraer los elementos que inspeccionará.

**3. Operador (cómo buscar coincidencias).** De lo más económico y preciso a lo más general:

| Familia de operadores | SecLang | AWS WAF | Uso habitual |
|---|---|---|---|
| Coincidencia exacta, prefijo o sufijo | `@streq`, `@beginsWith`, `@endsWith` | `ByteMatchStatement` con `EXACTLY`, `STARTS_WITH`, `ENDS_WITH` | Rutas, métodos y valores de encabezado |
| Subcadena o palabra | `@contains` | `ByteMatchStatement` con `CONTAINS`, `CONTAINS_WORD` | Cadenas conocidas |
| Muchas cadenas literales | `@pm` (Aho-Corasick, sin distinción entre mayúsculas y minúsculas) | `RegexPatternSetReferenceStatement` o varias coincidencias de bytes | Listas de palabras clave |
| Expresión regular | `@rx` (sintaxis RE2 en Coraza) | `RegexMatchStatement`, `RegexPatternSetReferenceStatement` (sintaxis libpcre con excepciones) | Patrones estructurados |
| Biblioteca de detección de ataques | `@detectSQLi`, `@detectXSS` (libinjection) | `SqliMatchStatement` (sensibilidad `LOW` o `HIGH`), `XssMatchStatement` | Clases de inyección que las expresiones regulares describen mal |
| Tamaño, dirección y geografía | `@gt`, `@ipMatch` | `SizeConstraintStatement`, `IPSetReferenceStatement`, `GeoMatchStatement` | Límites y orígenes |

Los dialectos de expresiones regulares difieren: un patrón que funciona en una regla CRS en Coraza (RE2) no es automáticamente válido en AWS WAF (libpcre con excepciones documentadas), ni viceversa. Prueba el patrón en el motor que lo ejecutará.

**libinjection** es una biblioteca que tokeniza la entrada como SQL o HTML y decide si la secuencia de tokens parece una inyección; Coraza documenta que `@detectSQLi` y `@detectXSS` la utilizan, y la regla 942100 de CRS llama a `@detectSQLi`. AWS documenta qué detectan sus instrucciones de inyección SQL y XSS, pero no qué motor utilizan, así que considera «AWS usa libinjection» como algo desconocido.

**4. Acción (qué hacer, registrar y etiquetar).** La acción decide si termina la evaluación (bloquear, denegar, permitir) o si continúa (pasar, contar), qué se registra y qué metadatos deja la regla para las reglas posteriores (una variable de puntuación de anomalías de CRS, una etiqueta de AWS WAF). La composición es la parte importante: una regla que **solo asigna puntuación o etiquetas** se puede combinar con otras para tomar una decisión que ninguna regla individual podría tomar de forma segura. La semántica de las acciones de AWS está en la [sección 5 del cuaderno 09](./09-edge-security-waf-ddos.md); los problemas con el orden están en la [sección 3 de security/14](../../security/14-waf-edge-api-security.md).

<a id="seclang"></a>

## 3. SecLang de ModSecurity y Coraza

ModSecurity (v2 y v3, como biblioteca libModSecurity) y Coraza leen el mismo lenguaje de reglas, SecLang. CRS documenta que ModSecurity v2 es su implementación de referencia, indica que ModSecurity v3 falla entre el 2 y el 4 por ciento de las pruebas unitarias de CRS y que Coraza supera toda la suite de pruebas de CRS v4. El proyecto marca como obsoleto el manual de referencia de la wiki de ModSecurity; en esta sección se cita la documentación de Coraza cuando ambos coinciden.

**Sintaxis:** `SecRule VARIABLES OPERATOR [ACTIONS]`. Las variables son los componentes de la solicitud (`ARGS`, `ARGS_NAMES`, `REQUEST_HEADERS:User-Agent`, `REQUEST_COOKIES`, `REQUEST_FILENAME` para la ruta sin la cadena de consulta, `REQUEST_URI` con ella). Si no se proporciona ningún operador, se usa `@rx`.

**Fases.** Cada regla se ejecuta en una de cinco fases:

| Fase | Nombre | Datos disponibles | ¿Puede bloquear aquí una regla? |
|---|---|---|---|
| 1 | Encabezados de la solicitud | Datos de conexión, URI y argumentos de consulta, encabezados de la solicitud | Sí |
| 2 | Cuerpo de la solicitud | Campos de formulario, argumentos multipart, JSON y XML, cuerpo sin procesar | Sí |
| 3 | Encabezados de la respuesta | Estado y encabezados de la respuesta | Sí (la solicitud ya llegó al backend) |
| 4 | Cuerpo de la respuesta | Cuerpo de la respuesta | Sí (el backend ya hizo el trabajo) |
| 5 | Registro | Todo | **No**: Coraza indica que no es disruptiva; puede ejecutarse después de enviar la respuesta |

Una regla que inspeccione campos JSON debe ejecutarse en la fase 2, porque el cuerpo no se analiza en la fase 1.

**Acciones que debes saber leer en CRS:**

| Acción | Significado |
|---|---|
| `id:N` | Obligatoria, numérica y única. De `1` a `99,999` está reservado para uso local; de `900,000` a `999,999`, para OWASP CRS |
| `phase:N` | Una de las cinco fases; Coraza usa la fase 2 de forma predeterminada si no se especifica |
| `t:none,t:...` | `t:none` elimina las transformaciones heredadas; el resto se ejecuta en orden |
| `severity:'CRITICAL'` | Valores de texto desde `EMERGENCY` (0) hasta `DEBUG` (7); CRS usa `CRITICAL`, `ERROR`, `WARNING`, `NOTICE` |
| `deny` | Detiene el procesamiento de reglas e intercepta la transacción (en Coraza: 403, salvo que se defina `status`) |
| `block` | Marcador de posición: realiza la acción disruptiva definida por el `SecDefaultAction` anterior |
| `pass` | Continúa con la siguiente regla a pesar de la coincidencia |
| `chain` | La regla siguiente también debe coincidir (AND lógico); `id` y las acciones disruptivas solo se colocan en el inicio de la cadena |
| `setvar` | Crea o actualiza una variable, por ejemplo, para añadir puntos a una puntuación de anomalías |
| `ctl` | Cambia la configuración del motor solo para esta transacción, por ejemplo, quitando una regla o un objetivo |
| `capture`, `msg`, `tag`, `log`, `nolog` | Capturan grupos de expresiones regulares, mensaje, etiqueta de categoría y registro |

**La diferencia entre `block` y `deny` es fundamental para leer CRS.** Las reglas de detección de CRS usan `block`. El archivo `crs-setup.conf.example` de CRS establece `SecDefaultAction "phase:2,log,auditlog,pass"` (y lo mismo para las demás fases), así que `block` en una regla de detección significa «registrar y pasar». Solo la regla de evaluación de bloqueo usa `deny` (sección 4).

**Dos reglas pequeñas.** La primera es la regla de `modsecurity.conf-recommended` de ModSecurity que indica al motor que analice los cuerpos JSON. Coraza documenta que los procesadores de cuerpos JSON y XML «nunca se usan implícitamente», así que, sin una regla como esta, los campos JSON nunca se convierten en argumentos:

```apache
SecRule REQUEST_HEADERS:Content-Type "^application/json" \
     "id:'200001',phase:1,t:none,t:lowercase,pass,nolog,ctl:requestBodyProcessor=JSON"
```

CRS en sí (`REQUEST-901-INITIALIZATION.conf`, reglas 901360 y 901370) habilita el procesador JSON para `application/x-amz-json-1.0` y `1.1`, y para los tipos de medios `+json`, pero no para `application/json` sin más; el JSON simple depende de la configuración del motor anterior. Con el procesador JSON, Coraza nombra cada valor con `json.` seguido de su ruta de claves unida por puntos (`{"filters":{"category":"books"}}` se convierte en `ARGS:json.filters.category`), según el código fuente de su procesador de cuerpos. **Copia siempre el nombre de la variable del registro de tu propio motor** en lugar de darlo por sentado.

La segunda es una regla local escrita para este cuaderno (con un ID del rango local) que muestra la fase, la cadena y una acción disruptiva al inicio de la cadena:

```apache
SecRule REQUEST_METHOD "@streq POST" \
    "id:10020,phase:1,deny,log,msg:'POST to retired API version',severity:'NOTICE',chain"
    SecRule REQUEST_FILENAME "@beginsWith /api/v1/" "t:none"
```

Solo deniega si coinciden ambas condiciones: el método es `POST` **y** la ruta empieza por `/api/v1/`. Como usa `deny`, bloquea de inmediato y no participa en la puntuación de anomalías de CRS; es una decisión deliberada para una regla de política, no para una regla de detección de ataques.

**Modos del motor.** `SecRuleEngine On` procesa reglas, `Off` no las procesa y `DetectionOnly` las procesa, pero nunca ejecuta acciones disruptivas. `DetectionOnly` equivale en SecLang a Count de AWS WAF aplicado a todo un conjunto de reglas.

<a id="crs-anomaly-scoring"></a>

## 4. OWASP CRS v4: puntuación de anomalías y niveles de paranoia

**Puntuación de anomalías.** Las reglas de detección de CRS no bloquean. Cada regla que coincide suma puntos a una puntuación por transacción con `setvar`, y una evaluación independiente compara el total con un umbral:

1. Ejecuta todas las reglas de solicitud (fases 1 y 2); cada una suma puntos a la puntuación de entrada.
2. `REQUEST-949-BLOCKING-EVALUATION.conf` compara la puntuación de entrada con `tx.inbound_anomaly_score_threshold`. La regla 949110 (fase 2) usa `deny` cuando la puntuación es mayor o igual que el umbral.
3. Ejecuta todas las reglas de respuesta (fases 3 y 4).
4. `RESPONSE-959-BLOCKING-EVALUATION.conf` compara la puntuación de salida con `tx.outbound_anomaly_score_threshold`. Un bloqueo de salida significa que no se devuelve la respuesta, pero el backend ya procesó la solicitud.

| Valor predeterminado | Valor | Fuente |
|---|---|---|
| Umbral de entrada | 5 | Regla 900110 de `crs-setup.conf.example`, página de puntuación de anomalías de CRS |
| Umbral de salida | 4 | La misma |
| `CRITICAL` suma | 5 (`tx.critical_anomaly_score`) | Página de puntuación de anomalías de CRS |
| `ERROR` suma | 4 (`tx.error_anomaly_score`) | La misma |
| `WARNING` suma | 3 (`tx.warning_anomaly_score`) | La misma |
| `NOTICE` suma | 2 (`tx.notice_anomaly_score`) | La misma |

Cálculo con los valores predeterminados: una coincidencia `CRITICAL` (5) llega a 5 y se deniega. Una coincidencia `WARNING` (3) por sí sola no basta. Dos coincidencias `WARNING` (3 + 3 = 6) se deniegan, al igual que una `WARNING` más una `NOTICE` (3 + 2 = 5). Ese es el propósito de la puntuación: varias señales débiles pueden provocar un bloqueo juntas, aunque cada una por separado se tolere. Un ajuste opcional de bloqueo anticipado (`tx.early_blocking`, regla 900120) añade una decisión después de la fase 1 y de la fase 3.

CRS describe como obsoleto el modo «tradicional» anterior, en el que cada regla se bloqueaba a sí misma al cambiar `SecDefaultAction` por una acción de denegación: «Desde la versión 3.0 en adelante, la puntuación de anomalías es el modo de detección predeterminado. Se desaconseja el modo de detección tradicional».

Así se interpreta la regla 942100 en la etiqueta de lanzamiento `v4.31.0`:

| Parte | Valor |
|---|---|
| Variables | `REQUEST_COOKIES`, `REQUEST_COOKIES_NAMES`, `REQUEST_HEADERS:User-Agent`, `REQUEST_HEADERS:Referer`, `ARGS_NAMES`, `ARGS`, `XML:/*`, `XML://@*` |
| Operador | `@detectSQLi` (libinjection) |
| Transformaciones | `t:none,t:utf8toUnicode,t:urlDecodeUni,t:removeNulls` |
| Acciones | `phase:2`, `block`, `capture`, `multiMatch`, `severity:'CRITICAL'`, etiqueta `paranoia-level/1` |
| Puntuación | `setvar:'tx.inbound_anomaly_score_pl1=+%{tx.critical_anomaly_score}'` |

Así que una sola coincidencia de 942100 suma 5 en el nivel de paranoia 1, lo que por sí solo alcanza el umbral predeterminado: en la práctica, 942100 se comporta como un bloqueo inmediato, por lo que es una causa habitual de falsos positivos.

<a id="paranoia-levels"></a>

**Niveles de paranoia.** Cada regla de detección pertenece a uno de cuatro niveles:

| Nivel | Descripción de CRS |
|---|---|
| PL1 | «Seguridad de referencia con necesidad mínima de ajustar falsos positivos» (el valor predeterminado) |
| PL2 | «Reglas adecuadas cuando hay datos reales de usuarios» |
| PL3 | «Seguridad de nivel de banca en línea con muchos falsos positivos» |
| PL4 | Reglas tan estrictas que son adecuadas para las «joyas de la corona» |

El archivo `crs-setup.conf.example` de v4 usa dos variables. `tx.blocking_paranoia_level` (regla 900000) establece qué niveles cuentan para el umbral. `tx.detection_paranoia_level` (regla 900001) establece qué niveles se ejecutan; su valor predeterminado es el nivel de bloqueo y «no debe ser inferior» a este. La página de niveles de paranoia de CRS llama a la segunda idea nivel de paranoia **de ejecución**: las reglas por encima del nivel de bloqueo se ejecutan y registran, «pero nunca cuentan para el umbral de puntuación de anomalías». Las puntuaciones se mantienen por nivel: `tx.inbound_anomaly_score_pl1` a `tx.inbound_anomaly_score_pl4` para las solicitudes y `tx.outbound_anomaly_score_pl1` a `tx.outbound_anomaly_score_pl4` para las respuestas. Las reglas 949052 a 949063 suman los niveles hasta el nivel de bloqueo en `tx.blocking_inbound_anomaly_score`, y la regla 949110 compara esa suma con el umbral de entrada. La página de puntuación de anomalías de CRS todavía muestra en su ejemplo el nombre de v3 `tx.anomaly_score_pl1`; los archivos de reglas de v4 usan los nombres indicados arriba.

**Por qué ajustar primero en PL1.** Cada nivel añade reglas y falsos positivos. Si subes el nivel antes de limpiar PL1, no podrás saber a qué nivel corresponde cada exclusión. El procedimiento documentado es:

1. Ejecuta PL1 en modo de bloqueo y elimina sus falsos positivos con exclusiones (sección 5).
2. Establece el nivel de detección un nivel por encima del nivel de bloqueo. Las nuevas reglas se registran, pero no cuentan.
3. Escribe exclusiones para los falsos positivos del nuevo nivel que aparezcan en esos registros.
4. Sube el nivel de bloqueo.

CRS califica la alternativa de subir el umbral para tolerar falsos positivos de «contraproducente y, además, una mala práctica». Advierte que los umbrales por encima de los valores predeterminados dejan pasar «una cantidad considerable de ataques». Acepta una excepción: un umbral **temporalmente** muy alto (menciona valores de hasta 10000) al empezar el ajuste, que se reduce gradualmente con el tiempo.

**Rangos de ID de reglas y organización de archivos.** CRS reserva los ID del 900,000 al 999,999. Cada archivo tiene su propio bloque de 1,000 ID, y el número del archivo está en el ID: `REQUEST-942-...` contiene reglas `942xxx`. Los archivos que más consulta quien ajusta las reglas son:

| Archivo | Contenido |
|---|---|
| `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf.example` | Tus exclusiones de ejecución (sección 5) |
| `REQUEST-901-INITIALIZATION.conf` | Valores predeterminados y selección del procesador de cuerpos |
| `REQUEST-911` a `REQUEST-922` | Aplicación de métodos, detección de escáneres, aplicación del protocolo y ataques, multipart |
| `REQUEST-930` a `REQUEST-934` | LFI, RFI, RCE, PHP, genérico |
| `REQUEST-941-APPLICATION-ATTACK-XSS.conf` | XSS |
| `REQUEST-942-APPLICATION-ATTACK-SQLI.conf` | Inyección SQL |
| `REQUEST-943`, `REQUEST-944` | Fijación de sesión y Java |
| `REQUEST-949-BLOCKING-EVALUATION.conf` | Decisión de entrada |
| `RESPONSE-950` a `RESPONSE-956` | Filtración de datos |
| `RESPONSE-959-BLOCKING-EVALUATION.conf` | Decisión de salida |
| `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf.example` | Tus exclusiones de configuración (sección 5) |

<a id="crs-exclusions"></a>

## 5. Exclusiones de reglas de CRS: eliminar la menor cantidad de protección

Una exclusión de reglas indica a CRS que no ejecute una regla o que no inspeccione una variable con esa regla en un contexto definido. CRS documenta cuatro tipos:

| | Regla completa (o etiqueta) | Una variable de una regla (o etiqueta) |
|---|---|---|
| **En tiempo de configuración** (se aplica a todas las solicitudes) | `SecRuleRemoveById`, `SecRuleRemoveByTag` | `SecRuleUpdateTargetById`, `SecRuleUpdateTargetByTag` |
| **En tiempo de ejecución** (un `SecRule` que decide por solicitud mediante `ctl`) | `ctl:ruleRemoveById`, `ctl:ruleRemoveByTag` | `ctl:ruleRemoveTargetById`, `ctl:ruleRemoveTargetByTag` |

**La ubicación es obligatoria.** Las exclusiones de ejecución deben ejecutarse **antes** de la regla a la que afectan, así que se colocan en `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`. Las exclusiones de configuración deben colocarse **después** de definir la regla, así que van en `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf`. Coraza indica que `SecRuleRemoveById` debe aparecer después de `Include`, que carga las reglas.

**La exclusión más acotada** es la celda inferior derecha con una condición: quitar **una variable** de **una regla** solo para **una ruta** (y, si se puede, un método). El propio ejemplo de ejecución de la documentación de CRS tiene esta forma:

```apache
SecRule REQUEST_URI "@beginsWith /dynamic/new_post" \
    "id:1020,phase:1,pass,t:none,nolog,ctl:ruleRemoveTargetById=941150;ARGS:text_input"
```

Significa que, para las solicitudes cuya URI empieza por `/dynamic/new_post`, la regla 941150 no inspecciona `ARGS:text_input`. La regla 941150 sigue inspeccionando todas las demás variables, y en todas las demás rutas sigue inspeccionando `text_input`. La regla de exclusión se ejecuta en la fase 1, antes de que la regla 941150 se ejecute en la fase 2, y usa un ID del rango local.

Ordenadas de la más amplia (evitar) a la más acotada (preferir):

| Cambio | Protección que se pierde |
|---|---|
| `SecRuleEngine DetectionOnly` o subir el umbral de forma permanente | Todas las reglas, para todas las solicitudes |
| `SecRuleRemoveByTag "attack-sqli"` | Todas las reglas SQLi, en todas partes |
| `SecRuleRemoveById 942100` | Una regla, en todas partes |
| `ctl:ruleRemoveById=942100` para una ruta | Una regla, en una ruta, para todas las variables |
| `SecRuleUpdateTargetById 942100 "!ARGS:json.query"` | Una variable de una regla, en todas las rutas |
| `ctl:ruleRemoveTargetById=942100;ARGS:json.query` para una ruta | Una variable de una regla, en una ruta |

Advertencias de la documentación de CRS y Coraza:

- Una exclusión de objetivo solo se aplica a la primera regla de una cadena.
- La documentación de CRS indica que `ctl` no admite expresiones regulares. La documentación de `ctl` de Coraza sí muestra un objetivo de expresión regular, `ARGS:/^json\.\d+\.jobdescription$/`. Considera los objetivos de expresiones regulares específicos de cada motor y prefiere un nombre de variable exacto.
- Una exclusión basada en una ruta la compara con la ruta que ve el WAF, así que normalízala como todo lo demás. `REQUEST_FILENAME` excluye la cadena de consulta, y `REQUEST_URI` la incluye.
- Registra cada exclusión con la regla, variable, ruta, motivo, responsable y fecha de vencimiento. La [sección 3 de security/14](../../security/14-waf-edge-api-security.md) ofrece el mismo consejo para las excepciones de AWS WAF.

**Complementos.** CRS v4 eliminó los paquetes de exclusión de aplicaciones de v3 y los sustituyó por un sistema de complementos. Los complementos de exclusión de reglas deshabilitan o ajustan reglas para una aplicación conocida. Los complementos se cargan alrededor de las reglas principales en este orden: `crs-setup.conf`, `plugins/*-config.conf`, `plugins/*-before.conf`, `rules/*.conf` y, después, `plugins/*-after.conf`. El registro está en [coreruleset/plugin-registry](https://github.com/coreruleset/plugin-registry). Un complemento sigue siendo una exclusión escrita por otra persona, así que revisa qué elimina antes de cargarlo.

<a id="aws-waf-statements"></a>

## 6. Instrucciones, componentes y capacidad de AWS WAF

El cuaderno 09 cubre el modelo de AWS WAF. Esta sección cubre los componentes básicos de una instrucción de regla.

**Tipos de instrucciones** (nombres de la API; «anidable» significa que se puede usar dentro de And/Or/Not y en instrucciones de reducción de ámbito):

| Instrucción | Busca coincidencias en | Anidable | WCU base |
|---|---|---|---|
| `ByteMatchStatement` (en la consola: coincidencia de cadenas) | Una cadena de un componente, con `EXACTLY`, `STARTS_WITH`, `ENDS_WITH`, `CONTAINS`, `CONTAINS_WORD` | Sí | 2 para coincidencia exacta, prefijo o sufijo; 10 para contiene o contiene palabra |
| `RegexMatchStatement` | Una expresión regular | Sí | Consulta la guía |
| `RegexPatternSetReferenceStatement` | Cualquier patrón de un conjunto de patrones de expresiones regulares administrado por separado | Sí | 25 |
| `SqliMatchStatement` | Inyección SQL; `SensitivityLevel` `LOW` (predeterminado) o `HIGH` | Sí | 20 (`LOW`) o 30 (`HIGH`) |
| `XssMatchStatement` | Scripting entre sitios | Sí | 40 |
| `SizeConstraintStatement` | Tamaño de un componente comparado con un número | Sí | Consulta la guía |
| `GeoMatchStatement` | Códigos de país; además, etiqueta todas las solicitudes que inspecciona con su país | Sí | Consulta la guía |
| `IPSetReferenceStatement` | Dirección de origen en un conjunto de IP | Sí | Consulta la guía |
| `LabelMatchStatement` | Una etiqueta (`Scope: LABEL`) o espacio de nombres (`Scope: NAMESPACE`) añadido por una regla anterior | Sí | 1 |
| `AndStatement`, `OrStatement`, `NotStatement` | Combinación lógica | Sí | Depende de las instrucciones anidadas |
| `RateBasedStatement` | Tasa de solicitudes por instancia de agregación ([cuaderno 09](./09-edge-security-waf-ddos.md)) | No | Consulta la guía |
| `ManagedRuleGroupStatement`, `RuleGroupReferenceStatement` | Un grupo de reglas | No: solo en el nivel superior de una regla de ACL web | Capacidad fija del grupo |

**Costos adicionales de WCU** para las instrucciones de coincidencia anteriores: suma 10 WCU para **todos los parámetros de consulta**, **duplica el costo base** para **JSON body** y suma 10 WCU **por cada transformación de texto** y por cada transformación previa al análisis. Una instrucción de reducción de ámbito cuesta lo mismo que la instrucción que contiene, sin costos adicionales.

**`FieldToMatch`** especifica exactamente un componente por instrucción: `UriPath`, `QueryString`, `SingleQueryArgument`, `AllQueryArguments`, `Method`, `SingleHeader`, `Headers`, `Cookies`, `HeaderOrder`, `Body`, `JsonBody`, `JA3Fingerprint`, `JA4Fingerprint` y otros. Para inspeccionar dos componentes, escribe dos instrucciones y combínalas. Cuando una instrucción inspecciona todos los encabezados (`Headers`) o todas las cookies (`Cookies`), solo se reenvían los primeros 8 KB y los primeros 200 elementos. Una instrucción `SingleHeader` inspecciona todo el contenido de ese único encabezado. El cuerpo solo se reenvía hasta el límite de inspección del tipo de recurso, que [la sección 4 de security/14](../../security/14-waf-edge-api-security.md) enumera junto con el tratamiento de tamaños excesivos.

**`JsonBody`** es el componente que permite crear reglas a nivel de campo:

| Campo | Valores | Significado |
|---|---|---|
| `MatchPattern` | `All: {}` o `IncludedPaths: ["/a/b", ...]` (JSON Pointer) | Qué elementos inspeccionar. **No existe** una opción de rutas excluidas: se enumeran las rutas que se quieren incluir. |
| `MatchScope` | `ALL`, `KEY`, `VALUE` | Claves, valores o ambos |
| `InvalidFallbackBehavior` | `EVALUATE_AS_STRING`, `MATCH`, `NO_MATCH` | Qué hacer si falla el análisis. Si no lo configuras, AWS WAF evalúa solo hasta el primer fallo de análisis. |
| `OversizeHandling` | `CONTINUE` (predeterminado), `MATCH`, `NO_MATCH` | Qué hacer con un cuerpo que supera el límite de inspección |

Las **transformaciones de texto** son una lista de objetos `{ "Priority": n, "Type": "..." }`. AWS WAF las ejecuta desde la prioridad más baja hasta la más alta. Las prioridades deben ser distintas, pero no tienen que ser consecutivas.

**Sensibilidad para la inyección SQL.** El valor predeterminado es `LOW`. La guía para desarrolladores considera que `HIGH` es la configuración recomendada porque detecta más ataques, y también indica que genera más falsos positivos. La referencia de la API recomienda `LOW` para los recursos que cuentan con otras protecciones contra la inyección SQL o que toleran pocos falsos positivos. El grupo de reglas administradas de base de datos SQL de AWS usa la instrucción incorporada en `LOW` para sus reglas `SQLi_*`.

**Ejemplo práctico de planificación de WCU.** Una ACL web puede usar hasta 5,000 WCU, y el precio base incluye 1,500 ([sección 5 del cuaderno 09](./09-edge-security-waf-ddos.md), que también enlaza el cambio de precios anunciado para febrero de 2027). Según los costos documentados:

| Elemento | WCU | Fuente del número |
|---|---|---|
| `AWSManagedRulesCommonRuleSet` | 700 | Capacidad del grupo de reglas administradas |
| `AWSManagedRulesSQLiRuleSet` | 200 | Capacidad del grupo de reglas administradas |
| `AWSManagedRulesKnownBadInputsRuleSet` | 200 | Capacidad del grupo de reglas administradas |
| Un `SqliMatchStatement`, `LOW`, en `JsonBody`, con `URL_DECODE` y `HTML_ENTITY_DECODE` | 20 × 2 + 2 × 10 = 60 | Costo base de la instrucción, duplicación por JSON y transformaciones |
| Un `LabelMatchStatement` | 1 | Costo de la instrucción |
| Subtotal antes de coincidencias de bytes y reglas basadas en tasa | 1,161 | Suma |

El total real puede ser **menor** que la suma, porque AWS WAF quizá cuente una transformación compartida solo una vez. La documentación no indica si una transformación `NONE` suma 10. Antes de implementar, envía la lista de reglas a `CheckCapacity`. Ese es el único número en el que debes confiar.

<a id="managed-rule-groups"></a>

## 7. Grupos de reglas administradas: anulaciones, reducción de ámbito, etiquetas y versiones

Las reglas administradas son opacas: ves nombres de reglas, descripciones y etiquetas, pero no sus patrones. Se ajustan con cuatro conmutadores, cada uno de los cuales elimina una cantidad distinta de protección:

| Conmutador | Qué hace | Qué protección se conserva |
|---|---|---|
| **Anulación de acción de regla** (`RuleActionOverrides`, por regla) | Las coincidencias de esa regla reciben la acción de anulación, normalmente `Count`; el resto del grupo sigue evaluándose | Todas las demás reglas; la regla anulada sigue **etiquetando** la solicitud |
| **Instrucción de reducción de ámbito** en el grupo | Las solicitudes que no coinciden con la reducción de ámbito se consideran solicitudes que no coinciden con **todo el grupo** | Ninguna protección de ese grupo para las solicitudes excluidas |
| **Regla de coincidencia de etiquetas** después del grupo | Tu propia regla lee la etiqueta añadida por la regla anulada y decide, por ejemplo, bloquear salvo cuando la ruta es la que causa el falso positivo | Todo excepto la combinación que excluiste |
| Fijar la **versión** | Mantiene una versión estática hasta que la cambies o caduque | Todo lo que incluya esa versión |

Notas de la referencia de la API y la guía para desarrolladores:

- **Los nombres de las reglas en las anulaciones distinguen entre mayúsculas y minúsculas**, y con los grupos de reglas administradas AWS WAF **ignora silenciosamente** las anulaciones que usan un nombre de regla no válido. Un error tipográfico deja la regla bloqueando y no aparece ningún error para avisarte. Copia los nombres de la documentación del grupo de reglas o de `DescribeManagedRuleGroup` y confirma la anulación en los registros (`overriddenAction`).
- `OverrideAction` en la regla que hace referencia al grupo normalmente debe ser `None`. Configurarlo como `Count` no cambia la forma en que se evalúan las reglas del grupo, como explica el [cuaderno 09](./09-edge-security-waf-ddos.md).
- Una instrucción de reducción de ámbito solo selecciona solicitudes. No puede cambiar la forma en que el grupo las inspecciona, y sus propias transformaciones de texto no se transfieren al grupo.
- Una instrucción de coincidencia de etiquetas solo ve las etiquetas de reglas evaluadas **antes** en la misma ACL web. Las etiquetas no persisten fuera de esa evaluación, pero aparecen en los registros y las métricas de etiquetas; además, una regla puede copiar sus valores en encabezados para el origen mediante interpolación dinámica de etiquetas (más abajo). Todos los grupos de AWS Managed Rules añaden etiquetas. Por ejemplo, el grupo de bases de datos SQL añade `awswaf:managed:aws:sql-database:SQLi_Body` para `SQLi_BODY`.
- **Versiones.** Si no especificas ninguna versión, obtienes la versión predeterminada del proveedor, y AWS envía una notificación SNS antes de cambiar la versión predeterminada de AWS Managed Rules por otra versión estática. Una versión estática (por ejemplo, `Version_8.0`) permanece activa hasta que la cambies o caduque. `ListAvailableManagedRuleGroupVersions` muestra las versiones y la versión predeterminada actual. Una versión de AWS Managed Rules caducada cambia automáticamente a la versión predeterminada, y AWS WAF bloquea otras actualizaciones de una ACL web que todavía use una versión caducada. Fija una versión estática cuando necesites probar los cambios de reglas antes de producción, supervisa la métrica de vencimiento y suscríbete a las notificaciones. Desde el 17 de noviembre de 2026, el grupo Bot Control (y solo ese grupo) también ofrece `LATEST`, que cambia a cada nueva versión estática cuando AWS la publica, sin aviso previo ni etapa de candidato de lanzamiento; por el contrario, AWS notifica por SNS al menos una semana antes de cambiar la versión predeterminada. `LATEST` sacrifica el control de probar antes de producción que propone este cuaderno para obtener detecciones más rápidas, así que registra qué grupos pueden cambiar de versión automáticamente ([sección 5 del cuaderno 09](./09-edge-security-waf-ddos.md)).

Este es el grupo de bases de datos SQL administrado con una regla anulada a Count y su versión fijada. Es **una regla dentro de una ACL web**, no una ACL web completa; la cadena de versión es un marcador de posición que debes sustituir con el valor de `ListAvailableManagedRuleGroupVersions`:

```json
{
  "Name": "aws-sqli",
  "Priority": 20,
  "Statement": {
    "ManagedRuleGroupStatement": {
      "VendorName": "AWS",
      "Name": "AWSManagedRulesSQLiRuleSet",
      "Version": "<static version from ListAvailableManagedRuleGroupVersions>",
      "RuleActionOverrides": [
        { "Name": "SQLi_BODY", "ActionToUse": { "Count": {} } }
      ]
    }
  },
  "OverrideAction": { "None": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "aws-sqli" }
}
```

**Las etiquetas como herramienta de composición.** Una regla Count que solo etiqueta, seguida de una regla que busca combinaciones de etiquetas mediante And, Or y Not, es la manera en que AWS WAF combina varias señales para tomar decisiones. AWS documenta este patrón para los falsos positivos: mantén la regla problemática en Count dentro del grupo y conserva después del grupo tu regla de coincidencia de etiquetas. Tus propias reglas añaden etiquetas mediante `RuleLabels` (hasta 5 espacios de nombres cada una; no se permiten palabras reservadas como `aws` y `managed`).

<a id="label-interpolation"></a>

**Reenvío de etiquetas: interpolación dinámica de etiquetas.** Según el [anuncio del 11 de mayo de 2026](https://aws.amazon.com/about-aws/whats-new/2026/05/aws-waf-dynamic-label-interpolation/), los encabezados personalizados de solicitudes, los encabezados personalizados de respuestas y los cuerpos personalizados de respuestas admiten marcadores `${namespace:}`, que AWS WAF resuelve durante la evaluación usando las etiquetas de la solicitud. No hay campos nuevos en la API ni costos adicionales. Reglas de resolución de la guía para desarrolladores:

- Los **dos puntos finales** son significativos: solicitan todas las etiquetas del espacio de nombres. Si hay una etiqueta, se resuelve en su segmento final (`${awswaf:managed:aws:bot-control:bot:category:}` da `scraping`); si hay varias, se obtiene una lista separada por comas; si no hay ninguna, se obtiene una cadena vacía.
- Las etiquetas de tus propias reglas deben escribirse con su **nombre completamente cualificado** (`${awswaf:<account id>:webacl:<web ACL name>:app:tier:}`), aunque una instrucción de coincidencia de etiquetas acepte la forma abreviada.
- Hasta **10 marcadores por valor de cadena**; los marcadores adicionales se dejan como texto literal en la salida.
- Las **etiquetas sintéticas** se resuelven a partir de la propia solicitud: `${awswaf:request_id:}`, `${awswaf:ip:}`, `${awswaf:ja3:}` y `${awswaf:ja4:}`. Una página de bloqueo que muestre el ID de solicitud da a los usuarios que informen de un falso positivo algo que puedan citar.

Esto es lo más parecido que ofrece AWS WAF a entregar a la aplicación un conjunto de señales al estilo de CRS: el WAF etiqueta en Count, y la aplicación combina las señales y decide, por ejemplo, si exige MFA. El siguiente fragmento está escrito para este cuaderno, es **una regla dentro de una ACL web** y se coloca después del grupo de bases de datos SQL del ejemplo JSON:

```json
{
  "Name": "forward-sqli-labels",
  "Priority": 23,
  "Statement": {
    "LabelMatchStatement": { "Scope": "NAMESPACE", "Key": "awswaf:managed:aws:sql-database:" }
  },
  "Action": {
    "Count": {
      "CustomRequestHandling": {
        "InsertHeaders": [
          { "Name": "sqli-labels", "Value": "${awswaf:managed:aws:sql-database:}" },
          { "Name": "request-id", "Value": "${awswaf:request_id:}" }
        ]
      }
    }
  },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "forward-sqli-labels" }
}
```

El origen recibe `x-amzn-waf-sqli-labels` (para la solicitud de la sección 11, `SQLi_Body`) y `x-amzn-waf-request-id`, porque AWS WAF antepone `x-amzn-waf-` a todos los encabezados de solicitud insertados. Dos advertencias:

- **Suplantación.** AWS WAF sobrescribe un encabezado con el mismo nombre solo cuando una regla lo inserta. Un cliente puede enviar sus propios encabezados `x-amzn-waf-*` en solicitudes que ninguna regla modifica. AWS documenta una regla de coincidencia de cadenas que bloquea las solicitudes cuyos nombres de encabezado ya empiezan por `x-amzn-waf-` (`Headers` con `MatchScope: KEY`, `STARTS_WITH`); colócala primero y haz que la aplicación solo confíe en estos encabezados en la ruta a través del WAF, que en el diseño de referencia es la única ruta ([cuaderno 08](./08-cdn-edge-delivery.md#edge-origin-path)).
- **Qué acción usar.** Los encabezados personalizados de solicitud solo se obtienen con acciones no bloqueantes, como Count o Allow; una solicitud bloqueada recibe los valores mediante un cuerpo o encabezado de respuesta personalizado.

<a id="crs-aws-mapping"></a>

## 8. Correspondencia de los conceptos de CRS con AWS WAF y dónde deja de funcionar

| Concepto de CRS o SecLang | Estructura más parecida en AWS WAF | Fidelidad |
|---|---|---|
| Variables (`ARGS`, `REQUEST_HEADERS`, `REQUEST_COOKIES`, JSON `ARGS`) | `FieldToMatch` (`AllQueryArguments`, `Headers`, `Cookies`, `JsonBody`, ...) | Parecida, pero una componente por instrucción, además de los límites de reenvío de la sección 6 |
| Cadena de transformaciones `t:` | `TextTransformations` por `Priority` | Parecida; los nombres y el comportamiento exacto difieren según la transformación |
| `@rx`, `@pm` | `RegexMatchStatement`, `RegexPatternSetReferenceStatement`, `ByteMatchStatement` | Intención parecida; difieren los dialectos de expresiones regulares (RE2 en Coraza y libpcre con excepciones en AWS WAF) |
| `@detectSQLi`, `@detectXSS` (libinjection) | `SqliMatchStatement` (`LOW`/`HIGH`), `XssMatchStatement` | **Aproximada**: AWS no documenta su motor de detección, así que los resultados pueden diferir para una misma cadena |
| `chain` | `AndStatement` | Parecida |
| `deny` / `pass` | `Block` / `Count` | Parecida; ten en cuenta que `Allow` de AWS también **termina** la evaluación, así que un Allow temprano omite todas las reglas posteriores |
| Puntuación de anomalías y umbral | No hay equivalente. Usa Count y etiquetas, y luego `LabelMatchStatement` con And/Or/Not | **Aproximada**: las etiquetas permiten una composición booleana («etiqueta A y etiqueta B»), no una suma con umbral. Hay que escribir explícitamente las combinaciones para expresar «dos señales débiles de cinco». |
| Niveles de paranoia | Elección de grupos administrados y `SensitivityLevel` | **Sin equivalente**: no existe un conmutador de niveles que añada o quite reglas |
| `SecRuleRemoveById` | `RuleActionOverrides` para Count | Parecida y mejor para la observabilidad: la regla sigue añadiendo etiquetas |
| `ctl:ruleRemoveTargetById` (una variable, una ruta) | No hay equivalente directo para reglas administradas. Anula la acción de la regla a Count, añade una regla de etiquetas que excluya la ruta y restablece la cobertura de los demás campos con tu propia instrucción sobre `JsonBody` `IncludedPaths` | **Poco precisa**: la exclusión se aplica por regla y ruta, y la cobertura a nivel de campo debe reconstruirse manualmente (sección 11) |
| `SecRuleEngine DetectionOnly` | Anulaciones a Count en todas las reglas o acciones Count en tus propias reglas | Parecida |
| Versiones de CRS | `Version` del grupo de reglas administradas | Parecida |
| Separador de argumentos (`SecArgumentSeparator`; `modsecurity.conf-recommended` de ModSecurity lo configura como `&` para `application/x-www-form-urlencoded`) | Análisis previo `REPLACE_SEMICOLONS_WITH_AMPERSANDS` (sección 2) | **No se puede trasladar a Coraza**: la página de directivas de Coraza enumera `SecArgumentSeparator` entre las directivas de ModSecurity que analiza y descarta |
| Envío de una puntuación o señal al backend | Interpolación dinámica de etiquetas en encabezados de solicitud `x-amzn-waf-` (sección 7) | Aproximada: valores de etiquetas, no una puntuación numérica |
| Pruebas de regresión de go-ftw | go-ftw en modo de nube (solo estado HTTP) frente a una ACL web de prueba aislada | Aproximada: no devuelve ID de reglas, solo códigos de estado |

Consecuencia práctica: una exclusión que requiere una línea en CRS puede requerir tres reglas en AWS WAF, y cada una cuesta WCU y necesita una prueba.

<a id="tuning-method"></a>

## 9. Método para ajustar falsos positivos

La [sección 10 del cuaderno 09](./09-edge-security-waf-ddos.md) ya presenta el plan de despliegue en modo de recuento, con coincidencias previstas y un criterio de reversión. Esta sección cubre el paso intermedio: convertir las coincidencias en exclusiones.

1. **Establece una línea de base sin bloquear.** Usa CRS con `SecRuleEngine DetectionOnly` o el umbral alto temporal documentado. En AWS WAF, anula las reglas administradas a Count. Ejecuta el tiempo suficiente para observar los ciclos semanales, los trabajos por lotes y las versiones.
2. **Recopila las pruebas que muestran las coincidencias no bloqueantes.** Para CRS, el registro de errores y auditoría del motor con el ID de regla, la variable que coincidió y el valor. Para AWS WAF, los registros (`nonTerminatingMatchingRules`, `ruleGroupList`, `labels`) y las métricas de etiquetas. Las solicitudes de muestra y las métricas de la ACL web pueden ocultar las coincidencias Count de los grupos de reglas administradas (sección 9 del cuaderno 09).
3. **Clasifica cada coincidencia** como verdadero positivo (un ataque o un escáner), falso positivo (tráfico legítimo) o desconocido. Agrupa los falsos positivos por ID de regla, variable y ruta. El mismo campo en la misma ruta es un solo problema, sin importar cuántas solicitudes haya generado.
4. **Corrige la causa cuando puedas.** Si tu propia regla está mal, corrige el componente, la transformación o el patrón. Si la aplicación envía algo inusual, como un campo de texto libre en un encabezado, considera cambiar la aplicación.
5. **Escribe la exclusión más acotada:** regla, luego campo, luego ruta y, por último, método. En CRS, es `ctl:ruleRemoveTargetById` dentro de una condición de ruta. En AWS WAF, es una anulación a Count más una regla de etiquetas, y cobertura de tus propias reglas cuando haga falta. **Nunca deshabilites un grupo de reglas completo, una etiqueta completa ni el motor para corregir un solo campo.** Registra el responsable y la fecha de vencimiento.
6. **Prueba la exclusión en regresión** (sección 10) con la solicitud benigna que la provocó y con solicitudes maliciosas conocidas similares.
7. **Promueve un cambio a la vez** al modo de bloqueo, con el criterio de reversión del cuaderno 09.
8. **Supervisa y vuelve a evaluar.** Los nuevos campos de la aplicación, las nuevas versiones de CRS y las nuevas versiones de reglas administradas pueden generar nuevos falsos positivos. Vuelve a ejecutar el corpus antes de cada actualización.

| Prueba | Qué demuestra | Qué no demuestra |
|---|---|---|
| Un ID de regla y una variable coincidente en una solicitud legítima conocida | Que la regla se activa con ese campo | Que ese campo nunca se use para ataques |
| Cero coincidencias tras una exclusión | Que la solicitud benigna ya no coincide | Que los ataques en ese campo sigan detectándose (por diseño, no es así) |
| Solicitudes maliciosas conocidas que siguen coincidiendo en la misma ruta | Que otros campos y reglas siguen protegiendo la ruta | La cobertura de codificaciones que no hayas incluido |

<a id="regression-testing"></a>

## 10. Pruebas de regresión de reglas

Una exclusión es un cambio de código en un control de seguridad. Necesita pruebas que fallen si alguien la amplía más adelante.

**go-ftw** es el ejecutor de pruebas del proyecto CRS; la página de pruebas de CRS lo llama «el sucesor del ejecutor de pruebas ftw que se usaba anteriormente» (según el README de go-ftw, FTW significa Framework for Testing WAFs). Las pruebas son archivos YAML con los campos de nivel superior `meta`, `rule_id` y `tests`. Cada prueba tiene `test_id`, `desc` y `stages`. Cada etapa tiene `input` (método, URI, encabezados, datos y destino) y `output`. La salida es una comprobación de estado (`status`) o comprobaciones de registros (`log` con `expect_ids` o `no_expect_ids`). De manera predeterminada, go-ftw lee el registro del WAF para ver qué ID de reglas se activaron. En **modo de nube** (`--cloud` o `mode: 'cloud'` en su configuración), decide únicamente a partir de los códigos de estado HTTP, que es el modo de usarlo con un WAF cuyos registros no puede leer, como una ACL web de prueba. Asocia esa ACL web de prueba con un ALB interno de prueba y ejecuta go-ftw desde un host dentro de la misma VPC, o asóciala con una distribución de CloudFront de prueba con un origen de VPC; nunca pongas delante un balanceador de carga accesible desde Internet para hacer pruebas. Las propias pruebas de CRS para la regla 942100 incluyen el cuerpo malicioso conocido `var=1234 OR 1=1`. Las pruebas de la fase de respuesta usan Albedo, un servidor backend sencillo para probar WAF.

Este archivo de prueba se escribió para este cuaderno siguiendo la estructura de los archivos de prueba de CRS. Está pensado para una instancia de prueba aislada en `127.0.0.1`, nunca para producción ni para sistemas de terceros:

```yaml
---
meta:
  author: "platform-team"
  description: "Exclusion 1100 for /api/search (worked scenario, not run)"
rule_id: 942100
tests:
  - test_id: 1
    desc: "Benign search phrase in json.query on /api/search is not flagged"
    stages:
      - input:
          dest_addr: 127.0.0.1
          port: 80
          method: POST
          uri: "/api/search"
          headers:
            Host: localhost
            User-Agent: "OWASP CRS test agent"
            Content-Type: application/json
          data: '{"query":"how to use union select in postgres","filters":{"category":"books"}}'
        output:
          log:
            no_expect_ids: [942100]
  - test_id: 2
    desc: "Known-bad string in another field on the same path is still flagged"
    stages:
      - input:
          dest_addr: 127.0.0.1
          port: 80
          method: POST
          uri: "/api/search"
          headers:
            Host: localhost
            User-Agent: "OWASP CRS test agent"
            Content-Type: application/json
          data: '{"query":"books","filters":{"category":"1234 OR 1=1"}}'
        output:
          log:
            expect_ids: [942100]
```

**Diseña el corpus en torno a los límites de la exclusión**, no en torno a ataques en general:

| Caso | Resultado esperado | Motivo |
|---|---|---|
| La solicitud legítima que causó el falso positivo | No marcada | La corrección funciona |
| Contenido malicioso conocido en **otro campo** de la misma ruta | Marcado | La exclusión está limitada al campo |
| Contenido malicioso conocido en el **mismo campo** de **otra ruta** | Marcado | La exclusión está limitada a la ruta |
| Contenido malicioso conocido en el **mismo campo** y la misma ruta | No marcado por la regla excluida (**riesgo residual**, documentado) | Muestra exactamente qué sacrificaste; otras reglas o controles de la aplicación deben cubrirlo |
| Contenido malicioso conocido en el mismo campo de una **ruta similar**, como `/api/search-export` | Marcado | Detecta si alguien flexibiliza después la coincidencia exacta de la ruta y amplía silenciosamente la exclusión |

El cuarto caso es el que los equipos olvidan escribir. Sin él, nadie puede decir cuánto cuesta la exclusión.

<a id="fp-exercise"></a>

## 11. Ejercicio de escritorio: un falso positivo de SQLi en un campo JSON de búsqueda

Ejercicio de escritorio. **Escenario resuelto, no medido.** Los registros que aparecen a continuación son ficticios, las direcciones provienen de rangos de documentación y no se probó si un motor real marcaría esta frase exacta.

**Escenario.** Un sitio de documentación para desarrolladores sirve `POST /api/search` con un cuerpo JSON. El cuerpo tiene `query`, un campo de texto libre, y `filters.category`. Los usuarios buscan tutoriales de SQL, por lo que `query` contiene con frecuencia palabras clave de SQL. La misma aplicación se ejecuta detrás de dos pilas:

- **Pila A**: Coraza con CRS v4 en PL1, dentro del clúster y detrás del ALB interno.
- **Pila B**: AWS WAF en la distribución de CloudFront, con `AWSManagedRulesSQLiRuleSet` en la prioridad 20.

La ruta del perímetro es la de referencia: CloudFront, origen de VPC y ALB interno ([cuaderno 08](./08-cdn-edge-delivery.md#edge-origin-path)). Ninguna parte de la corrección puede añadir un balanceador de carga accesible desde Internet ni una regla de CIDR pública.

**Extracto de registros de la pila A (ficticio, campos simplificados):**

| Hora (UTC) | Regla | Fase | Variable coincidente | Valor coincidente | Mensaje | Efecto |
|---|---|---|---|---|---|---|
| 10:02:11 | 942100 | 2 | `ARGS:json.query` | `how to use union select in postgres` | Ataque de inyección SQL detectado mediante libinjection | +5 a la puntuación de entrada de PL1 |
| 10:02:11 | 949110 | 2 | `TX:BLOCKING_INBOUND_ANOMALY_SCORE` | `5` | Se superó la puntuación de anomalías de entrada (puntuación total: 5) | `deny`, 403 |

**Extracto de registros de la pila B (ficticio, nombres de campos reales, algunos campos omitidos):**

```json
{
  "timestamp": 1797328931000,
  "formatVersion": 1,
  "terminatingRuleId": "aws-sqli",
  "terminatingRuleType": "MANAGED_RULE_GROUP",
  "action": "BLOCK",
  "terminatingRuleMatchDetails": [
    { "conditionType": "SQL_INJECTION", "sensitivityLevel": "LOW", "matchedData": ["union", "select"] }
  ],
  "ruleGroupList": [
    { "ruleGroupId": "...", "terminatingRule": { "ruleId": "SQLi_BODY", "action": "BLOCK", "ruleMatchDetails": null } }
  ],
  "nonTerminatingMatchingRules": [],
  "httpRequest": { "clientIp": "203.0.113.45", "uri": "/api/search", "httpMethod": "POST" },
  "labels": [ { "name": "awswaf:managed:aws:sql-database:SQLi_Body" } ]
}
```

Durante siete días, 3,400 bloqueos de este tipo provinieron de 2,900 direcciones de cliente distintas, y el equipo de soporte confirmó que cada solicitud de muestra correspondía a una búsqueda de un usuario real. No interviene ninguna otra regla ni ruta.

**Tareas:**

1. **(a) Exclusión de CRS.**
   - Escribe la exclusión de ejecución más acotada para la pila A. Asígnale un ID de regla del rango local e indica en qué archivo va y en qué fase se ejecuta.
   - Explica por qué la exclusión se dirige a 942100 y no a 949110.
   - Explica por qué `SecRuleRemoveById 942100` y `SecRuleUpdateTargetById 942100 "!ARGS:json.query"` abarcan más que tu solución.
2. **(b) Equivalente en AWS WAF.**
   - Escribe las reglas para la pila B: la anulación, la regla de etiquetas y sus prioridades.
   - Indica si sería aceptable una instrucción de reducción de ámbito en el grupo y por qué.
   - Indica qué cobertura de `filters.category` en `/api/search` mantiene tu diseño y añade una regla para restablecerla si se pierde.
   - Estima las WCU adicionales según la sección 6.
3. **(c) Casos de regresión.** Escribe el corpus de la sección 10 para ambas pilas. Para la pila B, indica qué puede y qué no puede comprobar go-ftw en modo de nube.
4. **(d) Criterios de promoción.**
   - Define las pruebas y la duración necesarias antes de que cada cambio bloquee.
   - Define quién aprueba el cambio.
   - Define el criterio de reversión. Usa el formato de la sección 10 del cuaderno 09, pero no copies sus números.
5. **Riesgo residual.** Escribe un párrafo sobre lo que un atacante obtiene en `query` en `/api/search` y qué control debe cubrirlo en su lugar, por ejemplo, consultas parametrizadas en el backend de búsqueda.

<details>
<summary>Esquema de respuesta de referencia (consúltalo después de escribir la tuya)</summary>

**(a)** Archivo `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`, fase 1:

```apache
SecRule REQUEST_FILENAME "@streq /api/search" \
    "id:1100,phase:1,pass,t:none,nolog,ctl:ruleRemoveTargetById=942100;ARGS:json.query"
```

- **Por qué 942100:** 949110 solo compara la puntuación con el umbral. Excluir 949110 deshabilitaría el bloqueo para todas las reglas. La regla 942100 es la que coincidió con el campo.
- **Por qué las alternativas abarcan más:**
  - `SecRuleRemoveById 942100` elimina la regla para todos los campos y todas las rutas.
  - `SecRuleUpdateTargetById` elimina `json.query` de la regla 942100 en todas las rutas.
- **Comprobaciones que todavía debes hacer:**
  - Confirma el nombre de la variable en el registro de tu propio motor.
  - Confirma que `REQUEST_FILENAME` contiene la ruta normalizada.
  - Añadir una condición de método con una cadena en `REQUEST_METHOD` acota aún más la exclusión.

**(b)**

- **Prioridad 20:** el grupo administrado con `SQLi_BODY` anulado a Count (el JSON de la sección 7).
- **Prioridad 21:** una regla que bloquea cuando la etiqueta `SQLi_Body` está presente y la ruta **no** es `/api/search`:

```json
{
  "Name": "sqli-body-except-search",
  "Priority": 21,
  "Statement": {
    "AndStatement": {
      "Statements": [
        { "LabelMatchStatement": { "Scope": "LABEL", "Key": "awswaf:managed:aws:sql-database:SQLi_Body" } },
        { "NotStatement": { "Statement": { "ByteMatchStatement": {
            "SearchString": "/api/search", "FieldToMatch": { "UriPath": {} },
            "TextTransformations": [{ "Priority": 0, "Type": "NORMALIZE_PATH" }],
            "PositionalConstraint": "EXACTLY" } } } }
      ]
    }
  },
  "Action": { "Block": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "sqli-body-except-search" }
}
```

En `/api/search`, este diseño deja de bloquear la inyección SQL en cualquier parte del cuerpo, no solo en `query`. Es menos preciso que la solución de CRS. Para restablecer la cobertura de los demás campos:

- **Prioridad 22:** añade una regla que exija que la ruta sea exactamente `/api/search` **y** aplique un `SqliMatchStatement` a `JsonBody` con esta configuración:
  - `"MatchPattern": { "IncludedPaths": ["/filters/category"] }`
  - `"MatchScope": "VALUE"`
  - `"InvalidFallbackBehavior": "EVALUATE_AS_STRING"`
  - `"OversizeHandling": "MATCH"`
  - Transformaciones de texto `URL_DECODE` (prioridad 0) y `HTML_ENTITY_DECODE` (prioridad 1).
  - Acción Block.
- **Riesgo de mantenimiento:** `IncludedPaths` enumera los campos que se van a inspeccionar, por lo que un campo que se añada más adelante a la API no se inspeccionará hasta que alguien lo agregue. Inclúyelo en la lista de comprobación de versiones.
- **Reducción de ámbito:** una instrucción de reducción de ámbito en el grupo que excluyera `/api/search` descartaría **todas** las reglas de bases de datos SQL para esa ruta, incluidas las reglas de encabezados, cookies y argumentos de consulta. Recházala.
- **Visibilidad opcional:** la regla `forward-sqli-labels` de la sección 7, con prioridad 23, permite al backend de búsqueda registrar qué solicitudes a `/api/search` habría bloqueado la regla administrada. No restablece ninguna protección.
- **Otras reglas:** comprueba también en los registros `SQLiExtendedPatterns_BODY`. Si también coincide con el campo, necesita el mismo tratamiento.
- **Estimación de WCU:**
  - Prioridad 21: 1 por la coincidencia de etiquetas, más 2 por la coincidencia exacta de bytes, más 10 por una transformación.
  - Prioridad 22: 60 por la instrucción SQLi para JSON, más entre 2 y 12 aproximadamente por la coincidencia de ruta.
  - Entre 75 y 85 WCU en total, aproximadamente. Confírmalo con `CheckCapacity`.

**(c)** Las cinco filas de la tabla de la sección 10, escritas para ambas pilas:

- **Pila A:** el archivo go-ftw anterior, ampliado con las pruebas 3 a 5.
- **Pila B:** asocia una ACL web de prueba aislada a un ALB interno de prueba y ejecuta go-ftw en modo de nube desde un host dentro de la misma VPC (o usa una distribución de CloudFront de prueba con un origen de VPC); nunca uses un balanceador de carga accesible desde Internet. Esto permite comprobar si la respuesta es 403 o no.
  - No puede indicar qué regla coincidió.
  - Lee en los registros de la ACL web de prueba `terminatingRuleId` y las etiquetas.

**(d)** Criterios de ejemplo:

- **Duración:** la exclusión se ejecuta durante 7 días con la regla afectada todavía en modo de detección o Count.
- **Pruebas:**
  - Cero coincidencias de 942100 en `ARGS:json.query` en `/api/search`.
  - Los cinco casos de regresión se superan en ambas pilas.
  - Las coincidencias Count en otras rutas no cambian con respecto a la línea de base.
  - La métrica de etiquetas para `SQLi_Body` en otras rutas no cambia.
- **Aprobación:** el responsable de seguridad de aplicaciones aprueba el cambio, y la exclusión tiene fecha de vencimiento y se revisa con cada actualización de versión de CRS o de reglas administradas.
- **Reversión:** si la tasa de solicitudes bloqueadas en cualquier ruta distinta de `/api/search` supera la línea de base de 7 días durante 15 minutos después de la promoción, el ingeniero de guardia revierte la regla de etiquetas a Count y registra el cambio.

</details>

**Criterios de revisión:**

- Cada exclusión especifica una regla, una variable o etiqueta y una ruta. No se deshabilita nada en todo el grupo.
- La exclusión de CRS se coloca antes de CRS y se ejecuta en una fase anterior a la regla afectada.
- El diseño de AWS indica claramente qué cobertura pierde en `/api/search` y cómo restablece el resto.
- El corpus de regresión incluye el caso de riesgo residual y el caso de la ruta similar.
- Ninguna prueba se dirige a producción ni a terceros, y ningún cambio de diseño expone el origen.

## 12. Entregables y criterios de finalización

| Entregable | Criterios de finalización |
|---|---|
| Hoja de anatomía de reglas | Para tres reglas que ejecutes, el componente, la cadena de transformaciones, el operador y la acción, cada uno con una evasión conocida o un riesgo de falso positivo |
| Nota de configuración de CRS | Niveles de paranoia de bloqueo y detección, umbrales, procesador de cuerpos para `application/json` y ubicación de los archivos de exclusión |
| Registro de exclusiones | Cada exclusión con regla, variable o etiqueta, ruta, método, motivo, responsable, fecha de vencimiento y archivo de prueba que la cubre |
| Diseño de reglas de AWS WAF | Anulaciones, reglas de etiquetas, versiones fijadas o predeterminadas con el motivo y el resultado de `CheckCapacity` |
| Corpus de regresión | Los cinco casos límite de cada exclusión y la línea de base maliciosa conocida para 942100 |

Has terminado cuando puedas explicar lo siguiente con fuentes:

- Por qué una regla de detección de CRS con `block` no bloquea por sí sola.
- Cómo se combinan los umbrales y las puntuaciones de gravedad predeterminados.
- Por qué ajustas primero en PL1 antes de subir el nivel de paranoia.
- Qué exclusión elimina menos protección.
- Cómo las etiquetas de AWS WAF aproximan la puntuación y dónde falla esa aproximación.
- Por qué es peligroso escribir mal el nombre de una regla administrada en una anulación.

Revisa el modelo de AWS WAF en el [cuaderno 09](./09-edge-security-waf-ddos.md) y los límites de inspección en [Seguridad de WAF, perímetro y API](../../security/14-waf-edge-api-security.md), y luego responde el [cuestionario](../../quizzes/networking/expert/11-waf-rule-engineering-quiz.md).

## Referencias

OWASP CRS

- [Documentación de CRS](https://coreruleset.org/docs/): [Puntuación de anomalías](https://coreruleset.org/docs/2-how-crs-works/2-1-anomaly_scoring/index.html) (umbrales 5 y 4, puntuaciones de gravedad, archivos de evaluación de bloqueo, bloqueo anticipado), [Niveles de paranoia](https://coreruleset.org/docs/2-how-crs-works/2-2-paranoia_levels/index.html), [Falsos positivos y ajuste](https://coreruleset.org/docs/2-how-crs-works/2-3-false-positives-and-tuning/index.html) (cuatro tipos de exclusión, ubicación y ejemplos)
- [ID de reglas](https://coreruleset.org/docs/3-about-rules/ruleid/index.html), [Las reglas](https://coreruleset.org/docs/3-about-rules/rules/index.html) (organización de archivos)
- [Complementos](https://coreruleset.org/docs/4-about-plugins/4-1-plugins/index.html), [Instalación](https://coreruleset.org/docs/1-getting-started/1-1-crs-installation/index.html) (versión más reciente mencionada; los paquetes de exclusión de aplicaciones se reemplazaron por complementos), [Opciones de integración con motores](https://coreruleset.org/docs/1-getting-started/1-4-engine_integration_options/index.html) (compatibilidad con ModSecurity v2, v3 y Coraza)
- [Modo de detección tradicional (obsoleto)](https://coreruleset.org/docs/5-advanced-topics/5-1-self-contained-mode/index.html)
- [Prueba del conjunto de reglas](https://coreruleset.org/docs/6-development/6-5-testing-the-rule-set/index.html) (go-ftw, Albedo)
- Archivos del repositorio de CRS en la etiqueta de lanzamiento `v4.31.0`: [crs-setup.conf.example](https://github.com/coreruleset/coreruleset/blob/v4.31.0/crs-setup.conf.example), [REQUEST-901-INITIALIZATION.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-901-INITIALIZATION.conf), [REQUEST-942-APPLICATION-ATTACK-SQLI.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-942-APPLICATION-ATTACK-SQLI.conf), [REQUEST-949-BLOCKING-EVALUATION.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-949-BLOCKING-EVALUATION.conf), [Pruebas de regresión de 942100](https://github.com/coreruleset/coreruleset/blob/v4.31.0/tests/regression/tests/REQUEST-942-APPLICATION-ATTACK-SQLI/942100.yaml)
- [README de go-ftw](https://github.com/coreruleset/go-ftw) (formato YAML y modo de nube), [Registro de complementos de CRS](https://github.com/coreruleset/plugin-registry)

Motores SecLang

- Coraza: [Sintaxis de SecLang](https://coraza.io/docs/seclang/syntax/), [Directivas](https://coraza.io/docs/seclang/directives/), [Acciones](https://coraza.io/docs/seclang/actions/), [Operadores](https://coraza.io/docs/seclang/operators/), [Transformaciones](https://coraza.io/docs/seclang/transformations/), [Variables](https://coraza.io/docs/seclang/variables/), [Flujo de ejecución](https://coraza.io/docs/seclang/execution-flow/), [Introducción](https://coraza.io/docs/tutorials/introduction/), [Código fuente del procesador de cuerpos JSON](https://github.com/corazawaf/coraza/blob/main/internal/bodyprocessors/json.go)
- ModSecurity: [Manual de referencia v2.x](https://github.com/owasp-modsecurity/ModSecurity/wiki/Reference-Manual-(v2.x)) y [v3.x](https://github.com/owasp-modsecurity/ModSecurity/wiki/Reference-Manual-(v3.x)) (marcados como obsoletos por el proyecto), [modsecurity.conf-recommended](https://github.com/owasp-modsecurity/ModSecurity/blob/v3/master/modsecurity.conf-recommended) (regla 200001)

Guía para desarrolladores de AWS WAF

- [Transformaciones de texto](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-transformation.html), [Transformaciones de texto previas al análisis](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-preparse-transformation.html), [Interpolación dinámica de etiquetas](https://docs.aws.amazon.com/waf/latest/developerguide/waf-dynamic-label-interpolation.html), [Inserción de encabezados de solicitud personalizados](https://docs.aws.amazon.com/waf/latest/developerguide/customizing-the-incoming-request.html) (prefijo `x-amzn-waf-` y regla contra prefijos suplantados), [Historial de documentos](https://docs.aws.amazon.com/waf/latest/developerguide/doc-history.html), [Coincidencia de cadenas](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-string-match.html), [Coincidencia de conjuntos de patrones de expresiones regulares](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-regex-pattern-set-match.html), [Inyección SQL](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-sqli-match.html), [Scripting entre sitios](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-xss-match.html), [Coincidencia de etiquetas](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-label-match.html), [Instrucción AND](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-and.html), [Instrucción de grupo de reglas administradas](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-managed-rule-group.html), [Instrucciones de reducción de ámbito](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-scope-down-statements.html)
- [Ejemplos de coincidencia de etiquetas](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-label-match-examples.html), [Unidades de capacidad de ACL web](https://docs.aws.amazon.com/waf/latest/developerguide/aws-waf-capacity-units.html)
- [Grupos de reglas administradas con versiones](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning.html), [Versión LATEST del grupo de reglas administradas Bot Control](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-latest.html), [Vencimiento de versiones](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-expiration.html), [Prácticas recomendadas para las versiones](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-best-practice.html)
- [Grupos de reglas específicos para cada caso de uso](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-use-case.html) (grupo de bases de datos SQL, 200 WCU, nombres de reglas y etiquetas)
- [Supervisión y ajuste](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html) (mitigación de falsos positivos), [Campos de los registros](https://docs.aws.amazon.com/waf/latest/developerguide/logging-fields.html), [Ejemplos de registros](https://docs.aws.amazon.com/waf/latest/developerguide/logging-examples.html) (ubicación del cuerpo JSON indicada como `UNKNOWN`)

Referencia de la API de AWS WAF

- [Statement](https://docs.aws.amazon.com/waf/latest/APIReference/API_Statement.html), [Rule](https://docs.aws.amazon.com/waf/latest/APIReference/API_Rule.html) (`RuleLabels`, `OverrideAction`), [OverrideAction](https://docs.aws.amazon.com/waf/latest/APIReference/API_OverrideAction.html), [FieldToMatch](https://docs.aws.amazon.com/waf/latest/APIReference/API_FieldToMatch.html), [JsonBody](https://docs.aws.amazon.com/waf/latest/APIReference/API_JsonBody.html), [JsonMatchPattern](https://docs.aws.amazon.com/waf/latest/APIReference/API_JsonMatchPattern.html), [TextTransformation](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html), [SqliMatchStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_SqliMatchStatement.html), [LabelMatchStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_LabelMatchStatement.html), [ManagedRuleGroupStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_ManagedRuleGroupStatement.html), [RuleActionOverride](https://docs.aws.amazon.com/waf/latest/APIReference/API_RuleActionOverride.html), [ListAvailableManagedRuleGroupVersions](https://docs.aws.amazon.com/waf/latest/APIReference/API_ListAvailableManagedRuleGroupVersions.html)

Estándares

- [RFC 3986, sección 2.1](https://www.rfc-editor.org/rfc/rfc3986.html#section-2.1) (codificación porcentual), [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901.html) (JSON Pointer, usado por `IncludedPaths`), [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html) (direcciones de documentación)

Alcance del examen (usado solo para elegir temas)

- [AWS Certified Advanced Networking - Specialty (ANS-C01): Dominio 4](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01-domain4.html)
