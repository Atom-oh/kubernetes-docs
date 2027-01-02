# Bloqueo y detección de la exfiltración de datos mediante consultas DNS

> **Serie re:Invent 2026 · Parte 13**\
> **Entorno de prueba**: Región de Seúl, DNS Firewall de Route 53 Resolver (incluido Advanced), registro de consultas de Resolver\
> **Medido el**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Incluso en un servidor sin acceso a Internet, las consultas al DNS predeterminado de la VPC ([Route 53 VPC Resolver](https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html)) no se filtran mediante grupos de seguridad ni listas de control de acceso de red. Los datos incluidos en las etiquetas iniciales de un nombre consultado llegan al servidor autoritativo de ese dominio (tunelización DNS). En esta página se explica cómo bloquear y vigilar esa vía con [DNS Firewall](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-overview.html) y cuáles son sus limitaciones. No se analizan las condiciones para evadirlo.

## 1. La vía que sigue abierta

En un servidor cuya única regla de salida permite el puerto 443 dentro de la VPC, `https://example.com` y `dig @1.1.1.1` agotaron el tiempo de espera, pero las consultas a través del DNS predeterminado de la VPC recibieron respuesta, y una respuesta `NXDOMAIN` para un nombre recién inventado **había llegado al servidor DNS del propietario del dominio**.

| Vía | Se permite toda la salida | Solo 443 dentro de la VPC |
|---|---|---|
| DNS predeterminado de la VPC | funciona | **funciona** |
| Web (443) | funciona | bloqueada |
| Resolver externo directamente (53) | funciona | bloqueado |
| DoH (443) | funciona | bloqueado |

## 2. Cuatro capas

```mermaid
flowchart LR
    A[1 restrict egress<br/>external DNS and DoH] --> B[2 domain allow list]
    B --> C[3 Advanced detection]
    C --> D[4 query log analysis]
```

### 1. Cerrar otras vías

DNS Firewall solo ve las consultas al DNS predeterminado de la VPC. No permitas el puerto 53 en los grupos de seguridad; DoH usa el puerto 443, así que limita los destinos o filtra con [Network Firewall](./27-sni-egress-control.md).

### 2. Lista de permitidos

Una lista de denegación bloquea solo lo que incluye. Una lista de permitidos bloquea todos los dominios desconocidos, pero **los nombres dentro de un dominio permitido siguen pasando**, así que mantén las entradas acotadas.

```text
wide:    *.partner.example      # you do not know who receives lookups under it
narrow:  api.partner.example    # only names actually used
```

- Las reglas de lista también se aplican a los nombres de zonas alojadas privadas, así que incluye los nombres internos y los endpoints de AWS, como SSM, STS y S3.
- De forma predeterminada, se inspeccionan los destinos CNAME, así que [también hay que incluirlos en la lista](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-rule-settings.html).
- Si no conoces tus dominios, [Automated Allowlists](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/firewall-advanced-automated-allowlists.html) ([noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/route-53-dns-firewall-auto-allowlists/)) genera candidatos (con precios de Advanced; no se probó).

### 3. Detección avanzada y orden de las reglas

La detección avanzada de tunelización y DGA tiene niveles de confianza. Resultados para consultas creadas por el autor (3 ejecuciones; **no son tasas reales de detección de ataques y cambian según la mezcla**):

| Regla de tunelización | Formas que transportan datos (1.080) | Nombres benignos (300 aleatorios largos + 380 de servicios reales) |
|---|---|---|
| HIGH | 30 % detectadas | 0 falsos positivos |
| LOW | 61 % detectadas | 40 % de los 300 nombres aleatorios largos, 1 de los 380 nombres de servicios reales |

La detección no sustituye a una lista de permitidos. Las reglas de DGA y de tunelización no se sustituyen entre sí, así que habilita ambas si es necesario.

DNS Firewall evalúa las reglas empezando por el número de prioridad más bajo y **se detiene en la primera coincidencia**. `ALERT` no significa «avisar y continuar», sino [**avisar y permitir el paso**](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-rule-actions.html). Añadir una regla `ALERT` antes de una de bloqueo anula el bloqueo. Orden propuesto, basado en el comportamiento documentado (no se probó la configuración completa):

```text
10  BLOCK  tunneling HIGH      # also evaluates exfiltration shapes under allowed domains
20  ALLOW  allowed domains
30  BLOCK  *
```

Empieza con alertas. Prepara primero el [registro de consultas](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-query-logs.html) o [EventBridge](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/dns-firewall-eventbridge-integration.html), comprueba las prioridades existentes y luego asocia el grupo detrás de ellas.

```bash
aws route53resolver list-firewall-rule-group-associations --vpc-id "$VPC_ID"
G=$(aws route53resolver create-firewall-rule-group --name dns-tunnel-alert \
  --query FirewallRuleGroup.Id --output text)
aws route53resolver create-firewall-rule --firewall-rule-group-id "$G" \
  --name tunnel-low --priority 10 --action ALERT \
  --dns-threat-protection DNS_TUNNELING --confidence-threshold LOW
aws route53resolver associate-firewall-rule-group --firewall-rule-group-id "$G" \
  --vpc-id "$VPC_ID" --priority 9000 --name dns-tunnel-alert
```

- Los eventos de alerta **no incluyen el nivel de confianza**; usa grupos de reglas separados para contar por nivel (Advanced cobra por grupo).
- Las consultas que coinciden con una regla `ALLOW` anterior o con `BLOCK *` nunca llegan a una regla `ALERT` posterior, así que **0 alertas no significa que no haya peligro**.
- Probar la detección de tunelización con nombres de zonas alojadas privadas no detecta nada y parece que «no funciona» (0 de 180 en la medición; causa sin confirmar). Verifica con un dominio público de tu propiedad.
- De forma predeterminada, las consultas se bloquean si el firewall falla (fallo seguro); configura este comportamiento en los [ajustes de la VPC](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-vpc-configuration.html).

### 4. Buscar en los registros de consultas

Lo que no detecta el sistema sigue quedando registrado. CloudWatch Logs Insights:

```text
filter ispresent(srcids.instance)
| parse query_name /(?<parent>[^.]+\.[^.]+)\.$/
| stats count_distinct(query_name) as names, count(*) as lookups by srcids.instance, parent
| sort names desc
| limit 20
```

Esto cuenta los **nombres distintos** que consultó un servidor bajo un dominio. La clasificación indica el orden de inspección, no una lista de culpables; los dominios con muchos nombres, como `amazonaws.com`, también aparecen arriba. Amplía la expresión regular para dominios del tipo `co.kr`.

## 3. Eliminación

Una asociación de un grupo con una regla de Advanced a una VPC cuesta **0,16 USD por hora**. Desasocia el grupo (`disassociate-firewall-rule-group`), espera a que se complete la operación y luego elimina la regla y el grupo. Consulta los [scripts](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dns-exfil-firewall) de origen.

## Costos y limitaciones

- Las reglas de lista cuestan 0,60 USD por millón de consultas y las listas personalizadas, 0,0005 USD por dominio al mes ([precios](https://aws.amazon.com/route53/pricing/), consultados el 26 de diciembre de 2026). El almacenamiento de los registros de consultas tiene un costo adicional.
- No se verificaron: dominios maliciosos reales, túneles bidireccionales, consultas de larga duración, otras regiones ni la configuración completa con `BLOCK *`. Los archivos de condiciones no se publican, así que los lectores no pueden reproducir los porcentajes.
- Las conexiones que usan directamente direcciones IP omiten el DNS y no son visibles aquí.

## Referencias

- [Artículo de origen (en coreano)](https://blog.atomai.click/dns-exfiltration-firewall/) · [Agregados](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dns-exfil-firewall)
- [Protecciones avanzadas](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/firewall-advanced-protections.html) · [Artículo de AWS sobre el control del tráfico de salida](https://aws.amazon.com/blogs/security/prevent-data-exfiltration-aws-egress-controls-for-cloud-workloads/)
- [Cuestionario](../quizzes/security/26-dns-exfiltration-firewall-quiz.md)
