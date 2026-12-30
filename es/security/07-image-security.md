# Seguridad de imágenes de contenedor

> **Última actualización**: 19 de diciembre de 2026
> **Base de validación**: Trivy 0.76.0, Trivy Operator 0.37.0/chart 0.39.0, Cosign 3.1.3, Kyverno 1.19.1, Connaisseur 3.13.0/chart 2.13.0. Estas son versiones de referencia para la CLI/configuración, no una afirmación de que se hayan probado implementaciones en todas las versiones de Kubernetes.

La seguridad de las imágenes comienza por confirmar que **el artefacto compilado, analizado y desplegado es el mismo**. El análisis identifica vulnerabilidades conocidas y problemas de configuración; las firmas vinculan a un firmante con un digest. Ninguna de las dos cosas garantiza la seguridad de la aplicación.

## Índice

1. [Descripción general del análisis de imágenes](#image-scanning-overview)
2. [Trivy](#trivy)
3. [Análisis de imágenes de Amazon ECR](#amazon-ecr-image-scanning)
4. [Firma de imágenes con Cosign/Sigstore](#image-signing-with-cosignsigstore)
5. [Verificación de imágenes en el control de admisión](#image-verification-in-admission-control)
6. [Seguridad de la cadena de suministro](#supply-chain-security)
7. [Selección de imágenes base](#base-image-selection)
8. [Prácticas recomendadas para el registro de imágenes](#image-registry-best-practices)
9. [Integración en el pipeline de CI/CD](#cicd-pipeline-integration)

<span id="shift-left-security"></span>
<span id="scan-targets"></span>

## Descripción general del análisis de imágenes

La estrategia de anticipar las comprobaciones incorpora controles en el IDE, las solicitudes de cambios (PR) y la compilación. Aparecen nuevas CVE después de la publicación, por lo que el nuevo análisis del registro y la detección en tiempo de ejecución siguen siendo requisitos independientes.

| Objetivo | Comprobación | Herramientas de ejemplo |
|---|---|---|
| Paquetes del SO/lenguaje | Identificación, antigüedad de la base de datos, versiones con correcciones, decisiones de VEX | Trivy, Grype |
| IaC/Dockerfiles | Ejecución sin privilegios de root, permisos, configuración | Trivy misconfig, Checkov |
| Secretos | Credenciales en capas de imagen o código fuente | Trivy secret, TruffleHog |
| Licencias/SBOM | Detección de componentes y cobertura de licencias | Syft, Trivy |
| Comportamiento en tiempo de ejecución | Llamadas al sistema, procesos y redes activos | Herramientas independientes, como Falco |

El flujo es `comprobaciones del código fuente → compilar una vez → analizar ese artefacto → enviar → firmar/verificar el digest → comprobaciones de admisión → volver a analizar`. Las organizaciones definen umbrales de gravedad y asignan a las excepciones una persona responsable, una justificación y una fecha de vencimiento.

<span id="trivy-installation"></span>
<span id="image-scanning"></span>
<span id="filesystem-scanning"></span>
<span id="trivy-configuration-file"></span>
<span id="trivy-operator-kubernetes-integration"></span>

## Trivy

### Instalación y análisis

Verifica el paquete de la versión oficial para el sistema operativo/la arquitectura de CPU y su suma de comprobación. No instales un binario amd64 en Linux ARM64 ni uses instrucciones obsoletas de apt-key. Fija las versiones de la CLI y de las acciones en la automatización.

```bash
trivy --version
# Replace with an immutable reference that you actually own.
IMAGE_REF='registry.example.com/team/app@sha256:REPLACE_WITH_64_HEX_DIGEST'
trivy image --severity HIGH,CRITICAL --exit-code 1 "$IMAGE_REF"
trivy image --format json --output results.json "$IMAGE_REF"
trivy image --format sarif --output results.sarif "$IMAGE_REF"
trivy image --scanners vuln,secret "$IMAGE_REF"
trivy fs --scanners vuln,secret,misconfig .
trivy config ./k8s/
trivy config ./charts/my-app/ --helm-values ./charts/my-app/values.yaml
```

`IMAGE_REF` es un marcador de posición intencional que requiere un digest real. Usa `misconfig`, no `--scanners config`. `--ignore-unfixed` oculta las vulnerabilidades que no tienen corrección, así que no lo actives indiscriminadamente en el control predeterminado. Comprueba los requisitos de red/caché para registros, bases de datos de vulnerabilidades/Java y paquetes de comprobaciones. `trivy config` no tiene la opción `--offline-scan`.

### Configuración y excepciones

```yaml
# Baseline for image/filesystem scans; explicitly review exceptions in .trivyignore.
severity:
  - HIGH
  - CRITICAL
exit-code: 1
ignorefile: .trivyignore
scan:
  scanners:
    - vuln
    - secret
    - misconfig
  parallel: 2
  disable-telemetry: true
vulnerability:
  ignore-unfixed: false
```

Esta es una configuración de referencia para el análisis de imágenes/sistemas de archivos. No añadas vulnerability.type no compatible ni una lista de exclusiones de nivel superior. Gestiona las excepciones mediante .trivyignore/formatos de políticas de exclusión compatibles, diferenciando las excepciones de secretos de las de vulnerabilidades. El ejemplo de .trivyignore no tiene exclusiones predeterminadas.

<span id="trivy-overview"></span>

### Trivy Operator

```bash
helm repo add aqua https://aquasecurity.github.io/helm-charts/
helm repo update aqua
helm upgrade --install trivy-operator aqua/trivy-operator   --version 0.39.0 --namespace trivy-system --create-namespace   --values trivy-operator-values.yaml
kubectl get vulnerabilityreports -A
```

El chart 0.39.0 despliega la aplicación 0.37.0. El [archivo de valores](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/image-security/trivy-operator-values.yaml) establece explícitamente ignoreUnfixed:false. Los informes son resultados generados por el Operator; no uses como evidencia del análisis un manifiesto inventado de CVE/versión de paquete. Comprueba el esquema real del informe, los namespaces supervisados, las credenciales del registro, los privilegios de los Jobs de análisis y los recursos. En esta auditoría se revisó el chart 0.37.0 generándolo; los valores del chart 0.39.0 se comprobaron para `ignoreUnfixed` el 19 de diciembre de 2026, pero no se generó el chart.

<span id="basic-scanning-vs-enhanced-scanning"></span>
<span id="enabling-enhanced-scanning"></span>
<span id="retrieving-scan-results"></span>
<span id="notifications-via-eventbridge"></span>

## Análisis de imágenes de Amazon ECR

| Propiedad | Básico | Mejorado |
|---|---|---|
| Motor actual | Analizador nativo de AWS | Amazon Inspector |
| Cobertura | Vulnerabilidades de paquetes del SO | Paquetes del SO y de lenguajes compatibles |
| Frecuencia | Manual o al enviar la imagen | Al enviar la imagen o continua |
| Resultados | imageScanFindings.findings | imageScanFindings.enhancedFindings |
| Eventos | Finalización del análisis básico de ECR | Eventos de análisis/hallazgo de Inspector2 |

Distingue las descripciones antiguas de Clair del motor Básico actual. Cambiar de modo de análisis puede modificar la visibilidad de los resultados existentes. La cobertura mejorada depende de los filtros del repositorio, la duración del nuevo análisis y los criterios de imágenes compatibles; no todas las imágenes se analizan para siempre. Las imágenes archivadas deben restaurarse antes de analizarlas.

```bash
aws ecr put-registry-scanning-configuration --scan-type ENHANCED --rules '[
  {"repositoryFilters":[{"filter":"production/*","filterType":"WILDCARD"}],"scanFrequency":"CONTINUOUS_SCAN"},
  {"repositoryFilters":[{"filter":"development/*","filterType":"WILDCARD"}],"scanFrequency":"SCAN_ON_PUSH"}
]'
# Enhanced results. For Basic, query findings instead of enhancedFindings.
aws ecr describe-image-scan-findings --repository-name production/my-app   --image-id imageDigest=sha256:REPLACE_WITH_64_HEX_DIGEST   --query 'imageScanFindings.enhancedFindings[?severity==`CRITICAL`]'
```

El comando de configuración escribe los ajustes del registro y no se ejecutó en esta auditoría. Usa DescribeImageScanFindings en lugar de depender del resumen Básico heredado de DescribeImages. Activar el análisis de ECR no bloquea automáticamente que se envíen, descarguen o desplieguen imágenes vulnerables.

### Alertas y permisos de Inspector

Filtra los hallazgos mejorados usando source aws.inspector2, detail-type Inspector2 Finding y detail.severity/status/resources[].type. No lo mezcles con el análisis de imágenes Básico de ECR ni con finding-severity-counts. Un campo cuyo valor numérico es cero sigue existiendo; exists:true no significa que el recuento de vulnerabilidades sea positivo.

El [ejemplo completo de CloudFormation](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/image-security/inspector-alerts.yaml) conecta un tema SNS cifrado con un rol de ejecución de EventBridge. Requiere una clave simétrica de KMS administrada por el cliente, existente en la misma cuenta/región y cuya política permita la delegación de IAM; las suscripciones aprobadas de los consumidores de SNS son independientes. EventBridge admite actualmente roles de ejecución para los destinos SNS. No copies condiciones SourceArn/SourceAccount de KMS para un bus de eventos en la ruta directa de una entidad de servicio a SNS cifrado. La plantilla superó cfn-lint; la entrega real, la autorización de KMS y los reintentos deben probarse en el entorno de despliegue.

<span id="cosign-overview"></span>
<span id="cosign-installation"></span>
<span id="key-based-signing"></span>
<span id="keyless-signing-oidc-based"></span>
<span id="github-actions-integration"></span>

<span id="image-signing-with-cosignsigstore"></span>

## Firma de imágenes con Cosign/Sigstore

### Orden de firma y confianza

En el flujo habitual con un registro, envía la imagen, obtén su digest y firma ese digest. Verifica una clave de confianza o el emisor/identidad OIDC exactos, el digest y las pruebas de transparencia/sello de tiempo requeridas. Una firma por sí sola no demuestra que el firmante esté aprobado ni que no haya vulnerabilidades.

```bash
cosign version
cosign generate-key-pair
cosign sign --key cosign.key "$IMAGE_REF"
cosign verify --key cosign.pub "$IMAGE_REF"
```

No incluyas claves privadas en el repositorio. Gestiona su ciclo de vida mediante administradores de credenciales/KMS o controles equivalentes. El modo sin claves de GitHub Actions usa id-token:write y el entorno OIDC de Actions. GITHUB_TOKEN es una credencial para el registro/la API, no el propio token de ID de OIDC.

```bash
cosign sign --yes "$IMAGE_REF"
cosign verify   --certificate-identity 'https://github.com/example-org/example-app/.github/workflows/secure-build.yaml@refs/heads/main'   --certificate-oidc-issuer 'https://token.actions.githubusercontent.com'   "$IMAGE_REF"
```

Sustituye la identidad por el flujo de trabajo aprobado. --certificate-identity-regexp acepta una expresión regular, no un patrón glob. Prefiere una identidad exacta o una expresión regular anclada en lugar de expresiones permisivas como `https://github.com/org/repo/*`. Comprueba la compatibilidad del formato de bundle/OCI-referrers de Cosign 3 con los verificadores posteriores.

<span id="kyverno-imageverify"></span>

## Verificación de imágenes en el control de admisión

Kyverno 1.19.1 advierte que ClusterPolicy está obsoleto. Los ejemplos nuevos usan ValidatingPolicy e ImageValidatingPolicy de policies.kyverno.io/v1. La regla heredada verifyImages no es el nombre del nuevo tipo de política.

### Política de registro y digest

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: approved-registry-and-digest
spec:
  failurePolicy: Fail
  validationActions: [Deny]
  evaluation:
    background:
      enabled: false
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: [v1]
        operations: [CREATE, UPDATE]
        resources: [pods, pods/ephemeralcontainers]
  variables:
    - name: containers
      expression: >-
        object.spec.containers +
        (has(object.spec.initContainers) ? object.spec.initContainers : []) +
        (has(object.spec.ephemeralContainers) ? object.spec.ephemeralContainers : [])
  validations:
    - expression: >-
        variables.containers.all(c,
          c.image.matches('^ghcr[.]io/example-org/[a-z0-9._/-]+@sha256:[a-f0-9]{64}$'))
      message: All container images must use the approved repository and a SHA-256 digest.
```

Esto abarca los contenedores normales, de inicialización y efímeros, incluidas las actualizaciones de pods/ephemeralcontainers. Sustituye example-org por los repositorios aprobados. Un formato de digest fija una dirección de contenido; no verifica firmas ni vulnerabilidades.

### Política de firma del flujo de trabajo

```yaml
apiVersion: policies.kyverno.io/v1
kind: ImageValidatingPolicy
metadata:
  name: verify-approved-workflow
spec:
  failurePolicy: Fail
  validationActions: [Deny]
  evaluation:
    background:
      enabled: false
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: [v1]
        operations: [CREATE, UPDATE]
        resources: [pods, pods/ephemeralcontainers]
  matchImageReferences:
    - glob: ghcr.io/example-org/*
  validationConfigurations:
    mutateDigest: false
    verifyDigest: true
    required: true
  images:
    - name: workloadImages
      expression: >-
        (object.spec.containers +
        (has(object.spec.initContainers) ? object.spec.initContainers : []) +
        (has(object.spec.ephemeralContainers) ? object.spec.ephemeralContainers : []))
        .map(c, c.image)
  attestors:
    - name: githubRelease
      cosign:
        keyless:
          identities:
            - issuer: https://token.actions.githubusercontent.com
              subject: https://github.com/example-org/example-app/.github/workflows/secure-build.yaml@refs/heads/main
        ctlog:
          url: https://rekor.sigstore.dev
          insecureIgnoreTlog: false
          insecureIgnoreSCT: false
  validations:
    - expression: >-
        images.workloadImages.map(image,
          verifyImageSignatures(image, [attestors.githubRelease]))
          .all(result, result > 0)
      message: Image signature must match the approved workflow and transparency proof.
```

Las imágenes que no coincidan con matchImageReferences pueden quedar fuera de la verificación de imágenes, así que aplica también la política de registro. Diseña las excepciones por namespace, el acceso a PolicyException, la disponibilidad/plazos de espera del webhook, las credenciales del registro y la confianza TLS; después, prueba solicitudes de admisión reales. La política de firma se comprobó con el esquema de la CRD; esto no demuestra una verificación activa del registro/Fulcio/Rekor. Los ejemplos de producción no desactivan las comprobaciones de transparencia.

<span id="connaisseur"></span>

### Alternativa Connaisseur: ruta de firma heredada

**Connaisseur 3.13.0 no consume los bundles predeterminados de Cosign 3.** Usa la ruta de verificación cosign/v2 con etiquetas de firma heredadas y cargas útiles SimpleSigning. Usa un productor independiente compatible. El [script de firma heredada](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/image-security/connaisseur-sign-legacy.sh) establece explícitamente `--new-bundle-format=false --registry-referrers-mode=legacy` para Cosign 3.1.3, conservando la carga/verificación de transparencia. La configuración de firma adjunta selecciona explícitamente Rekor v1 para el formato de registro del verificador heredado. Proporciona claves aprobadas reales y un digest. Esta ruta es independiente del formato de bundle predeterminado de secure-build.yaml; no proporciones directamente a Connaisseur la salida predeterminada de ese flujo de trabajo. Las opciones heredadas están obsoletas, así que planifica una migración coordinada del productor y el verificador. Se comprobaron las opciones de la CLI y los contratos de ambas fuentes; no se ejecutó la integración con el registro/la firma.

Connaisseur 3.13.0/chart 2.13.0 es otra opción. En el [ejemplo de valores](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/image-security/connaisseur-values.yaml), los validadores y la política deben ir bajo application, y deny es un validador estático definido explícitamente. La clave pública incluida es una clave de prueba sintética que debe sustituirse por la clave de confianza real.

```bash
helm repo add connaisseur https://sse-secure-systems.github.io/connaisseur/charts
helm upgrade --install connaisseur connaisseur/connaisseur   --version 2.13.0 --namespace connaisseur --create-namespace   --values connaisseur-values.yaml
kubectl label namespace production securesystemsengineering.connaisseur/webhook=validate
```

El ejemplo usa el modo validate de namespaced-validation y solo comprueba los namespaces que tienen esa etiqueta. Una identidad con permiso para cambiar las etiquetas del namespace puede eludir esta selección, así que controla esos permisos. Kyverno y Connaisseur son alternativas; no es necesario instalar ambos. La generación del chart con Helm no sustituye las pruebas reales de aceptación y rechazo de firmas.

<span id="sbom-software-bill-of-materials-generation"></span>
<span id="sbom-based-vulnerability-scanning"></span>
<span id="slsa-supply-chain-levels-for-software-artifacts"></span>

## Seguridad de la cadena de suministro

### SBOM y atestaciones

```bash
syft "$IMAGE_REF" -o spdx-json=sbom.spdx.json
trivy image --format spdx-json --output sbom.spdx.json "$IMAGE_REF"
trivy sbom sbom.spdx.json
# Alternatively, Grype:
# grype sbom:sbom.spdx.json
cosign attest --yes --type spdxjson --predicate sbom.spdx.json "$IMAGE_REF"
cosign verify-attestation --type spdxjson   --certificate-identity 'https://github.com/example-org/example-app/.github/workflows/secure-build.yaml@refs/heads/main'   --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' "$IMAGE_REF"
```

Los comandos de generación de Syft/Trivy son alternativas. Una SBOM inventaría lo que detecta la herramienta; no se garantiza que sea completa ni que el contenido sea seguro. cosign attach sbom está obsoleto, y un adjunto simple no equivale a una atestación firmada. Valida conjuntamente el contenido del predicado, el digest del sujeto, el firmante, el momento de la verificación y la política.

Para saber dónde se encuentra en una imagen el registro de paquetes que leen las herramientas de SBOM, por qué pueden faltar entradas y cómo vincular una lista con los Pods en ejecución, consulta [Principios de las listas de paquetes en imágenes de contenedor](./19-image-package-records.md).

### Procedencia de SLSA

La procedencia registra las relaciones entre las entradas de compilación, el constructor y el artefacto. Invocar una acción de generación no satisface automáticamente el nivel 3 de compilación de SLSA. Evalúa por separado los requisitos pertinentes de aislamiento, resistencia a la falsificación de la procedencia y políticas del código fuente.

Para los flujos de trabajo reutilizables existentes de slsa-github-generator, comprueba los requisitos del llamador y de la cadena de herramientas compatibles. El nuevo flujo de trabajo que aparece a continuación usa las acciones actuales de attest. La versión 4 de attest-build-provenance es un contenedor; para las nuevas implementaciones se indica usar actions/attest. Comprueba las diferencias de los planes de GitHub y las raíces de confianza de Sigstore entre repositorios públicos y privados.

<span id="image-type-comparison"></span>
<span id="using-distroless-images"></span>
<span id="using-chainguard-images"></span>
<span id="alpine-security-hardening"></span>

## Selección de imágenes base

| Imagen | Características | Comprobación |
|---|---|---|
| Distroless | Los entornos de ejecución estándar omiten el shell/administrador de paquetes | Las variantes de depuración, las bibliotecas y las dependencias de la aplicación son diferentes |
| Alpine | Distribución pequeña basada en musl | Compatibilidad con glibc, ciclo de mantenimiento, digest real |
| Chainguard | Variantes mínimas diferenciadas para ejecución y desarrollo | No des por sentado que las imágenes de ejecución incluyan shell/pip |
| Ubuntu/Debian | Mayor variedad de paquetes/herramientas | El tamaño por sí solo no determina el número de vulnerabilidades |
| Scratch | Imagen base vacía | Los binarios copiados, los archivos de CA y las dependencias de la aplicación aún pueden ser vulnerables |

No confundas los antiguos ejemplos de Go 1.22/Alpine 3.19 con las versiones de referencia compatibles actuales. Al actualizar, comprueba el mantenimiento, el fin de vida del SO, el ABI de CPU, los digests y los resultados del análisis. Distroless recibe los binarios de una etapa de compilación; sigue el patrón de Python de Chainguard: prepara las dependencias/el entorno virtual en una etapa de desarrollo y cópialos al entorno de ejecución. Este documento no ejecutó compilaciones de Dockerfile ni comparó el número de vulnerabilidades.

### Ejemplos de compilación con imágenes base mínimas

El [contexto de compilación completo](https://github.com/Atom-oh/kubernetes-docs/tree/main/examples/security/image-security/base-images) contiene programas de Go/Python que imprimen un mensaje fijo y tres Dockerfiles. Elige un Dockerfile para comparar los patrones; no son ejemplos de servidores web. Se comprobaron los digests de los índices base y la disponibilidad de amd64/arm64, pero no se ejecutaron las compilaciones ni los entornos de ejecución de los contenedores.

**Dockerfile.distroless**

```dockerfile
FROM golang:1.27.2@sha256:820153096fda4de6ac1b7194d12e416b7dd8f4e9a33d17e0345b111b945162d8 AS builder
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 go build -trimpath -o /out/app .
FROM gcr.io/distroless/static-debian13:nonroot@sha256:1c2c046bc09ed40fad370b599a0b1ae7987f55b01e247cf27a7c27cd97e5bbc7
COPY --from=builder /out/app /app
USER 65532:65532
ENTRYPOINT ["/app"]
```

**Dockerfile.chainguard**

```dockerfile
FROM cgr.dev/chainguard/python:latest-dev@sha256:b0bc807f4334fea6adaac0f4dfbde255b9938ca957facb26eaed8bb448fce473 AS builder
WORKDIR /app
COPY requirements.txt ./
RUN python -m venv /app/venv && /app/venv/bin/pip install --no-cache-dir -r requirements.txt
FROM cgr.dev/chainguard/python:latest@sha256:b5decb00aa1cb65ab71bb3f6632a44bb8e6fd8d661de1f0342fd513a06837b9a
WORKDIR /app
COPY --from=builder /app/venv /app/venv
COPY app.py /app/app.py
USER 65532:65532
ENTRYPOINT ["/app/venv/bin/python", "/app/app.py"]
```

**Dockerfile.alpine**

```dockerfile
FROM alpine:3.24.1@sha256:28bd5fe8b56d1bd048e5babf5b10710ebe0bae67db86916198a6eec434943f8b
RUN apk add --no-cache python3 && addgroup -g 10001 app && adduser -D -u 10001 -G app app
WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py
USER 10001:10001
ENTRYPOINT ["python3", "/app/app.py"]
```

Las aplicaciones se ejecutaron directamente con Go 1.27.1 y Python 3.12, y los tres Dockerfiles superaron las comprobaciones de configuración HIGH/CRITICAL. En este entorno de prueba, los requisitos de Python están vacíos. Añadir dependencias reales requiere archivos de bloqueo y hashes, comprobaciones de ABI entre el constructor y el entorno de ejecución, y análisis de vulnerabilidades. Gestiona por separado los repositorios apk de Alpine y las actualizaciones del digest base.

<span id="using-private-registries"></span>
<span id="image-pull-policies"></span>
<span id="immutable-tag-policy-kyverno"></span>

## Prácticas recomendadas para el registro de imágenes

- Las imágenes privadas necesitan identidades de descarga aprobadas. Los roles de ejecución de kubelet/nodo/Fargate para ECR son distintos de Pod Identity de la aplicación.
- Los registros externos pueden usar un Secret kubernetes.io/dockerconfigjson válido y imagePullSecrets de ServiceAccount. Base64 no es cifrado.
- imagePullPolicy:Always controla la comprobación de la referencia del registro, no la verificación de firmas. Configura por separado la fijación por digest, la verificación de admisión y los controles de análisis.
- Un patrón que prohíba solo latest puede pasar por alto las etiquetas omitidas y las imágenes de inicialización/efímeras. Prueba el alcance con la política de registro/digest anterior.
- La descarga anónima de imágenes deliberadamente públicas no es, por sí sola, una vulnerabilidad. Distingue los requisitos de confidencialidad, permisos de envío, procedencia, límites de frecuencia y licencias.
- Asegúrate de que la retención/recolección de elementos no elimine digests activos ni los referrers necesarios de firmas/atestaciones; prueba la recuperación.

<span id="complete-image-security-pipeline"></span>

<span id="cicd-pipeline-integration"></span>

## Integración en el pipeline de CI/CD

Revisa el [archivo completo del flujo de trabajo](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/image-security/secure-build.yaml) antes de colocarlo en .github/workflows/secure-build.yaml del repositorio de la aplicación. Se necesitan un Dockerfile real y un contexto de compilación. Sus propiedades previstas son:

1. El análisis de PR usa un Job de solo lectura, sin publicar en el registro ni firmar mediante OIDC.
2. El Job de publicación al enviar cambios a main compila una vez y analiza esa imagen local.
3. La envía sin volver a compilar y captura el RepoDigest.
4. La firma, la verificación, la atestación de SBOM y la procedencia usan ese mismo digest.
5. Las acciones se fijan a SHA de commits revisados; el almacenamiento independiente de registros de artefactos está desactivado.

```yaml
name: Secure Image Build
on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  pull-request-scan:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: docker/setup-buildx-action@37fe631027851001ddb9b187196cc803df7f5f0e # v4.3.0
      - uses: docker/build-push-action@53b7df96c91f9c12dcc8a07bcb9ccacbed38856a # v7.3.0
        with:
          context: .
          load: true
          tags: local/audit-app:${{ github.sha }}
      - uses: aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25 # v0.36.0
        with:
          version: v0.76.0
          scan-type: image
          image-ref: local/audit-app:${{ github.sha }}
          scanners: vuln,secret
          severity: HIGH,CRITICAL
          exit-code: '1'
          ignore-unfixed: 'false'
  release:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      packages: write
      id-token: write
      attestations: write
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: Normalize the registry image name
        id: image
        shell: bash
        run: |
          set -euo pipefail
          repository="ghcr.io/${GITHUB_REPOSITORY,,}"
          printf 'repository=%s\ntag=%s:%s\n' "$repository" "$repository" "$GITHUB_SHA" >> "$GITHUB_OUTPUT"
      - uses: docker/setup-buildx-action@37fe631027851001ddb9b187196cc803df7f5f0e # v4.3.0
      - name: Build once into the local image store
        uses: docker/build-push-action@53b7df96c91f9c12dcc8a07bcb9ccacbed38856a # v7.3.0
        with:
          context: .
          load: true
          tags: ${{ steps.image.outputs.tag }}
      - name: Scan the exact local artifact that will be pushed
        uses: aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25 # v0.36.0
        with:
          version: v0.76.0
          scan-type: image
          image-ref: ${{ steps.image.outputs.tag }}
          scanners: vuln,secret
          severity: HIGH,CRITICAL
          exit-code: '1'
          ignore-unfixed: 'false'
      - uses: docker/login-action@dbcb813823bdd20940b903addbd779551569679f # v4.6.0
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - name: Push without rebuilding and capture the registry digest
        id: published
        env:
          IMAGE_TAG: ${{ steps.image.outputs.tag }}
          IMAGE_REPOSITORY: ${{ steps.image.outputs.repository }}
        shell: bash
        run: |
          set -euo pipefail
          docker push "$IMAGE_TAG"
          ref=$(docker image inspect "$IMAGE_TAG" --format '{{index .RepoDigests 0}}')
          digest="${ref##*@}"
          [[ "$ref" == "$IMAGE_REPOSITORY"@* ]]
          [[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]
          printf 'ref=%s\ndigest=%s\n' "$ref" "$digest" >> "$GITHUB_OUTPUT"
      - uses: sigstore/cosign-installer@6f9f17788090df1f26f669e9d70d6ae9567deba6 # v4.1.2
        with:
          cosign-release: v3.1.3
      - name: Sign and verify the immutable image
        env:
          IMAGE_REF: ${{ steps.published.outputs.ref }}
        shell: bash
        run: |
          set -euo pipefail
          cosign sign --yes "$IMAGE_REF"
          cosign verify --certificate-identity "${GITHUB_SERVER_URL}/${GITHUB_WORKFLOW_REF}"             --certificate-oidc-issuer https://token.actions.githubusercontent.com "$IMAGE_REF"
      - name: Generate SBOM for the pushed digest
        uses: anchore/sbom-action@3ad7283483fc7af8ff2b4ea19663c2d5ca935e26 # v0.24.2
        with:
          image: ${{ steps.published.outputs.ref }}
          syft-version: v1.51.1
          format: spdx-json
          output-file: sbom.spdx.json
          upload-artifact: false
      - name: Sign the SBOM as an attestation
        env:
          IMAGE_REF: ${{ steps.published.outputs.ref }}
        shell: bash
        run: |
          set -euo pipefail
          cosign attest --yes --type spdxjson --predicate sbom.spdx.json "$IMAGE_REF"
          cosign verify-attestation --type spdxjson             --certificate-identity "${GITHUB_SERVER_URL}/${GITHUB_WORKFLOW_REF}"             --certificate-oidc-issuer https://token.actions.githubusercontent.com "$IMAGE_REF"
      - name: Publish build provenance
        uses: actions/attest@1e69f48acb82d1966a394da916b4c1698aa569d6 # v4.2.2
        with:
          subject-name: ${{ steps.image.outputs.repository }}
          subject-digest: ${{ steps.published.outputs.digest }}
          push-to-registry: true
          create-storage-record: false
```

Configura los permisos del paquete de GHCR, OIDC de Actions, la compatibilidad con el plan de atestaciones y el acceso a la red. Se comprobaron el YAML del flujo de trabajo, las entradas de las acciones y la sintaxis del shell, pero no se ejecutó ningún flujo de compilación/envío/firma/atestación en un runner de GitHub. No ignores los fallos de SBOM/firma ni pases digests vacíos a los pasos siguientes. Si añades cargas de SARIF, gestiona por separado los permisos de security-events para PR de forks y la conservación de resultados tras un fallo del análisis.

## Comprobaciones realizadas y límites

- Trivy 0.76: dos casos sintéticos de secretos y dos comprobaciones de Dockerfile sin privilegios de root. No se usó una base de datos de CVE real ni se analizaron imágenes remotas.
- Cosign 3.1.3: verificaciones válidas y manipuladas de una clave/blob local sintéticos. Omitir la transparencia en ese entorno de prueba privado no demuestra una verificación de producción del registro/OIDC.
- Kyverno 1.19.1: seis casos de objetos CEL de registro/digest, incluidos contenedores de inicialización/efímeros, y dos esquemas de CRD fijados. No se hicieron admisiones activas ni verificaciones de firmas por red.
- Se ejecutaron la generación con Helm de Trivy Operator/Connaisseur, fixtures sintéticos del modelo de API/JMESPath de ECR, la validación de CloudFormation y actionlint. No se crearon recursos de AWS ni se enviaron notificaciones o imágenes a registros.

<span id="summary"></span>
<span id="recommendations"></span>

## Referencias

- [Versiones de Trivy](https://github.com/aquasecurity/trivy/releases/tag/v0.76.0)
- [Documentación de Trivy](https://aquasecurity.github.io/trivy/)
- [Chart de Trivy Operator](https://github.com/aquasecurity/trivy-operator/tree/v0.37.0/deploy/helm)
- [Análisis de ECR](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-scanning.html)
- [Esquemas de eventos de Inspector](https://docs.aws.amazon.com/inspector/latest/user/eventbridge-integration.html)
- [Autorización de destinos de EventBridge](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-use-resource-based.html)
- [Compatibilidad de SNS con KMS](https://docs.aws.amazon.com/sns/latest/dg/sns-key-management.html)
- [Cosign 3.1.3](https://github.com/sigstore/cosign/releases/tag/v3.1.3)
- [Verificación de Sigstore](https://docs.sigstore.dev/cosign/verifying/verify/)
- [Migración de Kyverno a CEL](https://kyverno.io/docs/guides/migration-to-cel/)
- [ImageValidatingPolicy de Kyverno](https://kyverno.io/docs/policy-types/image-validating-policy/)
- [Validación por namespace de Connaisseur](https://github.com/sse-secure-systems/connaisseur/blob/v3.13.0/docs/features/namespaced_validation.md)
- [Requisitos de SLSA](https://slsa.dev/spec/v1.2/build-requirements)
- [Acción attest de GitHub](https://github.com/actions/attest/tree/v4.2.2)
- [Distroless](https://github.com/GoogleContainerTools/distroless)
- [Python de Chainguard](https://images.chainguard.dev/directory/image/python/overview)
