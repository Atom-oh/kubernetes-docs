# Verificación de TLS poscuántico en ALB y las API de AWS

> **Serie re:Invent 2026 · Parte 16**\
> **Entorno de prueba**: Región de Seúl, ALB interno y un cliente sin IP pública, `aws-cdk-lib` 2.279.0\
> **Medido el**: 22 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Los textos cifrados que se almacenan hoy podrían descifrarse más adelante con una computadora cuántica («capturar ahora, descifrar después»). La solución es migrar el intercambio de claves al híbrido **X25519MLKEM768** (X25519 + ML-KEM-768 de FIPS 203). Solo se negocia cuando **tanto el cliente como el servidor lo admiten; de lo contrario, la conexión usa silenciosamente el método anterior.** Solo existe en TLS 1.3. Esta página explica cómo verificarlo y habilitarlo.

## 1. Segmentos de conexión

```mermaid
flowchart LR
    C[Client] -->|1 listener policy| A[ALB] -->|2 backend policy<br/>per load balancer| T[HTTPS target]
    C2[SDK or CLI] -->|3 client TLS library| S[AWS API endpoint]
```

Cada segmento es una conexión TLS independiente y tiene su propio punto de verificación. El [lado del visor de CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/secure-connections-supported-viewer-protocols-ciphers.html) es automático, mientras que se [anunció que el lado de origen estará disponible próximamente](https://aws.amazon.com/security/post-quantum-cryptography/aws-pq-readiness-confidentiality/).

`key_share` aumenta a 1216 bytes (1184 + 32) en ClientHello y a 1120 (1088 + 32) en la respuesta. El tamaño total de ClientHello pasa de 332 bytes (OpenSSL 3.0.22) a 1,568 (3.5.10), por lo que ya no cabe en un solo paquete en una ruta con MTU de 1,500; prueba los proxies antiguos y los dispositivos DPI en la ruta real. La mediana del handshake en 200 ejecuciones dentro de una VPC fue de 4.82 ms a 5.05 ms.

## 2. Las políticas predeterminadas de ALB varían

| Creado con (sin política) | Predeterminado | Verificado |
|---|---|---|
| Consola | `ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09` | [documentación](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html) |
| CLI `create-listener` | **`ELBSecurityPolicy-2016-08`** | medido |
| CDK `ApplicationListener` sin indicador de función | **`ELBSecurityPolicy-2016-08`** | medido |
| CDK con `@aws-cdk/aws-elasticloadbalancingv2:usePostQuantumTlsPolicy` | `ELBSecurityPolicy-TLS13-1-2-PQ-2025-09` | síntesis |

`2016-08` no tiene TLS 1.3, así que nunca puede ser poscuántica. Solo los proyectos nuevos creados con `cdk init` reciben el indicador en `cdk.json`. **Especifica la política en el código.**

```bash
aws elbv2 describe-listeners --load-balancer-arn "$ALB_ARN" \
  --query 'Listeners[].[Port,SslPolicy]' --output text
aws elbv2 modify-listener --listener-arn "$LISTENER_ARN" \
  --ssl-policy ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09
```

```javascript
new elbv2.ApplicationListener(stack, 'Https', {
  loadBalancer: alb, port: 443, certificates: [cert],
  sslPolicy: elbv2.SslPolicy.TLS13_12_RES_PQ,
  open: false,   // default true adds 0.0.0.0/0 inbound to the security group
  defaultTargetGroups: [tg],
});
```

En `aws-cdk-lib` 2.279.0, `SslPolicy.RECOMMENDED` es `2016-08` y `RECOMMENDED_TLS` no es poscuántica. Las políticas PQ siguen aceptando el intercambio de claves clásico, por lo que **no imponen el uso de PQ**. Las políticas PQ llamadas `TLS13-1-3` rechazan los clientes TLS 1.2; primero busca los clientes que aún quedan en los registros de conexión. Para consultar las políticas CNSA 2.0, visita [AWS Load Balancer Controller](../networking/03-aws-lb-controller.md).

### Protección: condiciones de IAM

```json
[
  { "Sid": "DenyCreateHttpsWithoutPq", "Effect": "Deny",
    "Action": "elasticloadbalancing:CreateListener", "Resource": "*",
    "Condition": {
      "StringEquals": { "elasticloadbalancing:ListenerProtocol": "HTTPS" },
      "StringNotLike": { "elasticloadbalancing:SecurityPolicy": "*-PQ-*" } } },
  { "Sid": "DenyDowngradeFromPq", "Effect": "Deny",
    "Action": "elasticloadbalancing:ModifyListener", "Resource": "*",
    "Condition": {
      "Null": { "elasticloadbalancing:SecurityPolicy": "false" },
      "StringNotLike": { "elasticloadbalancing:SecurityPolicy": "*-PQ-*" } } }
]
```

Una única instrucción combinada para crear y modificar permitió degradar un listener PQ existente. `DenyDowngradeFromPq` deniega la acción solo cuando la clave de política está presente, así que es posible que no bloquee el cambio de HTTP a HTTPS si se omite la política. No se probaron ese caso, el uso de NLB ni el de SCP.

## 3. Segmento de backend

No puedes elegir la política de backend; [depende de las políticas del listener y se aplica **por cada balanceador de carga**](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html).

| Política del listener | Medido con un destino OpenSSL 3.5 |
|---|---|
| Hay alguna política PQ | TLSv1.3, X25519MLKEM768 |
| Política TLS 1.3 no PQ | TLSv1.3, X25519 |
| `2016-08` y otras | TLSv1.2, prime256v1 |

En un ALB con un listener PQ (443) y otro `2016-08` (8443), las conexiones de backend para las solicitudes en 8443 también usaron X25519MLKEM768. Un destino sin ML-KEM (OpenSSL 3.0) vuelve al intercambio clásico. Los grupos de destinos `HTTP` no usan TLS.

## 4. ¿El cliente realmente lo ofrece?

La versión por sí sola puede ser engañosa.

| Cliente | Resultado |
|---|---|
| OpenSSL 3.5.10 (Debian 13), Node.js 24.24.0 | PQ |
| Amazon Linux 2023 (OpenSSL 3.5.8), predeterminado | **clásico** (la política criptográfica no tiene ML-KEM) |
| AL2023 + `update-crypto-policies --set DEFAULT:PQ` (AL2023.12+) | PQ |
| Go 1.25.14 con `go.mod` `go 1.23` | **clásico** (`tlsmlkem=0`) |
| Go 1.25.14 con `go 1.25` o `GODEBUG=tlsmlkem=1` | PQ |
| Java 21 + cliente HTTP de Apache | clásico |
| Java 21 + cliente CRT (SDK 2.61.5; [predeterminado desde 2.35.11](https://docs.aws.amazon.com/sdkref/latest/guide/pqtls-details.html)) | PQ |
| Imágenes oficiales de AWS CLI 2.15.0 / 2.44.6, paquete AL2023 2.38.0 | clásico / PQ / clásico |

```java
SdkHttpClient http = AwsCrtHttpClient.builder()
    .postQuantumTlsEnabled(true)   // default from 2.35.11
    .build();
```

## 5. Pruebas: tres registros

Ni `TLSv1.3` ni el nombre de la suite de cifrado revelan el intercambio de claves.

- **Registro de conexiones de ALB** (desactivado de forma predeterminada), [campo 13](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-connection-logs.html) `tls_keyexchange`; solo cliente a ALB. Un `-` indicaba intercambio de claves RSA (sin confidencialidad directa).

```bash
zcat *.log.gz | awk '{split($14,a,"/"); print a[2], $4, $5, $13}' | sort | uniq -c
```

- **CloudTrail** `tlsDetails.keyExchange`; coincide con las capturas de paquetes de S3 y KMS. No todos los servicios lo registran, y los eventos realizados por los servicios de AWS en tu nombre no lo incluyen.

```bash
aws cloudtrail lookup-events --max-results 50 \
  --lookup-attributes AttributeKey=EventName,AttributeValue=ListKeys \
  --query 'Events[].CloudTrailEvent' --output text \
| jq -c 'select(.userIdentity.invokedBy == null) | {eventTime, userAgent, keyExchange: .tlsDetails.keyExchange}'
```

- **Captura de paquetes**: `tls.handshake.extensions_key_share_group` en `tshark` (4588 = X25519MLKEM768, 29 = x25519, 23 = secp256r1).

Para ver el resultado en el destino, se puede habilitar el encabezado de solicitud de ALB [`x-amzn-tls-kx`](../networking/03-aws-lb-controller.md) (según la documentación; no se midió).

Busca listeners HTTPS de ALB que no tengan PQ:

```bash
for lb in $(aws elbv2 describe-load-balancers \
    --query 'LoadBalancers[?Type==`application`].LoadBalancerArn' --output text); do
  aws elbv2 describe-listeners --load-balancer-arn "$lb" --output text \
    --query 'Listeners[?Protocol==`HTTPS` && !contains(SslPolicy, `-PQ-`)].[ListenerArn,SslPolicy]'
done
```

## 6. Aún clásico: firmas

Los endpoints comprobados (S3, KMS y un sitio de documentación servido por CloudFront) tenían intercambio de claves PQ, pero usaban firmas de handshake y cadenas RSA. La falsificación de una firma debe ocurrir durante la conexión, por lo que la prioridad es distinta. Las [claves ML-DSA](https://docs.aws.amazon.com/kms/latest/developerguide/pqkeys.html) de KMS firman datos y no son certificados TLS. ACM rechazó la importación de un certificado ML-DSA en Seúl. OpenSSH [ofrece intercambio de claves PQ de forma predeterminada desde la versión 9.0](https://www.openssh.com/pq.html), pero la política `DEFAULT` de AL2023 lo omite.

## Límites

No se verificaron los dispositivos intermediarios en las rutas de Internet, ACM en otras regiones, NLB y API Gateway, ni la creación manual de la política predeterminada de la consola.

## Referencias

- [Artículo de origen (coreano)](https://blog.atomai.click/aws-post-quantum-tls-alb/) · [Scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/aws-post-quantum-tls-alb)
- [Política PQ de AL2023](https://docs.aws.amazon.com/linux/al2023/ug/crypto-policies-pq.html) · [TLS PQ de KMS](https://docs.aws.amazon.com/kms/latest/developerguide/pqtls.html) · [SEC204](https://youtu.be/AAWK9hHLnGo) (solo se revisó el resumen de la sesión)
- [Cuestionario](../quizzes/security/29-post-quantum-tls-alb-quiz.md)
