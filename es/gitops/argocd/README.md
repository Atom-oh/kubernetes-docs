# ArgoCD

> **Base de revisión**: Argo CD 3.5.2, Argo Rollouts 1.10.0; los manifiestos de Argo CD se actualizaron a la versión de parche 3.5.5 tras revisar las notas de la versión (no se volvieron a ejecutar los ejemplos)
> **Última actualización**: 14 de diciembre de 2026

## Tabla de contenido
- [¿Qué es ArgoCD?](#what-is-argocd)
- [Beneficios clave](#key-benefits)
- [Descripción general de la arquitectura](#architecture-overview)
- [Conceptos básicos](#core-concepts)
- [Navegación por las guías complementarias](#sub-guide-navigation)
- [Inicio rápido](#quick-start)
- [Compatibilidad de versiones](#version-compatibility)

## ¿Qué es ArgoCD?

ArgoCD es una herramienta declarativa de entrega continua basada en GitOps para Kubernetes. Automatiza el despliegue de aplicaciones en clústeres de Kubernetes al sincronizar el estado deseado definido en repositorios Git con el estado real del clúster.

Argo CD forma parte del proyecto Argo de la CNCF, que se graduó. La adopción por sí sola no demuestra que sea adecuado para un requisito concreto de seguridad o disponibilidad.

![Diagrama de arquitectura que muestra el plano de control de ArgoCD obteniendo manifiestos de fuentes Git, Helm y OCI a través de su Repo Server, mientras el Application Controller reconcilia y sincroniza esos manifiestos con los clústeres de Kubernetes administrados. Los usuarios acceden al API Server mediante la interfaz web, la CLI o la API gRPC.](../../.gitbook/assets/en-gitops-argocd-overview-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-overview-0.html)

## Beneficios clave

### Nativo de GitOps

- **Git como única fuente de verdad**: todas las configuraciones de las aplicaciones se almacenan en Git
- **Despliegues declarativos**: define el estado deseado y ArgoCD se encarga del resto
- **Registro de auditoría**: historial completo de todos los cambios mediante commits de Git
- **Reversión**: vuelve a desplegar revisiones de configuración conservadas; la recuperación de bases de datos y estados externos se gestiona por separado

### Administración de varios clústeres

- **Control centralizado**: administra cientos de clústeres desde una sola instancia de ArgoCD
- **ApplicationSet**: despliegues en varios clústeres basados en plantillas
- **Generador de clústeres**: selección dinámica de clústeres según sus etiquetas

### Preparado para empresas

- **RBAC**: control de acceso basado en roles con permisos detallados
- **Integración con SSO**: OIDC directo o conectores de Dex compatibles con otros proveedores de identidad
- **Multiinquilinato**: aislamiento basado en proyectos
- **Alta disponibilidad**: despliegue de alta disponibilidad preparado para producción

### Experiencia del desarrollador

- **Interfaz web**: administración visual y supervisión de aplicaciones
- **CLI**: interfaz de línea de comandos con todas las funciones
- **Notificaciones**: integraciones con Slack, Teams, correo electrónico y webhook
- **Supervisión del estado**: comprobaciones de estado integradas y personalizadas

## Descripción general de la arquitectura

### Componentes principales

| Componente | Descripción | Réplicas (HA) |
|-----------|-------------|---------------|
| **API Server** | Gestiona todas las solicitudes de API, la autenticación y RBAC | 2+ |
| **Repository Server** | Clona repositorios, genera manifiestos y almacena resultados en caché | 2+ |
| **Application Controller** | Supervisa las aplicaciones y reconcilia el estado | 2+ (fragmentado) |
| **Redis** | Capa de caché para Repo Server y el controlador | 3 (HA) |
| **Dex** | Intermediario de identidad opcional; no es seguro escalar el almacenamiento en memoria incluido simplemente agregando réplicas | 1 en el paquete estándar |
| **Notification Controller** | Envía notificaciones sobre eventos | 1+ |
| **ApplicationSet Controller** | Administra los recursos ApplicationSet | 1+ |

### Flujo de datos

![Diagrama de secuencia que muestra cómo un usuario crea una aplicación de ArgoCD a través del API Server, que genera manifiestos mediante Repo Server. A continuación, el Application Controller compara repetidamente el estado deseado y el real con Kubernetes y aplica cambios cuando detecta divergencias, mediante un ciclo de reconciliación.](../../.gitbook/assets/en-gitops-argocd-overview-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-overview-1.html)

## Conceptos básicos

### Application

El CRD Application es el recurso principal de ArgoCD. Define:
- **Origen**: de dónde obtener los manifiestos (repositorio Git, Helm chart, OCI)
- **Destino**: dónde realizar el despliegue (clúster y espacio de nombres)
- **Política de sincronización**: cómo gestionar la sincronización

### Project

Los proyectos permiten agrupar recursos de forma lógica y controlar el acceso:
- Restringir los repositorios que se pueden usar
- Limitar los clústeres de destino y los espacios de nombres
- Definir los recursos permitidos o denegados

### ApplicationSet

ApplicationSet permite administrar varias aplicaciones desde una única definición mediante generadores:
- **Generador de listas**: lista estática de valores
- **Generador de clústeres**: clústeres registrados como destinos
- **Generador Git**: examina directorios y archivos del repositorio
- **Matriz/Combinación**: combina varios generadores

### Sincronización

La sincronización hace que el estado del clúster coincida con el estado deseado:
- **Sincronización manual**: iniciada por el usuario
- **Sincronización automática**: automática cuando hay cambios en Git
- **Autorreparación**: corrige automáticamente las divergencias
- **Poda**: elimina los recursos huérfanos

## Navegación por las guías complementarias

| Guía | Descripción |
|-------|-------------|
| [Instalación](01-installation.md) | Métodos de instalación, configuración de la CLI, configuración de HA e integración con EKS |
| [Aplicaciones](02-applications.md) | CRD Application, tipos de origen, comprobaciones de estado, hooks y patrón App of Apps |
| [Estrategias de sincronización](03-sync-strategies.md) | Políticas de sincronización, waves, ventanas, comparación de diferencias y configuración de reintentos |
| [ApplicationSets](04-applicationsets.md) | Todos los generadores, creación de plantillas, sincronización progresiva y patrones para varios clústeres |
| [Administración del tráfico](05-traffic-management.md) | Argo Rollouts, blue-green, canary, análisis e integración con ingress |
| [Proyectos y RBAC](06-projects-rbac.md) | AppProject, políticas RBAC, multiinquilinato y tokens JWT |
| [Seguridad](07-security.md) | Integración con SSO, administración de secretos, TLS y registro de auditoría |
| [Notificaciones](08-notifications.md) | Servicios de notificación, activadores, plantillas y suscripciones |
| [Prácticas recomendadas](09-best-practices.md) | Patrones de repositorio, optimización del rendimiento, resolución de problemas y consejos para EKS |
| [Análisis detallado de los experimentos de Rollouts](10-rollouts-experiment.md) | CRD Experiment, validación de ReplicaSet efímeros y veredictos de AnalysisRun |

## Inicio rápido

### 1. Instalar ArgoCD

Este es un ejemplo de evaluación autoadministrada y sin alta disponibilidad. Prepara un clúster compatible, permisos para CRD/RBAC y un espacio de nombres dedicado y vacío; consulta la [guía de instalación](01-installation.md) para tomar decisiones sobre HA, autenticación y actualizaciones en producción.

```bash
# Create namespace
kubectl create namespace argocd

# Install ArgoCD
kubectl apply --server-side -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.5/manifests/install.yaml

# Wait for pods to be ready
kubectl wait --for=condition=Ready pods --all -n argocd --timeout=300s
```

### 2. Acceder a la interfaz de usuario

```bash
# Port forward to access locally
kubectl port-forward svc/argocd-server -n argocd 8080:443
```

### 3. Obtener la contraseña inicial

```bash
# Retrieve the initial admin password
kubectl -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath="{.data.password}" | base64 -d && echo
```

### 4. Iniciar sesión mediante la CLI

Instala la CLI que corresponda al sistema operativo y a la arquitectura, y verifica las sumas de comprobación de la versión como se indica en la [guía de instalación](01-installation.md). Mantén el reenvío de puertos activo en otra terminal.

```bash
# Install CLI (macOS)
brew install argocd

# Login
argocd login localhost:8080

# Change the bootstrap password
argocd account update-password
kubectl -n argocd delete secret argocd-initial-admin-secret
```

### 5. Desplegar tu primera aplicación

```bash
# Create application via CLI
argocd app create guestbook \
  --repo https://github.com/argoproj/argocd-example-apps.git \
  --path guestbook \
  --dest-server https://kubernetes.default.svc \
  --dest-namespace default

# Sync the application
argocd app sync guestbook
```

O de forma declarativa:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: guestbook
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/argoproj/argocd-example-apps.git
    targetRevision: HEAD
    path: guestbook
  destination:
    server: https://kubernetes.default.svc
    namespace: default
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
```

## Compatibilidad de versiones

La base de revisión es **Argo CD 3.5.2 / Helm chart 10.8.4**; los ejemplos de manifiestos se actualizaron a la versión de parche 3.5.5 tras revisar las notas de la versión (no se volvieron a ejecutar). El chart 10.8.4 todavía despliega Argo CD v3.5.2; la versión 3.5.5 se incluye por primera vez en el chart 10.10.3. Las versiones de la aplicación y del chart de instalación son distintas. Argo CD aplica parches a las tres líneas menores más recientes; las líneas anteriores han llegado al fin de su vida útil (EOL).

### Combinaciones de Kubernetes probadas

| Argo CD | Kubernetes |
|---|---|
| 3.5 | 1.36, 1.35, 1.34, 1.33 |
| 3.4 | 1.35, 1.34, 1.33, 1.32 |
| 3.3 | 1.35, 1.34, 1.33, 1.32 |

Esta es la matriz de pruebas del upstream registrada en el repositorio 3.5.5. Es distinta de la restricción kubeVersion mínima de un chart, de los períodos de soporte de Kubernetes/EKS y de la política de versiones de Argo CD administrado. No existe una correspondencia directa entre una versión menor de EKS y una versión menor de Argo CD.

### Versiones recientes

- 3.5.0: publicada el **4 de agosto de 2026**. Consulta las indicaciones de migración para conocer los cambios, incluido el renderizador Helm 4 del servidor.
- 3.5.1: publicada el 12 de agosto de 2026.
- 3.5.2: publicada el 27 de agosto de 2026.
- 3.5.3: publicada el 14 de septiembre de 2026. Correcciones de errores (comprobaciones de estado, estado de reintentos de sincronización e interfaz de usuario).
- 3.5.4: publicada el 6 de octubre de 2026. Una **versión de parche de seguridad**: corrige cuatro problemas CRÍTICOS: ejecución de comandos en repo-server mediante una referencia remota de Kustomize y mediante un directorio de configuración de Helm de Kustomize, lectura de archivos de repo-server mediante una importación de Jsonnet y elusión de las restricciones de AppProject mediante hooks PreDelete/PostDelete (CVE-2026-77459). Las mismas correcciones se incluyeron en las versiones v3.4.10/v3.3.15. Cambios de comportamiento: las compilaciones de Kustomize ya no respetan `helmGlobals.configHome` y se rechazan los manifiestos OCI de más de 4 MiB; revisa las [notas de la versión](https://github.com/argoproj/argo-cd/releases/tag/v3.5.4) antes de actualizar.
- 3.5.5: publicada el 12 de octubre de 2026. Una versión de parche con correcciones de errores (manifiestos obsoletos y una fuga de goroutine en repo-server después de un fallo de CMP, comportamiento de la caché de OCI, entre otros); v3.4.11/v3.3.16 se publicaron el mismo día. Consulta las [notas de la versión](https://github.com/argoproj/argo-cd/releases/tag/v3.5.5).
- 3.5.6: publicada el 20 de octubre de 2026. Una versión de parche con correcciones de errores; v3.4.12 (21 de octubre de 2026) y v3.3.17 (20 de octubre de 2026) se publicaron durante el mismo período. Consulta las [notas de la versión](https://github.com/argoproj/argo-cd/releases/tag/v3.5.6).
- 3.3.18: publicada el 22 de octubre de 2026. Incluye una **corrección de seguridad** para la línea 3.3 que deja de confiar en los certificados de CA de eMudhra comprometidos (el compromiso de la CA intermedia se divulgó el 20 de octubre de 2026 y se aplicaron parches en todo el ecosistema). Consulta las [notas de la versión](https://github.com/argoproj/argo-cd/releases/tag/v3.3.18).
- [3.6.0-rc1](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc1): primera versión candidata de la línea 3.6, publicada el 15 de septiembre de 2026. No es una base para producción.
- [3.6.0-rc3](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc3): versión candidata de la línea 3.6, publicada el 15 de octubre de 2026. Tampoco es una base para producción.
- [3.6.0-rc4](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc4): última versión candidata de la línea 3.6, publicada el 22 de octubre de 2026. Tampoco es una base para producción.
- 3.5.7: publicada el 2 de noviembre de 2026. Una versión de parche con correcciones de errores; v3.4.13 y v3.3.19 se publicaron el mismo día. Consulta las [notas de la versión](https://github.com/argoproj/argo-cd/releases/tag/v3.5.7).
- 3.6.0: publicada el **3 de noviembre de 2026**, versión GA de la línea 3.6 (métricas y condiciones de sincronización progresiva de ApplicationSet y anotaciones de actualización forzada, configuración de almacenamiento y TLS de Dex, acciones de hibernación y rehidratación para clústeres de CloudNativePG, entre otros cambios). La versión de parche con correcciones de errores v3.6.1 se publicó el 4 de noviembre de 2026. La base de revisión de este documento sigue siendo 3.5.x; lee las [indicaciones de actualización y las notas de la versión](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0) antes de pasar a otra versión menor.
- 3.6.3: publicada el 24 de noviembre de 2026. Una **versión de parche de seguridad** que corrige siete avisos; los cuatro problemas HIGH son: crear repositorios con upsert sobrescribía repositorios existentes sin el permiso de actualización (GHSA-mfgm-4p7x-3ccr); una sola solicitud no autenticada podía bloquear el API server (GHSA-w7rw-fg89-2cjf); XSS almacenado a través del enlace a la página principal del Helm chart (GHSA-rxm8-qc6h-3c8h); y la API de eliminación de ApplicationSet ignoraba los espacios de nombres de ApplicationSet permitidos (GHSA-rvmf-gjc9-wjgq). Las mismas correcciones se incluyeron en v3.5.9/v3.4.15 ese mismo día. **Posible cambio incompatible**: los nombres de las versiones de Helm (`spec.source.helm.releaseName`) ahora se pasan a Helm literalmente, en lugar de evaluarse como plantillas, y deben ser nombres válidos de versiones de Helm; la generación de manifiestos falla en las Applications que dependían de la sintaxis de plantillas. Revisa las [notas de la versión](https://github.com/argoproj/argo-cd/releases/tag/v3.6.3) antes de actualizar.
- 3.6.4: publicada el 2 de diciembre de 2026, como versión de parche con correcciones de errores; v3.5.10 y v3.4.16 se publicaron el 1 de diciembre de 2026. Estas versiones suceden a los parches de finales de noviembre: v3.6.2 (que actualizó la dependencia dlclark/regexp2 para CVE-2026-77299) y el conjunto v3.6.3/v3.5.9/v3.4.15 del 24 de noviembre de 2026, que incluía correcciones de seguridad para siete avisos. Consulta las [notas de la versión](https://github.com/argoproj/argo-cd/releases/tag/v3.6.4).
- 3.6.6: publicada el 10 de diciembre de 2026. **La etiqueta v3.6.5 se creó, pero nunca se publicó**: la compilación de la versión falló, por lo que no existen binarios ni imágenes; v3.6.6 es la versión siguiente a v3.6.4. Incluye un **parche de seguridad** que actualiza la versión de Helm incluida a 4.3.3 ([GHSA-93vf-7wpc-3qjq](https://github.com/helm/helm/security/advisories/GHSA-93vf-7wpc-3qjq)): Helm ya no resuelve referencias `$ref` externas (`http://`, `https://`, `file://`, incluidos los esquemas de subcharts) en `values.schema.json`. Los charts que usan esas referencias `$ref` no pueden generar manifiestos; incluye las definiciones referenciadas en el esquema del chart o utiliza la alternativa `spec.source.helm.skipSchemaValidation: true`, que desactiva toda validación del esquema. Los parches con correcciones de errores v3.5.12/v3.4.18 (Go 1.26.12, Kustomize 5.8.3) se publicaron durante el mismo período. Consulta las [notas de la versión](https://github.com/argoproj/argo-cd/releases/tag/v3.6.6).

### Actualización de octubre de 2026: comienza la definición de la visión de Argo CD 4.0

Según la [publicación de la CNCF del 30 de septiembre](https://www.cncf.io/blog/2026/09/30/argocon-north-america-2026-what-to-expect-as-the-argo-community-looks-toward-cd-4-0/), la comunidad de Argo ha comenzado el proceso de definición de la visión para Argo CD 4.0, y ArgoCon North America 2026 (un evento de jornada completa y dos sesiones, celebrado junto con KubeCon NA) comenzará con ponencias principales de los responsables de mantenimiento sobre los avances recientes y las próximas versiones. Se trata de una orientación inicial para definir la hoja de ruta; todavía no se han confirmado las funciones ni el calendario de la versión 4.0.

### Argo Rollouts

Rollouts es un controlador independiente y se puede usar sin Argo CD. Esta revisión utiliza la documentación de la versión 1.10.0. Valida la integración de los CRD y el controlador de Rollouts, los plugins de tráfico, Kubernetes y las comprobaciones de estado de Argo CD, en lugar de establecer correspondencias entre números de versiones de productos no relacionados.

### Capacidad de Argo CD administrada por EKS

EKS Capability for Argo CD tiene un modelo operativo distinto al de una instalación autoadministrada. Su configuración personalizada solo se aplica a las claves de argocd-cm **compatibles**, en el espacio de nombres configurado para la capacidad y con la etiqueta `app.kubernetes.io/part-of: argocd`. Las claves y los indicadores no compatibles se ignoran; no des por sentado que están disponibles las bibliotecas estándar de Lua ni los plugins de ejecución arbitrarios. Consulta la [guía de configuración administrada](https://docs.aws.amazon.com/eks/latest/userguide/argocd-configure-settings.html).

En las pruebas de octubre de 2026, incluso fue necesario registrar el clúster local con un Secret de clúster que usara su ARN de EKS, y la entrada de acceso creada automáticamente no pudo sincronizarse hasta que se asociaron tanto `AmazonEKSEditPolicy` como `AmazonEKSAdminViewPolicy`. El sondeo predeterminado de Git tardó entre 342 y 697 segundos desde el commit hasta que el estado pasó a Synced; un webhook de GitHub redujo ese tiempo a unos 7 segundos. El inicio de sesión solo está disponible mediante IAM Identity Center, CMP y `argocd admin` no están disponibles y AWS elige la versión. Argo CD Notifications, que antes no estaba disponible, es compatible desde el [anuncio del 3 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-argo-cd-notifications/), incluida la entrega mediante Amazon SQS/EventBridge a través de IAM Capability Role y los tokens de terceros referenciados desde AWS Secrets Manager. Para obtener información sobre permisos, diseños de varios clústeres, preparación para versiones y comparación con la opción autoadministrada, consulta [EKS Capabilities](../../eks/13-eks-capabilities.md).

## Próximos pasos

1. **[Guía de instalación](01-installation.md)**: configura ArgoCD para producción
2. **[Guía de aplicaciones](02-applications.md)**: aprende sobre el CRD Application
3. **[Guía de ApplicationSets](04-applicationsets.md)**: despliegues en varios clústeres

## Recursos

- [Documentación oficial de ArgoCD](https://argo-cd.readthedocs.io/)
- [Repositorio de ArgoCD en GitHub](https://github.com/argoproj/argo-cd)
- [Documentación de Argo Rollouts](https://argoproj.github.io/argo-rollouts/)
- [Página del proyecto ArgoCD en la CNCF](https://www.cncf.io/projects/argo/)

## Cuestionario

Para comprobar lo que has aprendido, prueba el [cuestionario de instalación de ArgoCD](../../quizzes/gitops/argocd/01-installation-quiz.md).

### Fuentes de revisión por versión

- [Versiones de Kubernetes probadas con Argo CD 3.5.5](https://github.com/argoproj/argo-cd/blob/v3.5.5/docs/operator-manual/tested-kubernetes-versions.md)
- [Política de soporte de versiones](https://github.com/argoproj/argo-cd/blob/v3.5.5/docs/developer-guide/release-process-and-cadence.md)
- [Versión 3.5.0](https://github.com/argoproj/argo-cd/releases/tag/v3.5.0)
- [Versión 3.5.2](https://github.com/argoproj/argo-cd/releases/tag/v3.5.2)
- [Versión 3.5.3](https://github.com/argoproj/argo-cd/releases/tag/v3.5.3)
- [Versión 3.5.4](https://github.com/argoproj/argo-cd/releases/tag/v3.5.4)
- [Chart 10.10.3 (primer chart con Argo CD 3.5.5)](https://github.com/argoproj/argo-helm/releases/tag/argo-cd-10.10.3)
- [Comportamiento de los componentes en HA](https://github.com/argoproj/argo-cd/blob/v3.5.5/docs/operator-manual/high_availability.md)
