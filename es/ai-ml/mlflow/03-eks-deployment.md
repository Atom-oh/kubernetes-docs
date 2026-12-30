# Parte 3: Implementación de MLflow en EKS

> **Base de revisión**: MLflow 3.16.0 · chart de la comunidad 1.11.7; última versión 3.18.2 verificada · 2026-12-19

## Configuración del entorno del laboratorio

Prepare una versión de Kubernetes de EKS compatible, una versión compatible de kubectl, Helm 3, una base de datos de metadatos y almacenamiento de artefactos. Un límite inferior como `kubectl >=1.34` no establece la compatibilidad con todos los servidores de API. Consulte la política de desfase de versiones entre cliente y servidor para el clúster en cuestión.

Este capítulo se basa en un chart descargado, la renderización nativa de Helm y el código fuente del servidor MLflow 3.16.0. **No demuestra que el aprovisionamiento de AWS, la conectividad con RDS, las cargas a S3 ni la implementación en EKS hayan tenido éxito.** Consulte [la Parte 1](01-tracking.md) para las comprobaciones locales de SQLite/API y [la Parte 2](02-model-registry.md) para las comprobaciones de Registry.

## Por qué ejecutar el servidor de seguimiento de MLflow en EKS

Puede reutilizar los patrones de implementación, observabilidad e IAM de Kubernetes, a la vez que se hace responsable de los servidores, las bases de datos, los artefactos, el control de acceso, las copias de seguridad y las actualizaciones. SageMaker MLflow Apps y otros registros administrados son alternativas; sus versiones compatibles, autenticación, funciones y costos no son necesariamente idénticos.

Compartir con un equipo no exige automáticamente aprovisionar nuevos recursos independientes de RDS y S3. Son posibles los ejercicios pequeños con SQLite/PVC; elija la arquitectura de producción según los requisitos de concurrencia, durabilidad y recuperación.

## Arquitectura

| Capa | Responsabilidad y estado que se debe inspeccionar |
|---|---|
| Servidor HTTP | API de SDK, interfaz de usuario, proxy de artefactos; autenticación, autorización, política de host/CORS, workers |
| Base de datos de metadatos | Metadatos de experimentos, ejecuciones, métricas, modelos y registros; grupos de conexiones, migraciones, copias de seguridad |
| Almacén de artefactos | Archivos de modelos, datos y gráficos; bucket/prefijo, IAM, cifrado, retención |
| Almacén de autenticación | Base de datos de usuarios/permisos, secretos de sesión/firma, caché para el mecanismo de autenticación seleccionado |
| Estado de funciones opcionales | Colas, cachés y archivos temporales que utilizan los trabajos, el seguimiento/evaluación o las funciones de gateway habilitados |

PostgreSQL más S3 no hace que todas las funciones sean sin estado. Por ejemplo, las bases de datos SQLite de autenticación básica locales al Pod pueden dejar réplicas con usuarios o permisos distintos. Compruebe por separado las cachés del complemento OIDC y el almacenamiento de trabajos.

SQLite es una base de datos relacional y admite varios procesos con escrituras serializadas. No falla inmediatamente cuando se conecta un segundo usuario. Sin embargo, los archivos SQLite independientes, locales a cada Pod, no constituyen una base de datos compartida; incluso los archivos compartidos tienen restricciones de escritura, bloqueo del sistema de archivos y recuperación. Elija PostgreSQL para producción en función de esos requisitos.

![El acceso protegido conduce a servidores MLflow que utilizan bases de datos de metadatos/autenticación y artefactos en S3. Los permisos de IAM de S3 y los permisos de inicio de sesión de PostgreSQL son independientes; el estado compartido se externaliza antes de escalar las réplicas.](../../.gitbook/assets/en-ai-ml-mlflow-03-eks-deployment-0.png)

[Diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-mlflow-03-eks-deployment-0.html)

## Métodos de instalación y versiones fijadas

| Método | Qué se verificó |
|---|---|
| Chart de la comunidad | Se descargó/renderizó `community-charts/mlflow` 1.11.7; appVersion 3.16.0, imagen predeterminada `burakince/mlflow` |
| Chart del repositorio de MLflow | `v3.16.0/charts` contiene el chart 0.1.1 con appVersion 3.15.2; la etiqueta del código fuente, la versión del chart y la versión de la imagen son distintas |
| Manifiestos directos | Una opción cuando se necesita control directo sobre la entrega de credenciales basada en archivos, la red, la autenticación o las políticas de migración |

Que haya código fuente en el repositorio upstream no demuestra que se publique un paquete OCI con la misma versión. Durante la revisión, la descarga del chart OCI oficial 0.1.1 devolvió `not found`, por lo que aquí no se presenta como un comando de instalación verificado.

Estos comandos inspeccionan los valores predeterminados del chart mediante su consulta, descarga y renderización. Prepare por separado los valores de producción con las comprobaciones siguientes.

```bash
helm repo add community-charts https://community-charts.github.io/helm-charts
helm repo update community-charts
helm show chart community-charts/mlflow --version 1.11.7
helm pull community-charts/mlflow --version 1.11.7 --untar --untardir ./vendor
helm show values community-charts/mlflow --version 1.11.7 > values.reference.yaml
helm template mlflow ./vendor/mlflow --namespace mlflow -f values.reference.yaml > rendered.yaml
```

Inspeccione la imagen/digest renderizados, el ServiceAccount, la entrega de credenciales, los argumentos de CLI, las sondas, el Service y el Ingress antes de aplicarlos. El chart usa de forma predeterminada una imagen de la comunidad, no la imagen upstream de MLflow; verifique también sus controladores de bases de datos, AWS SDK y complementos de autenticación.

### Valores predeterminados importantes del chart 1.11.7

- Los valores predeterminados incluyen `replicaCount: 1`, `auth.enabled: false` y `ingress.enabled: false`.
- `backendStore.defaultSqlitePath: ":memory:"` configura metadatos en memoria. **Esto difiere del nuevo valor predeterminado del CLI upstream, que usa un archivo SQLite.** Una instalación con los valores predeterminados del chart no es un servicio de producción duradero.
- PostgreSQL externo se configura con `backendStore.postgres.*`; las referencias a credenciales usan `backendStore.existingDatabaseSecret.*`.
- Compruebe `artifactRoot.s3.*` junto con `artifactRoot.proxiedArtifactStorage: true`. La renderización nativa generó `--artifacts-destination=s3://...` y `--serve-artifacts`.
- La configuración de la base de datos de autenticación básica es independiente y se encuentra en `auth.postgres.*`. Cambiar la base de datos de seguimiento no comparte automáticamente el estado de autenticación.
- `backendStore.databaseMigration: true` añade una ruta de contenedor init al Pod. Planifique copias de seguridad, una fase de migración coordinada y comprobaciones de compatibilidad antes de permitir que varias réplicas migren al mismo tiempo.

Completar los nombres sin valores reales ni Secrets no finaliza la configuración de producción. Algunas referencias a bases de datos/autenticación de este chart se entregan mediante **variables de entorno del contenedor**. SecretKeyRef evita incluir valores en texto sin cifrar en Git, pero no elimina la exposición en el entorno del proceso. Cuando la política prohíbe los valores secretos en el entorno, prepare archivos de credenciales proporcionados desde Secrets Manager/SSM o un almacén equivalente, y una implementación que consuma esos archivos. No incluya claves estáticas de AWS en los valores de Helm ni en las imágenes.

## Autenticación de IAM y de bases de datos

Restrinja los permisos de S3 al bucket/prefijo previsto. Según las operaciones reales, compruebe los permisos `GetObject`, `PutObject`, de listado, de cargas multiparte y de KMS. El modo de proxy usa los permisos de AWS del servidor; el modo de artefactos directos usa los permisos del cliente. Las URI de experimentos existentes no se reescriben simplemente al cambiar las opciones del servidor.

EKS Pod Identity requiere el Agent, una asociación y un SDK compatible, y está destinado a workers EC2 con Linux. No está disponible universalmente para Pods de Fargate ni de Windows. IRSA sigue siendo otra opción dentro de las configuraciones compatibles. Especificar un nombre de ServiceAccount o una anotación no completa la configuración de confianza de IAM, la asociación ni la configuración del SDK.

Un rol de IAM para S3 no autoriza automáticamente el inicio de sesión en PostgreSQL. Verifique el acceso de red a la base de datos, la validación de TLS, los usuarios/credenciales o la autenticación de base de datos de IAM configurada por separado. Revise IMDS y la configuración del SDK para evitar la recuperación no deseada de credenciales del rol del nodo.

## Acceso al servidor y comprobaciones de estado

ClusterIP, los ALB privados y TLS proporcionan controles de red o transporte; no sustituyen los permisos de MLflow por usuario. Use la arquitectura de Ingress protegida de la organización, en lugar de dar por sentado que se expondrá directamente un ALB público.

Configure `allowed_hosts` y los orígenes CORS de MLflow 3.16.0 para los clientes reales. En este chart de la comunidad, establezca los argumentos de CLI correspondientes mediante `extraArgs.allowedHosts` y `extraArgs.corsAllowedOrigins`. Las restricciones de host/CORS no sustituyen el inicio de sesión ni la autorización.

La autenticación básica pasó a denegar el acceso de forma predeterminada en caso de fallo en la versión 3.16.0. La versión 3.16.1 eliminó la contraseña de administrador predeterminada incluida, así que no dependa de credenciales predeterminadas. Configure explícitamente una contraseña de administrador aprobada y los ajustes de autenticación antes del inicio. La combinación de este chart y MLflow 3.16.0 de este capítulo no se volvió a validar con 3.16.1 ni 3.17.x; pasar a 3.17.0 o posterior requiere actualizar el esquema del backend SQL.

El endpoint de estado verificado es **`/health`**, implementado para devolver `"OK", 200`. Comprueba la capacidad de respuesta del proceso HTTP, no la conectividad continua con RDS/S3 ni la autorización de usuarios. Esta versión exime los endpoints de estado de la validación de host. Compruebe las rutas de servicio reales cuando use `static-prefix`, reescrituras de Ingress o complementos.

## Notas operativas

Antes de escalar las réplicas, comparta o externalice las bases de datos de metadatos/autenticación, los secretos de sesión y las colas/cachés habilitadas; pruebe la conmutación por error. Luego aplique la distribución de topología, PDB, readiness y límites de recursos. Dos Pods por sí solos no garantizan alta disponibilidad.

Una llamada a la API no siempre equivale a una escritura SQL. Mida conjuntamente el registro por lotes, las transacciones, los datos de seguimiento, el historial de métricas y los grupos de conexiones por worker. Los grupos de conexiones de todas las réplicas/workers se suman; la configuración de un solo grupo no representa la demanda total de conexiones de la base de datos.

Aurora Serverless v2 funciona dentro de los rangos de capacidad configurados y de las restricciones de conexión, E/S y transacciones. No absorbe ráfagas ilimitadas ni garantiza un costo más bajo. Compárelo con RDS/Aurora aprovisionados según la carga medida y los requisitos de recuperación.

Haga copias de seguridad de las bases de datos de metadatos/autenticación y los artefactos en conjunto, y pruebe la restauración. Revise las herramientas de eliminación permanente, como `mlflow gc`, conforme a la política de retención, en lugar de incorporarlas como limpieza rutinaria. Los cambios de alias de modelo y la nueva implementación del servicio también son operaciones independientes.

## Fuentes principales

- [Versión de mantenimiento de MLflow 3.16.1](https://github.com/mlflow/mlflow/releases/tag/v3.16.1)
- [Base de revisión de MLflow 3.16.0](https://github.com/mlflow/mlflow/releases/tag/v3.16.0)
- [Arquitectura del servidor de seguimiento](https://mlflow.org/docs/3.16.0/self-hosting/architecture/tracking-server/)
- [Chart de la comunidad](https://github.com/community-charts/helm-charts/tree/main/charts/mlflow)
- [Chart del repositorio de MLflow](https://github.com/mlflow/mlflow/tree/v3.16.0/charts)
- [Implementación del estado del servidor](https://github.com/mlflow/mlflow/blob/v3.16.0/mlflow/server/__init__.py)
- [Restricciones de EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [Casos de uso y concurrencia de SQLite](https://www.sqlite.org/whentouse.html)
- [Configuración de capacidad de Aurora Serverless v2](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.setting-capacity.html)

[Página principal](README.md) · [Cuestionario](../../quizzes/ai-ml/mlflow/03-eks-deployment-quiz.md)
