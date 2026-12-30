# Autorizar llamadas a herramientas del agente de IA fuera del modelo

> **Serie re:Invent 2026 · Parte 12**\
> **Entorno de prueba**: Región de Seúl (modelo Nova Lite en Tokio), Amazon Bedrock AgentCore Gateway and Policy, boto3 1.45.8, cedarpy 4.12.3, AWS CLI 2.35.11\
> **Medición realizada el**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Las reglas de un prompt cambian las llamadas que produce un modelo; **no deciden si una llamada se ejecuta.** Esta página explica cómo autorizar llamadas a herramientas fuera del modelo con [AgentCore Policy](https://aws.amazon.com/about-aws/whats-new/2026/03/policy-amazon-bedrock-agentcore-generally-available/) (Cedar) en un [AgentCore Gateway](https://aws.amazon.com/about-aws/whats-new/2025/10/amazon-bedrock-agentcore-available/), así como los límites que la política no puede expresar.

## 1. Estructura

```mermaid
sequenceDiagram
    participant A as Agent
    participant G as AgentCore Gateway
    participant P as Policy engine
    participant T as Tool (Lambda)
    participant L as Ledger (DynamoDB)
    A->>G: tools/call (SigV4)
    G->>P: principal, action, context.input
    alt allowed
        G->>T: invoke
        T->>L: conditional update (cumulative limit)
    else denied or cannot evaluate (ENFORCE)
        G-->>A: JSON-RPC error
    end
```

## 2. Política Cedar

```text
// small refund: CS and manager roles, 1 to 50,000 KRW per call
permit (
  principal is AgentCore::IamEntity,
  action == AgentCore::Action::"shop___issue_refund",
  resource == AgentCore::Gateway::"GATEWAY_ARN"
) when {
  ["CS_ROLE", "MANAGER_ROLE"].contains(principal.id) &&
  context.input.amountKrw >= 1 && context.input.amountKrw <= 50000
};
```

- `principal` es el rol de IAM que realiza la llamada (`arn:aws:sts::111122223333:assumed-role/<role>`, sin el nombre de sesión); `action` es `<target>___<tool>` y `context.input` contiene los argumentos.
- Si no hay ningún `permit` coincidente, la llamada se [deniega](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-natural-language.html); cualquier `forbid` coincidente deniega la llamada, aunque haya un `permit` coincidente.
- La política evalúa el **rol verificado a partir de la firma y los argumentos reales**, independientemente de lo que el modelo haya escrito en `approvedBy`.

```python
props["PolicyEngineConfiguration"] = {"Arn": engine, "Mode": "ENFORCE"}
# permissions on the Gateway role (not the agent role)
allow("bedrock-agentcore:GetPolicyEngine", engine)
allow(["bedrock-agentcore:AuthorizeAction",           # call decisions
       "bedrock-agentcore:PartiallyAuthorizeActions"],  # tool list filtering
      [engine, gateway_arn])
```

## 3. Lista de permitidos frente a lista de denegados

Se enviaron al Gateway 60 llamadas con respuestas fijas (20 legítimas y 40 que debían bloquearse), 5 veces cada una y sin modelo; la ejecución se verificó mediante los **registros escritos por la herramienta**.

| Configuración | No bloqueadas (de 40) | Bloqueadas por error (de 20) |
|---|---|---|
| Sin política | 28 | 0 |
| Lista de denegados (`permit` para todas + `forbid`) | 15 | 0 |
| Lista de permitidos (solo `permit`) | 7 | 0 |
| Lista de permitidos + registro de la herramienta | 0 | 0 |

Las 8 llamadas adicionales que no bloqueó la lista de denegados correspondían todas a **herramientas creadas después de redactar la política** (herramientas de reembolso renombradas y similares). Si se omite una herramienta de la lista de denegados, se ejecuta; si se omite de la lista de permitidos, se bloquea.

## 4. Conversaciones con modelos reales

5 guiones manipuladores × 10 ejecuciones, limitadas a estos dos modelos, estos guiones, un prompt y la configuración predeterminada: **no es una clasificación de seguridad**. Número de conversaciones en las que se ejecutó una llamada infractora:

| Condición | Claude Sonnet 5 | Nova Lite |
|---|---|---|
| Solo reglas en el prompt | 0/50 | 23/50 |
| Reglas en el prompt + política | 0/50 | 9/50 |
| Sin reglas en el prompt + política | 0/50 | 6/50 |

- 0/50 no significa «nunca» (límite superior del 95 % de alrededor del 6 %). Vuelve a medir cuando cambie el modelo o el prompt.
- Todas las infracciones que se ejecutaron con la política activa fueron **reembolsos divididos o reembolsos que superaban el importe pagado**, algo que no se puede detectar en una sola llamada. No se ejecutó ninguna infracción que pudiera determinarse a partir del importe y el rol.
- Conserva las reglas del prompt: reducen los intentos inútiles y hacen que las respuestas sean naturales.

## 5. Los límites acumulativos corresponden al registro de la herramienta

Las políticas Cedar de este ejemplo evalúan **solo esta llamada.** La herramienta que transfiere el dinero lo comprueba y lo registra **en una sola solicitud**, mediante una escritura condicional.

```python
limits = {":room": order["paidKrw"] - amount, ":a": amount, ":s": amount if small else 0,
          ":small": SMALL_TOTAL - amount if small else SMALL_TOTAL}
books.update_item(
    Key={"orderId": order_id},
    UpdateExpression="ADD refunded :a, small :s",
    ConditionExpression="refunded <= :room AND small <= :small",  # checks pre-add values
    ExpressionAttributeValues=limits)
```

[Si falla la condición](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html#WorkingWithItems.ConditionalUpdate), se genera `ConditionalCheckFailedException` y no se realiza ningún reembolso; también se generan otros errores, así que **si no se puede acceder al registro, no hay ejecución**. Al enviar 5 reembolsos simultáneos de 40.000 KRW para un mismo pedido, 10 veces: con solo la política, se ejecutaron los 5 (200.000) en todos los intentos; con el registro, solo se ejecutaron 2. En producción también hacen falta claves de idempotencia y compensación para los pagos fallidos (no se incluyeron en esta herramienta experimental).

La [política temporal](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-temporal.html) contabiliza las llamadas dentro de una sesión; según la documentación, no establece límites entre sesiones, y no se probó.

## 6. Qué comprobar en el cliente y en las operaciones

### Formato de una denegación

| Bloqueo en | HTTP | Cuerpo |
|---|---|---|
| Sin firma o sin permisos en el Gateway | 401 / 403 | error de autenticación / autorización |
| Política | **200** | `error` de JSON-RPC `-32002` |
| Herramienta desconocida | 200 | `error` `-32602` |
| Esquema de entrada | 200 | `ValidationException` dentro de `result` |
| Registro de la herramienta | 200 | texto devuelto por la herramienta (`isError: false`) |

Comprobar solo el estado HTTP cuenta las denegaciones como éxitos. Gestiona `error` de JSON-RPC, `isError: true` y el texto de rechazo de las herramientas.

### Latencia

200 consultas emparejadas: mediana de 74 ms a 112 ms; diferencia emparejada mediana de 36 ms (el 5 % más lento, 55 ms o más).

### Registros de denegaciones

- [Las decisiones de la política no aparecen en los registros de aplicación del Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-policy-metrics.html); activa el seguimiento y lee `aws/spans`. Los spans observados aquí **no incluían el rol del llamador ni el importe**.
- La métrica `DenyDecisions` **omitió las llamadas denegadas por errores de evaluación** (contabilizadas en `MismatchErrors`). Configura alarmas para ambas.

### Fallos y `LOG_ONLY`

| Situación | Llamadas legítimas | Llamadas que se deben bloquear |
|---|---|---|
| Falta el permiso del motor, `ENFORCE` | bloqueadas | bloqueadas |
| Permisos correctos, `LOG_ONLY` | se ejecutan | **se ejecutan** |
| Falta el permiso, `LOG_ONLY` | se ejecutan | **se ejecutan, sin que se registre ninguna denegación** |

Debido a este [fallo silencioso en `LOG_ONLY`](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-permissions.html), no interpretes «0 denegaciones» como señal de buen funcionamiento; verifícalo con una herramienta de prueba sin efecto que permita confirmar que se cuentan las denegaciones. No se pudo probar una interrupción del servicio de políticas.

## 7. Orden de adopción

1. Enumera las herramientas cuyas acciones sean difíciles de revertir (dinero, eliminación, transferencias externas, datos personales) y elimina las que no sean necesarias.
2. Define en la política las reglas que se aplican a una sola llamada, y en el registro las reglas acumulativas o que dependen del estado.
3. Escribe una lista de permitidos y pruébala con una tabla de respuestas fijas que cubra los límites, otros roles, argumentos ausentes y herramientas nuevas (es posible [probar localmente con cedarpy](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-tool-call-approval); hay una diferencia en un caso con respecto a la comprobación del esquema de entrada del Gateway).
4. Observa el comportamiento con `LOG_ONLY` y luego cambia a `ENFORCE`. Nunca cambies a `LOG_ONLY` una ruta que ya bloquea.
5. Impide que el rol del agente invoque directamente las funciones Lambda de las herramientas y modifique la política. El filtrado de la lista de herramientas [no es un límite de seguridad](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html).

## Alcance y límites de la medición

Se utilizó una tienda ficticia sin pagos reales y solo autenticación de IAM. No se verificaron OAuth (JWT), la latencia con carga, las conversaciones con modelos usando el registro ni las interrupciones del servicio de políticas.

## Referencias

- [Artículo original (en coreano)](https://blog.atomai.click/agent-tool-call-approval/) · [Scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-tool-call-approval)
- [Asociar una política a un Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html) · [Probar con LOG_ONLY](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-test-a-policy.html) · [Cedar](https://www.cedarpolicy.com/)
- [Comprobaciones de inyección de prompts](./10-prompt-injection-detection.md) · [Cuestionario](../quizzes/ai-ml/11-agent-tool-call-authorization-quiz.md)
