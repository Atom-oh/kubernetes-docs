# Criterios para aprobar automáticamente cambios en políticas de IAM

> **Serie re:Invent 2026 · Parte 8**\
> **Entorno de prueba**: Región de Seúl, boto3 1.42.97, AWS CLI 2.35.11, Python 3.9\
> **Medido el**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Revisar manualmente cada solicitud de cambio de una política de IAM genera demoras; no revisar ninguna supone un riesgo. Esta página combina las comprobaciones de IAM Access Analyzer previas a la asociación para **aprobar automáticamente solo los cambios que estén dentro de un alcance aprobado de antemano** y enviar todo lo demás a una persona.

## 1. Antecedentes: el caso de Netflix

La sesión [IND379 de re:Invent 2026](https://youtu.be/VZPGkBVRnzA) describe 1.400 cuentas de AWS, 40.000 roles de IAM y 10 administradores de seguridad en la nube (verificado mediante subtítulos automáticos). Los desarrolladores indican una **intención** en lugar de JSON; una herramienta la convierte en una política y la compara con una política de bajo riesgo definida por un administrador mediante `CheckNoNewAccess`. Según la charla, el 70 % de los roles nuevos no requiere ninguna solicitud adicional y, del 30 % restante, el 24 % se aprueba automáticamente y el 76 % se revisa; esa proporción varía bastante. El ejemplo de abajo no reproduce ese proceso: solo una de sus comprobaciones aparece en la charla y las demás se añadieron.

## 2. API de comprobación previas a la asociación

| Pregunta | API | Precio |
|---|---|---|
| ¿Sintaxis y prácticas recomendadas? | `ValidatePolicy` | Gratis |
| ¿Hay algún acceso que no esté en la referencia? | `CheckNoNewAccess` | 0,002 $ por llamada |
| ¿Se permite una acción prohibida o un recurso crítico? | `CheckAccessNotGranted` | 0,002 $ por llamada |
| ¿Se permite el acceso público? | `CheckNoPublicAccess` | 0,002 $ por llamada |

Las comprobaciones personalizadas no comparan cadenas; [convierten las políticas en lógica](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-checks-validating-policies.html). Reordenar las instrucciones equivale a la misma política, un comodín que amplía el alcance constituye acceso nuevo y los casos difíciles poco frecuentes dan como resultado un fallo, no una aprobación.

Las llamadas confirmaron estas restricciones de la API: `access` en `CheckAccessNotGranted` acepta un solo elemento, por lo que las acciones prohibidas y los recursos críticos requieren llamadas separadas. La referencia de `CheckNoNewAccess` no puede estar vacía. `policyType` es `IDENTITY_POLICY` para las políticas de identidad y `RESOURCE_POLICY` para las políticas de bucket y de confianza.

```python
allowed = document((listed(current) if current else []) + listed(low_risk))   # current policy + low-risk list
c.check_no_new_access(existingPolicyDocument=allowed, newPolicyDocument=proposed, policyType=policy_type(kind))
c.check_access_not_granted(policyDocument=proposed, policyType=policy_type(kind), access=[access])
c.check_no_public_access(policyDocument=proposed, resourceType=RESOURCE_TYPE[kind])
```

## 3. Combinación de los resultados

```mermaid
flowchart TD
    C[current + proposed policy] --> V{ValidatePolicy<br/>fail?}
    V -- yes --> REJ[reject 20]
    V -- no --> B{forbidden/critical/public fail<br/>AND new access fail?}
    B -- yes --> REJ
    B -- no --> A{all required checks pass?}
    A -- yes --> OK[auto-approve 0]
    A -- no --> REV[human review 10]
```

```python
def decide(results):
    states = {n: r["state"] for n, r in results.items()}
    if states.get("validate") == "fail":
        return REJECT, ...
    blocked = [n for n in ("forbidden action", "critical resource", "public access") if states.get(n) == "fail"]
    if blocked and states.get("new access") == "fail":
        return REJECT, ...
    if "validate" in states and "new access" in states and all(s == "pass" for s in states.values()):
        return APPROVE, ...
    return REVIEW, ...
```

(Aquí se traducen los nombres de estado; el script de ejemplo usa claves en coreano). Para aprobar, deben cumplirse todas las condiciones y **la opción predeterminada es la revisión humana**. Una detección de una comprobación de elementos prohibidos sin acceso nuevo no provoca un rechazo, así que un permiso que ya existía no puede causar un rechazo por sí solo. Un `warn` también impide la aprobación.

### Comprobación separada para las instrucciones Deny eliminadas

Un rol puede tener varias políticas, por lo que comparar solo el documento modificado informa `PASS` si se eliminó un Deny. Conserva únicamente las instrucciones `Deny` de ambos documentos, anteponles a ambos el mismo «permitir todo» y compáralos.

```python
def denies_kept(c, kind, current, proposed):
    everything = {"Effect": "Allow", "Action": "sts:*" if kind == "trust" else "*"}
    if kind != "identity":
        everything["Principal"] = "*"
    if kind != "trust":
        everything["Resource"] = "*"
    def only_denies(doc):
        return document([everything] + [s for s in listed(doc) if s.get("Effect") == "Deny"])
    return no_new_access(c, kind, only_denies(current), only_denies(proposed))
```

La misma eliminación de Deny dio como resultado `PASS` tal como está escrito y `FAIL` con este método. Añade una llamada de pago, necesaria solo cuando la política actual tiene un Deny.

## 4. Resultados del experimento

Para 36 cambios en una aplicación ficticia de pedidos (13 aprobados automáticamente, 12 enviados a revisión y 11 rechazados), las respuestas esperadas se basaron en las reglas del equipo [fijadas antes de la medición](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/iam-policy-auto-approval/plan.md), y se verificaron por separado 37 hechos de permisos con el simulador de políticas de IAM. Cada cambio se evaluó 5 veces y los resultados fueron idénticos.

- La lista de bajo riesgo es, en sí misma, una política de IAM (incluidas las condiciones). La lista de elementos prohibidos especifica 16 acciones y 3 recursos.
- Aprobar basándose únicamente en `ValidatePolicy` aprueba automáticamente 19 de los 23 cambios que deberían detenerse. No generó ninguna advertencia de seguridad para `s3:*` en todo ni para una política de bucket público. «Sin advertencias» no significa «seguro».
- `CheckNoNewAccess` frente a la referencia de bajo riesgo no detectó 4 casos (2 Deny eliminados y 2 que no se podían determinar a partir del documento).
- La combinación de las cinco comprobaciones acertó en 31 de 36 casos. Las 2 aprobaciones erróneas correspondieron a casos que no se pueden resolver basándose únicamente en los documentos (véanse las limitaciones); 2 casos se bloquearon de más y 1 se envió a revisión en lugar de rechazarse. Entre los 34 casos que sí podían resolverse basándose únicamente en los documentos, no aprobó erróneamente ninguno.
- La falta de un permiso en la lista de elementos prohibidos **hace que pase**; si falta en la lista de bajo riesgo, se envía a **revisión humana**, por ejemplo, el permiso para cambiar el código de Lambda en producción.
- Tiempo combinado mediano: 0,24 s (0,10–0,55); costo medio: 0,0063 $ por cambio.

Los dos bloqueos excesivos: `s3:ListAllMyBuckets` (al parecer, se determinó que `Resource: *` incluía el recurso crítico) y un permiso para eliminar una clave de KMS que permanecía en la política (`CheckAccessNotGranted` examina el documento completo, no solo el cambio). Ambos casos se enviaron a revisión, no se rechazaron. Una política de confianza OIDC de GitHub sin condición de repositorio (resultado esperado: rechazar) se envió a revisión porque `CheckNoPublicAccess` devolvió `InvalidParameterException`.

### Lo que ninguna comprobación puede determinar

Documentos idénticos pueden tener respuestas correctas distintas, por ejemplo, si un bucket de informes empieza a contener datos de contacto de clientes.

- Si la empresa necesita el permiso y qué contiene hoy el bucket
- Otras políticas asociadas (la API solo ve lo que se le envía)
- Condiciones de organización y cuenta: según la [documentación](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-checks-validating-policies.html), no puede comparar los valores de `aws:PrincipalOrgID`/`aws:PrincipalAccount`, así que el ejemplo envía esos cambios a revisión
- Cuán amplios son los permisos del destino de `PassRole`

## 5. Evitar que los fallos se conviertan en aprobaciones

Acepta solo `PASS`/`FAIL` y registra como `error` todas las excepciones y todas las comprobaciones que no tengan una respuesta antes del plazo (15 s en total). En **22 situaciones de fallo (credenciales incorrectas, punto de conexión inaccesible, 403, 429, 500, ausencia de respuesta y respuesta desconocida), no hubo ninguna aprobación automática.**

| Fallo | Tiempo hasta el veredicto |
|---|---|
| 403, respuesta desconocida o vacía | 0,3 s |
| 429 | 7,9 s, 8,7 s |
| 500 | 5,6 s, 9,6 s |
| Conexión rechazada | 11,7 s, 12,1 s |

Los reintentos del SDK usan `retries={"total_max_attempts": 5, "mode": "standard"}`. Una política con claves JSON duplicadas se rechaza si es la propuesta y se envía a revisión si es la actual; una `Version` distinta de `2012-10-17` se envía a revisión.

**Limitación de solicitudes.** En la primera ejecución (2 intentos), al comprobar 4 cambios simultáneamente se produjo `TooManyRequestsException` en ambos intentos en 98 de 180 veredictos (se mezclaron 900 llamadas de comparación, así que esta no es la tasa propia del ejemplo). Las dos comprobaciones de pago tuvieron éxito hasta 5 veces por segundo y rechazaron 5 de 40 a 8 veces por segundo (para esta cuenta, una ejecución de 5 segundos en cada caso). La [tabla de cuotas](https://docs.aws.amazon.com/general/latest/gr/access-analyzer.html) no indica ningún límite por segundo. Pon en cola las solicitudes si los cambios llegan en ráfagas.

## 6. Ejecución

Permisos: `access-analyzer:ValidatePolicy`, `CheckNoNewAccess`, `CheckAccessNotGranted`, `CheckNoPublicAccess` (además de `iam:GetRolePolicy` y `iam:PutRolePolicy` para el ejemplo de aplicación).

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/Atom-oh/tech-blog
cd tech-blog && git sparse-checkout set assets/data/iam-policy-auto-approval
cd assets/data/iam-policy-auto-approval && export AWS_DEFAULT_REGION=ap-northeast-2
jq .current cases/A01.json > current.json
python3 scripts/make_policy.py intents/A01.json --current current.json > proposed.json
python3 scripts/check_policy.py --type identity --current current.json --proposed proposed.json
```

Códigos de salida: aprobar 0, revisión 10, rechazar 20. Aplica **solo el archivo exacto que se aprobó**.

```bash
# ROLE: role name, W: temporary folder
ROLE=<role-name>; W=$(mktemp -d)
aws iam get-role-policy --role-name $ROLE --policy-name app --query PolicyDocument --output json > "$W/current.json"
python3 scripts/make_policy.py intents/A01.json --current "$W/current.json" > "$W/proposed.json"
if python3 scripts/check_policy.py --type identity --current "$W/current.json" --proposed "$W/proposed.json"; then
  aws iam put-role-policy --role-name $ROLE --policy-name app --policy-document "file://$W/proposed.json"
fi
```

No apruebes basándote solo en un `PASS` de `check-no-new-access` ejecutado desde la CLI; el caso de eliminación de Deny también pasa esa comprobación.

## 7. Orden de adopción y controles

Este orden es una recomendación, no una medición.

1. Empieza con una lista breve de bajo riesgo (lecturas de buckets cuyo contenido pueda cambiar sin riesgo, métricas propias de la aplicación).
2. Al principio, limítate a registrar los resultados y compáralos con las decisiones humanas.
3. Recopila las solicitudes de revisión que siempre pasan para considerarlas como candidatas a la lista.
4. Añade la eliminación de Deny y las políticas de confianza a la aprobación automática al final.

Mantén la lista de bajo riesgo y el script de comprobación en una **rama protegida que quien solicita el cambio no pueda editar**, y lee la política actual desde IAM. Vuelve a comprobar si el archivo o la política cambian después de la comprobación.

## Alcance y limitaciones de la medición

Una sola persona redactó los 36 cambios, las reglas y la herramienta, así que esto muestra **qué tipos de cambios no detecta cada comprobación, no la precisión en el mundo real**. No se verificó el comportamiento de 8 políticas de bucket y de confianza, la facturación de llamadas fallidas o limitadas, ni los límites en otras regiones y cuentas. Durante la medición se aumentó el número de reintentos y se añadió el manejo de `Version`; después, se añadió la regla para las condiciones de organización y cuenta (los 36 veredictos no cambiaron).

## Referencias

- [Artículo original (en coreano)](https://blog.atomai.click/iam-policy-auto-approval/) · [Scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/iam-policy-auto-approval)
- [CheckNoNewAccess](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckNoNewAccess.html) · [CheckAccessNotGranted](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckAccessNotGranted.html) · [CheckNoPublicAccess](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckNoPublicAccess.html) · [ValidatePolicy](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_ValidatePolicy.html) · [Precios](https://aws.amazon.com/iam/access-analyzer/pricing/)
- [Autenticación y autorización en Kubernetes](./02-kubernetes-auth-authz.md) · [Cuestionario](../quizzes/security/23-iam-policy-auto-approval-quiz.md)
