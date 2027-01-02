# Kube Resource Orchestrator (kro)

> **Última actualización**: 23 de octubre de 2026 · **Versión de referencia**: kro 0.9.4

Probado de primera mano: [despliegue gradual y reversión zona por zona de una aplicación empaquetada con kro en EKS mediante el cambio de una sola línea de versión](https://blog.atomai.click/eks-kro-zonal-rollout/) (en coreano) usó kro 0.10.0; un controlador independiente, y no kro, decidió el orden de las AZ.

## Conceptos y alcance

El nombre oficial es Kube Resource Orchestrator, un subproyecto de Kubernetes SIG Cloud Provider. Un ResourceGraphDefinition (RGD) define esquemas de entrada, relaciones y estado entre recursos de Kubernetes. Después de la validación y la compilación, kro reconcilia dinámicamente las instancias de la CRD generada.

Un RGD define una API y un grafo de recursos; no es una instancia de aplicación. El spec de la instancia proporciona las entradas y las plantillas de spec.resources crean objetos como Deployments y Services. Pueden participar CRD existentes, como los recursos de ACK, pero kro no proporciona sus controladores ni los permisos de AWS IAM.

Las expresiones `${...}` dentro de YAML usan CEL. Los ejemplos anteriores con .parent, .children, childResources, resourceKind, statusMappings y plantillas Go no forman parte de esta API. No crees de forma independiente la misma CRD de aplicación ni compitas con el RGD por su propiedad.

## Comparación con Helm, Kustomize y Operators

| Herramienta | Función principal y límites |
| --- | --- |
| Helm | Representa charts de plantillas Go y gestiona el historial de versiones. Las dependencias de charts de v2 se declaran en Chart.yaml. |
| Kustomize | Transforma manifiestos mediante bases y parches; no es un controlador en tiempo de ejecución. |
| Operator personalizado | Puede implementar en código recuperación, migraciones y copias de seguridad específicas del dominio. |
| kro | Deduce un grafo de recursos a partir de referencias CEL y reconcilia instancias; no genera algoritmos de recuperación de bases de datos. |

Un Helm Chart puede instalar kro mientras GitOps gestiona los RGD y las instancias. Estas herramientas pueden funcionar conjuntamente. Pasar de Helm a kro no mejora automáticamente la seguridad, la recuperación ni las operaciones. Los controladores de Kubernetes Deployment también siguen gestionando los Deployments creados originalmente por Helm.

## Instalación y permisos

El repositorio oficial es kubernetes-sigs/kro; las rutas antiguas de kro-run pueden redirigir a otra ubicación. Esta es una **inspección sin conexión** de un chart OCI fijado a una versión. No uses las antiguas URL de descarga de kro-project ni inventes comandos de instalación de CLI. Esta versión no distribuye un binario de CLI independiente; usa kubectl y Helm.

```bash
helm template kro oci://registry.k8s.io/kro/charts/kro \
  --version 0.9.4 --namespace kro-system \
  --set rbac.mode=aggregation --include-crds
```

Antes de la instalación, verifica que la versión de Kubernetes sea compatible y revisa las políticas de admisión, los espacios de nombres y las CRD/controladores existentes. La antigua lista de versiones 1.31–1.33 no se presenta como una lista de compatibilidad vigente. Helm upgrade no actualiza automáticamente crds/; revisa la versión 0.9.4 y los cambios de las CRD mediante un proceso independiente.

El valor predeterminado rbac.mode=unrestricted concede amplio acceso al clúster. El ejemplo genera el modo aggregation, que sigue incluyendo permisos base para CRD, RGD, GraphRevisions y ConfigMaps. Añade permisos para la API de aplicación generada y los recursos secundarios. Este ClusterRole permite los tipos de recursos del ejemplo y puede conceder acceso en todo el clúster. Los administradores de plataformas de confianza deben controlar los RGD y las etiquetas de agregación.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: kro:controller:reviewed-nginxapps
  labels:
    rbac.kro.run/aggregate-to-controller: "true"
rules:
  - apiGroups: [platform.example.com]
    resources: [nginxapps]
    verbs: [get, list, watch, create, update, patch, delete]
  - apiGroups: [platform.example.com]
    resources: [nginxapps/status, nginxapps/finalizers]
    verbs: [get, update, patch]
  - apiGroups: [apps]
    resources: [deployments]
    verbs: [get, list, watch, create, update, patch, delete]
  - apiGroups: [""]
    resources: [services]
    verbs: [get, list, watch, create, update, patch, delete]
  - apiGroups: [networking.k8s.io]
    resources: [ingresses]
    verbs: [get, list, watch, create, update, patch, delete]
```

## Ejemplo completo de NginxApp

Los archivos del RGD, la instancia y RBAC también están en examples/platform/kro. Ingress está deshabilitado de forma predeterminada. Antes de habilitarlo, prepara un IngressClass/controlador aprobado, DNS del host y un Secret TLS en el mismo espacio de nombres. La cadena className=internal por sí sola no configura un balanceador de carga interno. Este ejemplo permite que las instancias establezcan directamente `ingress.className` y `ingress.host`, lo que en un clúster multiinquilino podría utilizarse para apropiarse del host de otro equipo. En los RGD de producción, fija la clase y deriva el host del nombre de la instancia y del espacio de nombres.

La imagen usa la misma etiqueta nginx-unprivileged que el ejemplo de Helm. Se configuran un UID distinto de root, un sistema de archivos raíz de solo lectura y un volumen /tmp, pero no se probó la ejecución de la imagen. Verifica los resúmenes criptográficos, la arquitectura y las políticas de despliegue.

### ResourceGraphDefinition

```yaml
apiVersion: kro.run/v1alpha1
kind: ResourceGraphDefinition
metadata:
  name: reviewed-nginxapps
spec:
  schema:
    apiVersion: v1alpha1
    group: platform.example.com
    kind: NginxApp
    scope: Namespaced
    spec:
      replicas: integer | default=2 minimum=1 maximum=5
      image: string | default="nginxinc/nginx-unprivileged:1.30.6-alpine"
      ingress:
        enabled: boolean | default=false
        className: string | default="internal"
        host: string | default="app.example.com"
        tlsSecret: string | default="app-tls"
    status:
      availableReplicas: ${deployment.status.availableReplicas}
      serviceIP: ${service.spec.clusterIP}
  resources:
    - id: deployment
      readyWhen:
        - ${deployment.status.availableReplicas >= deployment.spec.replicas}
        - ${deployment.status.observedGeneration >= deployment.metadata.generation}
      template:
        apiVersion: apps/v1
        kind: Deployment
        metadata:
          name: ${schema.metadata.name}
          namespace: ${schema.metadata.namespace}
          labels:
            app.kubernetes.io/name: ${schema.metadata.name}
        spec:
          replicas: ${schema.spec.replicas}
          selector:
            matchLabels:
              app.kubernetes.io/name: ${schema.metadata.name}
          template:
            metadata:
              labels:
                app.kubernetes.io/name: ${schema.metadata.name}
            spec:
              automountServiceAccountToken: false
              securityContext:
                runAsNonRoot: true
                runAsUser: 101
                runAsGroup: 101
                fsGroup: 101
                seccompProfile:
                  type: RuntimeDefault
              containers:
                - name: web
                  image: ${schema.spec.image}
                  ports:
                    - name: http
                      containerPort: 8080
                  securityContext:
                    allowPrivilegeEscalation: false
                    readOnlyRootFilesystem: true
                    capabilities:
                      drop: [ALL]
                  resources:
                    requests:
                      cpu: 100m
                      memory: 64Mi
                    limits:
                      cpu: 500m
                      memory: 128Mi
                  readinessProbe:
                    httpGet:
                      path: /
                      port: http
                  volumeMounts:
                    - name: tmp
                      mountPath: /tmp
              volumes:
                - name: tmp
                  emptyDir:
                    sizeLimit: 64Mi
    - id: service
      template:
        apiVersion: v1
        kind: Service
        metadata:
          name: ${schema.metadata.name}
          namespace: ${schema.metadata.namespace}
          labels:
            app.kubernetes.io/name: ${schema.metadata.name}
        spec:
          type: ClusterIP
          selector: ${deployment.spec.selector.matchLabels}
          ports:
            - name: http
              port: 8080
              targetPort: http
    - id: ingress
      includeWhen:
        - ${schema.spec.ingress.enabled}
      template:
        apiVersion: networking.k8s.io/v1
        kind: Ingress
        metadata:
          name: ${schema.metadata.name}
          namespace: ${schema.metadata.namespace}
          labels:
            app.kubernetes.io/name: ${schema.metadata.name}
        spec:
          ingressClassName: ${schema.spec.ingress.className}
          tls:
            - hosts:
                - ${schema.spec.ingress.host}
              secretName: ${schema.spec.ingress.tlsSecret}
          rules:
            - host: ${schema.spec.ingress.host}
              http:
                paths:
                  - path: /
                    pathType: Prefix
                    backend:
                      service:
                        name: ${service.metadata.name}
                        port:
                          number: 8080
```

### Instancia

```yaml
apiVersion: platform.example.com/v1alpha1
kind: NginxApp
metadata:
  name: reviewed-web
  namespace: example
spec:
  replicas: 2
  image: nginxinc/nginx-unprivileged:1.30.6-alpine
  ingress:
    enabled: false
    className: internal
    host: app.example.com
    tlsSecret: app-tls
```

SimpleSchema en schema.spec describe tipos, valores predeterminados y límites; kro lo convierte en el esquema OpenAPI de la CRD generada. CEL schema.metadata/spec hace referencia a la instancia, mientras que deployment/service hace referencia a los ID de recursos. Define el estado proyectado en schema.status.

La condición readyWhen de este ejemplo comprueba availableReplicas y observedGeneration del propio Deployment. Sin condiciones de disponibilidad, la existencia y las referencias resolubles podrían bastar para avanzar. readyWhen debe devolver valores Boolean y hacer referencia únicamente a su propio ID de recurso. Los SLO de la aplicación y las comprobaciones de la base de datos siguen siendo independientes.

El Service hace referencia al selector del Deployment y el Ingress hace referencia al nombre del Service, lo que crea dependencias. Los recursos independientes pueden compartir una oleada; los ciclos se rechazan. includeWhen controla la inclusión condicional y puede añadir o eliminar recursos cuando cambian las condiciones. Un externalRef a un recurso existente no equivale a asumir la propiedad para crearlo o eliminarlo.

### Orden de aplicación e inspección

En un clúster aprobado, aplica el RBAC revisado y el RGD, comprueba que el RGD esté Active y que la CRD generada nginxapps.platform.example.com esté Established, y luego aplica la instancia. Que kubectl apply se complete correctamente no demuestra que el grafo se haya compilado ni que la aplicación esté lista.

```bash
kubectl get rgd reviewed-nginxapps -o yaml
kubectl get graphrevisions \
  -l internal.kro.run/resource-graph-definition-name=reviewed-nginxapps
kubectl get crd nginxapps.platform.example.com -o yaml
kubectl get nginxapps.platform.example.com reviewed-web -n example -o yaml
kubectl get deployments,services,ingresses -n example \
  -l app.kubernetes.io/name=reviewed-web
```

## GraphRevisions y cambios

La versión 0.9.4 registra y compila GraphRevisions inmutables cuando cambia el spec del RGD. Una revisión más reciente que falla no vuelve automáticamente a la anterior; el progreso de la instancia puede detenerse. Inspecciona GraphAccepted, GraphVerified, GraphRevisionsResolved y los mensajes de error; luego aplica un spec válido.

GraphRevision es una API internal.kro.run. Úsala para inspección y diagnóstico, sin dar por sentado que existen contratos estables para herramientas externas. Revertir un spec de Git sigue requiriendo validación en una revisión nueva y no revierte transaccionalmente los datos de la base de datos ni los efectos externos.

Group, kind, apiVersion y scope son inmutables dentro de un RGD. Distingue la evolución compatible del esquema de la migración a una API nueva, y revisa las instancias existentes y los datos almacenados. No des por sentado que se generan automáticamente webhooks de conversión.

## Eliminación y propiedad

Cuando se elimina una instancia, kro usa el inventario de ApplySet y oleadas de eliminación para quitar primero los recursos dependientes, y conserva su finalizer hasta que desaparezcan los recursos gestionados. Los finalizers de los recursos secundarios pueden bloquear las oleadas posteriores. Las referencias externas son de solo lectura y kro nunca las elimina.

No es correcto afirmar que todos los recursos secundarios se recolectan inmediatamente como basura. Inspecciona ResourcesReady=Unknown/UnderDeletion, el inventario y los finalizers de los recursos secundarios. Planifica la limpieza y la retención de instancias, RGD, CRD y datos antes de eliminar controladores. La eliminación de una CRD también afecta a los datos de sus instancias.

## Migración y operaciones

Revisa nombres, selectores, propiedad, gestores de campos y controladores de GitOps para que Helm y kro no compitan por un objeto. Elige un grafo validado con un nombre nuevo y un cambio de tráfico, o un proceso revisado de transferencia de propiedad. No migres desinstalando a la ligera una versión que sea propietaria de StatefulSets, PVC o bases de datos.

Usa el mismo contrato de API y los mismos resúmenes criptográficos de imágenes revisados en todos los entornos, con instancias independientes para espacios de nombres, réplicas, ingress y políticas. Las herramientas de flota, como ApplicationSet, requieren kro, RGD y permisos en cada clúster de destino. kro no se conecta automáticamente a clústeres remotos arbitrarios.

Las aplicaciones con estado siguen necesitando las operaciones de copia de seguridad, restauración, conmutación por error y migración del Operator de base de datos o del servicio gestionado. La reconciliación de recursos por sí sola no recupera datos. Limita el tamaño del grafo y los permisos, define unidades reutilizables y expón solo el estado útil. No copies el contenido de los Secret en el estado, las etiquetas ni los registros.

## kro gestionado por EKS

La capacidad kro de EKS Capabilities ejecuta el mismo controlador upstream (versión medida: `0.9.4-eks-1`) en infraestructura propiedad de AWS. En las pruebas de octubre de 2026 se usó el RGD `NginxApp` de este capítulo, modificado para fijar la clase y el host de ingress; las expresiones CEL funcionaron sin cambios y los tiempos del ciclo de vida de las instancias coincidieron con los de OSS. Las diferencias están en los permisos y las operaciones.

- La política de entrada de acceso predeterminada `AmazonEKSKROPolicy` cubre únicamente `kro.run` y las CRD. Asocia un ClusterRole como `kro:controller:reviewed-nginxapps`, mostrado arriba, a un grupo de Kubernetes en la entrada de acceso; sin ello, el RGD informa `ControllerReady=False` con `cache sync timeout`, no un error de acceso prohibido. Las reglas son las mismas; solo cambia el mecanismo de asociación (grupo en lugar de etiqueta de agregación).
- AWS elige la versión y no puedes fijarla. Tampoco se pueden cambiar los indicadores del controlador ni los límites de recursos.
- Si en el espacio de nombres existe un CR con el mismo nombre que un recurso secundario, kro se apropia de él y lo sobrescribe (OSS se comporta igual). Añade sufijos específicos del RGD a los nombres de los recursos secundarios.

Para consultar mediciones y recomendaciones de selección, consulta [EKS Capabilities](../eks/13-eks-capabilities.md).

## Verificación y referencias

Se revisaron las dos guías originales de 504 líneas y los cuestionarios de 423 líneas, incluidos 16 bloques de código únicos y 20 temas de preguntas por idioma. Se representó el chart oficial de kro 0.9.4 en modo aggregation y se comprobó la estructura del RGD. Su dependencia cel-go 0.31.0 compiló y evaluó las 14 expresiones publicadas únicas. Cuatro casos sintéticos cubrieron ingress activado/desactivado, réplicas insuficientes y observedGeneration obsoleto.

Estas son comprobaciones de CEL con entradas sintéticas dinámicas, no una validación con el compilador completo de grafos de kro, la detección de la API de Kubernetes, la admisión de la CRD generada ni un controlador en ejecución. No se ejecutaron contenedores, Ingress/TLS, bases de datos ni recursos del clúster.

- [kro 0.9.4](https://github.com/kubernetes-sigs/kro/releases/tag/v0.9.4)
- [API y código fuente versionados](https://github.com/kubernetes-sigs/kro/tree/v0.9.4)
- [Esquema de RGD](https://github.com/kubernetes-sigs/kro/blob/v0.9.4/website/docs/docs/concepts/rgd/01-schema.md)
- [Control de acceso](https://github.com/kubernetes-sigs/kro/blob/v0.9.4/website/docs/docs/advanced/01-access-control.md)
- [Revisiones del grafo](https://github.com/kubernetes-sigs/kro/blob/v0.9.4/website/docs/docs/advanced/05-graph-revisions.md)
- [Eliminación de instancias](https://github.com/kubernetes-sigs/kro/blob/v0.9.4/website/docs/docs/advanced/06-instance-deletion.md)

[Cuestionario de kro](../quizzes/platform-engineering/03-kro-quiz.md)
