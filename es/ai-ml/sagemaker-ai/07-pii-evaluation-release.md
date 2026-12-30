# Taller: evaluación de modelos de PII y canalizaciones de enmascaramiento

> **Última actualización**: 15 de septiembre de 2026

El ejemplo ejecutable usa registros sintéticos y predicciones construidas manualmente en la CPU. Sus cifras no representan el rendimiento de un modelo entrenado.

Una pérdida de entrenamiento decreciente no demuestra que se elimine bien la PII. Un modelo puede encontrar nombres, pero pasar por alto correos electrónicos, o enmascarar números de documentos que la política de anotación considera no sensibles. Este capítulo evalúa **tanto la extracción de entidades como los reemplazos resultantes** y, después, relaciona los errores con el siguiente experimento de datos.

Lee primero el [taller de QLoRA](05-qlora-finetuning-workshop.md) y el [taller de aumento de datos](06-data-augmentation-workshop.md). Los comandos se ejecutan desde la raíz del repositorio y usan Python 3.12.

Probado de primera mano: consulta [Modelos de enmascaramiento de PII y modelos de decisión para detectar filtraciones, comparados antes y después del ajuste fino con documentos sintéticos de OCR financiero en coreano](https://blog.atomai.click/pii-masking-decision-models/) (en coreano).

## 1. Separar las responsabilidades del modelo y del procesamiento

El modelo de ejemplo emite candidatos `TYPE<TAB>ORIGINAL` en vez de reescribir el documento entero.

| Etapa | Entrada → salida | Qué comprobar |
| --- | --- | --- |
| Extracción | Fuente → candidatos de tipo/valor | Omisiones, tipos incorrectos, valores inventados |
| Validación | Candidatos → candidatos permitidos que coinciden con la fuente | Sintaxis, longitud, tipos permitidos, coincidencia con la fuente |
| Reemplazo | Fuente/candidatos → texto enmascarado, correspondencias, segmentos | Repeticiones, cobertura parcial, colisiones, solapamientos |
| Comprobaciones residuales | Resultado enmascarado → aprobación o revisión | Reglas/detectores independientes, política, entradas no compatibles |
| Entrega | Documento aprobado → sistema posterior | Exclusión de correspondencias, control de acceso, alcance del registro |

La coincidencia con la fuente demuestra que un candidato aparece en ella. No demuestra que su tipo semántico sea correcto ni que no haya otras instancias de PII. Combinar detectores tampoco hace que sus errores sean independientes.

`pseudonymize_text()` crea correspondencias reversibles de tokens. Conservar una correspondencia para `[PERSON_1]` tiene un propósito distinto al de eliminar un valor sin una función de restauración. Descartar una correspondencia, por sí solo, no demuestra que el contexto restante no permita identificar a alguien.

## 2. Asignar funciones de entrenamiento, validación y prueba final

1. **Entrenamiento:** actualizar los parámetros y aplicar el aumento de datos de entrenamiento.
2. **Validación:** seleccionar el rango, la tasa de aprendizaje, las épocas/pasos, las mezclas de datos y las reglas de salida.
3. **Prueba bloqueada:** evaluar el modelo y la política de procesamiento seleccionados.
4. **Conjunto de desafíos:** examinar por separado el OCR, los documentos largos, las plantillas desconocidas, los tipos poco frecuentes, las instrucciones incrustadas y otras condiciones difíciles.

Si los fallos de una prueba final influyen en la siguiente selección del modelo, esa prueba ya forma parte del desarrollo. Registra el cambio y prepara otra versión de evaluación. Documenta si la separación se basa en familias de documentos, clientes, plantillas, fechas u otro eje.

**El `src/train.py` histórico evalúa las predicciones de referencia y las ajustadas en `test_records` en cada ejecución.** No uses ese comportamiento sin cambios como un ciclo de HPO repetido. Una implementación de ajuste de hiperparámetros necesita seleccionar candidatos en función de la validación y realizar un paso de prueba final independiente y documentado. El ejercicio de CPU que aparece a continuación no ejecuta ese punto de entrada.

## 3. Reproducir en CPU el caso «mejor F1, pero aún quedan problemas»

Usa dos documentos:

- Un documento positivo en el que se anotan el nombre sintético y el correo de `example.com`.
- Un documento negativo cuyo número de documento no es PII según esta política.

El modelo de referencia solo encuentra el nombre. El candidato encuentra el nombre y el correo, pero clasifica incorrectamente el número del documento negativo como una cuenta. Las predicciones se construyen manualmente, sin invocar un modelo, para que se puedan comprobar los cálculos de las métricas. Ambas ediciones lingüísticas usan la misma plantilla sintética en coreano.

```bash
cd examples/ai-ml/qwen-pii-finetuning
mkdir -p "${XDG_CACHE_HOME:-$HOME/.cache}"
export PII_EVAL_DIR="$(mktemp -d "${XDG_CACHE_HOME:-$HOME/.cache}/pii-evaluation.XXXXXX")"
python3 - <<'PY'
import json
import os
from pathlib import Path

out = Path(os.environ["PII_EVAL_DIR"])
records = [
    {
        "id": "positive-1",
        "source_text": "담당자 김가상, 이메일 synthetic.ko.01@example.com",
        "entities": [
            {"type": "PERSON", "original": "김가상"},
            {"type": "EMAIL", "original": "synthetic.ko.01@example.com"},
        ],
        "target_tsv": "PERSON\t김가상\nEMAIL\tsynthetic.ko.01@example.com",
    },
    {
        "id": "negative-1",
        "source_text": "문서번호 DOC-2026-001의 처리 상태를 확인합니다.",
        "entities": [],
        "target_tsv": "",
    },
]
baseline = [
    {"id": "positive-1", "content": "PERSON\t김가상", "parse_success": True},
    {"id": "negative-1", "content": "", "parse_success": True},
]
candidate = [
    {
        "id": "positive-1",
        "content": records[0]["target_tsv"],
        "parse_success": True,
    },
    {
        "id": "negative-1",
        "content": "ACCOUNT\tDOC-2026-001",
        "parse_success": True,
    },
]
for name, rows in (
    ("gold", records), ("baseline", baseline), ("candidate", candidate)
):
    with (out / f"{name}.jsonl").open("x", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
PY

for phase in baseline candidate; do
  python3 -m src.evaluate \
    --test-jsonl "$PII_EVAL_DIR/gold.jsonl" \
    --predictions-jsonl "$PII_EVAL_DIR/$phase.jsonl" \
    --output-json "$PII_EVAL_DIR/$phase-metrics.json" \
    --environment cpu-demo --phase "$phase-demo" \
    --model-id synthetic-fixture-no-model \
    --duration-seconds 0 --hourly-usd 0
done

python3 - <<'PY'
import json
import os
from pathlib import Path

out = Path(os.environ["PII_EVAL_DIR"])
for phase in ("baseline", "candidate"):
    m = json.loads((out / f"{phase}-metrics.json").read_text())["metrics"]
    print(phase, json.dumps({
        "entity": m["entity"],
        "leaked_documents": m["documents"]["leaked"],
        "extra_pairs": m["entities"]["over_redacted"],
        "round_trip": m["tokenization"]["round_trip_rate"],
    }))
PY
```

`--test-jsonl` es el nombre del argumento de la CLI de evaluación. Aquí apunta a un archivo de ejercicio escrito a mano, no a un conjunto de prueba final de producción.

Resultados esperados:

| Métrica | Referencia | Candidato |
| --- | ---: | ---: |
| TP / FP / FN | 1 / 0 / 1 | 2 / 1 / 0 |
| Precisión | 1 | 2/3 |
| Exhaustividad | 1/2 | 1 |
| F1 de entidades | 2/3 | 0.8 |
| Documentos con entidades de referencia no cubiertas | 1 de 2 | 0 de 2 |
| Pares de extracción adicionales | 0 | 1 |
| Tasa de ida y vuelta | 1 | 1 |

El candidato mejora el F1, pero introduce el enmascaramiento del número de documento. Ambas predicciones completan correctamente la ida y vuelta: **que la restauración tenga éxito no sustituye a la calidad de detección de PII.** La duración y el precio por hora iguales a cero describen esta plantilla manual; no afirman que el entrenamiento en GPU sea gratuito.

## 4. Comprobar qué unidad hay detrás de cada métrica

Las métricas `entity` y `per_type` del paquete comparan conjuntos de pares `(TYPE, ORIGINAL)` a nivel de documento. Los pares idénticos repetidos dentro de un documento se cuentan una sola vez. Esto no es un F1 de NER basado en anotaciones de segmentos independientes.

| Métrica | Uso | Limitación que se debe examinar |
| --- | --- | --- |
| Exhaustividad por tipo | Encontrar categorías de PII omitidas | Informar el número de entidades poco frecuentes evaluadas |
| Precisión por tipo | Identificar texto no sensible que se está enmascarando | Requiere una política de anotación coherente |
| Tasa de filtración por documento | Documentos con alguna entidad de referencia no cubierta | No puede medir PII ausente de las etiquetas de referencia |
| Tasa de filtración de entidades | Cobertura de todas las apariciones coincidentes de un valor de referencia | Infiera los segmentos mediante la búsqueda del valor en lugar de usar etiquetas de referencia con desplazamientos |
| `over_redaction_rate` | FP / pares predichos | No es la fracción de caracteres eliminados innecesariamente |
| `hallucination_rate` | Candidatos TSV permitidos que no aparecen en la fuente | Excluye de su denominador los tipos no permitidos y la prosa común |
| Éxito del análisis | Estado de procesamiento del formato indicado por quien invoca el sistema | El asistente actual acepta algunas salidas que solo contienen un subconjunto de filas válidas |

Diseña un analizador estricto para el servicio que valide todas las filas y devuelva errores explícitos para las filas mal formadas, las respuestas truncadas y las entradas que excedan el límite de longitud. Omitir filas incorrectas de manera silenciosa no debe convertirse en «no se encontró PII». El `parse.success_rate` actual no demuestra que se haya implementado ese comportamiento estricto.

Sin anotaciones de referencia en documentos activos, no se puede obtener la misma tasa de filtración basada en datos de referencia. Observa muestras revisadas, detectores residuales y tasas de abstención/revisión, e identifica qué mide realmente cada uno.

## 5. Convertir los errores en el siguiente experimento de datos

Investiga los errores a nivel de documento en un espacio de trabajo de evaluación con control de acceso. Los registros generales deben contener categorías de error, intervalos de longitud, idioma, identificadores de plantilla y datos agregados, en lugar del texto fuente.

| Error observado | Qué examinar primero | Siguiente experimento |
| --- | --- | --- |
| Encuentra nombres, pero no detecta cuentas | Recuentos por tipo y anotaciones ausentes | Añadir casos de entrenamiento con contexto de cuenta |
| Falla con nombres separados por espacios o con OCR | Alineación de formas superficiales de fuente/etiqueta | Aumentar juntos la fuente y las etiquetas |
| Clasifica números de documentos como cuentas | Cobertura negativa y contrastes contextuales | Añadir contextos numéricos positivos/negativos emparejados |
| No detecta PII al final de documentos largos | Truncamiento del prompt y presupuesto de respuesta | Evaluar los límites de fragmentos, el solapamiento y la reconstrucción de desplazamientos |
| Resultados deficientes con nombres desconocidos | Solapamiento de entidades entre entrenamiento/prueba | Evaluación con entidades reservadas para la prueba y nuevas familias de entrenamiento |
| Resultados deficientes con diseños nuevos | Separación de plantillas | Evaluación con plantillas reservadas para la prueba y plantillas de entrenamiento aprobadas |
| Sigue instrucciones incrustadas en la fuente | Tratamiento de los documentos como datos | Casos sintéticos con instrucciones incrustadas y comprobaciones del esquema de salida |
| La pérdida disminuye mientras baja la exhaustividad | Validación contaminada, sobreajuste, límites de salida | Comparar puntos de control y criterios de parada temprana |

No copies en el entrenamiento ejemplos fallidos de prueba y anuncies mejoras en esa misma prueba. Registra que el conjunto de análisis de errores ha influido en el desarrollo e identifica un nuevo conjunto de evaluación final.

## 6. Diseñar conjuntamente las longitudes de entrenamiento e inferencia

`max_sequence_length=1024` no significa 1.024 caracteres del documento. Las plantillas de chat, las instrucciones del sistema, el texto fuente y las respuestas objetivo consumen el presupuesto del tokenizador. El coreano, el inglés y los números no tienen la misma proporción de caracteres por token.

- Comprueba que el truncamiento no elimine todos los tokens objetivo supervisados durante el entrenamiento.
- No consideres ausente durante la inferencia la PII que haya quedado fuera de la entrada truncada.
- La fragmentación requiere desplazamientos de la fuente, conciliación de duplicados, tratamiento de entidades que atraviesan límites y gestión de apariciones repetidas.
- Prueba deliberadamente casos de PII que atraviesen los límites, en lugar de suponer que el solapamiento basta.
- Informa explícitamente del desbordamiento de entrada y de las salidas incompletas, en vez de etiquetar como completo un resultado parcial.

## 7. Escribir una tabla de aceptación antes de medir

Lo siguiente es una **plantilla para las pruebas y los criterios de un equipo**, no un rendimiento alcanzado por el repositorio ni umbrales numéricos universales.

| Área | Pruebas | Acción si son insuficientes |
| --- | --- | --- |
| Etiquetas y separación | Versión de anotación, familia/división/hash, recuentos de subgrupos | Reconstruir la evaluación |
| Selección de candidatos | Comparaciones de validación, variable modificada, decisión | Ejecutar otro experimento controlado |
| Calidad final | Resultados y recuentos de errores por tipo en la prueba bloqueada | Detener la implementación |
| Contrato de salida | Pruebas de respuestas vacías, mal formadas y truncadas | Corregir el análisis/la abstención |
| Política de procesamiento | Segmentos de reemplazo, ciclo de vida de las correspondencias, comprobaciones residuales | Corregir la política o el procesamiento |
| Comportamiento operativo | Latencia, memoria, tiempos de espera, rendimiento por longitud | Ajustar la capacidad y los límites de longitud |
| Reproducción/recuperación | Revisión del modelo base/tokenizador, hash del adaptador, entorno, versión anterior | Completar el empaquetado |

Elige los criterios de F1, exhaustividad y latencia específicos de la tarea **antes de la evaluación**. Que no se observen errores en una muestra pequeña no demuestra que la tasa real de errores sea cero. Muestra los numeradores y denominadores de los resultados por subgrupo.

## 8. De los artefactos de SageMaker a un paquete para servir

Que un Training Job llegue a `Completed` describe la finalización del trabajo de entrenamiento. La creación del endpoint, la carga del adaptador, la validación de la salida y la aprobación del resultado enmascarado son pasos independientes.

1. Conserva los adaptadores, la configuración y los resultados agregados de `/opt/ml/model` y MLflow.
2. Registra junto con el adaptador la revisión exacta del modelo base/tokenizador, la plantilla de chat, la configuración de cuantización y la versión del analizador.
3. Prueba la recarga y la decodificación determinista en el entorno previsto. Un adaptador por sí solo no es un modelo base autónomo completo.
4. Observa la longitud, el formato de salida y las tasas de error en un flujo de trabajo en sombra o con un canario limitado.
5. Versiona la combinación **modelo + tokenizador + analizador + política** para que se pueda revertir en conjunto.

Este capítulo no implementa ni despliega un endpoint o una envoltura estricta de publicación. Una implementación real también debe probar la exposición de la fuente/respuesta/correspondencia a través de CloudWatch, el registro automático y el rastreo de MLflow, los errores y el rastreo de solicitudes. Los adaptadores se ven influidos por sus datos de entrenamiento y requieren su propia revisión antes de compartirse.

## Comprueba lo que has aprendido

1. ¿Por qué no implementar de inmediato el candidato con mayor F1? **Añade enmascaramiento en un documento negativo, y dos documentos sintéticos no constituyen una evaluación representativa.**
2. ¿Una ida y vuelta del 100 % significa que se eliminó toda la PII? **No. Puede que solo se haya restaurado correctamente los valores reemplazados.**
3. ¿Qué ocurre si la misma prueba sirvió para seleccionar varios rangos? **Participó en la selección y ya no es una prueba final independiente.**
4. ¿Un candidato que coincide con la fuente necesariamente es PII? **No; el número de documento es un contraejemplo.**
5. ¿Se puede calcular la tasa de filtración de este evaluador a partir únicamente de las salidas del modelo en tráfico sin etiquetar? **No; se necesitan anotaciones de referencia.**

## Referencias

- [CLI de evaluación del repositorio](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/ai-ml/qwen-pii-finetuning/src/evaluate.py)
- [Implementación real de las métricas](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/ai-ml/qwen-pii-finetuning/src/metrics.py)
- [Reemplazo y reconstrucción](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/ai-ml/qwen-pii-finetuning/src/pii_tokens.py)
- [Formato de los puntos de control de PEFT](https://huggingface.co/docs/peft/v0.17.0/en/developer_guides/checkpoint)
- [Directorios de contenedores de SageMaker](https://docs.aws.amazon.com/sagemaker/latest/dg/amazon-sagemaker-toolkits.html)
- [Operaciones de anonimización y restauración de Presidio](https://github.com/microsoft/presidio/blob/main/presidio-anonymizer/README.md)

Anterior: [Taller de aumento de datos](06-data-augmentation-workshop.md) · [Itinerario de aprendizaje](README.md)

[Cuestionario del taller](../../quizzes/ai-ml/sagemaker-ai/07-pii-evaluation-release-quiz.md)
