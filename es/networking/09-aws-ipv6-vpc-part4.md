# IPv6 de AWS y conectividad de VPC, parte 4: clústeres IPv6 de EKS

> **Última actualización**: 30 de diciembre de 2026

Esta página conecta IPv6 de VPC con las direcciones de Pod y Service de EKS, y con el tráfico de salida. El YAML de creación del clúster y la instalación y las actualizaciones de VPC CNI se encuentran en [la sección de IPv6 de Amazon VPC CNI](01-vpc-cni.md#ipv6-cluster-configuration). Los comandos de CLI son **ejemplos que no se ejecutaron**. La referencia es [IPv6 de EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-ipv6.html).

## 1. Requisitos previos y límites

- La familia de IP se elige **solo al crear el clúster** y no se puede cambiar. No se puede actualizar un clúster IPv4 a IPv6.
- EKS no admite Pods ni Services de doble pila. Kubernetes solo informa las direcciones IPv6 de los Pods y Services.
- La VPC y las subredes necesitan bloques CIDR IPv4 e IPv6, y las subredes de los nodos deben asignar IPv6 automáticamente.
- Los nodos deben ser instancias EC2 basadas en Nitro o Fargate. No se admiten Windows, redes personalizadas, Outposts ni FSx for Lustre.
- Los grupos de seguridad para Pods funcionan en clústeres IPv6 con nodos EC2 que ejecutan VPC CNI 1.16.0 o posterior ([Grupos de seguridad para Pods](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)).
- El rol de IAM de CNI (o el rol del nodo) necesita la [política de IAM para IPv6](https://docs.aws.amazon.com/eks/latest/userguide/cni-iam-role.html). `AmazonEKS_CNI_Policy` concede permisos para IPv4.

## 2. Asignación de direcciones

| Objeto | Dirección |
|---|---|
| Nodo | IPv4 e IPv6 |
| Pod (nodo EC2) | Una dirección de un prefijo `/80` asociado a una ENI, tomado del CIDR IPv6 de la subred (la delegación de prefijos IPv4 usa `/28`) |
| Pod (Fargate) | Una dirección IPv6 del CIDR de la subred. No se puede programar ningún Pod nuevo si la subred no tiene direcciones IPv4 libres |
| Service (ClusterIP) | Un rango que EKS elige dentro de `fc00::/7` (ULA); no se puede especificar |

En los nodos EC2 de los clústeres IPv6, VPC CNI solo usa la asignación de prefijos. Un `/80` contiene muchas más direcciones de las que necesita una ENI, por lo que el agotamiento de IP ya no limita la cantidad de Pods. La CPU, la memoria y el máximo de Pods del nodo siguen siendo límites. Los grupos de nodos administrados calculan el valor recomendado; con AMI personalizadas o nodos autoadministrados, se configura manualmente ([Prácticas recomendadas para IPv6](https://docs.aws.amazon.com/eks/latest/best-practices/ipv6.html)).

## 3. Tráfico de salida de los Pods

![Un Pod en un nodo de EKS tiene una dirección IPv6 y una dirección IPv4 local al host. Los destinos IPv6 salen por la puerta de enlace de Internet de solo salida con la dirección del Pod; los destinos IPv4 se someten a SNAT a la dirección IPv4 principal de la ENI del nodo y salen por la puerta de enlace NAT.](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part4-0.svg)

- **Destinos IPv6**: se conserva la dirección IPv6 del Pod; no se traduce a la dirección del nodo. Fuera de la VPC, el tráfico sigue la ruta de la subred hacia una puerta de enlace de Internet o una puerta de enlace de Internet de solo salida. En las subredes privadas de los nodos, configura `::/0` → puerta de enlace de Internet de solo salida.
- **Destinos IPv4**: un complemento CNI encadenado de tipo host-local asigna al Pod una dirección IPv4 secundaria. No se informa al plano de control y se somete a SNAT a la dirección IPv4 principal de la ENI del nodo. Por lo tanto, un clúster IPv6 de EKS **no necesita DNS64 ni NAT64** para llegar a destinos IPv4. Los destinos de Internet IPv4 siguen necesitando la ruta IPv4 de la subred del nodo (puerta de enlace NAT, etc.).

Si los nodos están en una subred con DNS64 habilitado, los nombres que solo tienen IPv4 se resuelven como direcciones del rango `64:ff9b::/96` y siguen la ruta NAT64 en lugar de usar SNAT del nodo. AWS indica que el patrón de SNAT del nodo descrito anteriormente requiere que DNS64 esté deshabilitado en las subredes donde se ejecutan los Pods de EKS ([prácticas recomendadas](https://docs.aws.amazon.com/eks/latest/best-practices/ipv6.html)). Decide qué ruta quieres usar y confírmalo en Flow Logs.

### Aspectos de seguridad

- **NetworkPolicy no se aplica** al tráfico de la interfaz IPv4 secundaria; la política se aplica a la interfaz principal del Pod ([política de red](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)). No des por hecho que una política IPv6 bloquea el tráfico externo.
- Si no necesitas tráfico de salida IPv4, configura `ENABLE_V4_EGRESS` en VPC CNI, o [`enableV4Egress` en NodeClass de EKS Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/create-node-class.html), en `false`. De forma predeterminada, está permitido. Comprueba primero las dependencias de IPv4. `ENABLE_V4_EGRESS` requiere VPC CNI v1.15.1 o posterior y afecta **solo a los Pods que se creen a partir de ese momento**, por lo que se recomienda reiniciar (o reemplazar) los nodos para volver a crear los Pods ([README de VPC CNI](https://github.com/aws/amazon-vpc-cni-k8s/blob/master/README.md)).
- El tráfico de los Pods que sale por IPv4 aparece en Flow Logs y en los registros externos con la dirección del nodo. El tráfico IPv6 conserva la dirección del Pod, así que registra la duración de los Pods para rastrearlo.

```yaml
# Example, not run: part of an EKS Auto Mode NodeClass
apiVersion: eks.amazonaws.com/v1
kind: NodeClass
metadata:
  name: ipv6-no-v4-egress
spec:
  advancedNetworking:
    enableV4Egress: false
  # required fields such as role and subnet selectors omitted
```

## 4. Balanceadores de carga

Con [AWS Load Balancer Controller](03-aws-lb-controller.md) 2.3.1 o posterior, los Pods IPv6 solo se pueden registrar en **modo de destino IP**, no en modo de instancia. Ejemplo de un ALB interno:

```yaml
# Example, not run
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: app
  annotations:
    alb.ingress.kubernetes.io/scheme: internal
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/ip-address-type: dualstack
spec:
  ingressClassName: alb
  rules:
  - http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: app
            port:
              number: 80
```

Un NLB usa la anotación `service.beta.kubernetes.io/aws-load-balancer-ip-address-type: dualstack`. Para exponer el servicio públicamente, considera usar un balanceador de carga interno detrás de un origen de VPC de CloudFront en lugar de un balanceador de carga accesible desde Internet.

## 5. Comandos de verificación

```bash
# Example, not run
aws eks describe-cluster --name example \
  --query 'cluster.kubernetesNetworkConfig'        # ipFamily, serviceIpv6Cidr
kubectl get pods -o wide                             # Pod IPv6 addresses
kubectl get svc -o custom-columns=NAME:.metadata.name,IP:.spec.clusterIP
kubectl exec deploy/app -- ip address show           # eth0 IPv6 and the IPv4 secondary interface
```

Una aplicación que solo esté enlazada a `0.0.0.0` no superará las sondas de disponibilidad y fallarán las conexiones al Service en un clúster IPv6. Comprueba que esté enlazada a `::`.

## No verificado

- Cómo se aplican los grupos de seguridad para Pods a la interfaz IPv4 secundaria del Pod.
- La compatibilidad con IPv6 de todos los complementos de EKS y los servicios integrados. Comprueba cada componente que uses.

## Preguntas de repaso

[Cuestionario de la parte 4](../quizzes/networking/09-aws-ipv6-vpc-part4-quiz.md)

Anterior: [Parte 3](09-aws-ipv6-vpc-part3.md)
