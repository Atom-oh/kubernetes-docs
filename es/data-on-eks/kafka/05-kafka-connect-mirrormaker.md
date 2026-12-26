# Parte 5: Kafka Connect y MirrorMaker

> **Referencia de revisión**: Strimzi 1.3.0, Kafka 4.3.1, Debezium PostgreSQL 3.6.3.Final, Aiven S3 sink 3.4.6 (la compatibilidad con Kafka 4.3.1 no se volvió a probar para 3.4.6; sha512 calculado a partir del archivo zip de la versión)\
> **Última revisión**: 19 de diciembre de 2026

## Workers y conectores de Connect

Kafka Connect ejecuta complementos que mueven datos entre Kafka y sistemas externos.
La configuración es suficiente solo cuando ya existe un complemento adecuado y
se cumplen los requisitos de permisos de la base de datos/almacenamiento, formato y red.

| Dirección | Ejemplo | Distinción importante |
| --- | --- | --- |
| Origen: sistema externo → Kafka | Debezium PostgreSQL CDC | La instantánea inicial y la transmisión lógica de WAL difieren del sondeo de JDBC |
| Destino: Kafka → sistema externo | Aiven S3 sink | Los formatos admitidos y el comportamiento de entrega dependen del complemento específico |

En modo distribuido, un **broker de Kafka** coordina el grupo de workers; un worker líder elegido calcula las asignaciones. Si falla un worker, se activa una reasignación, que
puede tardar y provocar la reproducción de datos. El fallo de una tarea del conector no es automáticamente
el mismo evento que el fallo de un worker; inspeccione los fallos y configure el comportamiento de reinicio.

Connect en modo independiente puede ejecutarse en un contenedor o en Kubernetes, pero no tiene
conmutación por error de workers distribuidos. `KafkaConnect` de Strimzi administra el modo distribuido.
Tres workers no hacen que un conector de PostgreSQL de una sola tarea ejecute tres tareas.

Connect distribuido usa temas compactados para la configuración, los offsets de origen y el estado.
El tema de configuración necesita **una partición**. Asigne a cada implementación de Connect su propio
ID de grupo y nombres de temas. RF=3 es la referencia aquí porque hay tres brokers;
no es un mínimo universal que funcione con menos brokers. La replicación no es una
copia de seguridad. Los offsets de consumidor del conector de destino normalmente residen en grupos de consumidores de Kafka, no en el tema de almacenamiento de offsets de origen.

## Strimzi v1 es más que un cambio de apiVersion

Strimzi 1.3.0 sirve la API `kafka.strimzi.io/v1`. Convierta los recursos antiguos mediante el
procedimiento de migración de la versión antes de actualizar; no se limite a cambiar el nombre de `v1beta2`.

| Recurso | Campo actual de v1 |
| --- | --- |
| Grupo de workers de KafkaConnect | `spec.groupId` |
| Nombres de temas internos de KafkaConnect | `spec.configStorageTopic`, `spec.offsetStorageTopic`, `spec.statusStorageTopic` |
| Destino y almacenamiento de workers de KafkaMirrorMaker2 | `spec.target`, con su propio `groupId` y los tres campos de nombres de temas |
| Conexión de origen de KafkaMirrorMaker2 | `spec.mirrors[].source` |

Los campos antiguos de MM2 `connectCluster`, `clusters`, `sourceCluster`, `targetCluster` y
`heartbeatConnector` no forman parte de este Schema de v1. Apache MM2 incluye una implementación
del conector de heartbeat, pero eso no lo convierte en un campo configurable de `KafkaMirrorMaker2` v1.

## Preparar el ejemplo de Connect

Use el clúster `my-cluster` de tres brokers de la [Parte 2](./02-strimzi-operator.md), con TLS/SCRAM
y los operadores Topic/User. Reemplace la cuenta/repositorio ECR y los nombres de DB/S3 del ejemplo
antes de la implementación. Prepare estas dependencias adicionales:

- `debezium-db-credentials`: un Secret de Kubernetes con una clave `password`.
- `rds-ca`: un Secret con `ca.crt`, que contenga la cadena de CA de PostgreSQL/RDS de confianza.
- Un repositorio ECR existente, un Secret de envío actual `kubernetes.io/dockerconfigjson`
  llamado `ecr-registry-credentials` y permiso de extracción de imágenes para los nodos.
- Una identidad de AWS para la carga de trabajo de los **pods de Connect**, limitada al bucket/prefijo de S3 previsto. Configure Pod Identity o IRSA y valide la cadena de credenciales real del complemento. La identidad para compilar y enviar imágenes y la identidad de S3 en tiempo de ejecución son distintas.

Los tokens de autorización de ECR caducan después de 12 horas. Mantenga/actualice el Secret de envío
antes de las compilaciones. Asignar un rol de IRSA por sí solo no garantiza que el constructor de imágenes seleccionado pueda iniciar sesión en ECR. Strimzi 1.3 compila imágenes de Connect solo con Buildah; compruebe los requisitos del pod de compilación en los nodos reales.

Guarde lo siguiente como `create-topics.py`, ejecútelo y aplique `connect-topics.json`.
La retención de datos de siete días es una opción para el laboratorio; dimensione la retención según los requisitos de interrupción y recuperación antes de depender de esta canalización.

```python
import json
from pathlib import Path

topics = [
    ("connect-cluster-configs", 1, "compact"),
    ("connect-cluster-offsets", 3, "compact"),
    ("connect-cluster-status", 3, "compact"),
    ("orders-db.public.orders", 3, "delete"),
    ("orders-db.public.order_items", 3, "delete"),
]
items = []
for name, partitions, cleanup in topics:
    config = {"cleanup.policy": cleanup, "min.insync.replicas": 2}
    if cleanup == "delete":
        config["retention.ms"] = 604800000
    items.append({
        "apiVersion": "kafka.strimzi.io/v1", "kind": "KafkaTopic",
        "metadata": {"name": name, "namespace": "kafka",
                     "labels": {"strimzi.io/cluster": "my-cluster"}},
        "spec": {"partitions": partitions, "replicas": 3, "config": config},
    })
Path("connect-topics.json").write_text(json.dumps({"apiVersion": "v1", "kind": "List", "items": items}, indent=2) + "\n")
```

```yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaUser
metadata:
  name: connect-cluster
  namespace: kafka
  labels:
    strimzi.io/cluster: my-cluster
spec:
  authentication:
    type: scram-sha-512
  authorization:
    type: simple
    acls:
      - resource:
          type: topic
          name: connect-cluster-
          patternType: prefix
        operations: [Read, Write, Create, Describe, DescribeConfigs]
      - resource:
          type: topic
          name: orders-db.
          patternType: prefix
        operations: [Read, Write, Describe]
      - resource:
          type: group
          name: connect-cluster
          patternType: literal
        operations: [Read]
      - resource:
          type: group
          name: connect-orders-s3-sink
          patternType: literal
        operations: [Read]
      - resource:
          type: cluster
        operations: [IdempotentWrite]
```

Guarde el recurso de usuario como `connect-user.yaml`. El permiso de creación está limitado
al prefijo de temas internos de Connect; el Topic Operator crea de antemano los cinco
temas con ajustes explícitos. La creación automática de temas de datos de origen está deshabilitada.
Las tablas/temas adicionales requieren una actualización explícita correspondiente.

## Compilar e implementar Connect

Guárdelo como `connect.yaml`. Ambos artefactos de complemento descargados tienen sumas de comprobación SHA-512.
`spec.build` es una opción admitida; una imagen probada y precompilada o volúmenes de imágenes de complementos admitidos son otras opciones. Una compilación correcta no demuestra que haya acceso a DB/S3.

El proveedor de configuración de directorios lee un Secret montado desde una ruta permitida; no
necesita RBAC para leer Secrets mediante la API de Kubernetes. Esto reemplaza el ejemplo incompleto
`${secrets:...}`, que no tenía ni proveedor ni permisos de acceso.

```yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaConnect
metadata:
  name: connect-cluster
  namespace: kafka
  annotations:
    strimzi.io/use-connector-resources: "true"
spec:
  version: 4.3.1
  replicas: 3
  bootstrapServers: my-cluster-kafka-bootstrap.kafka.svc:9093
  groupId: connect-cluster
  configStorageTopic: connect-cluster-configs
  offsetStorageTopic: connect-cluster-offsets
  statusStorageTopic: connect-cluster-status
  tls:
    trustedCertificates:
      - secretName: my-cluster-cluster-ca-cert
        certificate: ca.crt
  authentication:
    type: scram-sha-512
    username: connect-cluster
    passwordSecret:
      secretName: connect-cluster
      password: password
  config:
    config.storage.replication.factor: 3
    offset.storage.replication.factor: 3
    status.storage.replication.factor: 3
    offset.flush.interval.ms: 60000
    topic.creation.enable: false
    key.converter: org.apache.kafka.connect.json.JsonConverter
    key.converter.schemas.enable: true
    value.converter: org.apache.kafka.connect.json.JsonConverter
    value.converter.schemas.enable: true
    config.providers: dir
    config.providers.dir.class: org.apache.kafka.common.config.provider.DirectoryConfigProvider
    config.providers.dir.param.allowed.paths: /mnt/debezium
  template:
    pod:
      volumes:
        - name: debezium-credentials
          secret:
            secretName: debezium-db-credentials
        - name: rds-ca
          secret:
            secretName: rds-ca
    connectContainer:
      volumeMounts:
        - name: debezium-credentials
          mountPath: /mnt/debezium
          readOnly: true
        - name: rds-ca
          mountPath: /mnt/rds-ca
          readOnly: true
  build:
    output:
      type: docker
      image: 123456789012.dkr.ecr.ap-northeast-2.amazonaws.com/connect-cluster:kafka4.3.1-deb3.6.3-s3-3.4.6
      pushSecret: ecr-registry-credentials
    plugins:
      - name: debezium-postgres
        artifacts:
          - type: tgz
            url: https://repo.maven.apache.org/maven2/io/debezium/debezium-connector-postgres/3.6.3.Final/debezium-connector-postgres-3.6.3.Final-plugin.tar.gz
            sha512sum: 400495c485a1da532c5d7e2dcc3bbb1b7f7dcdbcdc74c82529309cb89a2c37298319ea45ea00414b3ce750a51ad01084e104725e810c55c1a7c1981baff201a0
      - name: aiven-s3
        artifacts:
          - type: zip
            url: https://github.com/Aiven-Open/cloud-storage-connectors-for-apache-kafka/releases/download/v3.4.6/s3-sink-connector-for-apache-kafka-3.4.6.zip
            sha512sum: 12d5f20afdcda112496340ddb8ce27d5ba50adc2d292148ef3bec63435c2bcb4157f9ca05e33c38905f697df025039659bc9f55091209e6f14778d71405700a2
  resources:
    requests:
      cpu: "1"
      memory: 2Gi
    limits:
      cpu: "2"
      memory: 2Gi
```

```bash
python3 create-topics.py
kubectl apply -f connect-topics.json -f connect-user.yaml
kubectl -n kafka wait --for=condition=Ready --timeout=180s kafkauser/connect-cluster
kubectl -n kafka wait --for=condition=Ready --timeout=180s \
  kafkatopic/connect-cluster-configs kafkatopic/connect-cluster-offsets \
  kafkatopic/connect-cluster-status kafkatopic/orders-db.public.orders \
  kafkatopic/orders-db.public.order_items
kubectl apply -f connect.yaml
kubectl -n kafka wait --for=condition=Ready --timeout=900s kafkaconnect/connect-cluster
```

Con `strimzi.io/use-connector-resources: "true"`, gestione los cambios de conectores mediante
los CR; los cambios directos en REST pueden revertirse durante la reconciliación. Restrinja la API REST de Connect
y los permisos de actualización de Kubernetes. Todos los complementos de esta implementación de workers comparten
sus Secrets montados y la identidad de carga de trabajo; aísle los distintos dominios de confianza en
implementaciones de Connect diferentes.

## Origen CDC de PostgreSQL

Antes de aplicar `source.yaml`, habilite la replicación lógica de PostgreSQL y disponga
las ranuras de replicación/WAL senders, el usuario de replicación y los privilegios de tabla necesarios.
En RDS PostgreSQL, habilitar el parámetro de replicación lógica puede requerir un reinicio.
Siga el procedimiento correspondiente a la versión real del motor. Supervise el WAL retenido: una ranura estancada puede llenar el almacenamiento. No elimine una ranura como paso rutinario de reinicio.

El propietario autorizado de la tabla crea la publicación en la base de datos `orders`:

```sql
CREATE PUBLICATION debezium_orders_pub
FOR TABLE public.orders, public.order_items;
```

Asegúrese de que las claves principales/identidades de réplica sean adecuadas para los eventos de actualización/eliminación que necesite. El conector toma una instantánea inicial y luego transmite WAL. El conector de PostgreSQL usa una tarea; `tasksMax` es un máximo, no una garantía de paralelismo.

```yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaConnector
metadata:
  name: orders-db-source
  namespace: kafka
  labels:
    strimzi.io/cluster: connect-cluster
spec:
  class: io.debezium.connector.postgresql.PostgresConnector
  tasksMax: 1
  config:
    database.hostname: orders-db.REPLACE.ap-northeast-2.rds.amazonaws.com
    database.port: 5432
    database.user: debezium
    database.password: "${dir:/mnt/debezium:password}"
    database.dbname: orders
    database.sslmode: verify-full
    database.sslrootcert: /mnt/rds-ca/ca.crt
    topic.prefix: orders-db
    plugin.name: pgoutput
    slot.name: debezium_orders
    publication.name: debezium_orders_pub
    publication.autocreate.mode: disabled
    table.include.list: 'public[.]orders,public[.]order_items'
    snapshot.mode: initial
```

La contraseña montada no aparece en el manifiesto. Pruebe la rotación de credenciales y
el comportamiento de reinicio/reconfiguración, en lugar de suponer que las conexiones existentes a la base de datos
adoptan inmediatamente un Secret modificado.

## Aiven S3 sink

Guárdelo como `sink.yaml`. La clase real del conector 3.4.6 es
`io.aiven.kafka.connect.s3.AivenKafkaConnectS3SinkConnector`.
La clase del ejemplo anterior, `io.aiven.kafka.connect.s3.S3SinkConnector`, no está presente en
ese artefacto. `flush.size` y `rotate.schedule.interval.ms` tampoco son claves de configuración suyas;
no deben copiarse de un conector S3 de otro proveedor.

```yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaConnector
metadata:
  name: orders-s3-sink
  namespace: kafka
  labels:
    strimzi.io/cluster: connect-cluster
spec:
  class: io.aiven.kafka.connect.s3.AivenKafkaConnectS3SinkConnector
  tasksMax: 3
  config:
    topics: orders-db.public.orders
    aws.s3.bucket.name: REPLACE-WITH-YOUR-BUCKET
    aws.s3.region: ap-northeast-2
    key.converter: org.apache.kafka.connect.json.JsonConverter
    key.converter.schemas.enable: true
    value.converter: org.apache.kafka.connect.json.JsonConverter
    value.converter.schemas.enable: true
    format.output.type: jsonl
    format.output.fields: key,value,offset,timestamp
    file.compression.type: gzip
    file.max.records: 10000
```

Esto almacena **envolturas de eventos CDC**, incluidos los datos de operación y de antes/después,
no una tabla de estado actual materializada automáticamente. El origen y el destino usan
convertidores JSON con envolturas de Schema habilitadas. Mantenga la configuración de los convertidores coherente
con los registros reales de Kafka. `file.max.records` controla la agrupación de registros, y el
`offset.flush.interval.ms` del worker afecta al vaciado periódico; no garantiza
que cada objeto llegue dentro de un plazo fijo.

Se usa la cadena de credenciales predeterminada de AWS cuando no se especifican opciones explícitas de credenciales.
Otorgue solo las operaciones de objetos/multipart necesarias para el complemento, limitadas al
destino previsto y a cualquier clave KMS requerida. Pruebe eventos normales, eliminaciones,
tombstones, reintentos y reproducción tras reinicios antes de considerar el archivo como una fuente de recuperación.
Los objetos de S3 no proporcionan automáticamente un comportamiento de exactamente una vez de extremo a extremo.

```bash
kubectl apply -f source.yaml -f sink.yaml
kubectl -n kafka get kafkaconnector orders-db-source orders-s3-sink -o yaml
```

Inspeccione la generación actual, las condiciones, `status.connectorStatus.connector.state`
y el estado/trace de cada tarea. Compruebe también el progreso real del origen y del destino.
`Ready=True` es una observación del estado del operador, no una prueba de que los datos estén actualizados.

## MirrorMaker 2 y recuperación ante desastres

MM2 conserva los bytes de los registros y los números de partición al escribir nuevos offsets de destino.
No conserva los números de offset de origen ni migra automáticamente los ID del registro de Schema, las transacciones de la aplicación, el estado de los destinos externos ni todas las políticas de seguridad.

| Componente | Responsabilidad y límite |
| --- | --- |
| MirrorSourceConnector | Copia registros y emite asignaciones de sincronización de offsets; la sincronización de temas/configuración/ACL depende de los ajustes |
| MirrorCheckpointConnector | Traduce los offsets de grupos de origen y emite checkpoints; puede actualizar grupos de destino inactivos aptos |
| Apache MirrorHeartbeatConnector | Emite registros heartbeat; su tarea puede hacerlo sin leer datos de origen, por lo que la presencia de heartbeats por sí sola no demuestra ni el estado del origen ni la replicación completa |

El modo activo-pasivo usa replicación unidireccional y un procedimiento explícito de conmutación.
Si no se puede recuperar el origen, es posible que se pierdan los registros que no se replicaron antes del fallo. Los registros reproducidos pueden duplicarse; la ventana de reproducción no tiene por qué ser pequeña.
Mida la replicación y la actualidad de los checkpoints, impida que los escritores antiguos escriban, verifique los permisos del destino y la disponibilidad del Schema, cambie los endpoints de la aplicación/suscripciones a temas
y pruebe las posiciones reanudadas. MM2 no realiza estos pasos de la aplicación.

En el modo activo-activo, `DefaultReplicationPolicy` agrega prefijos a los temas remotos y detecta
ciclos **de vuelta a un alias que ya esté en su cadena de origen**. No excluye
todos los temas con prefijo: la replicación de varios saltos a un tercer clúster puede ser legítima.
`IdentityReplicationPolicy` pierde esa información de nombres y no proporciona una protección equivalente contra bucles. Use filtros direccionales deliberados y una asignación clara de responsabilidades;
no es un sistema genérico para resolver conflictos entre dos escritores.

## Ejemplo actual de KafkaMirrorMaker2 v1

Esta plantilla unidireccional requiere acceso DNS/de red entre clústeres funcional,
tres brokers de destino, los Secrets de origen/destino enumerados en el espacio de nombres `kafka` y ACL de Kafka preparadas por separado. Las cadenas de endpoint son marcadores de posición. Ejecute los workers donde ambos
clústeres sean accesibles; `spec.target` selecciona el almacenamiento de Kafka, no una región de Kubernetes.

| Identidad | Alcance requerido que se debe planificar |
| --- | --- |
| Origen | Leer/describir los temas seleccionados y describir los offsets de los grupos seleccionados |
| Destino | Conectarse a los temas internos y al grupo de workers; escribir/crear los temas remotos previstos y los temas internos de MM2; leer asignaciones de offsets/checkpoints; actualizar los offsets de grupos inactivos seleccionados |

Cree de antemano los temas internos con la compactación/partición adecuadas o conceda
los permisos de creación específicos que requiera la configuración seleccionada. Las credenciales de origen y destino pueden ser distintas. Este ejemplo almacena las sincronizaciones de offsets en el destino y deshabilita
la copia de ACL/configuración, de modo que las políticas del destino se administran explícitamente.

```yaml
apiVersion: kafka.strimzi.io/v1
kind: KafkaMirrorMaker2
metadata:
  name: primary-to-dr
  namespace: kafka
spec:
  version: 4.3.1
  replicas: 3
  target:
    alias: dr-region
    bootstrapServers: dr-kafka-bootstrap.REPLACE.example.com:9093
    groupId: primary-to-dr
    configStorageTopic: primary-to-dr-configs
    offsetStorageTopic: primary-to-dr-offsets
    statusStorageTopic: primary-to-dr-status
    tls:
      trustedCertificates:
        - secretName: dr-cluster-ca-cert
          certificate: ca.crt
    authentication:
      type: scram-sha-512
      username: mm2-target
      passwordSecret:
        secretName: mm2-target
        password: password
    config:
      config.storage.replication.factor: 3
      offset.storage.replication.factor: 3
      status.storage.replication.factor: 3
  mirrors:
    - source:
        alias: us-east-1
        bootstrapServers: primary-kafka-bootstrap.REPLACE.example.com:9093
        tls:
          trustedCertificates:
            - secretName: primary-cluster-ca-cert
              certificate: ca.crt
        authentication:
          type: scram-sha-512
          username: mm2-source
          passwordSecret:
            secretName: mm2-source
            password: password
      sourceConnector:
        tasksMax: 5
        config:
          replication.factor: 3
          offset-syncs.topic.replication.factor: 3
          offset-syncs.topic.location: target
          sync.topic.acls.enabled: false
          sync.topic.configs.enabled: false
          replication.policy.class: org.apache.kafka.connect.mirror.DefaultReplicationPolicy
      checkpointConnector:
        config:
          checkpoints.topic.replication.factor: 3
          offset-syncs.topic.location: target
          sync.group.offsets.enabled: true
          sync.group.offsets.interval.seconds: 60
          emit.checkpoints.interval.seconds: 60
          replication.policy.class: org.apache.kafka.connect.mirror.DefaultReplicationPolicy
      topicsPattern: 'orders[.].*|payments[.].*'
      groupsPattern: 'orders-consumer-.*'
```

El patrón coincide con los prefijos `orders.` y `payments.`; no incluye
`orders`, `payments` ni `orders-db.public.orders` sin sufijo. Adáptelo al inventario real de temas.
Los conectores de origen y de checkpoint deben coincidir en la política de replicación,
el separador y la ubicación de sincronización de offsets.

`sync.group.offsets.enabled=true` solo actualiza grupos de destino **inactivos/ausentes** aptos con offsets traducibles; no sobrescribe un grupo que esté consumiendo activamente.
La pertenencia de consumidores, los permisos, la disponibilidad de asignaciones/checkpoints y
las posiciones de destino ya confirmadas afectan al resultado. Nunca deduzca que una
conmutación por error se completó correctamente solo por este ajuste o por una condición Ready del operador.

## Red y supervisión

Para los workers de la región de destino, el tráfico de lectura del origen al worker atraviesa regiones.
Comprimir el **productor de destino** del worker no comprime retroactivamente ese
tráfico de lectura; importan la compresión y la ubicación del productor/tema de origen. Mida
ambos tramos de red, la CPU y la latencia en vez de prometer un ahorro a partir de un solo ajuste.

`replication-latency-ms` se mide cuando el destino confirma un registro, en relación
con la marca de tiempo del registro. El modo de marca de tiempo, la reproducción histórica y la desviación del reloj influyen en el valor.
`record-age-ms` se observa en la ruta de lectura. Supervise también el progreso por partición,
los errores, la actualidad de los datos y la actualidad de los checkpoints; un flujo detenido o vacío puede producir muestras obsoletas/ausentes. Los nombres de las métricas de Prometheus dependen de las asignaciones del exportador, por lo que el nombre de una métrica de Kafka no es automáticamente un nombre de PromQL.

## Referencias y validación

Los ejemplos se verificaron con las definiciones de configuración de conectores nativos y los CRD v1 publicados. Las comprobaciones locales del comportamiento de MM2 no demuestran la conectividad real entre regiones, los privilegios de la base de datos, las compilaciones de ECR, la entrega a S3 ni una conmutación correcta para la recuperación ante desastres.

- [CRD de Strimzi 1.3.0: campos autoritativos de los recursos](https://github.com/strimzi/strimzi-kafka-operator/tree/1.3.0/install/cluster-operator)
- [Guía de implementación de Strimzi 1.3.0](https://strimzi.io/docs/operators/1.3.0/deploying.html)
- [Conector PostgreSQL de Debezium 3.6](https://debezium.io/documentation/reference/3.6/connectors/postgresql.html)
- [Conector S3 de Aiven 3.4.6](https://github.com/Aiven-Open/cloud-storage-connectors-for-apache-kafka/blob/v3.4.6/s3-sink-connector/README.md)
- [Duración del token de autorización de ECR](https://docs.aws.amazon.com/AmazonECR/latest/APIReference/API_GetAuthorizationToken.html)
- [MirrorSourceConnector de Kafka 4.3.1](https://github.com/apache/kafka/blob/4.3.1/connect/mirror/src/main/java/org/apache/kafka/connect/mirror/MirrorSourceConnector.java)
- [MirrorCheckpointTask de Kafka 4.3.1](https://github.com/apache/kafka/blob/4.3.1/connect/mirror/src/main/java/org/apache/kafka/connect/mirror/MirrorCheckpointTask.java)
- [MirrorHeartbeatTask de Kafka 4.3.1](https://github.com/apache/kafka/blob/4.3.1/connect/mirror/src/main/java/org/apache/kafka/connect/mirror/MirrorHeartbeatTask.java)
- [MirrorSourceTask de Kafka 4.3.1](https://github.com/apache/kafka/blob/4.3.1/connect/mirror/src/main/java/org/apache/kafka/connect/mirror/MirrorSourceTask.java)

## Pasos siguientes

[Parte 6: integración con MSK](./06-msk-integration.md) compara las opciones administradas.

[Volver a la página principal](./README.md)

## Cuestionario

[Cuestionario sobre temas](../../quizzes/data-on-eks/kafka/05-kafka-connect-mirrormaker-quiz.md)
