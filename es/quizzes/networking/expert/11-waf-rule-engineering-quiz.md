# 11. Ingeniería de reglas WAF: anatomía de las reglas, OWASP CRS y cuestionario de ajuste de AWS WAF

> **Última actualización**: 15 de diciembre de 2026

Volver al [cuaderno](../../../networking/expert/11-waf-rule-engineering.md).
Elige una respuesta por pregunta y explica qué regla del cuaderno la respalda.
Estos son ejercicios de razonamiento de diseño, no afirmaciones de que se haya implementado una regla o enviado una solicitud.

1. Una regla busca una comilla simple en un argumento de consulta, y el valor que inspecciona se ha decodificado de URL exactamente una vez en total (motor más transformaciones). La aplicación que hay detrás lo decodifica dos veces. ¿Qué ocurre con la entrada `%2527`?
   - A) La regla coincide, porque la decodificación de URL se repite siempre hasta que no quedan caracteres `%`.
   - B) La regla ve `%27` y no coincide, mientras que la aplicación acaba obteniendo `'`: la regla se evade.
   - C) La regla rechaza la solicitud porque `%25` no es válido.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La regla ve `%27` y no coincide, mientras que la aplicación acaba obteniendo `'`: la regla se evade.**

**Explicación:** `%25` es el signo de porcentaje codificado, así que una decodificación convierte `%2527` en `%27` y una segunda lo convierte en `'`. Una regla debe normalizar el valor de la misma manera que la aplicación. Decodificar más veces de las que lo hace la aplicación también puede crear falsos positivos; por eso Coraza advierte que no se decodifique dos veces, salvo que ese sea el propósito.

</details>

2. Una regla debe detectar `<` oculto en `%26lt%3B`. ¿Qué orden de transformación lo encuentra?
   - A) Primero `URL_DECODE` y después `HTML_ENTITY_DECODE`.
   - B) Primero `HTML_ENTITY_DECODE` y después `URL_DECODE`.
   - C) Cualquiera de los dos órdenes, porque las transformaciones son conmutativas.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Primero `URL_DECODE` y después `HTML_ENTITY_DECODE`.**

**Explicación:** La decodificación de URL produce `&lt;` y, a continuación, la decodificación de entidades produce `<`. En el orden inverso, el decodificador de entidades no encuentra ninguna entidad y el decodificador de URL deja `&lt;`. AWS WAF aplica las transformaciones desde la `Priority` más baja hasta la más alta, y SecLang aplica las acciones `t:` en el orden en que se escriben.

</details>

3. La regla 942100 de CRS tiene la acción `block`, pero en una instalación predeterminada de CRS no detiene por sí sola la solicitud. ¿Por qué?
   - A) `block` ejecuta la acción disruptiva de `SecDefaultAction`, que `crs-setup.conf.example` establece en `pass`; la regla suma puntos a la puntuación de anomalía y la regla 949110 usa después `deny`.
   - B) `block` solo funciona en la fase 5.
   - C) Las reglas de CRS siempre están en modo `DetectionOnly`.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) `block` ejecuta la acción disruptiva de `SecDefaultAction`, que `crs-setup.conf.example` establece en `pass`; la regla suma puntos a la puntuación de anomalía y la regla 949110 usa después `deny`.**

**Explicación:** Esto es puntuación de anomalía. Las reglas de detección registran eventos y suman puntos con `setvar`. La evaluación de bloqueo en `REQUEST-949-BLOCKING-EVALUATION.conf` compara el total con el umbral de entrada en la fase 2 y deniega la solicitud si se alcanza. La fase 5 es la fase de registro y no puede bloquear.

</details>

4. Con los valores predeterminados de CRS, ¿qué conjunto de coincidencias de entrada se deniega?
   - A) Una coincidencia `WARNING`.
   - B) Una coincidencia `WARNING` y una `NOTICE`.
   - C) Una coincidencia `NOTICE`.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Una coincidencia `WARNING` y una `NOTICE`.**

**Explicación:** El umbral de entrada predeterminado es 5. `WARNING` suma 3 y `NOTICE` suma 2, así que juntas alcanzan 5 y la solicitud se deniega porque la comparación es «mayor o igual que». Una sola coincidencia `WARNING` (3) o `NOTICE` (2) queda por debajo de 5. Una sola coincidencia `CRITICAL` (5) basta, por lo que 942100 se comporta como un bloqueo inmediato.

</details>

5. Un equipo quiere probar PL2 sin bloquear nada nuevo. ¿Qué configuración permite hacerlo en CRS v4?
   - A) Elevar `tx.blocking_paranoia_level` a 2 y el umbral de entrada a 10.
   - B) Eliminar todas las reglas PL1 y habilitar PL2.
   - C) Mantener `tx.blocking_paranoia_level` en 1 y establecer `tx.detection_paranoia_level` en 2, para que las reglas PL2 se ejecuten y registren eventos, pero no cuenten para el umbral.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Mantener `tx.blocking_paranoia_level` en 1 y establecer `tx.detection_paranoia_level` en 2, para que las reglas PL2 se ejecuten y registren eventos, pero no cuenten para el umbral.**

**Explicación:** La documentación de CRS denomina a esto nivel de paranoia de ejecución. Las reglas que superan el nivel de bloqueo se ejecutan, pero nunca cuentan para el umbral. El equipo ajusta las exclusiones para corregir los falsos positivos de esas reglas y luego eleva el nivel de bloqueo. CRS considera una mala práctica elevar el umbral para tolerar falsos positivos.

</details>

6. Un operador de CRS necesita una exclusión **en tiempo de ejecución** (`ctl:ruleRemoveTargetById`) y una exclusión **en tiempo de configuración** (`SecRuleRemoveById`). ¿Dónde va cada una?
   - A) Ambas van en `crs-setup.conf`.
   - B) La exclusión en tiempo de ejecución va en `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`, antes de CRS; la exclusión en tiempo de configuración va en `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf`, después de CRS.
   - C) La exclusión en tiempo de ejecución va después de CRS y la exclusión en tiempo de configuración va antes de CRS.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La exclusión en tiempo de ejecución va en `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`, antes de CRS; la exclusión en tiempo de configuración va en `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf`, después de CRS.**

**Explicación:** Una exclusión en tiempo de ejecución es una `SecRule` que debe ejecutarse antes de la regla que modifica. Una directiva en tiempo de configuración solo puede eliminar una regla después de que esta se haya definido; por eso Coraza indica que `SecRuleRemoveById` debe ir después del `Include` que carga las reglas.

</details>

7. La regla 942100 señala el campo legítimo `json.query` en `/api/search`. ¿Qué cambio elimina la menor cantidad de protección?
   - A) `SecRuleRemoveById 942100`.
   - B) `SecRuleUpdateTargetById 942100 "!ARGS:json.query"`.
   - C) Una regla en tiempo de ejecución que, solo para la ruta `/api/search`, aplica `ctl:ruleRemoveTargetById=942100;ARGS:json.query`.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Una regla en tiempo de ejecución que, solo para la ruta `/api/search`, aplica `ctl:ruleRemoveTargetById=942100;ARGS:json.query`.**

**Explicación:** La opción A elimina la regla en todas partes, y la opción B elimina el campo de la regla en todas las rutas. La opción C excluye una variable de una regla en una sola ruta, de modo que los demás campos y rutas siguen protegidos por la regla 942100. El campo sigue teniendo un riesgo residual, que el corpus de regresión debe registrar.

</details>

8. ¿Por qué un campo JSON como `query` no aparece como argumento en algunas configuraciones de SecLang?
   - A) SecLang no puede inspeccionar JSON.
   - B) El procesador del cuerpo JSON no se usa de forma implícita: una regla como la regla 200001 recomendada por ModSecurity debe establecer `ctl:requestBodyProcessor=JSON` para `application/json`, y las propias reglas de inicialización de CRS solo cubren los tipos `application/x-amz-json-*` y `+json`.
   - C) Los argumentos JSON solo están disponibles en la fase 1.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) El procesador del cuerpo JSON no se usa de forma implícita: una regla como la regla 200001 recomendada por ModSecurity debe establecer `ctl:requestBodyProcessor=JSON` para `application/json`, y las propias reglas de inicialización de CRS solo cubren los tipos `application/x-amz-json-*` y `+json`.**

**Explicación:** Coraza documenta que los procesadores JSON y XML nunca se usan de forma implícita. Los argumentos del cuerpo existen en la fase 2, no en la fase 1. El nombre de variable que se debe usar en una exclusión es el que registra el motor; Coraza asigna a los valores JSON el nombre `json.` seguido de la ruta de la clave.

</details>

9. Añades una instrucción de reducción del alcance a `AWSManagedRulesSQLiRuleSet` para excluir `/api/search`. ¿Qué ocurre con una solicitud a `/api/search`?
   - A) Se considera que no coincide con todo el grupo de reglas, por lo que ninguna de las reglas de bases de datos SQL —incluidas las reglas para encabezados, cookies y argumentos de consulta— la inspecciona.
   - B) Solo se omite `SQLi_BODY`.
   - C) La instrucción de reducción del alcance aplica sus propias transformaciones y luego el grupo inspecciona la solicitud transformada.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Se considera que no coincide con todo el grupo de reglas, por lo que ninguna de las reglas de bases de datos SQL —incluidas las reglas para encabezados, cookies y argumentos de consulta— la inspecciona.**

**Explicación:** Una instrucción de reducción del alcance solo selecciona qué solicitudes llegan al grupo. No transmite al grupo las transformaciones que aplica ni puede cambiar la forma en que el grupo inspecciona. Por eso es una solución demasiado amplia para un solo campo JSON.

</details>

10. En una entrada de `RuleActionOverrides`, escribes `"Name": "SQLI_BODY"` en lugar de `SQLi_BODY`. ¿Qué hace AWS WAF?
   - A) Rechaza la actualización de la ACL web con un error de validación.
   - B) Ignora silenciosamente la anulación en un grupo de reglas administrado, por lo que `SQLi_BODY` sigue bloqueando.
   - C) Reconoce el nombre sin distinguir mayúsculas y minúsculas y aplica la anulación.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Ignora silenciosamente la anulación en un grupo de reglas administrado, por lo que `SQLi_BODY` sigue bloqueando.**

**Explicación:** Los nombres de las reglas en las anulaciones distinguen entre mayúsculas y minúsculas. En los grupos de reglas administrados, AWS WAF ignora silenciosamente una anulación con un nombre no válido; solo los grupos de reglas propiedad del cliente provocan que se rechace la actualización. Copia el nombre de la documentación y confirma la anulación en los registros (`overriddenAction`).

</details>

11. ¿Qué diseño de AWS WAF se aproxima más a la puntuación de anomalía de CRS?
   - A) Una `SqliMatchStatement` con `SensitivityLevel` establecido en `HIGH`.
   - B) Una regla basada en la tasa con un límite de 5.
   - C) Reglas en `Count` que añaden etiquetas, seguidas de una regla que usa `LabelMatchStatement` con And, Or y Not; esto permite combinaciones booleanas, no una puntuación con umbral.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Reglas en `Count` que añaden etiquetas, seguidas de una regla que usa `LabelMatchStatement` con And, Or y Not; esto permite combinaciones booleanas, no una puntuación con umbral.**

**Explicación:** AWS WAF no tiene puntuación de anomalía. Se pueden combinar las etiquetas de reglas anteriores, pero hay que escribir como combinaciones explícitas la condición «cualquiera de dos de cinco señales débiles». La sensibilidad modifica la detección de una instrucción, y una regla basada en la tasa cuenta solicitudes, no señales.

</details>

12. Calcula las WCUs de una `SqliMatchStatement` con `LOW` sobre `JsonBody` y las transformaciones `URL_DECODE` y `HTML_ENTITY_DECODE`, e indica cuál es la comprobación de referencia.
   - A) 60 (base 20, duplicada para el cuerpo JSON a 40, más 10 por transformación); confirmar con `CheckCapacity`.
   - B) 20, porque las transformaciones son gratuitas.
   - C) 200, porque la inyección SQL siempre cuesta tanto como el grupo administrado.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) 60 (base 20, duplicada para el cuerpo JSON a 40, más 10 por transformación); confirmar con `CheckCapacity`.**

**Explicación:** La guía para desarrolladores indica una base de 20 con `LOW` (30 con `HIGH`), duplica la base para el cuerpo JSON y suma 10 por cada transformación de texto. La cifra de 200 WCU corresponde a la capacidad fija del grupo administrado de bases de datos SQL. El total real puede ser menor porque AWS WAF puede contar las transformaciones compartidas una sola vez, así que la cifra de `CheckCapacity` es la que se debe tomar como referencia.

</details>

13. Tu corpus de regresión para una exclusión de `json.query` en `/api/search` supera la prueba con la solicitud benigna. ¿Qué caso adicional documenta aquello a lo que se renunció con la exclusión?
   - A) Una cadena conocida como maliciosa en `filters.category` en `/api/search`, que se espera que sea señalada.
   - B) Una cadena conocida como maliciosa en `json.query` en `/api/search`, que se espera que la regla excluida **no** señale y que se registra como riesgo residual.
   - C) Una prueba de carga de 10 000 solicitudes por segundo.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Una cadena conocida como maliciosa en `json.query` en `/api/search`, que se espera que la regla excluida no señale y que se registra como riesgo residual.**

**Explicación:** La opción A demuestra que la exclusión se limita al campo, algo que también es necesario. Solo la opción B muestra exactamente a qué protección se renunció, de modo que se pueda asignar la responsabilidad a otro control, como las consultas parametrizadas en el backend. Las pruebas de carga no pertenecen a un corpus de regresión de reglas, y el corpus solo se ejecuta contra una instancia de prueba aislada.

</details>

14. ¿Por qué go-ftw en modo de nube contra una ACL web de prueba de AWS WAF no puede sustituir la lectura de los registros de WAF?
   - A) El modo de nube decide si una prueba pasa o falla basándose solo en los códigos de estado HTTP, así que no puede determinar qué regla o etiqueta causó un 403.
   - B) El modo de nube no envía solicitudes.
   - C) El modo de nube solo funciona con Coraza.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) El modo de nube decide si una prueba pasa o falla basándose solo en los códigos de estado HTTP, así que no puede determinar qué regla o etiqueta causó un 403.**

**Explicación:** El modo predeterminado de go-ftw lee el registro de WAF para comprobar `expect_ids` y `no_expect_ids`. Sin acceso al registro, el modo de nube solo puede ver si hay un 403 o no. Correlaciona cada prueba con `terminatingRuleId`, `ruleGroupList` y `labels` en los registros de la ACL web de prueba.

</details>

Finalización: explica cada respuesta con una regla del cuaderno y etiqueta tus exclusiones y casos de prueba como **escenario ilustrativo, no medido**.
