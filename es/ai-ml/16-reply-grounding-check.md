# Verificación oración por oración del fundamento de las respuestas de clientes de IA

> **Serie re:Invent 2026 · Parte 34**\
> **Entorno de prueba**: Amazon Bedrock en las regiones de Seúl y Tokio, Claude Haiku 5.5 (`jp`) y Opus 5.5 (en la región de Seúl), fundamentación contextual de Bedrock Guardrails, boto3 1.45.8, un manual sintético de 50 oraciones y 50 preguntas\
> **Medición**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

No preguntes «¿es correcta esta respuesta?». Haz que el modelo cree una tabla con **la oración que sirve de evidencia para cada oración** y deja que **el código decida**. La única referencia es el manual; un manual incorrecto dejará pasar respuestas incorrectas.

```mermaid
flowchart LR
  R[Reply] --> S[Code splits sentences] --> M[Model: kind/verdict/evidence per sentence] --> D{Code decides}
  D -->|pass| H[Agent reviews and sends]
  D -->|block| F[Fix or rewrite]
  D -->|error| F
```

## 1. Preparación de la solicitud

Coloca las reglas y el manual en `system`, y la respuesta en `messages`, separados por un `cachePoint`. Fuerza el formato de salida mediante un esquema JSON de salida estructurada.

Los literales de cadena que aparecen a continuación están traducidos del código fuente coreano.

```python
r = client.converse(
    modelId=model, system=[{"text": RULES + listing}, {"cachePoint": {"type": "default"}}],
    messages=[{"role": "user", "content": [{"text": "Reply:\n" + "\n".join(f"A{i} {s}" for i, s in enumerate(sentences(reply), 1))}]}],
    inferenceConfig={"maxTokens": max_tokens}, additionalModelRequestFields={"output_config": {"effort": "low"}},
    outputConfig={"textFormat": {"type": "json_schema", "structure": {"jsonSchema": {"name": "rows", "schema": json.dumps(schema(manual))}}}})
```

Incluir los ID del manual en el `enum` de `evidence` impide inventar ID. Añadir o quitar una oración del manual crea un esquema nuevo cuya primera compilación puede tardar unos 90 segundos, así que configura el tiempo de espera de lectura en 120 segundos o más y haz una llamada de calentamiento después de cada cambio. El esquema no impone que haya «exactamente una fila por oración», así que el código lo comprueba.

Orden de decisión: (1) cada número de oración aparece exactamente una vez; (2) cada ID de evidencia existe; (3) es plausible etiquetar algo como «no es una afirmación»; (4) bloquear una afirmación que no esté `supported`; (5) bloquear incluso una oración `supported` cuyo nombre de menú no figure en el manual.

```python
if not parts or sorted(r["n"] for r in rows) != list(range(1, len(parts) + 1)):
    return result("error", ["a sentence is missing or duplicated in the table"])
```

## 2. Resultados

| Comprobación (50 respuestas incorrectas / 50 correctas) | Respuestas incorrectas bloqueadas | Respuestas correctas bloqueadas |
|---|---:|---:|
| Solo código (nombres de menú, números) | 22 | 5 |
| Comprobación por oración, Haiku | 48 (IC del 95 %: 87–99 %) | 2 |
| Comprobación por oración, Opus | 50 (93–100 %) | 1 |
| Guardrails Classic | 28 | 15 |
| Guardrails Standard | 37 | 13 |

El código por sí solo no bloqueó ninguna de las diez respuestas que desviaban a los clientes a un menú existente. Sin embargo, de las 393 respuestas correctas escritas por IA a partir del manual, Haiku bloqueó 94 (más 8 con la etiqueta «no se puede verificar») y Opus, 105; en su mayoría, por lagunas en el manual y observaciones añadidas. Añadir dos oraciones al manual redujo el número de respuestas bloqueadas por Opus de 105 a 74 y el de Haiku de 94 a 78, **pero Opus bloqueó 18 respuestas que antes había dejado pasar**. El veredicto para una misma respuesta puede cambiar al volver a comprobarla.

Las **reglas originales**, fijadas antes de medir, verifican contra el manual únicamente las oraciones que el modelo etiqueta como afirmaciones. Las **reglas revisadas**, añadidas después de ver los resultados, también bloquean una oración etiquetada como «no sabe» que no sea ni una negación ni un saludo, y una oración etiquetada como saludo que contenga un menú o un número que no figure en el manual. La tabla utiliza las reglas originales; las cifras de las 393 respuestas anteriores utilizan las reglas revisadas (con las que Haiku bloquea 49 respuestas incorrectas). En las mismas 393 respuestas, Guardrails Standard bloqueó 44, pero dejó pasar 24 de las 168 respuestas incorrectas escritas sin el manual, que Haiku sí bloqueó todas.

## 3. Lagunas y cambios en las reglas

Haiku etiquetó una oración con una fecha no respaldada como una afirmación de «no sabe», y el código, que solo comprobaba las afirmaciones, la dejó pasar. Las etiquetas asignadas por el modelo también quedan fuera del límite de confianza. Después de cada cambio en las reglas, vuelve a medir **tanto las respuestas incorrectas bloqueadas como las correctas bloqueadas**. Las reglas basadas en palabras siguen teniendo lagunas.

## 4. Cerrar el paso ante cualquier fallo

```python
if check_claims(client, model, manual, reply)["status"] == "pass":
    to_reviewer(reply)
else:            # both 'block' and 'error' stop
    to_rewrite(reply)
```

Una comprobación puede omitirse sin que se produzca un error. Enviar una respuesta a Guardrails con `source="INPUT"` devolvió «no action» sin puntuaciones, y una tabla a la que le faltaba una oración no generó ningún error. Exige **pruebas de que se realizó la comprobación** (una fila por cada oración, o ambas puntuaciones). Los tiempos de espera agotados, el truncamiento por `maxTokens` (`stopReason` distinto de `end_turn`) y `AccessDeniedException` son errores. Genera una alerta cuando aumente el número de errores.

## 5. Elegir Guardrails o una comprobación por oración

| | Classic | Standard |
|---|---|---|
| Coreano | No compatible | Compatible |
| Ubicación del procesamiento | Región de la llamada | Se requiere un perfil multirregional (puede utilizar otra región de APAC) |

La puntuación abarca toda la respuesta y no indica qué oración es incorrecta. Usa la comprobación por oración si es necesario restringir la región de procesamiento o se necesitan motivos por oración; usa Standard si quieres evitar mantener un prompt, obtener respuestas rápidas y aceptar el procesamiento multirregional. Ajusta el umbral con tus propios datos.

| Comprobación | p50 | p95 | Por cada 1.000 (calculado) |
|---|---:|---:|---:|
| Comprobación con Haiku | 0.82 s | 3.11 s | USD 0.12 |
| Comprobación con Opus | 1.31 s | 3.45 s | USD 3.69 |
| Standard | 0.40 s | 0.47 s | USD 0.23 |

Los valores presuponen que la caché permanece activa. Si no se hace ninguna llamada durante 5 minutos, solo se pagan las escrituras en caché, que cuestan más.

## 6. Límites

Se usó una aplicación sintética y 50 preguntas, sin evaluación humana (se evaluaron 600 respuestas de IA con reglas basadas en una clave de respuestas; Claude volvió a comprobar una muestra de 120). Claude se encargó de la generación, la comprobación y la revisión, por lo que es posible que haya puntos ciegos compartidos. No se evaluaron manuales extensos, manuales incorrectos, entradas que intentan engañar al modelo de comprobación ni preguntas reales de clientes. Para comprobar ataques a las entradas, consulta [detección de inyección de prompts](./10-prompt-injection-detection.md); para la aprobación de ejecuciones, consulta [control de llamadas a herramientas](./11-agent-tool-call-authorization.md).

## Referencias

- [Comprobación del fundamento antes de enviar respuestas de IA (coreano)](https://blog.atomai.click/ai-reply-grounding-check/) · [scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-reply-grounding-check)
- [Comprobación de fundamentación contextual](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-contextual-grounding-check.html) · [Salida estructurada](https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html) · [Almacenamiento en caché de prompts](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)

[Cuestionario](../quizzes/ai-ml/16-reply-grounding-check-quiz.md)
