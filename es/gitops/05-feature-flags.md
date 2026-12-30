# Indicadores de funcionalidad y OpenFeature

> **Base de revisión**: flagd 0.16.3, OpenFeature Operator 0.9.4, Flagger 1.45.0; las versiones de los SDK están fijadas en sus ejemplos
> **Última actualización**: 19 de diciembre de 2026

Los indicadores de funcionalidad separan el despliegue del código de la exposición de funcionalidades en tiempo de ejecución. Esta guía abarca OpenFeature, flagd, la configuración de Kubernetes Operator, la integración de SDK y los flujos de trabajo de GitOps. Los cambios dependen de la sincronización y del estado de los consumidores; no garantizan una reversión instantánea.

Alcance de la validación: los cuatro ejemplos de SDK se compilaron y ejecutaron en modo de archivo local. La evaluación HTTP nativa de flagd y las métricas de Prometheus se comprobaron en una red de pruebas aislada. También se comprobaron Helm, Kustomize, los esquemas y los scripts. Esto no valida un despliegue real en EKS, imágenes de aplicaciones, todas las rutas RPC/TLS ni la carga de producción. Adapte las URL de despliegue, las imágenes y las políticas al entorno real.

---

## Tabla de contenidos

- [Descripción general y objetivos de aprendizaje](#overview-and-learning-objectives)
- [Arquitectura de OpenFeature](#openfeature-architecture)
- [flagd en Kubernetes](#flagd-on-kubernetes)
- [OpenFeature Operator](#openfeature-operator)
- [Integración de aplicaciones](#application-integration)
- [Combinación de lanzamientos canary e indicadores de funcionalidad](#canary-release-and-feature-flag-combination)
- [Integración con GitOps](#gitops-integration)
- [Observabilidad](#observability)
- [Prácticas recomendadas para producción](#production-best-practices)
- [Referencias](#references)

---

## Descripción general y objetivos de aprendizaje

### Objetivos de aprendizaje

Al terminar esta sección, podrá:

- Explicar el papel de los indicadores de funcionalidad en la entrega progresiva y el despliegue continuo
- Comparar plataformas de indicadores de funcionalidad y seleccionar la herramienta adecuada para su entorno
- Desplegar flagd en Kubernetes mediante OpenFeature Operator
- Integrar SDK de OpenFeature en aplicaciones Go, Java, Python y Node.js
- Combinar indicadores de funcionalidad con lanzamientos canary para lograr estrategias de despliegue sofisticadas
- Gestionar la configuración de indicadores de funcionalidad como código mediante flujos de trabajo de GitOps
- Supervisar las evaluaciones de indicadores con Prometheus y Grafana

### ¿Qué son los indicadores de funcionalidad?

Un indicador de funcionalidad (también llamado alternador o conmutador de funcionalidades) es un mecanismo que permite habilitar o deshabilitar funcionalidades en tiempo de ejecución sin desplegar código nuevo. La idea básica es sencilla: envolver una ruta de código en una condición que compruebe el valor de un indicador y controlar ese valor externamente.

```
if featureEnabled("new-checkout"):
    renderNewCheckout()
else:
    renderLegacyCheckout()
```

Los indicadores de funcionalidad sirven para varios fines distintos en la entrega de software:

| Categoría | Finalidad | Duración | Ejemplo |
|----------|---------|----------|---------|
| **Indicadores de lanzamiento** | Desacoplar el despliegue del lanzamiento | De días a semanas | Ocultar una funcionalidad sin terminar tras un indicador durante el desarrollo |
| **Indicadores de experimentación** | Pruebas A/B y decisiones basadas en datos | De semanas a meses | Mostrar la variante B de una página de precios al 10 % de los usuarios |
| **Indicadores operativos** | Control operativo y disyuntores | Permanente | Interruptor de emergencia para una dependencia downstream no crítica |
| **Indicadores de permisos** | Derechos y control de acceso | Permanente | Habilitar una funcionalidad premium solo para clientes de pago |

La exposición de funcionalidades no sustituye la autenticación ni la autorización. El código deshabilitado puede seguir presente en una imagen; los indicadores no son un almacén de secretos ni un límite de control de acceso.

### Indicadores de funcionalidad en la entrega progresiva

La entrega progresiva amplía la entrega continua al añadir un control detallado sobre qué usuarios ven las nuevas funcionalidades y cuándo. Los indicadores de funcionalidad son un elemento fundamental de este modelo:

![El lanzamiento de cargas de trabajo y la exposición de funcionalidades en tiempo de ejecución son controles independientes.](../.gitbook/assets/en-gitops-05-feature-flags-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-0.html)

El código sigue la estrategia de despliegue de la carga de trabajo, como una actualización gradual. Los indicadores de funcionalidad controlan por separado qué comportamiento de la aplicación se selecciona. Esto es fundamentalmente distinto de los enfoques de división del tráfico (como los despliegues canary), que controlan a qué versión de Pod llega una solicitud. Ambas técnicas se complementan, como se describe en la sección [Combinación de lanzamientos canary e indicadores de funcionalidad](#canary-release-and-feature-flag-combination).

### Comparación de herramientas de indicadores de funcionalidad

Evalúe conjuntamente las funciones de gestión, la evaluación en tiempo de ejecución y la compatibilidad de proveedores específica de cada lenguaje. La disponibilidad de un proveedor no implica que los hooks, los eventos o la semántica de selección sean idénticos en todos los lenguajes. Consulte la documentación vigente de cada proveedor para informarse sobre precios y condiciones contractuales; esta comparación se centra en la integración y la responsabilidad operativa.

| Herramienta | Función | Comprobaciones de integración y operación |
|------|------|------------------------------------|
| flagd | Evaluación autogestionada y sincronización de reglas | Configure las fuentes, el modo RPC/en proceso, Operator, la disponibilidad y la observabilidad |
| [LaunchDarkly](https://launchdarkly.com/docs/sdk/openfeature) | Servicio gestionado de indicadores de funcionalidad | Compruebe cada proveedor de lenguaje, la asignación de contexto/eventos y las capacidades del SDK subyacente |
| [Flagsmith](https://docs.flagsmith.com/integrating-with-flagsmith/openfeature) | Plataforma de indicadores gestionada o alojada por cuenta propia | Compruebe las diferencias entre los proveedores de servidor y web, y la cobertura de lenguajes |
| [Harness FME](https://github.com/harness/developer-hub/tree/main/docs/feature-management-experimentation) | Gestión de funcionalidades y experimentación | Compruebe la migración desde configuraciones de Split existentes, los proveedores y la integración de datos de experimentación |
| [Unleash](https://github.com/Unleash/unleash-openfeature-node-provider) | Ecosistema de proveedores respaldado por SDK de Unleash | Compruebe la traducción de contexto, la persistencia de asignaciones y las funciones opcionales; el proveedor de Node no implementa la API de seguimiento |

Esta guía valida directamente la ruta de flagd. No prueba las conexiones con cuentas comerciales ni la equivalencia de funcionalidades entre todos los proveedores.

### El estándar OpenFeature

OpenFeature es un proyecto incubador de la CNCF que ofrece una API neutral respecto a los proveedores y dirigida por la comunidad para evaluar indicadores de funcionalidad. Resuelve el problema de la dependencia de un proveedor al definir una interfaz estándar que funciona con cualquier proveedor de backend.

Ventajas principales de OpenFeature:

- **API neutral respecto al proveedor**: Reduce los cambios en las llamadas de evaluación al migrar la configuración y las reglas del proveedor
- **Modelo de evaluación coherente**: Tipos de indicadores booleanos, de cadena, numéricos y de objeto con una API de evaluación uniforme
- **Hooks**: Hooks del ciclo de vida para registro, métricas, validación y seguimiento
- **Contexto de evaluación**: Contexto estructurado (atributos de usuario, información del entorno) que se pasa a cada evaluación
- **Compatibilidad con varios lenguajes**: SDK oficiales para Go, Java, Python, Node.js, .NET, PHP y otros

---

## Arquitectura de OpenFeature

### Estructura del SDK

El SDK de OpenFeature sigue una arquitectura por capas que separa la API de evaluación del backend de gestión de indicadores:

![La evaluación RPC conecta la aplicación, el SDK, el proveedor y el backend; las claves y las reglas requieren una migración independiente.](../.gitbook/assets/en-gitops-05-feature-flags-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-1.html)

### Componentes principales

**API de evaluación**: La interfaz principal con la que interactúa el código de la aplicación. Proporciona métodos de evaluación tipada (`getBooleanValue`, `getStringValue`, `getNumberValue`, `getObjectValue`) y una abstracción `Client` para delimitar las evaluaciones.

**Proveedor**: Un proveedor es una implementación concreta que conecta el SDK de OpenFeature con un backend específico de gestión de indicadores. Solo hay un proveedor activo a la vez (por dominio), y el SDK le delega toda resolución de indicadores.

**Contexto de evaluación**: Conjunto de atributos de clave-valor que proporcionan contexto para evaluar los indicadores. Entre los atributos habituales están `targetingKey` (ID de usuario), `email`, `region`, `environment` y propiedades personalizadas. El contexto fluye por todo el proceso de evaluación.

**Hooks**: Los hooks interceptan el ciclo de vida de la evaluación del indicador en cuatro etapas:

| Etapa | Momento | Casos de uso habituales |
|-------|--------|-----------------|
| `before` | Antes de la evaluación | Enriquecer el contexto, validar entradas |
| `after` | Después de una evaluación correcta | Registrar métricas, anotar decisiones |
| `error` | Cuando falla la evaluación | Informar de errores, lógica alternativa |
| `finally` | Se ejecuta siempre (como try/finally) | Limpieza, finalización de spans |

### Modelo de proveedor

La abstracción del proveedor reduce el acoplamiento con un backend. Lo siguiente es una interfaz esquemática, no un contrato de implementación específico de un lenguaje; la inicialización, los eventos y la compatibilidad con cambios de contexto varían según el SDK:

```
Provider Interface:
  - resolveBooleanValue(flagKey, defaultValue, context) -> ResolutionDetails
  - resolveStringValue(flagKey, defaultValue, context) -> ResolutionDetails
  - resolveNumberValue(flagKey, defaultValue, context) -> ResolutionDetails
  - resolveObjectValue(flagKey, defaultValue, context) -> ResolutionDetails
  - initialize(context) -> void
  - shutdown() -> void
```

Cambiar de proveedor conserva la API de evaluación cuando es compatible, pero aún es necesario migrar y probar las claves de indicadores, las variantes, la selección de audiencia, las credenciales, la semántica del contexto y el comportamiento operativo. Compruebe el constructor de cada proveedor y espere a que esté listo antes de reutilizar un cliente. Consulte el ejemplo completo del [SDK de Go](#go-sdk) que aparece a continuación. El diagrama es un ejemplo de selección de proveedor, no una regla que limite flagd al desarrollo.

![Ejemplos de selección e inicialización de proveedores; el registro no migra la configuración ni el comportamiento operativo.](../.gitbook/assets/en-gitops-05-feature-flags-2.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-2.html)

### Flujo de evaluación

La ruta correcta ejecuta Before, resolución del proveedor, After y Finally. Los errores en Before, en la resolución del proveedor o en After siguen la ruta Error antes de la finalización. En la interfaz actual de Go, Finally recibe los detalles de la evaluación.

![Rutas correctas y de error a través de los hooks Before, provider, After, Error y Finally.](../.gitbook/assets/en-gitops-05-feature-flags-11.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-11.html)

---

## flagd en Kubernetes

### ¿Qué es flagd?

flagd es un daemon ligero y de código abierto para indicadores de funcionalidad, y es la implementación de referencia de un motor de evaluación de indicadores compatible con OpenFeature. Está diseñado específicamente para entornos nativos de la nube y se ejecuta de forma nativa en Kubernetes.

Características principales:

- **Ligero**: Servicio Go cuyas necesidades de CPU y memoria dependen del número de indicadores, las fuentes, el tráfico y la telemetría habilitada
- **Nativo de Kubernetes**: Lee la configuración de indicadores de CRD FeatureFlag, ConfigMaps o archivos
- **gRPC y HTTP**: El servicio de evaluación usa el puerto 8013; el endpoint HTTP OFREP independiente usa el puerto 8016. La gestión y las métricas usan el puerto 8014, y la sincronización de definiciones usa el puerto 8015 de forma predeterminada
- **Sincronización en tiempo real**: Sincroniza definiciones desde las fuentes configuradas; las actualizaciones son asíncronas y es necesario comprobar que los consumidores tengan datos recientes
- **Evaluación fraccionaria**: Compatibilidad integrada con lanzamientos basados en porcentajes mediante hash coherente
- **Reglas de selección de audiencia**: Selección basada en JSON Logic para segmentar audiencias complejas

### Arquitectura de flagd

![La sincronización de fuentes es distinta de las llamadas RPC de la aplicación en las ubicaciones de sidecar y flagd compartido.](../.gitbook/assets/en-gitops-05-feature-flags-3.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-3.html)

### Instalación con Helm

El repositorio oficial publica el chart `open-feature-operator`. No suponga que existe un chart independiente `openfeature/flagd`. Después de instalar Operator, configure la inyección en Pod o un recurso `Flagd` para crear un servicio de evaluación. Prepare primero [cert-manager](../security/10-cert-manager.md) para los certificados del webhook.

Guarde el archivo `openfeature-values.yaml`. Operator `v0.9.4` usa flagd `v0.16.2` de forma predeterminada; este ejemplo fija las imágenes tanto del sidecar como del despliegue compartido en `v0.16.3`. Los valores de recursos son un punto de partida para un laboratorio, no un dimensionamiento medido para producción.

```yaml
sidecarConfiguration:
  image:
    repository: ghcr.io/open-feature/flagd
    tag: v0.16.3
  resources:
    requests:
      cpu: 50m
      memory: 64Mi
    limits:
      cpu: 200m
      memory: 256Mi
flagdConfiguration:
  image:
    repository: ghcr.io/open-feature/flagd
    tag: v0.16.3
```

```bash
helm repo add openfeature https://open-feature.github.io/open-feature-operator/
helm repo update
helm upgrade --install open-feature-operator openfeature/open-feature-operator \
  --version v0.9.4 \
  --namespace open-feature-operator-system --create-namespace \
  -f openfeature-values.yaml --wait --timeout 5m
```

`sidecarConfiguration` y `flagdConfiguration` configuran ubicaciones distintas. Los ejemplos anteriores `sidecarConfig`, `flagdProxyConfig` y `controllerManager.manager.env` no usan las rutas de configuración de este chart. El webhook tiene `failurePolicy: Ignore` como valor predeterminado, por lo que si no está disponible, los Pods pueden quedarse sin sidecar. Limite el alcance de las cargas de trabajo afectadas y evalúe el impacto de los fallos antes de elegir `Fail`; defina también el comportamiento de inicialización del proveedor y de alternativa de la aplicación.

### CRD FeatureFlag

OpenFeature Operator introduce una definición de recurso personalizado `FeatureFlag` que permite declarar indicadores de funcionalidad como recursos de Kubernetes. Es el mecanismo principal para gestionar la configuración de indicadores de forma nativa en Kubernetes.

Este es un ejemplo completo de un recurso CR `FeatureFlag` que muestra los principales tipos de indicadores y reglas de selección de audiencia:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: flag-demo
---
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: product-flags
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      new-checkout:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'off'
        targeting:
          if:
          - ==:
            - var: tier
            - internal
          - 'on'
          - fractional:
            - - 'on'
              - 10
            - - 'off'
              - 90
      banner-color:
        state: ENABLED
        variants:
          blue: '#0055ff'
          green: '#008855'
        defaultVariant: blue
        targeting:
          if:
          - ==:
            - var: tier
            - enterprise
          - green
          - blue
      rate-limit:
        state: ENABLED
        variants:
          standard: 100
          premium: 500
        defaultVariant: standard
        targeting:
          if:
          - in:
            - var: tier
            - - premium
              - enterprise
          - premium
          - standard
      feature-config:
        state: ENABLED
        variants:
          default:
            maxUploadBytes: 10485760
            enableOCR: false
          enhanced:
            maxUploadBytes: 52428800
            enableOCR: true
        defaultVariant: default
        targeting:
          if:
          - and:
            - ==:
              - var: environment
              - production
            - in:
              - var: tier
              - - premium
                - enterprise
          - enhanced
          - default
```

### Inyección de sidecar frente a despliegue independiente

flagd puede ejecutarse en Kubernetes de dos maneras. La elección depende de los requisitos de latencia, el modelo operativo y el presupuesto de recursos.

**Modo sidecar** (inyectado por OpenFeature Operator):

![La aplicación llama a su sidecar flagd, que lee una fuente de archivos ConfigMap proyectada.](../.gitbook/assets/en-gitops-05-feature-flags-4.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-4.html)

**Modo independiente** (despliegue centralizado):

![Las aplicaciones usan un Service compartido y un despliegue Flagd gestionado por Operator que lee archivos proyectados.](../.gitbook/assets/en-gitops-05-feature-flags-5.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-5.html)

| Aspecto | Sidecar | Independiente |
|--------|---------|------------|
| **Ruta RPC** | Llamada a localhost | Llamada a un Service compartido; mida la latencia real |
| **Uso de recursos** | Un flagd por Pod | Compartido entre Pods |
| **Alcance de los fallos** | El fallo del daemon local afecta a cada Pod por separado; la configuración compartida puede afectar a muchos Pods | El fallo del servicio compartido puede afectar a varios consumidores |
| **Escalado** | Escala con los Pods de la aplicación | Escalado independiente |
| **Configuración** | Admisión del Pod por Operator y referencia a la fuente | CR Flagd gestionado por Operator o despliegue gestionado por separado |
| **Compensación** | Sobrecarga operativa y de ejecución por Pod | Capacidad compartida y dependencia de un servicio |

Cree el FeatureFlag y el FeatureFlagSource descrito a continuación antes de aplicar este `Flagd` compartido. Operator es propietario de su Deployment y de su Service ClusterIP. La fuente de archivos no necesita que se monte un token de API en el Pod de flagd. Su servicio es `flagd.flag-demo.svc.cluster.local`, con RPC en el puerto 8013.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: flagd-demo
  namespace: flag-demo
automountServiceAccountToken: false
---
apiVersion: core.openfeature.dev/v1beta1
kind: Flagd
metadata:
  name: flagd
  namespace: flag-demo
spec:
  replicas: 2
  serviceType: ClusterIP
  serviceAccountName: flagd-demo
  featureFlagSource: product-flags-source
```

---

## OpenFeature Operator

OpenFeature Operator es un operador de Kubernetes que gestiona el ciclo de vida de las instancias de flagd y sincroniza las configuraciones de los indicadores de funcionalidad. Es la forma recomendada de ejecutar flagd en entornos de Kubernetes de producción.

### Instalación

Use la instalación fijada de Operator y las sustituciones de imágenes indicadas en [Instalación con Helm](#helm-installation).
La instalación de Operator no despliega automáticamente un servicio flagd compartido para cada aplicación.

### CRD que introduce Operator

Operator introduce varias CRD para gestionar los indicadores de funcionalidad:

| CRD | Finalidad |
|-----|---------|
| `FeatureFlag` | Declara definiciones de indicadores de funcionalidad en línea (clave del indicador, variantes, reglas de selección de audiencia) |
| `FeatureFlagSource` | Señala la(s) fuente(s) de configuración de indicadores de una carga de trabajo (CRD, archivo, HTTP) |

### CRD FeatureFlagSource

`FeatureFlagSource` configura las fuentes y los ajustes de las instancias de flagd inyectadas o compartidas. Esta base usa la fuente `file` para hacer referencia a `flag-demo/product-flags`. Operator proporciona un volumen ConfigMap, por lo que el contenedor de flagd no necesita observar Kubernetes directamente. Cree primero ese FeatureFlag.

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlagSource
metadata:
  name: product-flags-source
  namespace: flag-demo
spec:
  sources:
  - source: flag-demo/product-flags
    provider: file
  port: 8013
  managementPort: 8014
  evaluator: json
  logFormat: json
  probesEnabled: true
```

| Fuente | Formato de `source` | Requisito previo |
|--------|---------------|--------------|
| `file` | `namespace/FeatureFlag-name` | Volumen ConfigMap proporcionado por Operator |
| `kubernetes` | `namespace/FeatureFlag-name` | Permisos de la API de Kubernetes y credenciales para flagd |
| `flagd-proxy` | Configuración documentada de la fuente proxy de Operator | Servicio proxy y límite de acceso |
| `http` | Endpoint JSON HTTPS real | Conectividad, autenticación y confianza del servidor |
| `grpc` | `host:port` real | Servidor de sincronización, TLS y autenticación necesaria |

Todas las fuentes configuradas deben existir realmente. Estos son valores de FeatureFlagSource, no URI de autodetección de la CLI de flagd. La CLI acepta `core.openfeature.dev/flag-demo/product-flags` para la autodetección de Kubernetes. No incluya tokens de autenticación en una CR. `evaluator: json` selecciona el motor de evaluación; no habilita el almacenamiento en caché ni el registro de cada evaluación de indicador.

Al añadir otra CR FeatureFlag, haga referencia a ella en FeatureFlagSource o combine sus definiciones con el mapa `product-flags` existente. Crear una CR por sí sola no hace que todas las instancias de flagd o todos los SDK la consuman.

### Inyección automática en Pod

Establezca ambas anotaciones en la plantilla de Pod del Deployment; una etiqueta de espacio de nombres por sí sola no habilita la inyección. La siguiente plantilla de integración requiere una imagen de aplicación real que use el SDK y sirva HTTP en el puerto 8080. Con la fuente de archivos, el sidecar no necesita un token de la API de Kubernetes.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-service
  namespace: flag-demo
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: flag-demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
      annotations:
        # This annotation triggers flagd sidecar injection
        openfeature.dev/enabled: "true"
        # Reference the FeatureFlagSource to use
        openfeature.dev/featureflagsource: "product-flags-source"
    spec:
      serviceAccountName: order-service
      automountServiceAccountToken: false
      containers:
        - name: order-service
          image: YOUR_REGISTRY/order-service:YOUR_VERSION
          ports:
            - containerPort: 8080
              name: http
          env:
            # The flagd provider connects to localhost because the sidecar
            # runs in the same pod
            - name: FLAGD_HOST
              value: "localhost"
            - name: FLAGD_PORT
              value: "8013"
```

Inspeccione el Pod admitido para confirmar que la inyección se realizó correctamente y que su imagen, argumentos y volúmenes coinciden con el FeatureFlagSource previsto. Que un Pod esté en ejecución no demuestra por sí solo que la inyección haya sido correcta cuando la política de fallo del webhook es Ignore.

### Sincronización de ConfigMap y CRD

En la fuente de archivos usada aquí, Operator proporciona las definiciones de FeatureFlag mediante volúmenes ConfigMap. Las fuentes directas de Kubernetes y proxy siguen rutas diferentes. El siguiente diagrama describe la ruta de la fuente de archivos:

![Rutas de gestión de ConfigMap de la fuente de archivos y admisión de Pod; las etiquetas de espacio de nombres por sí solas no habilitan la inyección.](../.gitbook/assets/en-gitops-05-feature-flags-6.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-6.html)

Los cambios en las definiciones de la fuente de archivos pueden ser consumidos sin reiniciar el Pod, pero la proyección de ConfigMap y la lectura del archivo son asíncronas. Al cambiar una imagen o la configuración de una fuente, inspeccione por separado la configuración del Pod desplegado y si se requiere una actualización gradual. La preparación inicial no demuestra que todos los consumidores tengan la definición más reciente.

---

## Integración de aplicaciones

### SDK de Go

Este ejemplo usa Go 1.25+, el SDK de Go de OpenFeature `v1.18.0` y el proveedor flagd `v0.6.0`. `NewProvider` devuelve tanto un proveedor como un error. Seleccione la resolución de archivo local con `WithFileResolver` y `WithOfflineFilePath`; los ejemplos antiguos que usan `WithResolverType` o `flagd.GRPC` no corresponden a esta API de proveedor.

Guarde el objeto JSON dentro de `spec.flagSpec` como `flags.json`, en lugar de guardar el recurso de Kubernetes completo. Debe contener las cuatro claves de indicador que se leen a continuación. Al exportar un recurso existente, seleccione el espacio de nombres real.

```bash
kubectl get featureflag product-flags -n flag-demo -o json | jq '.spec.flagSpec' > flags.json
mkdir go-flag-demo
cp flags.json go-flag-demo/
cd go-flag-demo
go mod init example.com/go-flag-demo
go get github.com/open-feature/go-sdk@v1.18.0
go get github.com/open-feature/go-sdk-contrib/providers/flagd@v0.6.0
# Save the code below as main.go, then run it.
go run . flags.json
```

El modo de archivo es una ruta de validación local; no llama a Kubernetes ni a un servidor flagd. En producción, obtenga atributos como `tier` del estado autenticado del servidor. Los encabezados de solicitudes no confiables no deben determinar derechos ni autorizaciones.

```go
package main

import (
    "context"
    "encoding/json"
    "errors"
    "log"
    "os"
    "time"

    "github.com/open-feature/go-sdk/openfeature"
    flagd "github.com/open-feature/go-sdk-contrib/providers/flagd/pkg"
)

func run(flagFile string) error {
    provider, err := flagd.NewProvider(
        flagd.WithFileResolver(),
        flagd.WithOfflineFilePath(flagFile),
    )
    if err != nil {
        return err
    }
    if err := openfeature.SetProviderAndWait(provider); err != nil {
        return err
    }
    defer openfeature.Shutdown()

    client := openfeature.NewClient("docs-demo")
    ctx, cancel := context.WithTimeout(context.Background(), time.Second)
    defer cancel()
    evaluation := openfeature.NewEvaluationContext("synthetic-user", map[string]interface{}{
        "tier": "internal",
        "region": "ap-northeast-2",
        "environment": "development",
    })

    enabled, errBool := client.BooleanValue(ctx, "new-checkout", false, evaluation)
    color, errString := client.StringValue(ctx, "banner-color", "#000000", evaluation)
    limit, errInteger := client.IntValue(ctx, "rate-limit", 10, evaluation)
    config, errObject := client.ObjectValue(ctx, "feature-config", map[string]interface{}{}, evaluation)
    if err := errors.Join(errBool, errString, errInteger, errObject); err != nil {
        return err
    }
    return json.NewEncoder(os.Stdout).Encode(map[string]interface{}{
        "enabled": enabled,
        "color": color,
        "limit": limit,
        "config": config,
    })
}

func main() {
    if len(os.Args) != 2 {
        log.Fatal("usage: go run . flags.json")
    }
    if err := run(os.Args[1]); err != nil {
        log.Fatal(err)
    }
}
```

Para usar RPC con un sidecar flagd, sustituya únicamente el constructor por el siguiente. Mantenga la espera a que el proveedor esté listo, la gestión de errores de evaluación y el cierre. Para un despliegue `Flagd` compartido, use el nombre DNS de su Service en lugar de loopback y ajuste la configuración de red y TLS a ese despliegue.

```go
provider, err := flagd.NewProvider(
    flagd.WithHost("127.0.0.1"),
    flagd.WithPort(8013),
)
```

### SDK de Java

Este ejemplo usa JDK 21, Maven 3.9, el SDK de Java de OpenFeature `1.22.1` y el proveedor flagd `0.14.1`. Seleccione el resolver mediante `Config.Resolver`, no con `FlagdOptions.ResolverType`. `MutableContext.add` tiene sobrecargas para cadenas, enteros, booleanos y otros valores de contexto compatibles.

Guarde este `pom.xml` en un proyecto nuevo.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.docs</groupId><artifactId>flag-demo</artifactId><version>1.0.0</version>
  <properties><maven.compiler.release>21</maven.compiler.release><project.build.sourceEncoding>UTF-8</project.build.sourceEncoding></properties>
  <dependencies>
    <dependency><groupId>dev.openfeature</groupId><artifactId>sdk</artifactId><version>1.22.1</version></dependency>
    <dependency><groupId>dev.openfeature.contrib.providers</groupId><artifactId>flagd</artifactId><version>0.14.1</version></dependency>
  </dependencies>
  <build><plugins><plugin><groupId>org.apache.maven.plugins</groupId><artifactId>maven-compiler-plugin</artifactId><version>3.14.1</version></plugin></plugins></build>
</project>
```

Guarde lo siguiente como `src/main/java/FlagDemo.java` y coloque el mismo `flags.json` en la raíz del proyecto. El modo de archivo evalúa indicadores sin conectarse a un servidor.

```java
import dev.openfeature.contrib.providers.flagd.Config;
import dev.openfeature.contrib.providers.flagd.FlagdOptions;
import dev.openfeature.contrib.providers.flagd.FlagdProvider;
import dev.openfeature.sdk.Client;
import dev.openfeature.sdk.FlagEvaluationDetails;
import dev.openfeature.sdk.MutableContext;
import dev.openfeature.sdk.MutableStructure;
import dev.openfeature.sdk.OpenFeatureAPI;
import dev.openfeature.sdk.Value;
import java.nio.file.Path;
import java.util.List;

public class FlagDemo {
    public static void main(String[] args) {
        if (args.length != 1) throw new IllegalArgumentException("usage: FlagDemo flags.json");
        OpenFeatureAPI api = OpenFeatureAPI.getInstance();
        FlagdOptions options = FlagdOptions.builder()
                .resolverType(Config.Resolver.FILE)
                .offlineFlagSourcePath(Path.of(args[0]).toAbsolutePath().toString())
                .build();
        try {
            api.setProviderAndWait(new FlagdProvider(options));
            Client client = api.getClient("docs-demo");
            MutableContext context = new MutableContext("synthetic-user");
            context.add("tier", "internal");
            FlagEvaluationDetails<Boolean> enabled = client.getBooleanDetails("new-checkout", false, context);
            FlagEvaluationDetails<String> color = client.getStringDetails("banner-color", "#000000", context);
            FlagEvaluationDetails<Integer> limit = client.getIntegerDetails("rate-limit", 10, context);
            Value fallback = new Value(new MutableStructure().add("maxUploadBytes", 0).add("enableOCR", false));
            FlagEvaluationDetails<Value> config = client.getObjectDetails("feature-config", fallback, context);
            for (FlagEvaluationDetails<?> result : List.of(enabled, color, limit, config)) {
                if (result.getErrorCode() != null) throw new IllegalStateException(result.getErrorCode().toString());
            }
            System.out.printf("enabled=%s color=%s limit=%d config=%s%n", enabled.getValue(), color.getValue(), limit.getValue(), config.getValue().asStructure().asObjectMap());
        } finally {
            api.shutdown();
        }
    }
}
```

```bash
mvn compile org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath \
  -Dmdep.outputFile=classpath.txt
java -cp "target/classes:$(cat classpath.txt)" FlagDemo flags.json
```

Para RPC, elija `Config.Resolver.RPC`, configure `host`, `port` y `deadline`, y quite `offlineFlagSourcePath`. Use `setProviderAndWait` con un servidor listo y llame a `shutdown` al salir de la aplicación. Este ejemplo independiente no añade una implementación de registro, por lo que SLF4J puede mostrar su advertencia de registrador NOP. En un servicio real, use la configuración de registro SLF4J existente en la aplicación.

### SDK de Python

Este ejemplo completo con archivos locales usa Python 3.10+, `openfeature-sdk==0.10.0` y `openfeature-provider-flagd==0.5.2`. Reutilice el mismo `flags.json`. El parámetro público del constructor es `resolver_type`, con un valor de enumeración como `ResolverType.FILE`; `ResolverType.GRPC` y la cadena simple `"rpc"` no corresponden a esta API de configuración.

```bash
python -m venv python-flag-demo/.venv
python-flag-demo/.venv/bin/python -m pip install \
  openfeature-sdk==0.10.0 openfeature-provider-flagd==0.5.2
# Save the code below as python-flag-demo/main.py.
python-flag-demo/.venv/bin/python python-flag-demo/main.py flags.json
```

```python
import json
import sys
from pathlib import Path

from openfeature import api
from openfeature.contrib.provider.flagd import FlagdProvider
from openfeature.contrib.provider.flagd.config import ResolverType
from openfeature.evaluation_context import EvaluationContext

if len(sys.argv) != 2:
    raise SystemExit("usage: python main.py flags.json")

provider = FlagdProvider(
    resolver_type=ResolverType.FILE,
    offline_flag_source_path=str(Path(sys.argv[1]).resolve()),
)
try:
    api.set_provider_and_wait(provider)
    client = api.get_client("docs-demo")
    context = EvaluationContext(targeting_key="synthetic-user", attributes={"tier": "internal"})
    results = {
        "enabled": client.get_boolean_details("new-checkout", False, context),
        "color": client.get_string_details("banner-color", "#000000", context),
        "limit": client.get_integer_details("rate-limit", 10, context),
        "config": client.get_object_details("feature-config", {"maxUploadBytes": 0, "enableOCR": False}, context),
    }
    for name, result in results.items():
        if result.error_code is not None:
            raise RuntimeError(f"{name}: {result.error_code}")
    print(json.dumps({name: result.value for name, result in results.items()}))
finally:
    api.shutdown()
```

Para RPC, use en su lugar `FlagdProvider(host="127.0.0.1", port=8013, resolver_type=ResolverType.RPC, deadline_ms=500)`. Quite la opción del archivo sin conexión e inicialice con un servidor flagd listo. Mantenga `set_provider_and_wait` y `shutdown`. Cuando haya que distinguir una alternativa de una evaluación correcta, compruebe `error_code` del resultado detallado, como se muestra arriba.

### SDK de Node.js

Este ejemplo de TypeScript usa Node.js 22, `@openfeature/server-sdk@1.23.0` y `@openfeature/flagd-provider@0.16.1`. `resolverType` acepta `rpc` o `in-process`, no `grpc`. En este SDK, añadir `offlineFlagSourcePath` al resolver en proceso selecciona archivos locales en vez de la sincronización de red.

```bash
mkdir node-flag-demo
cp flags.json node-flag-demo/
cd node-flag-demo
npm init -y
npm pkg set type=module
npm install @openfeature/server-sdk@1.23.0 @openfeature/flagd-provider@0.16.1
npm install --save-dev typescript@5.9.3 @types/node@22.19.0
# Save the code below as main.ts.
npx tsc main.ts --target ES2022 --module NodeNext --moduleResolution NodeNext \
  --strict --skipLibCheck --outDir dist
node dist/main.js flags.json
```

```typescript
import { OpenFeature, type EvaluationContext } from '@openfeature/server-sdk';
import { FlagdProvider } from '@openfeature/flagd-provider';

const flagFile = process.argv[2];
if (!flagFile) throw new Error('usage: node dist/main.js flags.json');
const provider = new FlagdProvider({
  resolverType: 'in-process',
  offlineFlagSourcePath: flagFile,
});
try {
  await OpenFeature.setProviderAndWait(provider);
  const client = OpenFeature.getClient('docs-demo');
  const context: EvaluationContext = {targetingKey: 'synthetic-user', tier: 'internal'};
  const results = {
    enabled: await client.getBooleanDetails('new-checkout', false, context),
    color: await client.getStringDetails('banner-color', '#000000', context),
    limit: await client.getNumberDetails('rate-limit', 10, context),
    config: await client.getObjectDetails('feature-config', {maxUploadBytes: 0, enableOCR: false}, context),
  };
  for (const [name, result] of Object.entries(results)) {
    if (result.errorCode) throw new Error(`${name}: ${result.errorCode}`);
  }
  console.log(JSON.stringify(Object.fromEntries(Object.entries(results).map(([name, result]) => [name, result.value]))));
} finally {
  await OpenFeature.clearProviders();
}
```

Para RPC, configure `resolverType: 'rpc'`, el `host` del servidor y `port: 8013`, y quite `offlineFlagSourcePath`. Espere a que termine `setProviderAndWait` antes de aceptar solicitudes y espere a que termine `clearProviders` al cerrar la aplicación. No construya un proveedor por solicitud. Esta prueba con archivos locales no valida una conexión RPC real.

### Análisis detallado de las reglas de selección de audiencia

`targeting` debe devolver, en última instancia, un **nombre de variante** presente en `variants`. `fractional` devuelve un nombre de variante, no una lista de usuarios, así que no compruebe si la clave de un usuario está `in` ese resultado. Combine una regla para usuarios internos con un lanzamiento gradual, como en la base: `if: [internal condition, on, fractional rule]`.

Haga referencia a esta CR adicional en la fuente o combine sus definiciones con el mapa `flags` de base. Use atributos confiables y normalice `app_version` como SemVer.

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: targeting-examples
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      premium-feature:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'off'
        targeting:
          if:
          - and:
            - ==:
              - var: tier
              - enterprise
            - '>=':
              - var: account_age_days
              - 30
          - 'on'
          - 'off'
      new-search-algo:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'off'
        targeting:
          fractional:
          - - 'on'
            - 20
          - - 'off'
            - 80
      api-v2:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'off'
        targeting:
          if:
          - sem_ver:
            - var: app_version
            - '>='
            - 2.0.0
          - 'on'
          - 'off'
```

Los pesos enteros fraccionarios son relativos. El ejemplo divide el espacio de hash en una proporción 20/80; no garantiza exactamente el 20 % de los usuarios o solicitudes reales. La clave de la cubeta predeterminada combina la clave del indicador y `targetingKey`. Use una clave estable y no vacía, y no asigne la misma clave a todas las visitas anónimas. Las evaluaciones repetidas con la misma regla y clave son estables; cambiar los pesos, las claves o las implementaciones del evaluador puede cambiar las asignaciones.

El `defaultVariant` de un indicador cuando la selección de audiencia no produce resultado es distinto del valor predeterminado del autor de la llamada del SDK. En el proveedor flagd de Go probado, `DISABLED` devuelve el valor predeterminado del autor de la llamada sin error e informa el motivo `DISABLED`. Deshabilitar un indicador no necesariamente produce false. Diseñe un interruptor de emergencia para seleccionar una variante explícita de desactivación mientras el estado es `ENABLED`, y verifique los valores, los errores, los motivos y la propagación a los consumidores.

---

## Combinación de lanzamientos canary e indicadores de funcionalidad

Esta secuencia presupone que una versión v1 primaria está en buen estado e inicializada. Distinga la inicialización inicial de Canary del análisis de una revisión posterior de la carga de trabajo. Confirme que el estado inicial sea OFF mediante una evaluación real, incluida la selección de audiencia; que el valor predeterminado sea off no es suficiente.

Los indicadores de funcionalidad y los lanzamientos canary son estrategias complementarias. Los lanzamientos canary controlan el tráfico en el nivel de infraestructura (qué versión de Pod atiende una solicitud), mientras que los indicadores de funcionalidad controlan el comportamiento en el nivel de aplicación (qué ruta de código se ejecuta). La combinación de ambos ofrece el mayor nivel de seguridad para los lanzamientos.

### Arquitectura: Flagger + indicadores de funcionalidad

![La promoción y recuperación de la carga de trabajo son independientes de las decisiones de exposición y restauración de los indicadores de funcionalidad.](../.gitbook/assets/en-gitops-05-feature-flags-7.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-7.html)

Esta es una plantilla de integración con Istio para [Flagger](./04-flagger.md) 1.45. El controlador debe observar `flag-demo`, y ya deben existir el Deployment, Istio y las métricas de Prometheus. La imagen de la aplicación debe integrar realmente el SDK. `threshold: 5` es el límite acumulado de comprobaciones fallidas para un análisis, no una cantidad de éxitos requerida. Estas cifras ilustran políticas que se deben adaptar al SLO real.

Un `release_id` proporcionado por la aplicación y de confianza puede delimitar quién reúne los requisitos para usar el nuevo comportamiento. No confunda el rol canary de un Pod con el ID de lanzamiento de la aplicación. La promoción de la carga de trabajo no abre automáticamente el indicador de funcionalidad al 100 %; la ampliación del indicador y su restauración requieren aprobación, cambios de Git o automatización implementada por separado.

### Flujo de trabajo de Flagger + indicador de funcionalidad

El flujo de trabajo siguiente usa Flagger para gestionar el tráfico e indicadores de funcionalidad para un control detallado dentro de los Pods canary:

**Fase 1 -- Desplegar con el indicador desactivado**: Envíe v2 con una nueva funcionalidad detrás de un indicador (valor predeterminado: desactivado). Flagger comienza a dirigir un pequeño porcentaje del tráfico a v2.

**Fase 2 -- Habilitar una cohorte limitada**: Use atributos de confianza como `tier: internal` y el ID de lanzamiento previsto. Confirme la revisión real del consumidor y la exposición antes de ampliar.

**Fase 3 -- Ampliar la cohorte**: Cambie por separado los pesos aprobados del indicador y supervise los resultados de la aplicación junto con el análisis de la carga de trabajo.

**Fase 4 -- Separar las decisiones de promoción**: Flagger puede promover la carga de trabajo tras su análisis. Habilitar la funcionalidad para el 100 % es un cambio de configuración independiente con su propia validación.

Ejemplo de recurso Canary de Flagger:

```yaml
apiVersion: flagger.app/v1beta1
kind: Canary
metadata:
  name: order-service
  namespace: flag-demo
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-service
  progressDeadlineSeconds: 600
  service:
    port: 8080
    targetPort: 8080
  analysis:
    interval: 1m
    threshold: 5
    maxWeight: 50
    stepWeight: 10
    metrics:
    - name: request-success-rate
      thresholdRange:
        min: 99
      interval: 1m
    - name: request-duration
      thresholdRange:
        max: 500
      interval: 1m
```

La integración con el webhook requiere un receptor real, autenticación, gestión de reintentos y comprobaciones de revisión. Un hook `rollback` correcto solicita una reversión; no es una notificación posterior a la reversión. `post-rollout` puede ejecutarse en caso de éxito o de fallo, así que inspeccione el resultado. Las cadenas de metadatos son literales, no expresiones de plantilla de Go. Este ejemplo no instala ningún servicio externo de control de indicadores.

### Pruebas A/B con indicadores de funcionalidad

Una clave de selección estable y una regla sin cambios producen una asignación estable de variante. Añada esta CR a la fuente o combínela con el mapa de indicadores existente. Los pesos 34/33/33 no son cuotas que garanticen cantidades exactas de usuarios.

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: ab-test-checkout
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      checkout-variant:
        state: ENABLED
        variants:
          control: classic
          variant-a: streamlined
          variant-b: one-click
        defaultVariant: control
        targeting:
          fractional:
          - - control
            - 34
          - - variant-a
            - 33
          - - variant-b
            - 33
```

Use los detalles de evaluación de cadena para inspeccionar el valor, la variante y el error. Registre la exposición cuando la experiencia seleccionada se ofrezca realmente; una evaluación por sí sola no demuestra exposición ni conversión. Defina por separado los eventos de conversión, el tamaño de la muestra, la duración del experimento y las métricas de resultados. La asignación estable por hash no garantiza una experiencia idéntica en versiones antiguas y nuevas de la aplicación ni con conjuntos de reglas obsoletos.

### Patrón de lanzamiento oscuro

Un lanzamiento oscuro despliega nuevas funcionalidades en producción, pero solo las expone a usuarios internos o a una canalización de sombra. Los indicadores de funcionalidad facilitan este enfoque:

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: dark-launch-quote-v2
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      shadow-quote-v2:
        state: ENABLED
        variants:
          "on": true
          "off": false
        defaultVariant: "off"
        targeting:
          # Only enable for specific internal test accounts
          if:
            - in:
              - var: targetingKey
              - - "test-user-001"
                - "test-user-002"
                - "qa-bot-001"
            - "on"
            - "off"
```

La ejecución en sombra no debe realizar dos veces la operación de negocio. En particular, no llame a dos procesadores de pagos para un mismo pedido. Compare un cálculo de solo lectura o reproduzca entradas enmascaradas en un entorno aislado que no pueda cobrar, escribir registros de negocio ni enviar notificaciones. El autor de la llamada sigue recibiendo el resultado de la implementación existente.

Lo siguiente es un fragmento de integración: `calculateLegacyQuote`, `calculateCandidateQuote` y `compareQuotes` son funciones de la aplicación. Ambos calculadores deben carecer de efectos secundarios y respetar la cancelación del contexto. Este ejemplo síncrono puede añadir a la solicitud hasta el tiempo de espera del candidato; una implementación asíncrona necesita una cola acotada y su propio tiempo de espera.

```go
func quoteOrder(ctx context.Context, order Order,
    evalCtx openfeature.EvaluationContext) (Quote, error) {
    original, err := calculateLegacyQuote(ctx, order)
    if err != nil {
        return original, err
    }

    shadowEnabled, flagErr := client.BooleanValue(
        ctx, "shadow-quote-v2", false, evalCtx,
    )
    if flagErr == nil && shadowEnabled {
        shadowCtx, cancel := context.WithTimeout(ctx, 50*time.Millisecond)
        defer cancel()
        candidate, err := calculateCandidateQuote(shadowCtx, order)
        if err == nil {
            compareQuotes(original, candidate)
        }
    }
    return original, nil
}
```

### Lanzamiento automático basado en métricas

Las plantillas siguientes requieren la instrumentación de la aplicación y el PodMonitor que se muestran en [Observabilidad](#observability). La etiqueta `app` debe identificar el Deployment objetivo y excluir primary. Sustituya la URL de Prometheus por la dirección real del servicio. Las métricas de un servidor flagd compartido no pueden identificar de forma fiable los fallos de evaluación de un canary específico.

```yaml
apiVersion: flagger.app/v1beta1
kind: MetricTemplate
metadata:
  name: app-flag-errors
  namespace: flag-demo
spec:
  provider:
    type: prometheus
    address: http://prometheus.monitoring.svc:9090
  query: |-
    100 * (
      sum(rate(app_feature_flag_evaluations_total{namespace="{{ namespace }}",app="{{ target }}",flag_key="new-checkout",reason="ERROR"}[{{ interval }}]))
      or vector(0)
    ) / sum(rate(app_feature_flag_evaluations_total{namespace="{{ namespace }}",app="{{ target }}",flag_key="new-checkout"}[{{ interval }}]))
---
apiVersion: flagger.app/v1beta1
kind: MetricTemplate
metadata:
  name: app-flag-samples
  namespace: flag-demo
spec:
  provider:
    type: prometheus
    address: http://prometheus.monitoring.svc:9090
  query: sum(increase(app_feature_flag_evaluations_total{namespace="{{ namespace }}",app="{{
    target }}",flag_key="new-checkout"}[{{ interval }}]))
```

Añada estos elementos a la lista existente `spec.analysis.metrics` de Canary después de confirmar que las series existen. Estas políticas ilustrativas requieren al menos 100 evaluaciones del SDK en un minuto y un máximo de 1 % de errores; no cuentan usuarios únicos ni demuestran que el comportamiento de negocio sea correcto. Los resultados DISABLED/default requieren supervisión por separado.

```yaml
- name: app-flag-error-rate
  templateRef:
    name: app-flag-errors
  thresholdRange:
    max: 1
  interval: 1m
- name: app-flag-evaluation-count
  templateRef:
    name: app-flag-samples
  thresholdRange:
    min: 100
  interval: 1m
```

Un análisis correcto de Flagger solo permite promover la carga de trabajo. Los cambios en los indicadores de funcionalidad siguen siendo una decisión independiente. La falta de observaciones y NaN no se deben tratar como un resultado correcto.

---

## Integración con GitOps

### Indicadores de funcionalidad como código

Use los recursos verificados anteriormente: `product-flags.yaml` contiene el Namespace y FeatureFlag; `feature-source.yaml` contiene el FeatureFlagSource en modo de archivo; y `flagd.yaml` contiene el ServiceAccount y Flagd del servicio compartido. Instale primero Operator y cert-manager. Sustituya la URL del repositorio y configure la autenticación del repositorio cuando sea necesario.

```text
gitops-config/
├── base/feature-flags/
│   ├── kustomization.yaml
│   ├── product-flags.yaml
│   ├── feature-source.yaml
│   └── flagd.yaml
├── overlays/dev/feature-flags/kustomization.yaml
├── overlays/production/feature-flags/kustomization.yaml
├── validate-flags.py
└── .github/workflows/feature-flags.yml
```

`base/feature-flags/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
- product-flags.yaml
- feature-source.yaml
- flagd.yaml
```

### Sustituciones específicas del entorno con Kustomize

Estos son **parches dentro de una Kustomization**, no FeatureFlag incompletos para aplicar directamente. Para habilitar a todos los usuarios de desarrollo, elimine la regla de selección de audiencia existente y establezca también la variante predeterminada en on. La selección de audiencia puede prevalecer sobre un valor predeterminado modificado. Los otros tres indicadores permanecen intactos.

`overlays/dev/feature-flags/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
- ../../../base/feature-flags
patches:
- target:
    group: core.openfeature.dev
    version: v1beta1
    kind: FeatureFlag
    name: product-flags
  patch: |
    - op: remove
      path: /spec/flagSpec/flags/new-checkout/targeting
    - op: replace
      path: /spec/flagSpec/flags/new-checkout/defaultVariant
      value: 'on'
```

`overlays/production/feature-flags/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
- ../../../base/feature-flags
patches:
- target:
    group: core.openfeature.dev
    version: v1beta1
    kind: FeatureFlag
    name: product-flags
  patch: |
    - op: replace
      path: /spec/flagSpec/flags/new-checkout/targeting
      value:
        if:
        - ==:
          - var: tier
          - internal
        - 'on'
        - fractional:
          - - 'on'
            - 5
          - - 'off'
            - 95
```

Renderice ambas configuraciones con Kustomize 5.8.3 y revise la salida completa antes del despliegue.

```bash
kustomize build overlays/dev/feature-flags
kustomize build overlays/production/feature-flags
```

### Despliegue de la CR FeatureFlag con ArgoCD

El AppProject `platform` existente debe permitir el repositorio real, el destino `flag-demo` y los tipos de recurso Namespace, ServiceAccount y OpenFeature que aparecen en esta ruta. Una sincronización correcta no demuestra que el Deployment creado por Operator ni todos los SDK hayan consumido las definiciones de indicadores más recientes.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: feature-flags
  namespace: argocd
spec:
  project: platform
  source:
    repoURL: https://github.com/YOUR_ORG/gitops-config.git
    targetRevision: main
    path: overlays/production/feature-flags
  destination:
    server: https://kubernetes.default.svc
    namespace: flag-demo
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    retry:
      limit: 3
      backoff:
        duration: 5s
        factor: 2
        maxDuration: 1m
```

### Despliegue de la CR FeatureFlag con Flux

Se supone que la instalación de Operator ya existe, así que no se hace referencia mediante `dependsOn` a una Kustomization inexistente. Si Flux también gestiona Operator, use el nombre real de su dependencia. La comprobación de estado observa la preparación inicial del Deployment `flagd` creado por Operator; no demuestra continuamente que los indicadores estén actualizados.

```yaml
apiVersion: source.toolkit.fluxcd.io/v1
kind: GitRepository
metadata:
  name: feature-flags
  namespace: flux-system
spec:
  interval: 1m
  url: https://github.com/YOUR_ORG/gitops-config.git
  ref:
    branch: main
---
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: feature-flags-production
  namespace: flux-system
spec:
  interval: 5m
  sourceRef:
    kind: GitRepository
    name: feature-flags
  path: ./overlays/production/feature-flags
  prune: true
  timeout: 3m
  healthChecks:
  - apiVersion: apps/v1
    kind: Deployment
    name: flagd
    namespace: flag-demo
```

### Flujo de trabajo de cambios de indicadores basado en PR

![PR, comprobaciones de renderizado/esquema/políticas, revisión, reconciliación y verificación de consumidores; las notificaciones se configuran por separado.](../.gitbook/assets/en-gitops-05-feature-flags-8.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-8.html)

El archivo siguiente, `.github/workflows/feature-flags.yml`, valida las definiciones renderizadas. Fija las herramientas y los esquemas, y verifica las sumas de comprobación. No usa acceso al clúster, secretos ni permisos para escribir comentarios en PR. Configure CODEOWNERS y las revisiones obligatorias por separado mediante la protección del repositorio.

```yaml
name: Validate Feature Flags
'on':
  pull_request:
    paths:
    - base/feature-flags/**
    - overlays/**/feature-flags/**
    - validate-flags.py
    - .github/workflows/feature-flags.yml
permissions:
  contents: read
jobs:
  validate:
    runs-on: ubuntu-24.04
    steps:
    - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
    - uses: actions/setup-python@ece7cb06caefa5fff74198d8649806c4678c61a1
      with:
        python-version: '3.12'
    - name: Install pinned tools and schemas
      run: |
        curl -fsSL https://github.com/kubernetes-sigs/kustomize/releases/download/kustomize%2Fv5.8.3/kustomize_v5.8.3_linux_amd64.tar.gz -o kustomize.tgz
        echo 'cb9e31198d3f63b44848bd0afc4c8efc56e6cfef9c93a4a39a211940e6decd61  kustomize.tgz' | sha256sum --check
        tar -xzf kustomize.tgz kustomize
        mkdir -p .flag-schemas rendered
        curl -fsSL https://raw.githubusercontent.com/open-feature/flagd-schemas/58d732724359b272001ee6a5b8b7a96c549397e4/json/flags.json -o .flag-schemas/flags.json
        curl -fsSL https://raw.githubusercontent.com/open-feature/flagd-schemas/58d732724359b272001ee6a5b8b7a96c549397e4/json/targeting.json -o .flag-schemas/targeting.json
        echo 'a9b065cc3e140d10a5e139a3f2bbd2f24d4fe8a728ce824a5f2a1231ed60680b  .flag-schemas/flags.json' | sha256sum --check
        echo 'fb94d3d24f0edab22b28d1895ee045c698eed0ff8d4c151c791a92a07738a605  .flag-schemas/targeting.json' | sha256sum --check
        python -m pip install PyYAML==6.0.3 jsonschema==4.26.0
    - name: Validate rendered definitions
      run: |
        for environment in dev production; do
          ./kustomize build "overlays/${environment}/feature-flags" > "rendered/${environment}.yaml"
        done
        python validate-flags.py rendered .flag-schemas
```

Guarde este archivo completo `validate-flags.py` en la raíz del repositorio. Rechaza claves YAML duplicadas, variantes predeterminadas ausentes, definiciones con formato incorrecto y un conjunto vacío de recursos comprobados. El uso de kebab-case es una política del equipo de este ejemplo, no un requisito general de OpenFeature. Esto no sustituye la admisión de Kubernetes/CEL, las comprobaciones de referencias ni las pruebas de intención de negocio. Añada evaluaciones del SDK para contextos representativos y verifique los consumidores después del despliegue.

```python
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

import jsonschema
import yaml
from referencing import Registry, Resource


class UniqueKeys(yaml.SafeLoader):
    pass


def unique_mapping(loader, node, deep=False):
    loader.flatten_mapping(node)
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise ValueError(f"duplicate YAML key: {key}")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueKeys.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)
rendered, schema_dir = map(Path, sys.argv[1:3])
registry, schemas = Registry(), {}
for name in ("flags.json", "targeting.json"):
    uri = f"https://flagd.dev/schema/v0/{name}"
    schema = json.loads((schema_dir / name).read_text())
    schema["$id"] = uri

    def normalize_refs(value):
        if isinstance(value, dict):
            for key, item in list(value.items()):
                if key == "$ref" and isinstance(item, str) and not item.startswith("#"):
                    value[key] = urljoin(uri, item)
                else:
                    normalize_refs(item)
        elif isinstance(value, list):
            for item in value:
                normalize_refs(item)

    normalize_refs(schema)
    schemas[name] = schema
    registry = registry.with_resource(uri, Resource.from_contents(schema))
validator = jsonschema.Draft7Validator(schemas["flags.json"], registry=registry)
checked = 0
for path in sorted(rendered.glob("*.yaml")):
    for resource in yaml.load_all(path.read_text(), Loader=UniqueKeys):
        if not isinstance(resource, dict) or resource.get("kind") != "FeatureFlag":
            continue
        definition = resource["spec"]["flagSpec"]
        validator.validate(definition)
        for key, flag in definition["flags"].items():
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
                raise ValueError(f"example naming policy failed: {key}")
            if flag["defaultVariant"] not in flag["variants"]:
                raise ValueError(f"default variant missing: {key}")
        checked += 1
if checked == 0:
    raise ValueError("no rendered FeatureFlag resources were checked")
print(f"validated {checked} rendered FeatureFlag resources")
```
---

## Observabilidad

### Métricas de evaluación de indicadores (Prometheus)

Estos nombres se verificaron mediante solicitudes sintéticas al exportador Prometheus predeterminado de flagd 0.16.3 en el puerto 8014, `/metrics`. No mezcle la nomenclatura de OTLP con la de Prometheus.

| Métrica | Significado y límite |
|--------|-------------------|
| `feature_flag_flagd_impression_total` | Evaluaciones correctas de indicador/variante; no es el denominador de todos los errores |
| `feature_flag_flagd_result_reason_total` | Motivos de evaluación, incluidos los errores; las muestras de error pueden omitir `feature_flag_key` |
| `http_server_request_duration_seconds` | Histograma de procesamiento HTTP, no latencia de extremo a extremo para todos los SDK y transportes |

En la prueba, un indicador inexistente devolvió HTTP 404, pero la etiqueta de estado de duración HTTP registró 200. En esta versión, no use esa etiqueta para decidir si la evaluación de indicadores fue correcta. La información de variantes correctas y los motivos de error pueden aparecer en contadores distintos.

El Service Flagd compartido usa `app: flagd` y un puerto de Service llamado `metrics`. Prometheus Operator debe estar ya instalado, y sus selectores de etiquetas de versión y de espacio de nombres deben incluir este ServiceMonitor.

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: flagd
  namespace: flag-demo
  labels:
    release: prometheus
spec:
  selector:
    matchLabels:
      app: flagd
  namespaceSelector:
    matchNames:
    - flag-demo
  endpoints:
  - port: metrics
    path: /metrics
    interval: 15s
```

Para un PodMonitor de sidecar, inspeccione el Pod admitido y haga referencia a su puerto con nombre `management`. La cadena `"8014"` puede interpretarse como nombre de puerto, no como puerto numérico. Las evaluaciones del SDK en proceso no incrementan automáticamente los contadores de evaluación de un servidor flagd remoto.

### Métricas de evaluación de la aplicación

Este código se validó con el SDK de Go 1.18.0 y `github.com/prometheus/client_golang@v1.24.1`. Llame a través de este wrapper y exponga su registro mediante el servidor HTTP de la aplicación. Instalar un SDK o declarar contadores no instrumenta automáticamente las evaluaciones. No etiquete las métricas con ID de usuario ni valores de indicadores; controle el conjunto de claves de indicadores que usa la aplicación.

```go
package main

import (
    "context"
    "time"
    "github.com/open-feature/go-sdk/openfeature"
    "github.com/prometheus/client_golang/prometheus"
)

type FlagMetrics struct {
    evaluations *prometheus.CounterVec
    duration *prometheus.HistogramVec
}

func NewFlagMetrics(reg prometheus.Registerer) *FlagMetrics {
    m := &FlagMetrics{
        evaluations: prometheus.NewCounterVec(prometheus.CounterOpts{
            Name: "app_feature_flag_evaluations_total",
            Help: "SDK evaluations, including explicit fallback reasons.",
        }, []string{"flag_key", "variant", "reason"}),
        duration: prometheus.NewHistogramVec(prometheus.HistogramOpts{
            Name: "app_feature_flag_evaluation_duration_seconds",
            Help: "SDK evaluation duration including local or remote resolution.",
            Buckets: prometheus.DefBuckets,
        }, []string{"flag_key"}),
    }
    reg.MustRegister(m.evaluations, m.duration)
    return m
}

func (m *FlagMetrics) Boolean(ctx context.Context, client *openfeature.Client,
    key string, fallback bool, evaluation openfeature.EvaluationContext) (bool, error) {
    start := time.Now()
    result, err := client.BooleanValueDetails(ctx, key, fallback, evaluation)
    reason, variant := string(result.Reason), result.Variant
    if err != nil { reason = "ERROR" }
    if variant == "" { variant = "fallback" }
    m.evaluations.WithLabelValues(key, variant, reason).Inc()
    m.duration.WithLabelValues(key).Observe(time.Since(start).Seconds())
    return result.Value, err
}
```

Conecte el siguiente fragmento a la inicialización y la evaluación de la aplicación. `promhttp` forma parte del mismo módulo cliente de Prometheus. El ciclo de vida existente de la aplicación es responsable del servidor HTTP.

```go
registry := prometheus.NewRegistry()
flagMetrics := NewFlagMetrics(registry)
http.Handle("/metrics", promhttp.HandlerFor(registry, promhttp.HandlerOpts{}))
value, err := flagMetrics.Boolean(ctx, client, "new-checkout", false, evaluation)
```

Haga seguimiento por separado de los resultados correctos, ERROR y DISABLED. DISABLED puede usar el valor predeterminado del autor de la llamada del SDK sin error. El histograma mide la duración de la llamada al SDK, no la solicitud completa del usuario.

Este PodMonitor supone que la aplicación expone métricas en un puerto llamado `http`. Copia la etiqueta `app` del Pod para distinguir el objetivo de Flagger de primary. Confirme las etiquetas `namespace` y `app` en las series reales de Prometheus antes de usar las consultas.

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: order-service-flags
  namespace: flag-demo
  labels:
    release: prometheus
spec:
  namespaceSelector:
    matchNames:
    - flag-demo
  selector:
    matchExpressions:
    - key: app
      operator: In
      values:
      - order-service
      - order-service-primary
  podTargetLabels:
  - app
  podMetricsEndpoints:
  - port: http
    path: /metrics
    interval: 15s
```

### Panel de Grafana

Cree paneles a partir de estas consultas y configure el intervalo de tiempo, las unidades y las fuentes de datos. La tasa de errores de un servidor flagd compartido no es la tasa de errores de una aplicación canary específica. Exporte un panel verificado en Grafana para aprovisionarlo. No use el contenedor `{"dashboard": ...}` de una solicitud de API como si fuera el archivo del panel.

Tasa de errores de evaluación de todo el servidor (%):

```promql
100 * (
  sum(rate(feature_flag_flagd_result_reason_total{namespace="flag-demo",feature_flag_reason="ERROR"}[5m]))
  or vector(0)
) / sum(rate(feature_flag_flagd_result_reason_total{namespace="flag-demo"}[5m]))
```

Proporción de variantes entre las evaluaciones correctas (%), distinta de la exposición/conversión:

```promql
100 * sum by (feature_flag_result_variant) (
  rate(feature_flag_flagd_impression_total{namespace="flag-demo",feature_flag_key="new-checkout"}[5m])
) / scalar(sum(rate(feature_flag_flagd_impression_total{namespace="flag-demo",feature_flag_key="new-checkout"}[5m])))
```

Tasa de errores de indicadores del objetivo de la aplicación (%):

```promql
100 * (
  sum(rate(app_feature_flag_evaluations_total{namespace="flag-demo",app="order-service",flag_key="new-checkout",reason="ERROR"}[5m]))
  or vector(0)
) / sum(rate(app_feature_flag_evaluations_total{namespace="flag-demo",app="order-service",flag_key="new-checkout"}[5m]))
```

P99 de evaluación del SDK de la aplicación (segundos):

```promql
histogram_quantile(0.99, sum by (le) (
  rate(app_feature_flag_evaluation_duration_seconds_bucket{namespace="flag-demo",app="order-service",flag_key="new-checkout"}[5m])
))
```

La falta de observaciones o las evaluaciones con valor cero pueden producir un resultado vacío o NaN. No lo convierta en una tasa de errores saludable del 0 %. Las decisiones de despliegue también requieren muestras suficientes, exposición real y resultados de negocio.

### Seguimiento del historial de cambios

La identidad del autor de Git, del actor de la API de Kubernetes y del reconciliador de ArgoCD/Flux puede ser distinta. Correlacione el historial de Git, las revisiones desplegadas y los registros de auditoría de la API. No suponga que siempre se emite el evento no documentado `FlagConfigurationUpdated`.

```bash
kubectl get events -n flag-demo --sort-by='.metadata.creationTimestamp'
```

Los eventos de Kubernetes son señales operativas de corta duración, no un registro de auditoría duradero. `/readyz` también sigue devolviendo 200 después de que todas las fuentes se hayan sincronizado una vez; no demuestra que sigan actualizadas. Verifique por separado las revisiones de metadatos, las respuestas reales del SDK y el estado de las fuentes y los proveedores.

### Registro de auditoría

Un archivo de política de auditoría de Kubernetes autogestionado configura el servidor de API; no es un recurso normal que se deba aplicar. En EKS, use el registro de auditoría del plano de control compatible. Elija la retención y el acceso de acuerdo con la política del equipo. `evaluator: json` o `logFormat: json` no garantiza un registro de cada evaluación.

Use los servicios, disparadores y plantillas validados en [notificaciones de ArgoCD](./argocd/08-notifications.md). No sobrescriba un ConfigMap de notificaciones existente con un ejemplo abreviado independiente.

---

## Prácticas recomendadas para producción

### Gestión del ciclo de vida de los indicadores

Asigne propietarios y fechas de revisión a los indicadores de lanzamiento y experimentación, y distíngalos de los interruptores operativos de larga duración. Compruebe todas las versiones de la aplicación, los demás consumidores y el período de reversión antes de eliminar ramas y definiciones. No elimine una definición mientras el código siga dependiendo de esa clave.

![Los indicadores temporales de lanzamiento se retiran después de comprobar los consumidores y el período de reversión, conservando el comportamiento final elegido.](../.gitbook/assets/en-gitops-05-feature-flags-9.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-05-feature-flags-9.html)

### Prevención de la deuda técnica

Este es un **fragmento de metadatos para añadir a un FeatureFlag existente**. Si una CR contiene varios indicadores, estas anotaciones se aplican al recurso completo. La fecha de revisión es una política del equipo; Operator no elimina ni deshabilita automáticamente los indicadores en esa fecha.

```yaml
metadata:
  annotations:
    example.com/owner: checkout-team
    example.com/review-on: "2026-12-31"
```

Este CronJob de solo lectura informa sobre los recursos cuya revisión vence hoy o antes, según UTC, y las fechas no válidas. Solo puede enumerar FeatureFlag de su espacio de nombres y respeta la paginación. El token de la cuenta de servicio autentica la solicitud a la API. No modifica ni elimina indicadores, y que un Job termine correctamente no demuestra que se hayan completado las revisiones. El registro y las alertas se gestionan por separado.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: flag-review
  namespace: flag-demo
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: flag-review
  namespace: flag-demo
rules:
- apiGroups:
  - core.openfeature.dev
  resources:
  - featureflags
  verbs:
  - list
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: flag-review
  namespace: flag-demo
subjects:
- kind: ServiceAccount
  name: flag-review
  namespace: flag-demo
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: flag-review
---
apiVersion: batch/v1
kind: CronJob
metadata:
  name: flag-review
  namespace: flag-demo
spec:
  schedule: 0 9 * * 1
  timeZone: Etc/UTC
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 1
  failedJobsHistoryLimit: 1
  jobTemplate:
    spec:
      backoffLimit: 1
      activeDeadlineSeconds: 60
      template:
        spec:
          serviceAccountName: flag-review
          restartPolicy: Never
          securityContext:
            runAsNonRoot: true
            runAsUser: 65532
            seccompProfile:
              type: RuntimeDefault
          containers:
          - name: review
            image: python:3.12.13-slim@sha256:229a2c5bfa27522db7815ea81f9bed70af17ccb9de9fc7ad142b1877b5830d36
            command:
            - python
            - -I
            - -B
            - -c
            - |
              import datetime
              import json
              import re
              import ssl
              import urllib.parse
              import urllib.request
              from pathlib import Path

              ANNOTATION = "example.com/review-on"


              def review_dates(items, today):
                  results = []
                  for item in items:
                      metadata = item.get("metadata", {})
                      value = metadata.get("annotations", {}).get(ANNOTATION)
                      if value is None:
                          continue
                      identity = {"namespace": metadata.get("namespace"), "name": metadata.get("name")}
                      try:
                          if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                              raise ValueError("expected YYYY-MM-DD")
                          due = datetime.date.fromisoformat(value)
                      except (ValueError, TypeError):
                          results.append({**identity, "status": "invalid-review-date"})
                          continue
                      if due <= today:
                          results.append({**identity, "status": "review-due", "reviewOn": due.isoformat()})
                  return results


              def fetch_flags(namespace, token, tls_context, open_url=urllib.request.urlopen):
                  endpoint = (
                      "https://kubernetes.default.svc/apis/core.openfeature.dev/v1beta1/namespaces/"
                      + urllib.parse.quote(namespace, safe="") + "/featureflags"
                  )
                  items, cursor = [], ""
                  while True:
                      query = urllib.parse.urlencode({"limit": 500, "continue": cursor})
                      request = urllib.request.Request(endpoint + "?" + query, headers={
                          "Authorization": "Bearer " + token, "Accept": "application/json"
                      })
                      with open_url(request, context=tls_context, timeout=10) as response:
                          page = json.load(response)
                      items.extend(page.get("items", []))
                      cursor = page.get("metadata", {}).get("continue", "")
                      if not cursor:
                          return items


              if __name__ == "__main__":
                  service_account = Path("/var/run/secrets/kubernetes.io/serviceaccount")
                  namespace = (service_account / "namespace").read_text().strip()
                  token = (service_account / "token").read_text().strip()
                  tls_context = ssl.create_default_context(cafile=str(service_account / "ca.crt"))
                  today = datetime.datetime.now(datetime.timezone.utc).date()
                  for result in review_dates(fetch_flags(namespace, token, tls_context), today):
                      print(json.dumps(result))
            resources:
              requests:
                cpu: 50m
                memory: 64Mi
              limits:
                cpu: 200m
                memory: 128Mi
            securityContext:
              allowPrivilegeEscalation: false
              readOnlyRootFilesystem: true
              capabilities:
                drop:
                - ALL
        metadata:
          annotations:
            sidecar.istio.io/inject: 'false'
```

### Interruptor de emergencia

Diseñe los interruptores para que seleccionen un valor booleano explícito. Este ejemplo permanece en `ENABLED` y cambia `defaultVariant` entre on/off sin selección de audiencia. `DISABLED` puede devolver el valor predeterminado del autor de la llamada del SDK, así que no sirve para garantizar false.

```yaml
apiVersion: core.openfeature.dev/v1beta1
kind: FeatureFlag
metadata:
  name: kill-switches
  namespace: flag-demo
spec:
  flagSpec:
    flags:
      external-payment-enabled:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'on'
      recommendation-enabled:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'on'
      notification-enabled:
        state: ENABLED
        variants:
          'on': true
          'off': false
        defaultVariant: 'on'
```

Haga referencia a esta CR adicional en FeatureFlagSource o combine sus indicadores con el mapa existente. Antes de hacer un cambio manual, coordine la propiedad de GitOps y la autorreparación de ese recurso, y prepare la actualización correspondiente en Git. No suspenda globalmente aplicaciones que no estén relacionadas.

Este script de Bash/jq rechaza las acciones no válidas, los indicadores con selección de audiencia y las variantes booleanas incorrectas. Una prueba de resourceVersion en la misma solicitud JSON Patch evita sobrescribir un cambio concurrente. En caso de conflicto, vuelva a leer el estado y confirme el cambio previsto.

```bash
#!/usr/bin/env bash
set -euo pipefail
FLAG_NAME="${1:?usage: emergency-kill-switch.sh FLAG on|off}"
FLAG_ACTION="${2:?usage: emergency-kill-switch.sh FLAG on|off}"
case "$FLAG_ACTION" in on|off) ;; *) echo 'action must be on or off' >&2; exit 2 ;; esac
[[ "$FLAG_NAME" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]] || { echo 'invalid flag name' >&2; exit 2; }
FLAG_OBJECT_JSON="$(kubectl get featureflag kill-switches -n flag-demo -o json)"
jq -e --arg flag "$FLAG_NAME" '
  .spec.flagSpec.flags[$flag] as $f |
  ($f != null) and ($f.state == "ENABLED") and
  ($f.variants.on == true) and ($f.variants.off == false) and
  (($f | has("targeting")) | not)
' <<< "$FLAG_OBJECT_JSON" >/dev/null || { echo 'expected an ENABLED boolean kill switch without targeting' >&2; exit 2; }
FLAG_RESOURCE_VERSION="$(jq -er '.metadata.resourceVersion' <<< "$FLAG_OBJECT_JSON")"
FLAG_PATCH="$(jq -nc --arg version "$FLAG_RESOURCE_VERSION" --arg flag "$FLAG_NAME" --arg action "$FLAG_ACTION" '
  [ {op:"test", path:"/metadata/resourceVersion", value:$version},
    {op:"replace", path:("/spec/flagSpec/flags/" + $flag + "/defaultVariant"), value:$action} ]
')"
kubectl patch featureflag kill-switches -n flag-demo --type=json -p "$FLAG_PATCH"
echo 'Configuration updated; verify GitOps reconciliation and actual consumer behavior.'
```

Una respuesta correcta de Kubernetes demuestra que se actualizó la configuración. Verifique también el comportamiento y la revisión de los consumidores: la sincronización y las cachés pueden retrasarse, y algunos proveedores conservan reglas anteriores. Un cambio de indicador y una reversión de carga de trabajo no forman automáticamente una única transacción.

### Estrategias de lanzamiento gradual

Elija la audiencia, el período de observación y los criterios de promoción según el SLO y el tamaño de la muestra. La siguiente secuencia es un ejemplo, no un requisito universal de tiempos o porcentajes.

| Etapa | Comprobaciones principales |
|-------|-------------|
| Audiencia interna | Comportamiento, compatibilidad, disponibilidad del SDK y política de valores predeterminados |
| Cohorte limitada | Errores, latencia, exposición real y conversión |
| Ampliación | Muestras suficientes, capacidad y resultados de negocio |
| Audiencia completa | Propagación real del indicador y de la carga de trabajo, y plan de reversión |
| Limpieza | Consumidores restantes y período de reversión antes de eliminar código/definiciones |

Cambie los pesos mediante la ruta de Kustomize/Git validada. La asignación por hash no equivale a un porcentaje exacto de tráfico, y los recuentos de evaluaciones no son recuentos de usuarios únicos.

### Minimización del impacto en el rendimiento

- Mida la latencia RPC/en proceso, la CPU, la memoria y el retraso de sincronización en el entorno real. No hay una garantía universal de 20 MB de memoria ni de 5 ms de latencia.
- Use el comportamiento documentado de almacenamiento en caché e invalidación del proveedor. Reutilice los resultados dentro de una solicitud cuando el contexto no cambie. Una caché de larga duración indexada solo por indicador e ID de usuario puede pasar por alto otros atributos, actualizaciones de reglas, cambios de proveedor y valores alternativos.
- La evaluación en proceso usa reglas locales. Que una desconexión conserve reglas antiguas o devuelva errores/valores predeterminados depende del estado y la configuración del proveedor; verifique que los indicadores estén actualizados.
- Establezca plazos límite y políticas de valores predeterminados de la aplicación. Observe DISABLED/DEFAULT y otros motivos, además de los errores. La preparación inicial no demuestra que las reglas estén actualizadas.
- La evaluación por lotes y las optimizaciones de red son capacidades de productos/proveedores, no una API de SDK de OpenFeature compatible universalmente.

---

## Referencias

### Documentación oficial

- [Definiciones y selección de audiencia de flagd](https://flagd.dev/reference/flag-definitions/)
- [Supervisión y preparación inicial de flagd](https://flagd.dev/reference/monitoring/)
- [Configuración y CRD de Operator 0.9.4](https://github.com/open-feature/open-feature-operator/tree/v0.9.4/docs)

- [Especificación de OpenFeature](https://openfeature.dev/specification/)
- [Documentación del SDK de OpenFeature](https://openfeature.dev/docs/reference/intro/)
- [Documentación de flagd](https://flagd.dev/)
- [OpenFeature Operator](https://github.com/open-feature/open-feature-operator)
- [Proyecto OpenFeature de la CNCF](https://www.cncf.io/projects/openfeature/)

### Documentación de proveedores

- [Proveedor flagd (Go)](https://github.com/open-feature/go-sdk-contrib/tree/main/providers/flagd)
- [Proveedor flagd (Java)](https://github.com/open-feature/java-sdk-contrib/tree/main/providers/flagd)
- [Proveedor flagd (Python)](https://github.com/open-feature/python-sdk-contrib/tree/main/providers/openfeature-provider-flagd)
- [Proveedor flagd (Node.js)](https://github.com/open-feature/js-sdk-contrib/tree/main/libs/providers/flagd)
- [Proveedores OpenFeature de LaunchDarkly](https://launchdarkly.com/docs/sdk/openfeature)
- [Proveedores OpenFeature de Flagsmith](https://docs.flagsmith.com/integrating-with-flagsmith/openfeature)

### Documentación interna relacionada

- [Descripción general de GitOps](./README.md) -- Principios de GitOps y selección de herramientas
- [ArgoCD](./argocd/README.md) -- Instalación de ArgoCD, aplicaciones y estrategias de sincronización
- [FluxCD](./02-fluxcd.md) -- Controladores de FluxCD y automatización de imágenes
- [Gestión del tráfico con ArgoCD](./argocd/05-traffic-management.md) -- Argo Rollouts y entrega progresiva
- [División del tráfico con Istio](../service-mesh/istio/traffic-management/04-traffic-splitting.md) -- Gestión del tráfico de la malla de servicios
- [Prometheus](../observability/metrics/01-prometheus.md) -- Recopilación de métricas y alertas
- [Grafana](../observability/grafana/README.md) -- Creación y visualización de paneles

### Recursos de la comunidad

- [Organización de OpenFeature en GitHub](https://github.com/open-feature)
- [Ecosistema de OpenFeature](https://openfeature.dev/ecosystem/) -- Lista completa de proveedores, hooks e integraciones
- [Prácticas recomendadas para indicadores de funcionalidad (Martin Fowler)](https://martinfowler.com/articles/feature-toggles.html)
