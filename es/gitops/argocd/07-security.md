# Seguridad de ArgoCD

> **Revisado con**: Argo CD 3.5.2, Sealed Secrets 0.41.2/chart 2.22.0 (comandos actualizados desde 0.40.0/chart 2.20.0 el 2026-12-19, no se volvieron a ejecutar), ESO 2.10.0 (revisado con ESO 2.10.0; comandos actualizados a chart 2.15.0 el 2026-12-19, no se volvieron a ejecutar), AVP 1.18.1, KSOPS 4.5.1, SOPS 3.13.3
> **Última actualización**: 19 de diciembre de 2026

## Tabla de contenido
- [Integración de SSO](#sso-integration)
- [Administración de secretos](#secret-management)
- [Configuración de TLS](#tls-configuration)
- [Registro de auditoría](#audit-logging)
- [Seguridad de la red](#network-security)
- [Credenciales de repositorio](#repository-credentials)
- [Verificación de firmas GPG](#gpg-signature-verification)

## Integración de SSO

Los ejemplos de SSO son alternativas: combine los campos necesarios con los ConfigMaps/Secrets existentes sin reemplazar las claves de firma del servidor ni otras credenciales de `argocd-secret`. Sustituya los marcadores de posición por la configuración real del IdP y proporcione los secretos mediante la administración externa de secretos o archivos protegidos. El YAML de Secret que aparece a continuación ilustra la estructura; no confirme sus valores en texto sin cifrar.

ArgoCD admite varios proveedores de SSO para la autenticación.

### Configuración de OIDC

Configuración genérica de OIDC en `argocd-cm`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com

  oidc.config: |
    name: OIDC
    issuer: https://auth.example.com
    clientID: argocd
    clientSecret: $oidc.clientSecret
    requestedScopes:
      - openid
      - profile
      - email
      - groups
    requestedIDTokenClaims:
      groups:
        essential: true
```

Almacene el secreto del cliente:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: argocd-secret
  namespace: argocd
type: Opaque
stringData:
  oidc.clientSecret: <your-client-secret>
```

### Integración con Okta

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com

  oidc.config: |
    name: Okta
    issuer: https://dev-123456.okta.com
    clientID: 0oa1234567890abcdef
    clientSecret: $oidc.okta.clientSecret
    requestedScopes:
      - openid
      - profile
      - email
      - groups
    requestedIDTokenClaims:
      groups:
        essential: true
```

Configuración de la aplicación de Okta:
1. Cree una nueva aplicación OIDC en Okta.
2. Establezca el URI de redirección de inicio de sesión: `https://argocd.example.com/auth/callback`
3. Habilite el ámbito «groups».
4. Añada la reclamación de grupos al ID token.

### Integración con Microsoft Entra ID

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com
  oidc.config: |
    name: Microsoft Entra ID
    issuer: https://login.microsoftonline.com/<tenant-id>/v2.0
    clientID: <application-id>
    clientSecret: $oidc.azure.clientSecret
    requestedScopes:
    - openid
    - profile
    - email
    requestedIDTokenClaims:
      groups:
        essential: true
```

Configuración de Microsoft Entra ID:
1. Registre una nueva aplicación en Azure AD.
2. Establezca el URI de redirección: `https://argocd.example.com/auth/callback`
3. Añada los permisos de API: `openid`, `profile`, `email`.
4. Configure la reclamación de grupos en la configuración de tokens.

### AWS IAM Identity Center (AWS SSO)

Cree una aplicación SAML personalizada de IAM Identity Center, asigne el acceso y configure ACS/audience para /api/dex/callback. Un issuer inventado de identitycenter.amazonaws.com no constituye una integración OIDC genérica. Asigne el atributo de correo electrónico y use la URL de inicio de sesión y el certificado de firma de los metadatos. No dé por hecho que existe una asignación dinámica oficial de atributos de grupo; inspeccione la aserción real. Este ejemplo usa la ruta de la reclamación de correo electrónico.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com
  dex.config: |
    connectors:
    - type: saml
      id: identity-center
      name: AWS IAM Identity Center
      config:
        ssoURL: https://portal.sso.ap-northeast-2.amazonaws.com/saml/assertion/APP_ID
        caData: BASE64_OF_THE_COMPLETE_IDP_SIGNING_CERTIFICATE_PEM
        entityIssuer: https://argocd.example.com/api/dex/callback
        redirectURI: https://argocd.example.com/api/dex/callback
        usernameAttr: email
        emailAttr: email
```

Combine este fragmento de datos de RBAC con un correo electrónico real aprobado y el rol de visualización restringido definido en el capítulo de RBAC.

```yaml
data:
  scopes: '[groups, email]'
  policy.identity-center.csv: |
    g, approved.user@example.com, role:viewer
```

### Integración de Dex con LDAP

Para LDAP/Active Directory, use Dex como intermediario de identidad:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com
  dex.config: |
    connectors:
    - type: ldap
      name: Active Directory
      id: ad
      config:
        host: ldap.example.com:636
        insecureNoSSL: false
        insecureSkipVerify: false
        bindDN: cn=argocd-reader,ou=Service Accounts,dc=example,dc=com
        bindPW: $dex.ldap.bindPW
        usernamePrompt: Username
        userSearch:
          baseDN: ou=Users,dc=example,dc=com
          filter: (objectClass=person)
          username: sAMAccountName
          idAttr: sAMAccountName
          emailAttr: mail
          nameAttr: displayName
        groupSearch:
          baseDN: ou=Groups,dc=example,dc=com
          filter: (objectClass=group)
          userMatchers:
          - userAttr: DN
            groupAttr: member
          nameAttr: cn
        rootCA: /etc/dex/ldap-ca/ca.crt
```

Proporcione un `ca.crt` verificado en el ConfigMap `ldap-ca` y combine estos valores de Helm. Proporcione `bindPW` mediante la clave `dex.ldap.bindPW` de `argocd-secret`, usando una cuenta de directorio que solo tenga los permisos de búsqueda necesarios.

```yaml
dex:
  volumes:
  - name: ldap-ca
    configMap:
      name: ldap-ca
  volumeMounts:
  - name: ldap-ca
    mountPath: /etc/dex/ldap-ca
    readOnly: true
```

### Integración de SAML

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com
  dex.config: |
    connectors:
    - type: saml
      id: saml
      name: SAML Provider
      config:
        ssoURL: https://idp.example.com/sso/saml
        caData: BASE64_OF_THE_COMPLETE_IDP_SIGNING_CERTIFICATE_PEM
        redirectURI: https://argocd.example.com/api/dex/callback
        usernameAttr: name
        emailAttr: email
        groupsAttr: groups
        entityIssuer: https://argocd.example.com/api/dex/callback
```

### Asignar grupos de SSO a RBAC

Combine estas asignaciones con las definiciones de roles personalizados del capítulo sobre Projects/RBAC; developer y viewer no son roles integrados.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
data:
  policy.security-sso.csv: |
    # Map SSO groups to ArgoCD roles
    g, ArgoCD-Admins, role:admin
    g, ArgoCD-Developers, role:developer
    g, ArgoCD-Viewers, role:viewer

    # Azure AD group IDs
    g, 12345678-1234-1234-1234-123456789012, role:admin

    # Okta groups
    g, argocd-admins, role:admin
  scopes: '[groups]'
```

## Administración de secretos

Base64 en un manifiesto de Secret de Git no es cifrado. Para configuraciones nuevas, es preferible crear el Secret en el clúster de destino con ESO o Sealed Secrets. La inyección durante la generación mediante AVP/KSOPS puede exponer texto sin cifrar en las cachés de manifiestos de repo-server y Redis; implica un modelo de confianza distinto.

### Sealed Secrets

Este ejemplo usa el controlador 0.41.2/chart 2.22.0. La antigua URL de Helm de bitnami-labs ahora devuelve 404; use el repositorio de bitnami. Instale el binario `kubeseal` correspondiente y verifique las sumas de comprobación de la [versión oficial](https://github.com/bitnami/sealed-secrets/releases/tag/v0.41.2). Los administradores de la plataforma crean de antemano el namespace de destino.

```bash
helm repo add sealed-secrets https://bitnami.github.io/sealed-secrets
helm repo update sealed-secrets
helm upgrade --install sealed-secrets sealed-secrets/sealed-secrets \
  --version 2.22.0 --namespace kube-system \
  --set fullnameOverride=sealed-secrets-controller --wait --timeout 5m
kubeseal --version  # use 0.41.2 for this example
```

Verifique que el kubeconfig actual apunte al clúster previsto y obtenga el certificado público de ese controlador. El ámbito estricto predeterminado vincula el texto cifrado al nombre y al namespace del Secret; no lo renombre ni lo mueva después de sellarlo. Este procedimiento lee la contraseña de un archivo protegido, en vez de incluirla en Git o en los argumentos del comando.

```bash
set -euo pipefail
umask 077
: "${SECRET_INPUT_FILE:?Provide a protected password file outside Git}"
seal_dir="$(mktemp -d)"
trap 'rm -rf "$seal_dir"' EXIT
kubeseal --controller-name sealed-secrets-controller \
  --controller-namespace kube-system --fetch-cert > "$seal_dir/controller.pem"
kubectl create secret generic my-secret --namespace my-app \
  --from-file=password="$SECRET_INPUT_FILE" --dry-run=client -o yaml \
  | kubeseal --format yaml --cert "$seal_dir/controller.pem" > sealed-secret.yaml
test -s sealed-secret.yaml
```

Revise y confirme únicamente el SealedSecret generado. Una muestra truncada como Ag... no es texto cifrado utilizable. Proteja la copia de seguridad y la recuperación de las claves del controlador como operaciones de administración; renovar la clave de sellado no rota por sí solo el secreto de la aplicación.

### External Secrets Operator

ESO sincroniza valores de secretos externos con Secrets del clúster de destino; no cifra el texto sin cifrar en Git. Los ejemplos de la versión 2.15.0 usan external-secrets.io/v1. El `jwt.serviceAccountRef` de AWS que aparece a continuación usa IRSA: aprovisione el ServiceAccount de ese namespace, la anotación del rol de IAM y la relación de confianza de OIDC. Pod Identity usa la asociación del ServiceAccount del controlador y la cadena de credenciales del SDK, en lugar de esta configuración `jwt`.

Sincronice secretos de proveedores externos:

```bash
# Install External Secrets Operator
helm repo add external-secrets https://charts.external-secrets.io
helm upgrade --install external-secrets external-secrets/external-secrets \
  --version 2.15.0 --namespace external-secrets --create-namespace --wait --timeout 5m
```

Ejemplo de ServiceAccount con IRSA: configure el ARN real del rol y la relación de confianza de OIDC, y permita solo los ARN de secretos necesarios para GetSecretValue/DescribeSecret y, cuando corresponda, KMS Decrypt. Para Vault, vincule su rol a este SA/namespace y a audience=vault, con una política KV restringida y una configuración apropiada de la cuenta revisora. Vault 1.21 o posterior requiere audiences para los roles.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: external-secrets-sa
  namespace: my-app
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/eso-my-app-reader
automountServiceAccountToken: false
```

#### AWS Secrets Manager

```yaml
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: aws-secrets
  namespace: my-app
spec:
  provider:
    aws:
      service: SecretsManager
      region: us-west-2
      auth:
        jwt:
          serviceAccountRef:
            name: external-secrets-sa
---
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: my-app-secrets
  namespace: my-app
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: aws-secrets
    kind: SecretStore
  target:
    name: my-app-secrets
    creationPolicy: Owner
  data:
  - secretKey: database-password
    remoteRef:
      key: myapp/production
      property: database-password
  - secretKey: api-key
    remoteRef:
      key: myapp/production
      property: api-key
```

#### HashiCorp Vault

```yaml
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: vault
  namespace: my-app
spec:
  provider:
    vault:
      server: https://vault.example.com
      path: secret
      version: v2
      auth:
        kubernetes:
          mountPath: kubernetes
          role: external-secrets
          serviceAccountRef:
            name: external-secrets-sa
            audiences:
            - vault
---
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: vault-secrets
  namespace: my-app
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: vault
    kind: SecretStore
  target:
    name: app-secrets
  data:
  - secretKey: password
    remoteRef:
      key: myapp/config
      property: password
```

### ArgoCD Vault Plugin (AVP)

Para las integraciones existentes con AVP, use un sidecar CMP con la versión 3.5.2. Copiar un binario al repo-server principal o crear solo un ConfigMap no registra el plugin. ConfigManagementPlugin es un archivo de configuración de sidecar, no un CRD de Kubernetes. Los valores de Secret generados pueden estar presentes en las cachés de texto sin cifrar de Redis/repo-server; limite su uso a repositorios de confianza y a un límite de aislamiento adecuado.

Verifique el binario de AVP 1.18.1 correspondiente a la arquitectura con el archivo oficial de sumas de comprobación y colóquelo en el contexto de compilación como `argocd-vault-plugin`. Compile/verifique esta imagen y sustituya la imagen ilustrativa del registro que aparece a continuación por la imagen que haya publicado.

```dockerfile
FROM quay.io/argoproj/argocd:v3.5.2
COPY --chmod=0755 --chown=999:999 argocd-vault-plugin /usr/local/bin/argocd-vault-plugin
USER 999
```

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: avp-plugin-config
  namespace: argocd
data:
  plugin.yaml: |
    apiVersion: argoproj.io/v1alpha1
    kind: ConfigManagementPlugin
    metadata:
      name: argocd-vault-plugin
    spec:
      generate:
        command:
        - argocd-vault-plugin
        - generate
        - .
```

Combine estos valores con la configuración de argo-cd chart 10.8.4, conservando las demás entradas de sidecars/volúmenes. El chart proporciona var-files/plugins; el sidecar tiene su propio volumen temporal.

```yaml
repoServer:
  automountServiceAccountToken: false
  serviceAccount:
    create: true
    name: argocd-repo-server
  extraContainers:
  - name: avp
    image: registry.example.com/argocd-avp:3.5.2-avp1.18.1
    command:
    - /var/run/argocd/argocd-cmp-server
    securityContext:
      runAsNonRoot: true
      runAsUser: 999
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop:
        - ALL
      seccompProfile:
        type: RuntimeDefault
    env:
    - name: AVP_TYPE
      value: vault
    - name: AVP_AUTH_TYPE
      value: k8s
    - name: AVP_K8S_ROLE
      value: argocd-readonly
    - name: AVP_K8S_MOUNT_PATH
      value: auth/kubernetes
    - name: AVP_K8S_TOKEN_PATH
      value: /var/run/secrets/avp/token
    - name: VAULT_ADDR
      value: https://vault.example.com
    - name: VAULT_CACERT
      value: /etc/vault/ca.crt
    volumeMounts:
    - name: var-files
      mountPath: /var/run/argocd
    - name: plugins
      mountPath: /home/argocd/cmp-server/plugins
    - name: avp-config
      mountPath: /home/argocd/cmp-server/config/plugin.yaml
      subPath: plugin.yaml
      readOnly: true
    - name: avp-tmp
      mountPath: /tmp
    - name: avp-cache
      mountPath: /home/argocd/.avp
    - name: avp-token
      mountPath: /var/run/secrets/avp
      readOnly: true
    - name: vault-ca
      mountPath: /etc/vault
      readOnly: true
  volumes:
  - name: avp-config
    configMap:
      name: avp-plugin-config
  - name: avp-tmp
    emptyDir: {}
  - name: avp-cache
    emptyDir:
      medium: Memory
  - name: avp-token
    projected:
      sources:
      - serviceAccountToken:
          path: token
          audience: vault
          expirationSeconds: 600
  - name: vault-ca
    configMap:
      name: vault-ca
```

Configure el rol `argocd-readonly` de Vault para el ServiceAccount `argocd/argocd-repo-server`, con audience=vault, una política de lectura de ámbito restringido y una cuenta revisora de tokens adecuada. Proporcione la clave `ca.crt` en el ConfigMap `vault-ca` y un certificado TLS válido para Vault. No sustituya estos requisitos por permisos amplios de Kubernetes en repo-server.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: my-app
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/myorg/myapp.git
    targetRevision: main
    path: manifests
    plugin:
      name: argocd-vault-plugin
  destination:
    server: https://kubernetes.default.svc
    namespace: my-app
```

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: db-secret
  namespace: my-app
  annotations:
    avp.kubernetes.io/path: secret/data/my-app/database
type: Opaque
stringData:
  username: <username>
  password: <password>
```

Limite el Application, el proyecto, el repositorio y las rutas KV de Vault al entorno previsto. Las credenciales compartidas por un sidecar no constituyen un límite de aislamiento entre proyectos que no confían entre sí.

### SOPS (Secrets OPerationS)

Este ejemplo usa SOPS 3.13.3 y KSOPS 4.5.1. Mantenga el destinatario público de age separado de su identidad privada. Sustituya el destinatario ilustrativo y mantenga la clave privada fuera de Git.

```yaml
creation_rules:
- path_regex: ^secrets/.*\.enc\.yaml$
  encrypted_regex: ^(data|stringData)$
  age: age1_REPLACE_WITH_YOUR_PUBLIC_RECIPIENT
```

```bash
set -euo pipefail
umask 077
: "${KUBERNETES_SECRET_FILE:?Provide a protected Secret YAML file outside Git}"
mkdir -p secrets
sops --encrypt --filename-override secrets/db-secret.enc.yaml \
  "$KUBERNETES_SECRET_FILE" > secrets/db-secret.enc.yaml
test -s secrets/db-secret.enc.yaml
```

`creation_rules` coincide con la ruta de entrada/`filename-override`, no con el destino de la redirección del shell. Argo CD no descifra SOPS automáticamente de forma predeterminada: necesita el ejecutable KSOPS, la compatibilidad de Kustomize con alpha/exec y las credenciales de descifrado.

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: my-app
generators:
- secret-generator.yaml
```

```yaml
apiVersion: viaduct.ai/v1
kind: ksops
metadata:
  name: secret-generator
  annotations:
    config.kubernetes.io/function: |
      exec:
        path: ksops
files:
- secrets/db-secret.enc.yaml
```

Los siguientes valores de Helm son para una instancia existente de Argo CD restringida a repositorios de confianza. La compatibilidad global con exec confía en la ejecución de código proporcionado por el repositorio; no la considere un mecanismo de aislamiento entre proyectos que no sean de confianza. Para entornos nuevos, prefiera la administración de Secrets en el clúster de destino.

```yaml
configs:
  cm:
    kustomize.buildOptions: --enable-alpha-plugins --enable-exec
repoServer:
  env:
  - name: SOPS_AGE_KEY_FILE
    value: /etc/sops-age/key.txt
  volumes:
  - name: ksops-tools
    emptyDir: {}
  - name: sops-age
    secret:
      secretName: sops-age
  initContainers:
  - name: install-ksops
    image: viaductoss/ksops:v4.5.1
    command:
    - /usr/local/bin/ksops
    - install
    - --with-kustomize
    - /custom-tools
    volumeMounts:
    - name: ksops-tools
      mountPath: /custom-tools
  volumeMounts:
  - name: ksops-tools
    mountPath: /usr/local/bin/kustomize
    subPath: kustomize
  - name: ksops-tools
    mountPath: /usr/local/bin/ksops
    subPath: ksops
  - name: sops-age
    mountPath: /etc/sops-age
    readOnly: true
```

```bash
# Create the Secret from an existing protected age identity file.
kubectl create secret generic sops-age -n argocd \
  --from-file=key.txt=./age-identity.txt
# Validate in a protected local environment; generated output contains plaintext.
umask 077
render_dir="$(mktemp -d)"
trap 'rm -rf "$render_dir"' EXIT
kustomize build --enable-alpha-plugins --enable-exec . > "$render_dir/rendered.yaml"
```

No confirme el resultado descifrado ni la identidad privada. Estas instalaciones de plugins son alternativas; combinarlas requiere fusionar explícitamente las matrices de valores, los permisos y los ámbitos de las claves.

## Configuración de TLS

### Certificado del servidor

En producción, use una CA de confianza y SAN correctos. Importe los certificados proporcionados externamente desde archivos protegidos; mantenga las claves privadas fuera de Git.

```bash
: "${TLS_CERT_FILE:?Provide the certificate chain file}"
: "${TLS_KEY_FILE:?Provide the protected private-key file}"
kubectl create secret tls argocd-server-tls -n argocd \
  --cert="$TLS_CERT_FILE" --key="$TLS_KEY_FILE" --dry-run=client -o yaml \
  | kubectl apply --server-side -f -
```

Incluso un certificado autofirmado para desarrollo necesita SAN; por ejemplo, OpenSSL `-addext "subjectAltName=DNS:argocd.example.com"`. Configure la confianza del cliente en lugar de usar --insecure como opción predeterminada en producción.

### Ejemplo de cert-manager

Se supone que cert-manager y un ClusterIssuer de confianza llamado letsencrypt-prod ya están configurados. Prepare un solver apropiado, como DNS01, para los servicios privados. No base las nuevas instalaciones en la integración HTTP01 retirada de ingress-nginx.

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: argocd-server-tls
  namespace: argocd
spec:
  secretName: argocd-server-tls
  issuerRef:
    name: letsencrypt-prod
    kind: ClusterIssuer
  dnsNames:
  - argocd.example.com
  privateKey:
    algorithm: RSA
    size: 4096
```

### TLS con Gateway API

Se supone que Envoy Gateway 1.9.1, GatewayClass eg y las CRD de Gateway API, incluida v1 BackendTLSPolicy, están instalados, y que el Certificate anterior está en estado Ready. Gateway y argocd-server usan el mismo certificado de confianza pública; mantenga `server.insecure` en false. Configure el DNS y el límite de acceso previsto, y use --grpc-web para la CLI.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: argocd-gateway
  namespace: argocd
spec:
  gatewayClassName: eg
  listeners:
  - name: https
    hostname: argocd.example.com
    port: 443
    protocol: HTTPS
    tls:
      mode: Terminate
      certificateRefs:
      - kind: Secret
        name: argocd-server-tls
    allowedRoutes:
      namespaces:
        from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: argocd-server
  namespace: argocd
spec:
  parentRefs:
  - name: argocd-gateway
    sectionName: https
  hostnames:
  - argocd.example.com
  rules:
  - backendRefs:
    - name: argocd-server
      port: 443
---
apiVersion: gateway.networking.k8s.io/v1
kind: BackendTLSPolicy
metadata:
  name: argocd-server
  namespace: argocd
spec:
  targetRefs:
  - group: ''
    kind: Service
    name: argocd-server
    sectionName: https
  validation:
    hostname: argocd.example.com
    wellKnownCACertificates: System
```

`wellKnownCACertificates:System` presupone la confianza en una CA pública. Para certificados internos o autofirmados, configure `caCertificateRefs` con la CA de confianza correspondiente. Compruebe los listeners de Gateway, los estados Accepted/ResolvedRefs de Route y la validación del certificado del backend.

### Confianza en la CA de Git frente a TLS RPC interno

`argocd-tls-certs-cm` establece la confianza para los endpoints HTTPS privados de Git/Helm; no es el certificado de servicio propio de repo-server.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-tls-certs-cm
  namespace: argocd
data:
  git.example.com: REPLACE_WITH_VERIFIED_PUBLIC_CA_PEM
```

El RPC interno de repo-server puede cifrarse sin validar el certificado del servidor de forma predeterminada. Proporcione un `argocd-repo-server-tls` persistente con SAN de DNS de servicio y reinicie repo-server. Monte la CA de confianza y use `--repo-server-ca-cert-path` en server/application-controller/applicationset-controller, y `--argocd-repo-server-ca-cert-path` en notifications-controller. Prefiera el método de la ruta de CA a las opciones obsoletas strict-tls. Esto no es mTLS por sí solo; siga la [guía de mTLS](https://github.com/argoproj/argo-cd/blob/v3.5.2/docs/operator-manual/mtls.md) para los certificados de cliente.

## Registro de auditoría

`server.audit.enabled/path` no son opciones compatibles en 3.5.2. Configure los registros stdout de los componentes, combine los cambios con el `argocd-cmd-params-cm` existente y luego reinicie las cargas de trabajo correspondientes.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cmd-params-cm
  namespace: argocd
data:
  server.log.format: json
  server.log.level: info
  controller.log.format: json
  controller.log.level: info
  reposerver.log.format: json
  reposerver.log.level: info
```

```bash
kubectl logs -n argocd deployment/argocd-server --tail=100
```

Los campos y eventos reales varían según el componente y la versión. No considere una única secuencia de registros operativos como un registro de auditoría completo; correlacione los eventos de Argo CD/Kubernetes, los registros de auditoría de la API de Kubernetes o EKS y el historial de Git, aplicando una política de retención. Evite que los secretos aparezcan en registros de depuración y en la salida de manifiestos renderizados.

### Ejemplo de recopilación en CloudWatch

Combine esto con una implementación existente de Fluent Bit/observabilidad a nivel de nodo. Configure por separado los montajes de registros de contenedores/DB, `parsers.conf`, los permisos de IAM y el acceso a la red. stdout no se recopila conectando un volumen compartido vacío `audit.log`.

```ini
[SERVICE]
    Parsers_File      /fluent-bit/etc/parsers.conf
[INPUT]
    Name              tail
    Tag               argocd.*
    Path              /var/log/containers/argocd-server-*_argocd_*.log
    multiline.parser  docker, cri
    DB                /var/log/fluent-bit/argocd.db
    Mem_Buf_Limit     10MB
    Skip_Long_Lines   On
[OUTPUT]
    Name              cloudwatch_logs
    Match             argocd.*
    region            ap-northeast-2
    log_group_name    /aws/eks/example-cluster/argocd
    log_stream_prefix argocd-
    auto_create_group false
    log_key           log
```

Cree de antemano el grupo de registros con la configuración de retención y cifrado, y sustituya el grupo/la región. Limite los permisos de flujo/eventos del recopilador a ese grupo. El entramado CRI de containerd y el JSON de la aplicación son capas distintas.

## Seguridad de la red

Estas son plantillas de políticas básicas para configuraciones sin alta disponibilidad. El CNI debe admitir y aplicar NetworkPolicy. Las reglas de autorización de las políticas que seleccionan el mismo Pod son aditivas, así que revise también las políticas amplias existentes. Sustituya el namespace/las etiquetas del plano de datos de Gateway y las direcciones de DNS, API/Git/IdP por las de la implementación real.

192.0.2.10 (API), 198.51.100.10 (Git) y 198.51.100.20 (IdP) son direcciones destinadas únicamente a la documentación. NetworkPolicy estándar no puede seleccionar FQDN; diseñe los destinos dinámicos con políticas FQDN compatibles con el CNI o con un proxy de salida administrado, teniendo en cuenta el comportamiento anterior y posterior a NAT.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: argocd-server-restricted
  namespace: argocd
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: argocd-server
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: envoy-gateway-system
    ports:
    - protocol: TCP
      port: 8080
  egress:
  - to:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-repo-server
    ports:
    - protocol: TCP
      port: 8081
  - to:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-redis
    ports:
    - protocol: TCP
      port: 6379
  - to:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-dex-server
    ports:
    - protocol: TCP
      port: 5556
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
  - to:
    - ipBlock:
        cidr: 192.0.2.10/32
    ports:
    - protocol: TCP
      port: 443
  - to:
    - ipBlock:
        cidr: 198.51.100.20/32
    ports:
    - protocol: TCP
      port: 443
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: argocd-repo-server-restricted
  namespace: argocd
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: argocd-repo-server
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-server
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-application-controller
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-applicationset-controller
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-notifications-controller
    ports:
    - protocol: TCP
      port: 8081
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
  - to:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-redis
    ports:
    - protocol: TCP
      port: 6379
  - to:
    - ipBlock:
        cidr: 198.51.100.10/32
    ports:
    - protocol: TCP
      port: 443
    - protocol: TCP
      port: 22
```

Redis HA/proxies, NodeLocal DNS, recopiladores de métricas, Dex LDAP/SAML/OIDC, AVP Vault/KMS y los componentes adicionales requieren los flujos correspondientes. Estas dos políticas no constituyen un inventario completo de la implementación. Evalúe Pod Security en modo audit/warn antes de aplicarlo a las cargas de trabajo existentes.

## Credenciales de repositorio

Los manifiestos de Secret que aparecen a continuación solo muestran la estructura. Limite los PAT a los repositorios y permisos de lectura necesarios, y las GitHub Apps al ámbito apropiado de instalación/lectura de Contents. Proporcione las credenciales mediante la administración externa de secretos o archivos protegidos. Configure las claves de host SSH verificadas en `argocd-ssh-known-hosts-cm`. `repo-creds.url` es un prefijo de URL, no un patrón glob; prevalece la coincidencia más larga y las plantillas no reemplazan las credenciales propias de un Secret de repositorio.

### HTTPS con token de acceso personal

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: repo-creds-github
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repo-creds
type: Opaque
stringData:
  type: git
  url: https://github.com/myorg/
  password: ghp_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
  username: git
```

### Autenticación con clave SSH

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: private-repo-ssh
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: git@github.com:myorg/private-repo.git
  sshPrivateKey: |
    -----BEGIN OPENSSH PRIVATE KEY-----
    b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW
    ...
    -----END OPENSSH PRIVATE KEY-----
```

### Autenticación de GitHub App

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: repo-creds-github-app
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repo-creds
type: Opaque
stringData:
  type: git
  url: https://github.com/myorg/
  githubAppID: '123456'
  githubAppInstallationID: '12345678'
  githubAppPrivateKey: |
    -----BEGIN RSA PRIVATE KEY-----
    ...
    -----END RSA PRIVATE KEY-----
```

### Credenciales de repositorio Helm

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: helm-repo-creds
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: helm
  name: private-charts
  url: https://charts.example.com
  username: repo-reader
  password: REPLACE_FROM_SECRET_MANAGER
```

## Verificación de firmas GPG

Use el formato `sourceIntegrity` incorporado en Argo CD 3.5. Verifica commits de Git y etiquetas anotadas, no las firmas de Helm/OCI/imágenes. Un Secret arbitrario o una clave de ConfigMap llamada `developer1.asc` no registra una clave de confianza.

```bash
gpg --armor --export YOUR_VERIFIED_KEY_ID > public-key.asc
argocd gpg add --from public-key.asc
argocd gpg list
```

Verifique la huella digital de la clave pública por un canal alternativo antes de importarla. Las entradas declarativas del conjunto de claves pertenecen a `argocd-gpg-keys-cm` y deben usar el ID real de la clave GPG. Sustituya el valor ilustrativo 0123456789ABCDEF por una clave importada de la organización. Elimine `signatureKeys` heredado al migrar a `sourceIntegrity`.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: secure-project
  namespace: argocd
spec:
  sourceRepos:
  - https://github.com/myorg/secure-repo
  destinations:
  - namespace: my-app
    server: https://kubernetes.default.svc
  clusterResourceWhitelist: []
  sourceIntegrity:
    git:
      policies:
      - repos:
        - url: '*'
        gpg:
          mode: head
          keys:
          - 0123456789ABCDEF
```

`head` verifica el commit de destino o la etiqueta anotada; la verificación estricta del historial es una política distinta. Las fuentes que no coincidan no se verifican. `sourceNamespaces` controla los namespaces permitidos para los CR de Application, no las claves de firma.

```bash
# Repository-local configuration; replace the key ID first.
git config user.signingkey YOUR_VERIFIED_KEY_ID
git config commit.gpgsign true
git commit -S -m "Signed change"
git log --show-signature -1
```



## Referencias

- [Administración de secretos de Argo CD 3.5.2](https://github.com/argoproj/argo-cd/blob/v3.5.2/docs/operator-manual/secret-management.md)
- [Configuración de CMP sidecar](https://github.com/argoproj/argo-cd/blob/v3.5.2/docs/operator-manual/config-management-plugins.md)
- [Límites de confianza de TLS](https://github.com/argoproj/argo-cd/blob/v3.5.2/docs/operator-manual/tls.md)
- [SAML de IAM Identity Center](https://github.com/argoproj/argo-cd/blob/v3.5.2/docs/operator-manual/user-management/identity-center.md)
- [KSOPS 4.5.1](https://github.com/viaduct-ai/kustomize-sops/tree/v4.5.1)

## Cuestionario

Para poner a prueba lo que aprendió, pruebe el [cuestionario de seguridad de ArgoCD](../../quizzes/gitops/argocd/07-security-quiz.md).
