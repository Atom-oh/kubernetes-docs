# Parte 2: Registro de modelos de MLflow

> **Base de revisión**: MLflow 3.16.0; se comprobó la versión más reciente, 3.18.2 · 19-12-2026

## Configuración del entorno del laboratorio

Use Python 3.10 o posterior y `mlflow==3.16.0`. Las API del registro también funcionan con SQLite local; no es obligatorio usar un servidor HTTP independiente. Están disponibles la versión de mantenimiento 3.16.1 y las líneas posteriores 3.17.x y 3.18.x (la más reciente es la 3.18.2), pero los ejemplos de este capítulo usan la 3.16.0 y no se volvieron a ejecutar con ninguna versión posterior.

Consulte la [Parte 3](03-eks-deployment.md) para el despliegue del equipo y la [Parte 1](01-tracking.md) para configurar Tracking. En este capítulo se describe MLflow de código abierto. Los registros gestionados, como Databricks Unity Catalog, pueden tener comportamientos distintos en cuanto a permisos, copias y retención.

## Qué es el Registro de modelos

El registro gestiona nombres lógicos de modelos, versiones numeradas, alias y metadatos. Registrar candidatos, aprobar una promoción y desplegar un punto de conexión son operaciones independientes. Disponer de un registro no implementa automáticamente los procesos de aprobación ni el comportamiento del servicio de inferencia.

## Conceptos básicos

| Entidad | Significado y límites de modificación |
|---|---|
| Registered Model | colección de versiones bajo un nombre lógico, como `fraud-detector` |
| Model Version | registro numerado con información de origen; las descripciones, las etiquetas y las relaciones con etapas o alias pueden cambiar |
| Alias | nombre mutable que apunta a una versión; varios alias pueden apuntar a la misma versión |
| LoggedModel | entidad independiente de Tracking para modelos; distinta de Registered Models y Model Versions |

### Model Version

Por lo general, los nuevos resultados de modelos deberían convertirse en versiones nuevas. Sin embargo, **no todos los campos de una versión ni todos los bytes de sus artefactos son inmutables**. `update_model_version` modifica las descripciones; las etiquetas de las versiones también son mutables. Quien tenga acceso de escritura puede modificar archivos en una URI `source` externa. El número de versión del registro no impone la inmutabilidad de los objetos ni un hash del contenido.

`run_id` y `model_id` son opcionales en `create_model_version`. El registro a partir de una URI de origen directa puede no tener un vínculo con una ejecución de entrenamiento. Que el registro funcione como puntero, copie artefactos o utilice otra ubicación de almacenamiento depende del backend del registro y de la operación; verifique el comportamiento real.

### Alias

`models:/fraud-detector@champion` encuentra la versión del alias **cuando se resuelve o se carga**. `models:/fraud-detector/7` es una referencia explícita a una versión. Mover un alias no reemplaza automáticamente un modelo que ya esté cargado en memoria ni en una caché. Implemente por separado las políticas de despliegue, recarga y caché del controlador del servicio de inferencia, y registre la versión que realmente atiende las solicitudes.

`champion` y `challenger` son nombres definidos por el equipo. No configuran porcentajes de tráfico en vivo o en modo sombra ni ejecutan una evaluación por sí mismos. Actualizar un alias no demuestra que haya habido aprobación de calidad ni de seguridad.

### El modelo heredado de etapas

Las etapas heredadas son `None`, `Staging`, `Production` y `Archived`. `transition_model_version_stage` está **obsoleto desde la versión 2.9.0** y sigue formando parte de la API de la versión 3.16.0. No afirme que se eliminó de todas las versiones actuales. Los nuevos flujos de trabajo pueden combinar alias y etiquetas con Registered Models específicos de cada entorno y permisos explícitos. El nombre de una etapa o una etiqueta no constituye un control de acceso.

## Registro de un modelo

Después de registrar un modelo real con un sabor, llame a `mlflow.register_model(model_uri, name)` o pase `registered_model_name` a la llamada `log_model` del sabor. La API de nivel inferior `MlflowClient.create_model_version` permite especificar directamente un origen. El registro y la reasignación de alias son operaciones independientes.

Este **ejercicio de metadatos del registro** no crea un modelo capaz de realizar inferencias. Se verificó con Python 3.12, MLflow 3.16.0 y SQLite.

```python
from pathlib import Path
import mlflow
from mlflow import MlflowClient

root = Path(".registry-demo").resolve()
root.mkdir(exist_ok=True)
mlflow.set_tracking_uri(f"sqlite:///{root / 'registry.db'}")
client = MlflowClient()
name = "registry-contract-demo"
# Run once in a fresh demo DB. Inspect the existing name before repeating.
client.create_registered_model(name)
versions = []
for number in (1, 2):
    source = root / f"candidate-{number}"
    source.mkdir(exist_ok=True)
    (source / "metadata.json").write_text('{"fixture": true}')
    versions.append(client.create_model_version(name, source=source.as_uri()))

first, second = versions
assert first.run_id is None
client.update_model_version(name, first.version, description="metadata fixture")
client.set_model_version_tag(name, first.version, "review_state", "demo-only")
client.set_registered_model_alias(name, "champion", first.version)
snapshot = client.get_model_version_by_alias(name, "champion")
client.set_registered_model_alias(name, "champion", second.version)
assert snapshot.version == first.version
assert client.get_model_version_by_alias(name, "champion").version == second.version
```

`READY` es un estado de registro. Se puede registrar un artefacto de prueba de metadatos sin un sabor de modelo ni pesos, como en el ejemplo anterior; compruebe por separado la compatibilidad con inferencias y los criterios de evaluación. El ejercicio deja la base de datos local y los artefactos de prueba en `.registry-demo`.

## Gobernanza y flujo de traspaso

1. Registre los artefactos de origen reales, los hashes del modelo, el código y los datos, las dependencias y las referencias a la ejecución y al modelo.
2. Evalúe los criterios de calidad, seguridad y negocio; conserve las pruebas de aprobación.
3. Un actor autorizado llama a `set_registered_model_alias`. Completar el entrenamiento no implica una aprobación automática.
4. Los sistemas de servicio de inferencia resuelven la nueva referencia y llevan a cabo una recarga o un despliegue. Fije los números de versión y los hashes de los artefactos cuando sea necesario para facilitar la reproducibilidad y la reversión.

Separar la creación de candidatos de su promoción requiere autenticación, autorización y una canalización operativa. Una etiqueta como `review_state=approved`, por sí sola, no restringe el acceso de escritura ni hace que las pruebas de aprobación sean a prueba de manipulaciones. Coordine las actualizaciones simultáneas de alias provenientes de varios trabajos de despliegue.

![Un consumidor resuelve los alias champion y challenger en referencias a Model Version. La resolución de alias no dirige el tráfico ni reemplaza automáticamente un modelo que ya esté cargado.](../../.gitbook/assets/en-ai-ml-mlflow-02-model-registry-0.png)

[Diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-mlflow-02-model-registry-0.html)

## Linaje y reproducibilidad

El linaje solo puede ser tan completo como la información registrada y conservada. El registro no puede reconstruir después los valores `run_id` o `model_id`, las revisiones del código ni los hashes de los conjuntos de datos que falten. Los cambios en los archivos de origen, la eliminación de Runs o Model Versions y la limpieza de artefactos también pueden dejar vínculos incompletos.

Una auditoría necesita el ID de la versión o del modelo que realmente está en servicio, los hashes y las ubicaciones de los artefactos, el commit de origen, la instantánea del conjunto de datos, las dependencias y los registros de evaluación y aprobación. Gestione conjuntamente las copias de seguridad y la retención de la base de datos de metadatos y del almacén de artefactos. Un alias no es un registro de auditoría permanente de todos los cambios.

## Próximos pasos

La [Parte 3: Despliegue en EKS](03-eks-deployment.md) cubre los límites de permisos del servidor, la base de datos y los artefactos.

## Fuentes principales

- [Registro de modelos](https://mlflow.org/docs/3.16.0/ml/model-registry/)
- [API del cliente del registro de la versión 3.16.0](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/tracking/client.py)
- [Campos de ModelVersion](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/entities/model_registry/model_version.py)
- [Implementación del registro SQL de código abierto](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/store/model_registry/sqlalchemy_store.py)

[Página principal](README.md) · [Cuestionario](../../quizzes/ai-ml/mlflow/02-model-registry-quiz.md)
