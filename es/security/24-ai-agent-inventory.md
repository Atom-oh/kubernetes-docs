# Inventario y gestión de propiedad de agentes de IA

> **Serie re:Invent 2026 · Parte 9**\
> **Entorno de prueba**: Región de Tokio (Seúl no es una Región compatible con Agent Registry), Amazon Nova 2 Lite y gpt-oss-20b, AWS CLI 2.44.8, boto3 1.45.8\
> **Medido el**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Para responder «cuántos agentes de IA se ejecutan en la organización y quién es responsable de cada uno», hay que comparar un **registro de detección automática** con los **registros de llamadas**. Esta página informa qué elementos incluye cada lista y cuáles omite respecto de los objetivos conocidos, además de tratar la gestión de la propiedad y la puesta en cuarentena.

## 1. Qué se considera un agente

Una función que llama a un modelo una vez y devuelve un resultado no es un agente. Debe haber un **bucle en el que el modelo elija la siguiente acción (herramienta)** (re:Invent 2026 SEC398 usa el mismo criterio).

```python
for turn in range(4):
    r = c.converse(modelId=MODEL, messages=msgs, toolConfig=tools, inferenceConfig={"maxTokens": 300})
    m = r["output"]["message"]; msgs.append(m)
    calls = [b["toolUse"] for b in m["content"] if "toolUse" in b]
    if not calls:
        return {"model_calls": turn + 1, "tool_calls": used}
    used += len(calls)
    msgs.append(...)   # append tool results and call again
```

En CloudTrail, tanto un agente como una función de una sola ejecución aparecen como `Converse`, así que **los registros por sí solos no permiten distinguirlos**.

## 2. Cobertura de las dos listas

| | AWS Agent Registry | CloudTrail |
|---|---|---|
| Contenido | Recursos registrados y [detectados automáticamente](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection-resource-types.html) (disponible de forma general desde el 31 de agosto de 2026) | Roles que llamaron a un modelo (más la función para Lambda) |
| Alcance | Solo tipos de recursos compatibles | `Converse`, `ConverseStream`, `InvokeModel`, `InvokeModelWithResponseStream` en `bedrock-runtime` durante [90 días sin configuración](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html) |
| Omisiones | Lambda no compatible, tareas cron en servidores, etc. | [Streaming bidireccional y llamadas asíncronas](https://docs.aws.amazon.com/bedrock/latest/userguide/logging-using-cloudtrail.html), [`bedrock-mantle`](https://docs.aws.amazon.com/bedrock/latest/userguide/logging-cloudtrail-mantle.html) (eventos de datos), modelos externos |

```mermaid
flowchart LR
    R[Agent Registry] --> J{compare}
    T[CloudTrail records] --> J
    J --> A[calls only: unregistered]
    J --> B[both: registered]
    J --> C[registry only: never called or other path]
    J --> D[neither: ask people]
```

## 3. Resultados

Se crearon 10 agentes y 3 elementos que no eran agentes (una función de traducción, un servidor de herramientas MCP y un Gateway), con los [criterios de evaluación establecidos de antemano](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/ai-agent-inventory/plan.md).

- El Registro mostró 3 de los 10 agentes; CloudTrail, 6; entre ambos, 7. Los 4 que solo se encontraron en CloudTrail no están registrados; 3 no aparecieron en ninguna de las dos listas.
- Solo AgentCore Runtime y Gateway aparecieron en el Registro, incluido un Runtime que nunca se invocó.
- **El campo de propietario estaba vacío en todos los registros creados automáticamente.** La información de propiedad incluida en etiquetas o descripciones no se trasladó.
- El servidor de herramientas MCP apareció como `recordType: AGENT`, `serverProtocol: MCP` (documentado; una persona puede cambiarlo a `MCP`).
- Agrupar CloudTrail solo por rol convierte 6 agentes en 5 filas (dos funciones comparten un rol). Agrupe también por sesión y función.

| Medida (mediana, mín.–máx.) | Tiempo |
|---|---|
| Desde la creación del Runtime hasta que aparece en el Registro (5 ejecuciones) | 77s (35–145) |
| Desde la eliminación del Runtime hasta que desaparece (5 ejecuciones) | 93s (23–134) |
| Desde la llamada al modelo hasta que aparece en CloudTrail (7 objetivos, 3 rondas) | 85s (30–110) |

3 recursos que ya existían antes de activar la detección automática aparecieron juntos **solo después de 22 minutos** (observado una vez). Que la lista esté vacía justo después de activarla no significa que no haya ninguno.

## 4. Averiguar quién lo creó

Lea `userIdentity.sessionContext.sessionIssuer.userName` (rol) y `userIdentity.inScopeOf.credentialsIssuedTo` (ARN de la función) del evento `Converse`.

```bash
aws cloudtrail lookup-events --region ap-northeast-1 --no-paginate --max-results 1 \
  --lookup-attributes AttributeKey=EventName,AttributeValue=Converse \
  --query 'Events[0].CloudTrailEvent' --output text |
jq '{eventTime, eventName,
     role: .userIdentity.sessionContext.sessionIssuer.userName,
     function: .userIdentity.inScopeOf.credentialsIssuedTo,
     model: .requestParameters.modelId}'
```

No confíe en el nombre de sesión de AgentCore Runtime solo porque empiece por `AgentCore-` (se puede imitar). Cuéntelo como una llamada a Runtime solo si coinciden el rol, el nombre de sesión y la hora de emisión de un registro `AssumeRole` cuyo `invokedBy == "bedrock-agentcore.amazonaws.com"`. La información sobre quién los creó procede de los eventos `CreateFunction*`, que se conservan durante 90 días; una herramienta de implementación muestra el nombre de la herramienta. **La primera persona a quien hay que preguntar es quien lo creó, pero no necesariamente es el propietario.**

## 5. Gestión de propietarios

Si se establece el campo de propietario como obligatorio en `customMetadataSchemaConfiguration` `defaultSchema` del Registro, se podrán listar solo los registros que no lo tengan.

```json
{"type": "object",
 "properties": {"owner": {"type": "string"}, "source_arn": {"type": "string"}},
 "required": ["owner"]}
```

```bash
aws agent-registry-control update-registry-record --region ap-northeast-1 \
  --registry-id $REGISTRY_ID --record-id $RECORD_ID \
  --custom-metadata '{"optionalValue": {"owner": "audit-team"}}'

aws agent-registry-control list-registry-records --region ap-northeast-1 --registry-id $REGISTRY_ID \
  --query "registryRecords[?customMetadataSchemaComplianceStatus=='NON_COMPLIANT']"
```

Registre las funciones Lambda que no se detectan automáticamente con `create_registry_record` (`recordType="CUSTOM"`), `submit_registry_record_for_approval` y `update_registry_record_status(status="APPROVED")`; los permisos de quien registra y de quien aprueba se pueden separar (no probado). Solo AWS escribe `provenance`. `find-agents.py` da prioridad a ese valor escrito por AWS sobre un `source_arn` introducido por una persona (el propio Registro no lo hace cumplir). Lambda no tiene esa protección, así que quienes aprueban deben verificar el ARN y el propietario.

## 6. Ejecutarlo en su cuenta

[find-agents.py](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-inventory) es de solo lectura y funciona sin un Registro.

```bash
python3 find-agents.py --region ap-northeast-1 --hours 24 --role-prefix re-09- \
  --registry-id $REGISTRY_ID --leavers leavers.txt
```

`--role-prefix` limita la ejecución a los recursos del experimento; omítalo para el uso real. `LookupEvents` permite [2 llamadas por segundo](https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_LookupEvents.html) con 50 eventos por página, por lo que consultar 100,000 eventos supone unos 18 minutos de espera (cálculo).

Orden sugerido: (1) ejecute el proceso por Región, primero sin un Registro (`--hours 2160` para tareas trimestrales); (2) pregunte para cada fila: «¿el modelo elige la siguiente acción?»; (3) cree un Registro y active la [detección automática](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection.html) (crea un grabador de Config y un rol vinculado al servicio); (4) asigne y apruebe propietarios para las filas no registradas; (5) vuelva a comparar cada mes.

### Lo que no muestra ninguna de las dos listas

| Caso | Cómo encontrarlo (documentación o recomendación, no probado) |
|---|---|
| Una tarea trimestral que todavía no se ha ejecutado | Amplíe el intervalo; revise los roles con permiso para llamar a modelos |
| Llamadas a `bedrock-mantle` | Active los eventos de datos de CloudTrail (con cargo) |
| Modelos fuera de AWS | Registro de claves de API externas, facturas, tráfico saliente |

Tampoco se incluyen agentes de otras cuentas, Regiones, nubes o equipos portátiles. EKS se [detecta automáticamente](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection-resource-types.html) solo para Deployments que tengan una etiqueta en el propio Deployment (documentado, no probado).

```yaml
metadata:
  labels:
    agent-registry.amazonaws.com/workload-type: AGENT
```

## 7. Poner en cuarentena un agente sin propietario

No lo elimine de inmediato; deténgalo de forma reversible. AgentCore Runtime admite la [puesta en cuarentena](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-quarantining-records.html).

```bash
aws agent-registry-control quarantine-registered-workload --region ap-northeast-1 \
  --registry-id $REGISTRY_ID --record-id $RECORD_ID --reason "owner lookup" \
  --query quarantineStatus --output text
```

| Después de que el comando responda (3 ejecuciones) | Observación |
|---|---|
| Inmediatamente | `QUARANTINING`; las llamadas siguen teniendo éxito |
| 6.8–7.2s | Se rechazan las llamadas nuevas (`ValidationException: The agent runtime endpoint is not available for invocation.`) |
| 82–84s | Último fragmento de streaming y última escritura del hilo de trabajo |
| 263–266s | Estado `QUARANTINED` |

- **El trabajo en curso continuó durante más de 80 segundos.** La documentación indica que el efecto completo puede tardar más de 5 minutos; compruebe el estado y los resultados.
- Con boto3, un streaming interrumpido terminó **como si hubiera finalizado normalmente, sin errores**, y el rechazo no menciona la cuarentena. Informe a quienes hacen las llamadas.
- `StopRuntimeSession` interrumpió los streamings a los 9.6–9.8s, pero al volver a llamar a la misma sesión, respondió de inmediato (la termina, no la bloquea).
- **Los permisos del rol de IAM se mantienen.** Revíquelos si sospecha que se ha producido una vulneración. La puesta en cuarentena funciona solo para AgentCore Runtimes detectados automáticamente; para Lambda, el método documentado es [concurrencia reservada igual a 0](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html) (no probado).

## Alcance y límites de las mediciones

Esta configuración es pequeña. No se verificaron la detección automática en toda la organización, cientos de recursos, los eventos de datos ni otras nubes; el modelo externo era un modelo ficticio dentro del código y la tarea cron se imitó tomando prestado el rol desde una estación de trabajo. `find-agents.py` se escribió para este experimento y no garantiza que la lista sea completa en otros entornos. No se probó [AWS Continuum para agentes](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/) (vista previa restringida, no disponible en Seúl ni Tokio).

## Referencias

- [Artículo fuente (en coreano)](https://blog.atomai.click/ai-agent-inventory/) · [Scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-inventory)
- [Disponibilidad general de Agent Registry](https://aws.amazon.com/about-aws/whats-new/2026/08/aws-agent-registry-generally-available/) · [Metadatos personalizados](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-agent-registry-custom-metadata-registry-records/) · [Regiones compatibles](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html)
- [Aprobación automática de políticas de IAM](./23-iam-policy-auto-approval.md) · [Cuestionario](../quizzes/security/24-ai-agent-inventory-quiz.md)
