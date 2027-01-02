# GuardDuty: de la detección a la alerta: latencia, agregación y comprobación de brechas

> **Serie re:Invent 2026 · Parte 15**\
> **Entorno de prueba**: Región de Ohio (us-east-2), detector existente sin cambios (protección de S3 y Lambda activada, frecuencia de publicación de hallazgos de 6 horas)\
> **Medido el**: 27 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Tener GuardDuty activado y recibir una alerta son cosas distintas. Esta página mide los tiempos de detección y alerta con acciones inocuas, muestra dónde se pierde información de las alertas y explica cómo comprobarlo. Para la supervisión en tiempo de ejecución, consulta [Seguridad en tiempo de ejecución](./08-runtime-security.md).

## 1. El recorrido

```mermaid
flowchart LR
    E[CloudTrail, S3 data events,<br/>Lambda network logs, S3 object scan] --> D[Detector<br/>per Region]
    D --> F[Finding]
    F --> B[EventBridge rule] --> T[SNS, SQS, tickets]
```

- **Sin una regla de EventBridge, no hay alerta** (Security Hub CSPM y la exportación de S3 son vías independientes).
- Las entradas se activan en distintos ámbitos: los eventos de administración de CloudTrail están [siempre activados](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_data-sources.html), los eventos de datos de S3 requieren la protección de S3 y **el análisis del contenido de los objetos de S3 requiere un [plan de Protección contra malware](https://docs.aws.amazon.com/guardduty/latest/ug/gdu-malware-protection-s3.html) para cada bucket**.

## 2. Resultados

Cada acción se ejecutó 5 veces con intervalos de 12 minutos (el archivo de prueba es la cadena estándar [EICAR](https://www.eicar.org/download-anti-malware-testfile/); se registraron la hora de la acción, `CreatedAt` y la llegada a SQS).

| Acción | Tipo de hallazgo (gravedad) | Hallazgo creado, mediana (mín.–máx.) | Llegada de la alerta |
|---|---|---|---|
| Carga de EICAR | `Object:S3/MaliciousFile` (8.0) | 1.1s (0.8–1.5) | 26.2s |
| Bloqueo de acceso público desactivado | `Policy:S3/BucketBlockPublicAccessDisabled` (2.0) | 8m58s (7:32–9:28) | 9m6s |
| Registro de acceso al servidor desactivado | `Stealth:S3/ServerAccessLoggingDisabled` (2.0) | 8m55s (7:18–9:28) | 9m7s (ronda 1) |

AWS indica que la [detección basada en registros tarda unos 15 minutos](https://aws.amazon.com/blogs/security/get-to-know-amazon-guardduty-runtime-monitoring-for-amazon-ec2/), sin ningún SLA. Estas son muestras de un solo día.

**Mismo estado final, distinto resultado.** Se detectó en 5 de 5 ocasiones un bucket cuyo registro se había desactivado; uno que nunca lo había tenido activado obtuvo 0 de 5. Los archivos cargados antes de que existiera el plan, o en buckets sin un plan, también obtuvieron 0 de 5. Los hallazgos describen **acciones**: comprueba las configuraciones incorrectas existentes con los [controles de S3 de Security Hub CSPM](https://docs.aws.amazon.com/securityhub/latest/userguide/s3-controls.html) o AWS Config, y los objetos existentes con un [análisis bajo demanda](https://docs.aws.amazon.com/guardduty/latest/ug/malware-protection-s3-on-demand.html).

## 3. Agregación de hallazgos

Cuando un rol desactivó el registro en 5 buckets, solo el primero generó una alerta nueva; los demás se [fusionaron con el hallazgo existente](https://docs.aws.amazon.com/guardduty/latest/ug/finding-aggregation.html) (`Count` 5). Una actualización llegó a una [hora programada](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_findings_eventbridge.html) y nombraba **solo el último bucket**. Los buckets 2–4 no aparecieron en ninguna alerta. Los criterios de agregación varían según el tipo.

Por tanto, el silencio no significa que no haya ocurrido nada: consulta CloudTrail para cada llamada de este tipo.

```bash
aws cloudtrail lookup-events --region us-east-2 --start-time 2026-12-27T03:10:00Z \
  --lookup-attributes AttributeKey=EventName,AttributeValue=PutBucketLogging \
  --query 'Events[].CloudTrailEvent' --output json |
jq -r '.[] | fromjson
  | select(.errorCode == null and .requestParameters.BucketLoggingStatus.LoggingEnabled == null)
  | [.eventTime, .requestParameters.bucketName,
     .userIdentity.sessionContext.sessionIssuer.userName // .userIdentity.arn] | @tsv'
```

La frecuencia de publicación puede ser de 15 minutos o de 1 hora; la [documentación de Detective](https://docs.aws.amazon.com/detective/latest/userguide/detective-recommendations.html) recomienda 15 minutos (sin impacto en el costo de GuardDuty; no se cambió en este caso).

```bash
# not run. In Organizations only the administrator account can change it
aws guardduty update-detector --detector-id <detector-id> --finding-publishing-frequency FIFTEEN_MINUTES
```

## 4. Filtros de gravedad

Con el [ejemplo documentado](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_findings_eventbridge.html) `"severity": [{"numeric": [">=", 4]}]`, los hallazgos de baja gravedad sobre la configuración de buckets nunca llegan. Excluirlos es válido, pero «no hay alerta» no significa «no ha ocurrido nada». En lugar de descartarlos por gravedad, **dirige** las alertas: las de gravedad alta o superior a la paginación, y las de gravedad baja y media a un canal diario.

## 5. Acciones que no produjeron ningún hallazgo

La lectura y eliminación en bloque por parte de un rol nuevo, la consulta de un dominio de prueba desde una Lambda fuera de una VPC y la conexión a una entrada de una lista de amenazas que contenía una dirección reservada para documentación no produjeron ningún hallazgo en 5 ejecuciones. **Esto no significa que GuardDuty no pueda detectarlas.** Los hallazgos de anomalías se comparan con el comportamiento aprendido ([tipos de S3](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_finding-types-s3.html)); la [protección de Lambda](https://docs.aws.amazon.com/guardduty/latest/ug/lambda-protection.html) actualmente lee registros de flujo, y las listas de amenazas se aplican [solo a direcciones enrutables públicamente](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_upload-lists.html). No reutilices los procedimientos de prueba de EC2 para Lambda. En re:Invent 2026, [SEC501](https://youtu.be/OJh5UYolGPM) explica que, ante eventos maliciosos poco frecuentes, incluso un detector preciso genera principalmente falsas alarmas, por lo que las alertas se generan para **conjuntos de eventos**, no para eventos aislados.

## 6. Comprobación de la cuenta

[`check-gaps.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/guardduty-findings-timing) (solo lectura, Python y boto3) detecta protecciones desactivadas, buckets sin analizar y gravedades sin una ruta de alerta. Los códigos de salida son 0/10/30 (correcto/brecha/error de lectura). Los detectores son por Región, así que ejecútalo en cada Región; solo lee el bus de eventos predeterminado y no comprueba los receptores. Su salida está en coreano.

```bash
python3 check-gaps.py --region us-east-2 --bucket <bucket-name>
```

Una configuración mínima de alertas consta de un tema de SNS, una política del tema que limite la publicación a esa regla mediante `aws:SourceArn` y un transformador de entrada que incluya `detail.service.count`. Si `count` aumentó, busca llamadas repetidas en CloudTrail.

### Límites de los hallazgos de muestra

`create-sample-findings` solo demuestra que la regla y el receptor están conectados. Los títulos de la API y de EventBridge no incluían `[SAMPLE]`, así que comprueba `service.additionalInfo.sample`. Las muestras repetidas llegan a la vez, por lo que **no se reproduce el retraso de las actualizaciones**, ni la cobertura del análisis ni el tiempo de detección.

## Orden sugerido

1. Comprueba si hay brechas en el detector y las alertas en cada Región que utilices.
2. Activa los planes de Protección contra malware en los buckets de carga, [confirma que estén `ACTIVE`](https://docs.aws.amazon.com/guardduty/latest/ug/how-malware-protection-for-s3-gdu-works.html) y, luego, haz una prueba ([costo](https://aws.amazon.com/guardduty/pricing/)).
3. Decide la frecuencia de publicación.
4. Busca configuraciones incorrectas existentes con Security Hub CSPM o Config.
5. Para las acciones prohibidas específicas de tu organización, revisa las [reglas de detección personalizadas](https://docs.aws.amazon.com/guardduty/latest/ug/custom-detection-rules.html) (no se probaron).

## Límites

11 acciones, 5 veces cada una (las repeticiones de Lambda no son independientes), una Región, con una espera mínima de 180 minutos. La hora de actualización y las alertas de muestras repetidas se observaron una vez. No se verificaron las condiciones que generan hallazgos de anomalías, las listas de amenazas con direcciones públicas ni las [funciones preliminares](https://docs.aws.amazon.com/guardduty/latest/ug/what-is-guardduty.html) (Investigación).

## Referencias

- [Artículo original (en coreano)](https://blog.atomai.click/guardduty-detection-gaps/) · [Scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/guardduty-findings-timing)
- [Sesión IND3350](https://youtu.be/U-u1nGpLzyY) · [Cuestionario](../quizzes/security/28-guardduty-detection-alerting-quiz.md)
