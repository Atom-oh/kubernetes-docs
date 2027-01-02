# Evaluación y verificación de la preparación para llamadas a la API por agentes de IA

> **Serie re:Invent 2026 · Parte 31**\
> **Fuentes**: los criterios de puntuación publicados, la documentación de AWS y la configuración descrita en la publicación de la serie\
> **Alcance**: la documentación de AWS marca la definición `agentic-readiness-analysis` como **Early access**, por lo que aquí no se reproducen los resultados de ejecución de la publicación (calificaciones, cantidad de hallazgos, mediciones de tiempo y costo).\
> **Última actualización**: 28 de diciembre de 2026

La calificación de la comprobación de AWS Transform CLI (`atx ct`) evalúa la **seguridad cuando un agente llama a un sistema en ejecución**. Que un agente de programación funcione bien en el repositorio es otra cuestión.

## 1. Regla de calificación

Los hallazgos de las preguntas de los criterios se muestran como Alto/Medio/Bajo, y la calificación depende **solo de la cantidad de elementos BLOCKER y RISK-SAFETY**, ambos de nivel Alto. Cualquier cantidad de hallazgos de nivel Medio o Bajo no cuenta.

| Calificación | BLOCKER | RISK-SAFETY |
|---|---:|---:|
| Listo para agentes | 0 | 0 |
| Listo para piloto | 0 | 1–2 |
| Listo para piloto (problemas de seguridad) | 0 | 3+ |
| Se requiere corrección | 1–2 | cualquiera |
| No integrable con agentes | 3+ | cualquiera |

La cantidad de preguntas varía según la fuente: 43 en los criterios de calificación públicos y 56 en la guía del usuario de AWS.

## 2. Cómo ejecutarlo

```bash
atx ct source add --name shop --provider local --path /work
atx ct discovery scan --source shop
atx ct analysis run --type agentic-readiness --source shop --repo shop::orders-api --wait --json
```

El comando se ejecuta localmente, pero el modelo está en AWS, así que **el código que lee se envía allí**. Una ejecución puede ejecutar las pruebas y los scripts de comprobación del repositorio, así que aíslala:

```mermaid
flowchart LR
  R[Mount only the repository under test] --> C[Non-root, capabilities dropped, IMDS blocked container]
  K[2-hour temporary credentials, least-privilege role] --> C
  C --> A[AWS Transform]
```

Revisa primero las condiciones sobre la inferencia entre regiones y la mejora del servicio (para excluirse, se usa una política de exclusión de IA de AWS Organizations). `ATXCT_DO_NOT_LEARN=1` no sustituye esa exclusión.

## 3. Qué no responde la calificación

- Los hallazgos de nivel Medio y Bajo no cuentan. Si el manejo de entradas que cambia el estado sin aprobación se clasifica como Medio, la calificación no cambia.
- Los criterios publicados no incluyen ninguna pregunta sobre instrucciones de ejecución o pruebas, ni sobre AGENTS.md. Comprueba por separado la preparación para agentes de programación: desde un entorno vacío, ejecuta las pruebas usando solo los comandos documentados.
- Que no haya hallazgos no demuestra que no haya problemas.

Por ejemplo, con el código siguiente, enviar `"draft": "true"` (una cadena) hace que `is True` sea falso, así que se confirma un pedido cuya cantidad es igual o inferior al límite de aprobación sin esperar la aprobación. Rechaza con el código 422 los valores de tipo incorrecto.

```python
waits = data.get("draft") is True or data["quantity"] > APPROVAL_ABOVE["orders:write"]
```

## 4. Verificación de hallazgos

No corrijas nada basándote únicamente en el texto del informe; **reproduce cada hallazgo con una solicitud**. Conserva la solicitud como prueba y, después de la corrección, comprueba que cambió su respuesta, no la calificación.

```mermaid
flowchart LR
  F[Finding] --> R[Reproduce with a request] --> T[Failing test] --> X[Fix] --> V[Replay the request]
```

## 5. Orden de corrección

1. Ejecuta la comprobación al menos dos veces y combina los hallazgos.
2. Reproduce cada hallazgo con una solicitud y consérvala como prueba.
3. Cualquier elemento al que le falte aprobación o autorización (independientemente de la gravedad)
4. Cualquier elemento que no se pueda detener o deshacer: límite de frecuencia, revocación de claves, cancelación
5. Diferencias entre la especificación y el comportamiento
6. Métricas, eventos y documentación

Comprobaciones sin la herramienta: una clave de solo lectura recibe un 403 al intentar escribir; se puede deshabilitar una clave; las solicitudes duplicadas son idempotentes; se responde con 429 y se indica cuándo volver a intentarlo; quienes aprueban pueden leer lo que aprueban; se rechaza la autoaprobación; se rechaza `"true"` en lugar de `true`; se aceptan los valores permitidos por la especificación; y se puede deshacer una acción dejando un registro de auditoría.

## 6. Costos y límites

La facturación es por minuto de agente; consulta la [página de precios](https://aws.amazon.com/transform/pricing/) para conocer la tarifa. Se suman los tiempos de los agentes concurrentes, así que revisa el uso de una ejecución antes de decidir cuántos ejecutar. La definición está en Early access, por lo que las preguntas y reglas pueden cambiar.

## Referencias

- [Qué mide la calificación de preparación para agentes de IA (coreano)](https://blog.atomai.click/ai-agent-readiness-grade/) · [scripts e informes](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-readiness-grade)
- [Modernización continua de AWS Transform](https://docs.aws.amazon.com/transform/latest/userguide/continuous-modernization.html)
- [Criterios de puntuación publicados](https://github.com/aws-samples/sample-agentic-readiness-analysis-orchestrator)

[Cuestionario](../quizzes/ai-ml/14-agent-readiness-assessment-quiz.md)
