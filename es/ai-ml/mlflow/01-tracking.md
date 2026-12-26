# Parte 1: Seguimiento de MLflow

> **Base de revisión**: MLflow 3.16.0; última versión 3.18.2 verificada · 19-12-2026

## Configuración del entorno de laboratorio

Instale `mlflow==3.16.0` con Python 3.10 o posterior. El ejemplo siguiente se verificó con Python 3.12, SQLite y un almacén local de artefactos. No requiere GPU, un modelo entrenado ni un servidor remoto.

Están disponibles la versión de parche 3.16.1 y las ramas posteriores 3.17.x y 3.18.x (la última es la 3.18.2), pero este ejemplo no se ha vuelto a ejecutar en ninguna versión posterior a la 3.16.0. La [Parte 3](03-eks-deployment.md) aborda un servidor HTTP para equipos y las operaciones en EKS.

## ¿Qué es el seguimiento de MLflow?

El seguimiento ofrece API e interfaz de usuario para experimentos, ejecuciones, parámetros, métricas, artefactos, modelos registrados y trazas. El SDK puede conectarse a un servidor de seguimiento HTTP o directamente a un backend local de archivos/SQL. No se requiere un proceso de servidor independiente para cada uso.

Incluso con un servidor remoto, los metadatos y las transferencias de artefactos pueden seguir rutas distintas. Los metadatos pasan por la API de seguimiento; el servidor puede intermediar los artefactos o estos pueden transferirse directamente entre el cliente y un almacén como S3. A continuación se distinguen estas configuraciones.

## Conceptos básicos: experimentos y ejecuciones

Un **Experiment** agrupa ejecuciones y resultados relacionados. Una **Run** puede representar una evaluación, un preprocesamiento o una comparación, además de un entrenamiento. El valor de una clave de parámetro no se puede cambiar por otro dentro de una ejecución. Las métricas pueden tener varias observaciones con marcas de tiempo y pasos; distinga el resumen actual del historial completo.

Los valores siguientes son **datos de prueba de la API de seguimiento, no mediciones de precisión del modelo**. El ejemplo crea su propio artefacto JSON en lugar de depender de un archivo de imagen no definido.

```python
from pathlib import Path
import mlflow
from mlflow import MlflowClient

root = Path(".mlflow-demo").resolve()
root.mkdir(exist_ok=True)
mlflow.set_tracking_uri(f"sqlite:///{root / 'mlflow.db'}")
client = MlflowClient()
experiment = client.get_experiment_by_name("tracking-demo")
experiment_id = (
    experiment.experiment_id if experiment else
    client.create_experiment(
        "tracking-demo", artifact_location=(root / "artifacts").as_uri()
    )
)
mlflow.set_experiment(experiment_id=experiment_id)

with mlflow.start_run(run_name="demo") as run:
    mlflow.log_param("learning_rate", 0.01)
    mlflow.log_metric("demo_score", 0.92, step=0)
    mlflow.log_metric("demo_score", 0.95, step=1)
    mlflow.log_dict({"synthetic_example": True}, "summary.json")
    run_id = run.info.run_id

assert client.get_run(run_id).info.status == "FINISHED"
assert len(client.get_metric_history(run_id, "demo_score")) == 2
```

Al salir normalmente del contexto, la ejecución termina con el estado `FINISHED`; si se produce una excepción en el bloque, termina con el estado `FAILED`. La finalización de una ejecución no respalda los artefactos ni verifica que todo el proceso de entrenamiento haya tenido éxito. Al repetir el ejemplo, se añade una ejecución al mismo experimento. La condición no modifica la ubicación de los artefactos de un experimento existente.

### Registro automático

`mlflow.autolog()` configura las integraciones compatibles. Los valores capturados, las versiones de los frameworks compatibles, el registro de modelos y la recopilación de ejemplos de entrada varían según la integración. No dé por sentado que un bucle normal de PyTorch y un flujo de trabajo de Lightning reciben una instrumentación automática idéntica. Consulte la API específica del framework y la compatibilidad de versiones; registre manualmente las métricas adicionales.

Antes de habilitar el registro automático, revise dónde se almacenarán las entradas, las salidas, los modelos y las muestras de datos. Habilitar esta función no elimina la información de identificación personal ni instrumenta todas las rutas de código personalizadas.

## El cambio de MLflow 3: los modelos como entidades de primera clase

Un `LoggedModel` tiene su propio `model_id`, estado, ubicación de artefactos y metadatos. Puede hacer referencia a una ejecución de entrenamiento mediante `source_run_id` y tener relaciones con otras ejecuciones de evaluación, métricas y trazas. Es distinto de los modelos registrados y las versiones de modelos.

**Llamar a `log_model()` sin un bloque explícito de `start_run()` no es algo nuevo de la versión 3.x.** `Model.log()` ya utilizaba `_get_or_start_run()` cuando era necesario en la versión 2.22.0; la ruta de registro de modelos de la versión 3.16.0 sigue teniendo este comportamiento. El cambio importante es la identidad independiente del modelo y el seguimiento de relaciones.

Después de configurar el seguimiento como se indicó arriba, esto crea metadatos de modelo sin una ejecución activa:

```python
model = mlflow.initialize_logged_model(
    name="metadata-only", model_type="demo"
)
assert mlflow.active_run() is None
assert model.source_run_id is None
print(model.model_id, model.status)  # PENDING
```

Todavía no contiene pesos de modelo utilizables ni un *flavor* de modelo. Complete el registro real del modelo, la conservación de artefactos y la finalización antes de usarlo. El estado `READY` no demuestra que el modelo cuente con aprobación para su despliegue ni que haya superado revisiones de calidad o seguridad.

## GenAI y observabilidad de LLM: trazas

MLflow Tracing se introdujo en la versión **2.14.0, el 17-06-2024**. La versión 3.x amplió la integración de modelos, evaluaciones y GenAI con la interfaz de usuario; la versión 3.16.0 añadió enlaces entre spans y rediseñó la interfaz de trazas. El trazado no apareció por primera vez en la versión 3.

Una traza representa pasos de una solicitud, como la recuperación, la ejecución de herramientas y las llamadas a LLM, mediante spans. Distinga la estructura de padre e hijo de los enlaces entre spans. La recopilación de tokens depende de la integración y de la respuesta del proveedor; los spans de recuperación o de herramientas no necesariamente contienen campos de tokens o costes de LLM. Para estimar los costes se necesitan la identidad del modelo, el uso y la información de precios; la estimación no equivale al total de facturación conciliado.

Combine la instrumentación automática con spans manuales cuando corresponda. Las entradas, las salidas, las excepciones, los argumentos de herramientas y el razonamiento pueden contener información sensible; defina el alcance de la recopilación, el acceso, el enmascaramiento y la retención. Instalar una integración no garantiza la cobertura completa de las rutas ni el cálculo de los costes.

## Almacén de backend frente a almacén de artefactos

| Almacén o valor predeterminado | Significado |
|---|---|
| Backend | metadatos de experimentos, ejecuciones, parámetros, métricas y modelos; SQLite, PostgreSQL, MySQL y otros almacenes SQL compatibles |
| Artefactos | archivos de modelos, gráficos, JSON y otros archivos; rutas locales, S3 y otros almacenes |
| Valor predeterminado | un entorno nuevo de la versión 3.16.0 usa `sqlite:///mlflow.db`; compruebe el comportamiento de compatibilidad si ya existe `./mlruns` |
| Backend de archivos heredado | en modo de mantenimiento; para nuevas operaciones, elija un backend SQL explícito y un plan de migración |

SQLite también es una base de datos relacional. Es adecuada para ejercicios locales pequeños; la escritura simultánea, varias réplicas del servidor, las copias de seguridad y la alta disponibilidad requieren una evaluación aparte. Una copia de seguridad de la base de datos de metadatos no incluye automáticamente los archivos de artefactos.

### Dos rutas de artefactos con un servidor remoto

- **Modo proxy:** el cliente usa una ubicación `mlflow-artifacts:` y envía los archivos a través del servidor, que conserva los permisos del almacén de artefactos. Es posible que los clientes no necesiten acceso propio a S3, por lo que la autenticación y la autorización del servidor de seguimiento son importantes.
- **Modo directo:** con `--no-serve-artifacts` y una raíz de artefactos `s3://...` directa, los clientes acceden por su cuenta al almacenamiento. Necesitan los permisos de AWS pertinentes, acceso a la red y las bibliotecas necesarias.

Cambiar las opciones del servidor no reescribe retroactivamente los URI de artefactos de los experimentos existentes. Inspeccione el URI real del experimento o de la ejecución. La interfaz web consulta las API HTTP del servidor; no se conecta directamente a PostgreSQL.

![Los clientes y la interfaz web se conectan a la API del servidor de seguimiento, que accede a los metadatos SQL y al almacenamiento de artefactos. En el modo directo de artefactos, un cliente autorizado usa una ruta independiente de transferencia de archivos al almacenamiento.](../../.gitbook/assets/en-ai-ml-mlflow-01-tracking-0.png)

[Diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-mlflow-01-tracking-0.html)

## Próximos pasos

La [Parte 2](02-model-registry.md) aborda el registro, las versiones y los alias. La [Parte 3](03-eks-deployment.md) aborda el almacenamiento y el control de acceso en EKS. Cambiar un alias por sí solo no vuelve a desplegar automáticamente todos los procesos que sirven el modelo.

## Fuentes principales

- [Lanzamiento de MLflow 3.16.0](https://github.com/mlflow/mlflow/releases/tag/v3.16.0)
- [Almacén de backend](https://mlflow.org/docs/3.16.0/self-hosting/architecture/backend-store/)
- [Almacén de artefactos](https://mlflow.org/docs/3.16.0/self-hosting/architecture/artifact-store/)
- [Implementación del registro de modelos de la versión 2.22.0](https://github.com/mlflow/mlflow/blob/v2.22.0/mlflow/models/model.py)
- [Implementación de la API de seguimiento de la versión 3.16.0](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/tracking/fluent.py)
- [Introducción del trazado en la versión 2.14.0](https://github.com/mlflow/mlflow/releases/tag/v2.14.0)

[Volver a la página principal](README.md) · [Cuestionario](../../quizzes/ai-ml/mlflow/01-tracking-quiz.md)
