# Análisis en profundidad de MLflow en EKS

> **Versión de referencia revisada**: MLflow 3.16.0
> **Última versión comprobada**: MLflow 3.18.2 (17 de diciembre de 2026); último parche de 3.16: 3.16.1 (17 de septiembre de 2026)
> **Documentación revisada**: 19 de diciembre de 2026

## Descripción general

MLflow proporciona seguimiento de experimentos, registro y registro en el catálogo de modelos, gestión de versiones, evaluación de GenAI y trazas. Las trazas llegaron en la versión 2.14.0; la versión 3.x amplió LoggedModel, la evaluación y la integración con la interfaz de usuario. La versión 3.16.0 se publicó el 4 de septiembre de 2026.

El parche 3.16.1 llegó después, el 17 de septiembre de 2026, y eliminó la contraseña predeterminada de administrador de autenticación básica que se incluía. Los ejemplos siguientes se comprobaron con la versión 3.16.0 y no se volvieron a ejecutar con la 3.16.1. MLflow 3.17.0 (7 de octubre de 2026) es una versión menor posterior que requiere una actualización coordinada del esquema SQL para los servidores respaldados por SQL; la versión 3.17.1 (13 de octubre de 2026) es su versión de parche. Esta serie no cubre la versión 3.17.x.

Úsalo localmente con el SDK y SQLite, o ejecuta un servicio de seguimiento HTTP con almacenes SQL de metadatos y de artefactos independientes. Un servicio lógico no tiene por qué constar de un solo Pod o sistema de almacenamiento. Esta serie cubre Tracking, Registry y la implementación en EKS; no valida todas las funciones de MLflow ni garantiza que el entrenamiento con GPU se ejecute correctamente.

## Mapa de componentes

| Concepto | Problema que resuelve | Análisis en profundidad |
|---------|--------------------|-----------|
| **Seguimiento** | Registrar y consultar parámetros, métricas, artefactos, modelos y trazas de GenAI de los experimentos | [Parte 1](01-tracking.md) |
| **Registro de modelos** | Dar a un modelo una identidad estable y con versiones, independiente de cualquier ejecución de entrenamiento | [Parte 2](02-model-registry.md) |
| **Implementación en EKS** | Ejecutar el servidor de seguimiento, el almacén de backend y el almacén de artefactos en EKS | [Parte 3](03-eks-deployment.md) |

![Diagrama de una canalización de tres etapas: MLflow Tracking (experimentos, ejecuciones y trazas) alimenta el Model Registry (modelos registrados y alias), que a su vez proporciona la resolución a una etapa de Serving, fuera del alcance de esta serie de documentación.](../../.gitbook/assets/en-ai-ml-mlflow-readme-0.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-mlflow-readme-0.html)

## Por qué ejecutarlo en EKS

La disyuntiva es la misma que se aborda en otras secciones de datos/ML de este sitio de documentación: un equipo que ya ejecuta EKS puede reutilizar para el servidor de seguimiento de MLflow los mismos patrones de implementación, IAM (IRSA/Pod Identity) y observabilidad que para los demás componentes del clúster, a cambio de operar directamente el servidor de seguimiento, su base de datos de backend y su almacén de artefactos en lugar de usar una alternativa administrada.

La [guía de SageMaker AI](../sagemaker-ai/README.md) describe un diseño de comparación con Qwen. Ese ejemplo tiene versiones históricas fijadas por separado y actualmente bloquea la ejecución en GPU porque su DLC llegó al fin del soporte de parches. Las comprobaciones locales de esta serie con MLflow 3.16.0 no constituyen una validación integral de ese ejemplo.

El registro en Model Registry es un paso opcional del ciclo de vida. Los sistemas de Serving consumen URI de modelos o alias mediante una configuración independiente; el registro de un modelo o un cambio de alias no implementa automáticamente un modelo.

## Contenido actual

1. [Parte 1: MLflow Tracking](01-tracking.md): experimentos, ejecuciones, registro automático, el cambio a `LoggedModel` en MLflow 3 y el seguimiento de GenAI
2. [Parte 2: MLflow Model Registry](02-model-registry.md): modelos registrados, versiones de modelos, alias y linaje
3. [Parte 3: Implementación de MLflow en EKS](03-eks-deployment.md): servidor de seguimiento, almacén de backend PostgreSQL, almacén de artefactos S3 y acceso de IAM

## Fuentes principales

- [Versión MLflow 3.18.2](https://github.com/mlflow/mlflow/releases/tag/v3.18.2)
- [Versión MLflow 3.17.0 (notas sobre la actualización de la base de datos)](https://github.com/mlflow/mlflow/releases/tag/v3.17.0)
- [Versión MLflow 3.16.1](https://github.com/mlflow/mlflow/releases/tag/v3.16.1)
- [Versión de referencia revisada: MLflow 3.16.0](https://github.com/mlflow/mlflow/releases/tag/v3.16.0)
- [Trazas introducidas en MLflow 2.14.0](https://github.com/mlflow/mlflow/releases/tag/v2.14.0)
- [Almacén de backend](https://mlflow.org/docs/3.16.0/self-hosting/architecture/backend-store/)
