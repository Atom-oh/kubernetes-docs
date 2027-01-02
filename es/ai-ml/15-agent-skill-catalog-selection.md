# Tamaño del catálogo de habilidades de agentes y precisión de selección

> **Serie re:Invent 2026 · Parte 32**\
> **Entorno de prueba**: Amazon Bedrock Converse en la región de Tokio, Claude Haiku 5.5 y Sonnet 5.5 (perfil de inferencia `jp`, esfuerzo `low`), Cohere Embed v4, 1.000 habilidades sintéticas y 200 preguntas (150 con respuesta, 50 `NONE`)\
> **Medición**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

La lista de nombres y descripciones de habilidades se incluye en el prompt **en cada solicitud**. En este caso, cada línea tenía unos 73 tokens y las 1.000 habilidades, unos 73.000. Reducir la lista ahorra tokens, pero puede dejar fuera la habilidad necesaria; por eso, cuenta por separado los fallos debidos a que la habilidad **no está en la lista** y los debidos a que **está en la lista, pero se seleccionó mal**.

```mermaid
flowchart LR
  Q[Request] --> A{Narrowing}
  A -->|All| L[1,000]
  A -->|Role| R[200 in the department]
  A -->|Search| S[top-k]
  L --> M[Model: one name or NONE]
  R --> M
  S --> M
  M --> V{Is the name in the shown list?}
  V -->|No| N[Treat as NONE]
```

## 1. Resultados

| Lista | Haiku correctas (de 150) | Sonnet correctas (de 150) |
|---|---:|---:|
| 10 habilidades | 150 | 149 |
| Las 1.000 | 148 | 150 |
| Búsqueda top-5 | 129 | 132 |
| Búsqueda top-20 | 140 | 140 |
| Rol (departamento correcto) | 150 | 150 |
| Rol (otro departamento) | 0 | 0 |

Las cifras de Haiku son los votos mayoritarios de 3 ejecuciones (5 para la lista completa); a Sonnet se le preguntó una vez. En cada llamada, Haiku falló en 22 de 750 (2,9 %) con la lista completa y en 0 de 450 con el departamento correcto.

Casi todos los fallos de búsqueda se debieron a que la habilidad «no estaba en la lista». De las nueve que no encontró la búsqueda top-20, ocho solo mostraron **habilidades hermanas con el objeto correcto y la acción incorrecta** (crear en vez de cancelar). Cambiar de modelo no permite seleccionar una habilidad que no aparece en la lista.

En las 50 preguntas `NONE`, Sonnet obtuvo 50 y Haiku, 38. Haiku eligió una habilidad hermana parecida o inventó un nombre (con la lista completa, inventó un nombre en 17 de 250 llamadas y eligió otra habilidad de la lista en otras 35). Verifica los nombres en el código:

```python
picked = answer if answer in shown_names else "NONE"
```

Esa línea eleva la puntuación de Haiku de 38 a 43 (cálculo posterior). El código no puede detectar la elección de una **habilidad hermana incluida en la lista**, por lo que la ejecución sigue necesitando aprobación y autorización ([control de llamadas a herramientas](./11-agent-tool-call-authorization.md)). Otra opción es indicar en la descripción de una habilidad hermana lo que no hace, por ejemplo, «no cancela»; su efecto no se midió.

## 2. Listas por rol y «recurrir a todas»

De 150 solicitudes de otro departamento, Sonnet respondió `NONE` a 143. Al volver a preguntar con la lista completa, se recuperaron 143; con una búsqueda top-20, 133 (cálculo encadenando los registros). Si una respuesta `NONE` activa una nueva pregunta con la lista completa, la precisión de Sonnet es de aproximadamente el 99,5 % cuando el 10 % de las solicitudes proviene de otros departamentos (90 % con solo la lista por rol) y del 98,6 % cuando proviene de otros departamentos el 30 % (70 %). **Lo primero que hay que contar es esa proporción.**

## 3. Coste y almacenamiento en caché de prompts

El coste de entrada para 1.000 preguntas (Sonnet 5.5, precio de Tokio, caché mantenida activa): todas, 8,06 USD; rol, 1,63 USD; top-20, 3,68 USD; top-5, 1,26 USD. Una lista por rol es idéntica byte por byte y se puede almacenar en caché; una lista de búsqueda cambia con cada pregunta y no se puede. La cifra de 1,63 para la lista por rol no incluye la segunda llamada cuando la respuesta es `NONE`; si se incluye un nuevo intento con la lista completa, el coste es de unos 2,44 USD cuando el 10 % de las solicitudes proviene de otros departamentos y de 4,05 USD cuando proviene el 30 %. La cifra del 30 % supera el coste de top-20 (3,68 USD).

```python
system = [{"text": skill_list}, {"cachePoint": {"type": "default"}}]
```

- El TTL es de 5 minutos y se renueva al leer. La longitud mínima para ambos modelos es de 512 tokens.
- `usage.inputTokens` solo cuenta la parte que no está en caché; suma `cacheReadInputTokens` y `cacheWriteInputTokens` para obtener el total.
- No se midió el envío de llamadas en paralelo antes de que finalizara la primera; el script esperó a que terminara.
- Si se incluyen las escrituras en caché, la lista por rol supera a top-20 solo después de unas 20 llamadas para Sonnet y 90 para Haiku.
- Haiku 5.5 cuesta cinco veces más cuando una solicitud supera los 100.000 tokens (documentación).

## 4. Cómo aplicarlo

1. Primero, mide con la lista completa.
2. Si el coste importa, limita la lista por rol y vuelve a preguntar con todas las habilidades cuando la respuesta sea `NONE`.
3. Si no se pueden separar los roles o el almacenamiento en caché no es aplicable, usa la búsqueda y mide primero el valor de k.
4. En todos los casos, verifica que el nombre devuelto esté en la lista mostrada.

```bash
python3 scripts/skillcheck.py --skills skills.jsonl --questions example-questions.tsv --dry-run
```

El script está en los [datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-skill-count). Necesita `bedrock:InvokeModel` y `bedrock:InvokeModelWithResponseStream`, y envía a Bedrock las descripciones de las habilidades y las preguntas.

## 5. Límites

Las habilidades sintéticas tienen descripciones ordenadas y son más sencillas que los catálogos reales. No se midieron el éxito de las tareas después de la selección, los diálogos de varios turnos, las solicitudes que necesitan varias habilidades ni la API de uso de herramientas. Solo el autor revisó las respuestas y a Sonnet se le preguntó una vez por pregunta.

## Referencias

- [Cuántas habilidades mostrar a un agente (en coreano)](https://blog.atomai.click/agent-skill-count/) · [scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-skill-count)
- [Almacenamiento en caché de prompts de Amazon Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)
- [Descripción general de Agent Skills](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)

[Cuestionario](../quizzes/ai-ml/15-agent-skill-catalog-selection-quiz.md)
