# Bloqueo de la suplantación de SNI en Network Firewall mediante la validación de IP resueltas por Route 53

> **Serie re:Invent 2026 · Parte 14**\
> **Entorno de prueba**: Región de Seúl, AWS Network Firewall (orden estricto, política clásica), AWS CLI 2.44.8, `jq`, Amazon Linux 2023 (arm64)\
> **Medido el**: 27 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Los cortafuegos de salida basados en dominios suelen examinar el SNI del TLS ClientHello. El cliente escribe el SNI, por lo que **no está vinculado a la IP de destino.** Esta página trata sobre cómo reducir esa brecha con la [validación de IP resueltas por Route 53](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html) ([octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/network-firewall-route-53-ip-validation/)), cuándo se interrumpen las conexiones legítimas y qué sigue sin resolverse.

## 1. Dos puntos de inspección

Se registran las IP respondidas por el VPC Resolver y el cortafuegos compara las IP de destino con ellas.

```mermaid
flowchart TB
    D[DNS lookup] -->|record answered IPs| R[(lookup records)]
    S[SYN] --> P{policy check<br/>was this IP ever resolved}
    P --> H[ClientHello] --> Q{rule condition<br/>SNI, and IP resolved<br/>for that name}
    R -.-> P
    R -.-> Q
```

| Configuración | Pregunta |
|---|---|
| Política `Route53ResolvedIPValidation` | ¿Se resolvió con **cualquier nombre**? |
| Regla `aws_route_53_resolved_domain` | ¿Se resolvió con **este nombre**? (requiere la configuración de la política) |

```json
"Route53ResolvedIPValidation": {
  "Action": "REJECT",
  "DNSFirewallRuleGroupId": "<rule-group-id>",
  "DNSExpiryExceptionPolicy": "CONTINUE"
}
```

```text
pass tls $HOME_NET any -> any 443 (tls.sni; content:"example.com"; nocase; startswith; endswith; aws_route_53_resolved_domain:"example.com"; flow:to_server,established; sid:20;)
```

Los grupos de reglas de listas de dominios usan `"TargetTypes": ["TLS_SNI", "AWS_ROUTE_53_RESOLVED_DOMAIN"]`. El grupo de reglas de DNS Firewall es únicamente el canal para los registros de consultas: puede estar vacío, pero debe estar asociado a la VPC.

## 2. Resultados

SNI configurado con un dominio permitido al conectarse a un servidor diferente (60 intentos).

| Configuración | Permitidas |
|---|---|
| Solo SNI | 60/60 |
| SNI + comprobación de política; el nombre del destino nunca se resolvió | 0/30 |
| SNI + comprobación de política, después de resolver una vez el nombre real del destino | **30/30** |
| SNI + condición de nombre en la regla | 0/60 |

La comprobación de la política por sí sola es una capa de protección contra las **conexiones a IP codificadas de forma fija**; la regla con la condición de nombre es la que detiene la suplantación de SNI. Si se usa solo la condición de IP, sin SNI, se permiten otros nombres que compartan la misma IP (CDN). Los registros de consultas se [comparten](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html) entre todas las VPC asociadas al grupo de reglas. `route53_resolved_ip: true` en el registro de alertas significa «resuelto con algún nombre», no «legítimo». Con `REJECT`, se rechazan las conexiones a IP que nunca se consultaron, incluso cuando no son TLS; se bloqueó una consulta UDP 53 a `8.8.8.8` a pesar de haber una regla de paso.

## 3. Conexiones legítimas que se interrumpen

| Situación | Resultado | Solución |
|---|---|---|
| IP resuelta antes de habilitar la función | 15/15 bloqueadas | Habilite primero `ALERT` para crear registros |
| IP de S3 obtenida de otro resolvedor (`8.8.8.8`) | 24/50 bloqueadas (intermitente) | Use el DNS predeterminado de la VPC |
| Servidor en una AZ distinta de la del cortafuegos | 20/20 bloqueadas | Un punto de conexión del cortafuegos por AZ (los registros son por AZ) |
| La regla solo incluye el destino del CNAME | 10/10 bloqueadas | Incluya el **nombre que solicita el programa** |

Estas condiciones se eligieron para provocar fallos; no representan tasas de falsos positivos en producción. No se bloquearon las conexiones realizadas inmediatamente después de la consulta a servicios con IP rotativas como S3, ni la reutilización de IP durante 3 horas después de que venciera el TTL bajo `CONTINUE` (no se determinó la causa).

## 4. Lo que sigue sin resolverse

- **Otros inquilinos bajo un dominio permitido**: las solicitudes al bucket de otra persona a través del punto de conexión de S3 permitido llegan a S3. Use controles que tengan en cuenta el bucket o la cuenta, como una [política de punto de conexión de VPC de S3](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html).
- **ECH (Encrypted Client Hello)**: el SNI en texto sin cifrar es el nombre externo del proveedor, por lo que permitirlo oculta qué sitio se visita a continuación. No incluya en la lista de permitidos los nombres externos; deshabilite ECH en los servidores y navegadores administrados.
- Bloquee el tráfico DNS externo y DoH de salida, y combínelo con una [lista de permitidos de DNS](./26-dns-exfiltration-firewall.md).

## 5. Puesta en marcha

Use una versión actual de AWS CLI. Una versión anterior (2.35.11) no reconoce esta configuración, y `update-firewall-policy` sobrescribe toda la política, lo que puede eliminarla. Compruebe también la compatibilidad de las herramientas de IaC.

1. **Comprobaciones previas**: registros FLOW y ALERT, si la política y el grupo de reglas se comparten (`NumberOfAssociations`) y todas las VPC que resuelven nombres. La primera vez que se habilita o deshabilita la función, puede que [se reinicie el motor](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-policy-setting.html); los flujos existentes siguen [`StreamExceptionPolicy`](https://docs.aws.amazon.com/network-firewall/latest/developerguide/stream-exception-policy.html) (el valor predeterminado de la API es `DROP`), así que use una ventana de mantenimiento. El orden estricto requiere acciones predeterminadas de descarte y alerta.
2. Asocie un grupo de reglas de DNS Firewall vacío a la VPC (si DNS Firewall no responde, [las consultas se bloquean de forma predeterminada](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-vpc-configuration.html)).
3. Configure la política en `ALERT` y [observe durante unas 24 horas](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-recommendations.html).

```bash
# destinations never resolved = sources to fix
find fwlogs -path '*flow*' -name '*.gz' -exec zcat {} + \
  | jq -r '.event | select(.netflow.route53_resolved_ip == false)
      | [.src_ip, .dest_ip, .dest_port, .proto] | @tsv' | sort | uniq -c | sort -rn
```

4. Primero confirme que `DnsAzUnavailableFlows` de CloudWatch sea 0: en una AZ no compatible, la regla de nombre descarta el tráfico incluso cuando la política está en `ALERT`. Después, añada la condición de nombre a las reglas. **Las reglas bloquean de inmediato, incluso cuando la política está en `ALERT`.**
5. Cambie la política a `REJECT` y verifique con conexiones reales; durante unos segundos después de un cambio, el comportamiento antiguo y el nuevo pueden mezclarse.
6. Para revertir el cambio, **elimine primero la condición de nombre de la regla** y, después, elimine la configuración.

`BypassDestinationValidationIPRanges` (destinos que se omiten) y `SourceIPRanges` (orígenes que se comprueban) tienen significados opuestos, y `SourceIPRanges: []` [no comprueba nada](https://docs.aws.amazon.com/network-firewall/latest/APIReference/API_Route53ResolvedIPValidation.html) (solo se verificó que la configuración se guardara). Si se omite `SourceIPRanges`, solo se validan los CIDR de la VPC del cortafuegos y de las VPC asociadas, por lo que un cortafuegos central de Transit Gateway debe incluir todos los rangos de los clientes y el suyo propio. Genere una alarma para `DnsUnresolvedFlows`. Las conexiones bloqueadas durante el SYN por la comprobación de la política no dejan registros de alertas, y los registros de flujo aparecieron con más de 10 minutos de retraso. El script de solo lectura [`check-egress.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/sni-spoofing-egress) detecta reglas que confían únicamente en los nombres.

## 6. Ejemplo de operación

En re:Invent 2026 [SEC364](https://youtu.be/N22qT-aULaE), Coupang describió cómo concentrar el tráfico de salida de muchas cuentas mediante un Transit Gateway en una VPC de inspección, usar denegación predeterminada con permisos por dominio, combinar `alert` con `pass` y automatizar las solicitudes de permiso mediante PR y CI/CD. La documentación indica que un diseño central necesita que el [cortafuegos esté asociado al Transit Gateway](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html) para transmitir información de AZ (no se probó; esto no reproduce su configuración).

## Costos y límites

La función no tiene costo adicional. En Seúl, el cortafuegos cuesta 0,395 USD por hora de punto de conexión y 0,065 USD por GB ([precios](https://aws.amazon.com/network-firewall/pricing/), consultados el 27 de diciembre de 2026). No se verificaron el comportamiento de caducidad de los registros, DoH, los diseños centralizados, IPv6/QUIC, la política Next Generation ni las tasas de falsos positivos en producción.

## Referencias

- [Artículo de origen (coreano)](https://blog.atomai.click/sni-spoofing-egress/) · [Datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/sni-spoofing-egress)
- [Blog de seguridad de AWS](https://aws.amazon.com/blogs/security/introducing-route-53-resolved-ip-validation-for-aws-network-firewall/) · [Solución de problemas](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-troubleshooting.html) · [SNI, RFC 6066](https://www.rfc-editor.org/rfc/rfc6066#section-3)
- [Bloqueo de la exfiltración de DNS](./26-dns-exfiltration-firewall.md) · [Cuestionario](../quizzes/security/27-sni-egress-control-quiz.md)
