# ArgoCD

> **Review baseline**: Argo CD 3.5.2, Argo Rollouts 1.10.0; Argo CD manifest pins updated to patch 3.5.5 after release-note review (examples not re-run)
> **Last Updated**: December 21, 2026

## Table of Contents
- [What is ArgoCD?](#what-is-argocd)
- [Key Benefits](#key-benefits)
- [Architecture Overview](#architecture-overview)
- [Core Concepts](#core-concepts)
- [Sub-Guide Navigation](#sub-guide-navigation)
- [Quick Start](#quick-start)
- [Version Compatibility](#version-compatibility)

## What is ArgoCD?

ArgoCD is a declarative, GitOps continuous delivery tool for Kubernetes. It automates the deployment of applications to Kubernetes clusters by synchronizing the desired state defined in Git repositories with the actual state in the cluster.

Argo CD is part of the CNCF Graduated Argo project. Adoption alone does not establish suitability for a particular security or availability requirement.

![Architecture diagram showing ArgoCD's control plane fetching manifests from Git, Helm, and OCI sources through its Repo Server, with the Application Controller reconciling and syncing them into managed Kubernetes clusters, while users reach the API Server through the web UI, CLI, or gRPC API.](../../.gitbook/assets/en-gitops-argocd-overview-0.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-overview-0.html)

## Key Benefits

### GitOps Native

- **Git as Single Source of Truth**: All application configurations stored in Git
- **Declarative Deployments**: Define desired state, ArgoCD handles the rest
- **Audit Trail**: Complete history of all changes via Git commits
- **Rollback**: Redeploy retained configuration revisions; database/external-state recovery is separate

### Multi-Cluster Management

- **Centralized Control**: Manage hundreds of clusters from a single ArgoCD instance
- **ApplicationSet**: Template-based multi-cluster deployments
- **Cluster Generator**: Dynamic cluster targeting based on labels

### Enterprise Ready

- **RBAC**: Fine-grained role-based access control
- **SSO Integration**: Direct OIDC or supported Dex connectors for other identity providers
- **Multi-Tenancy**: Project-based isolation
- **High Availability**: Production-ready HA deployment

### Developer Experience

- **Web UI**: Visual application management and monitoring
- **CLI**: Full-featured command-line interface
- **Notifications**: Slack, Teams, email, webhook integrations
- **Health Monitoring**: Built-in and custom health checks

## Architecture Overview

### Core Components

| Component | Description | Replicas (HA) |
|-----------|-------------|---------------|
| **API Server** | Handles all API requests, authentication, and RBAC | 2+ |
| **Repository Server** | Clones repos, generates manifests, caches results | 2+ |
| **Application Controller** | Monitors applications, reconciles state | 2+ (sharded) |
| **Redis** | Caching layer for repo server and controller | 3 (HA) |
| **Dex** | Optional identity broker; bundled in-memory storage is not safely scaled by adding replicas | 1 in the standard bundle |
| **Notification Controller** | Sends notifications on events | 1+ |
| **ApplicationSet Controller** | Manages ApplicationSet resources | 1+ |

### Data Flow

![Sequence diagram showing a user creating an ArgoCD application through the API Server, which renders manifests via the Repo Server, followed by the Application Controller repeatedly comparing desired and actual state against Kubernetes and applying changes on drift in a reconciliation loop.](../../.gitbook/assets/en-gitops-argocd-overview-1.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-overview-1.html)

## Core Concepts

### Application

The Application CRD is the primary resource in ArgoCD. It defines:
- **Source**: Where to get the manifests (Git repo, Helm chart, OCI)
- **Destination**: Where to deploy (cluster and namespace)
- **Sync Policy**: How to handle synchronization

### Project

Projects provide logical grouping and access control:
- Restrict which repositories can be used
- Limit destination clusters and namespaces
- Define allowed/denied resources

### ApplicationSet

ApplicationSet enables managing multiple applications from a single definition using generators:
- **List Generator**: Static list of values
- **Cluster Generator**: Target registered clusters
- **Git Generator**: Scan repository directories/files
- **Matrix/Merge**: Combine multiple generators

### Sync

Synchronization brings the cluster state to match the desired state:
- **Manual Sync**: User-triggered
- **Auto Sync**: Automatic on Git changes
- **Self-Heal**: Correct drift automatically
- **Prune**: Remove orphaned resources

## Sub-Guide Navigation

| Guide | Description |
|-------|-------------|
| [Installation](01-installation.md) | Installation methods, CLI setup, HA configuration, EKS integration |
| [Applications](02-applications.md) | Application CRD, source types, health checks, hooks, App of Apps |
| [Sync Strategies](03-sync-strategies.md) | Sync policies, waves, windows, diffing, retry configuration |
| [ApplicationSets](04-applicationsets.md) | All generators, templating, progressive sync, multi-cluster patterns |
| [Traffic Management](05-traffic-management.md) | Argo Rollouts, blue-green, canary, analysis, ingress integration |
| [Projects & RBAC](06-projects-rbac.md) | AppProject, RBAC policies, multi-tenancy, JWT tokens |
| [Security](07-security.md) | SSO integration, secret management, TLS, audit logging |
| [Notifications](08-notifications.md) | Notification services, triggers, templates, subscriptions |
| [Best Practices](09-best-practices.md) | Repository patterns, performance tuning, troubleshooting, EKS tips |
| [Rollouts Experiments Deep Dive](10-rollouts-experiment.md) | Experiment CRD, ephemeral ReplicaSet validation, AnalysisRun verdicts |

## Quick Start

### 1. Install ArgoCD

This is a self-managed non-HA evaluation example. Prepare a compatible cluster, CRD/RBAC permissions and an empty dedicated namespace; use the [installation guide](01-installation.md) for production HA/authentication/upgrade decisions.

```bash
# Create namespace
kubectl create namespace argocd

# Install ArgoCD
kubectl apply --server-side -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.5.5/manifests/install.yaml

# Wait for pods to be ready
kubectl wait --for=condition=Ready pods --all -n argocd --timeout=300s
```

### 2. Access the UI

```bash
# Port forward to access locally
kubectl port-forward svc/argocd-server -n argocd 8080:443
```

### 3. Get Initial Password

```bash
# Retrieve the initial admin password
kubectl -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath="{.data.password}" | base64 -d && echo
```

### 4. Login via CLI

Install the matching OS/architecture CLI and verify release checksums as shown in the [installation guide](01-installation.md). Keep port forwarding running in another terminal.

```bash
# Install CLI (macOS)
brew install argocd

# Login
argocd login localhost:8080

# Change the bootstrap password
argocd account update-password
kubectl -n argocd delete secret argocd-initial-admin-secret
```

### 5. Deploy Your First Application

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

Or declaratively:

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

## Version Compatibility

The reviewed baseline is **Argo CD 3.5.2 / Helm chart 10.8.4**; the manifest examples were updated to patch 3.5.5 after release-note review (not re-run). Chart 10.8.4 still deploys Argo CD v3.5.2; 3.5.5 first ships in chart 10.10.3. Application and installation-chart versions differ. Argo CD patches the three most recent minor lines; older lines are EOL.

### Tested Kubernetes Combinations

| Argo CD | Kubernetes |
|---|---|
| 3.5 | 1.36, 1.35, 1.34, 1.33 |
| 3.4 | 1.35, 1.34, 1.33, 1.32 |
| 3.3 | 1.35, 1.34, 1.33, 1.32 |

This is the upstream test matrix recorded in the 3.5.5 repository. It differs from a chart's minimum kubeVersion constraint, Kubernetes/EKS support windows and the managed Argo CD version policy. There is no one-to-one EKS-minor-to-Argo-CD-minor mapping.

### Recent Releases

- 3.5.0: released **2026-08-04**. Check migration guidance for changes including the server's Helm 4 renderer.
- 3.5.1: released 2026-08-12.
- 3.5.2: released 2026-08-27.
- 3.5.3: released 2026-09-14. Bug fixes (health checks, sync retry state, UI).
- 3.5.4: released 2026-10-06. A **security patch release**: it fixes four CRITICAL issues, namely command execution in the repo-server via a Kustomize remote ref and via a Kustomize Helm config home, repo-server file reads via a Jsonnet import, and AppProject restrictions bypassed by PreDelete/PostDelete hooks (CVE-2026-77459). The same fixes were backported in v3.4.10/v3.3.15. Behavior changes: Kustomize builds no longer honor `helmGlobals.configHome`, and OCI manifests over 4 MiB are rejected; review the [release notes](https://github.com/argoproj/argo-cd/releases/tag/v3.5.4) before upgrading.
- 3.5.5: released 2026-10-12. A bug-fix patch release (stale manifests and a goroutine leak in the repo-server after a CMP failure, OCI cache behavior, and more); v3.4.11/v3.3.16 were published the same day. See the [release notes](https://github.com/argoproj/argo-cd/releases/tag/v3.5.5).
- 3.5.6: released 2026-10-20. A bug-fix patch release; v3.4.12 (2026-10-21) and v3.3.17 (2026-10-20) were published in the same window. See the [release notes](https://github.com/argoproj/argo-cd/releases/tag/v3.5.6).
- 3.3.18: released 2026-10-22. Contains a **security fix** for the 3.3 line that distrusts the compromised eMudhra CA certificates (the intermediate-CA compromise disclosed October 20, 2026, patched across the ecosystem). See the [release notes](https://github.com/argoproj/argo-cd/releases/tag/v3.3.18).
- [3.6.0-rc1](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc1): first release candidate of the 3.6 line, published 2026-09-15. Not a production baseline.
- [3.6.0-rc3](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc3): release candidate of the 3.6 line, published 2026-10-15. Likewise not a production baseline.
- [3.6.0-rc4](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc4): latest release candidate of the 3.6 line, published 2026-10-22. Likewise not a production baseline.
- 3.5.7: released 2026-11-02. A bug-fix patch release; v3.4.13 and v3.3.19 were published the same day. See the [release notes](https://github.com/argoproj/argo-cd/releases/tag/v3.5.7).
- 3.6.0: released **2026-11-03**, the GA release of the 3.6 line (ApplicationSet progressive-sync metrics/conditions and forced-refresh annotations, configurable Dex storage and TLS settings, hibernate/rehydrate actions for CloudNativePG clusters, and more). The bug-fix patch v3.6.1 followed on 2026-11-04. This document's review baseline remains 3.5.x; read the [upgrade guidance and release notes](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0) before moving a minor version.
- 3.6.3: released 2026-11-24. A **security patch release** fixing seven advisories; the four HIGH issues are repository create with upsert overwriting existing repositories without the update permission (GHSA-mfgm-4p7x-3ccr), a single unauthenticated request crashing the API server (GHSA-w7rw-fg89-2cjf), stored XSS via the Helm chart home link (GHSA-rxm8-qc6h-3c8h), and the ApplicationSet delete API ignoring the allowed ApplicationSet namespaces (GHSA-rvmf-gjc9-wjgq). The same fixes were backported in v3.5.9/v3.4.15 the same day. **Potentially breaking**: Helm release names (`spec.source.helm.releaseName`) are now passed to Helm literally instead of being evaluated as templates and must be valid Helm release names; manifest generation fails for Applications that relied on template syntax. Review the [release notes](https://github.com/argoproj/argo-cd/releases/tag/v3.6.3) before upgrading.
- 3.6.4: released 2026-12-02, a bug-fix patch release; v3.5.10 and v3.4.16 were published 2026-12-01. These follow the late-November patches v3.6.2 (which upgraded the dlclark/regexp2 dependency for CVE-2026-77299) and the 2026-11-24 v3.6.3/v3.5.9/v3.4.15 set, which carried security fixes for seven advisories. See the [release notes](https://github.com/argoproj/argo-cd/releases/tag/v3.6.4).
- 3.6.6: released 2026-12-10. **v3.6.5 was tagged but never published** — its release build failed, so no binaries or images exist and v3.6.6 is the next release after v3.6.4. It includes a **security patch** that upgrades the bundled Helm to 4.3.3 ([GHSA-93vf-7wpc-3qjq](https://github.com/helm/helm/security/advisories/GHSA-93vf-7wpc-3qjq)): Helm no longer resolves external `$ref`s (`http://`, `https://`, `file://`, including subchart schemas) in `values.schema.json`. Charts using such `$ref`s fail manifest generation; inline the referenced definitions in the chart schema, or work around it with `spec.source.helm.skipSchemaValidation: true`, which disables all schema validation. The bug-fix patches v3.5.12/v3.4.18 (Go 1.26.12, Kustomize 5.8.3) were published in the same window. See the [release notes](https://github.com/argoproj/argo-cd/releases/tag/v3.6.6).
- 3.6.7: released 2026-12-15, a **security patch release**, with the same fixes backported to v3.5.13/v3.4.19 the same day. This is the December 15, 2026 GHSA advisory patch set; it includes fixes so that `ARGOCD_GPG_ENABLED=false` no longer skips only the first source's integrity check, refusal of implicit bare repositories, no longer forwarding client-supplied Argo CD headers to extension backends, escaping text inserted into the status badge SVG, refusing a Helm post-renderer in the Kustomize Helm wrapper, and preventing a stack overflow in PodLogs on cyclic parentRefs. Review the [release notes](https://github.com/argoproj/argo-cd/releases/tag/v3.6.7) and upgrade.
- [3.7.0-rc1](https://github.com/argoproj/argo-cd/releases/tag/v3.7.0-rc1): first release candidate of the 3.7 line, published 2026-12-16. Not a production baseline.

### October 2026 Update: Argo CD 4.0 Visioning Begins

Per the [September 30 CNCF post](https://www.cncf.io/blog/2026/09/30/argocon-north-america-2026-what-to-expect-as-the-argo-community-looks-toward-cd-4-0/), the Argo community has begun the visioning process for Argo CD 4.0, and ArgoCon North America 2026 (a full-day, two-track event co-located with KubeCon NA) will open with maintainer keynotes covering recent developments and upcoming versions. This is early roadmap direction-setting; 4.0 features and timing are not yet committed.

### Argo Rollouts

Rollouts is a separate controller and can be used without Argo CD. This review uses its 1.10.0 documentation. Validate Rollouts CRDs/controller, traffic plugins, Kubernetes and Argo CD health-check integration instead of mapping unrelated product version numbers.

### EKS Managed Argo CD Capability

EKS Capability for Argo CD is a distinct operating model from a self-managed installation. Its custom configuration applies only to **supported** argocd-cm keys, in the capability-configured namespace and with the label `app.kubernetes.io/part-of: argocd`. Unsupported keys/flags are ignored; do not assume standard Lua libraries or arbitrary execution plugins are available. See the [managed configuration guide](https://docs.aws.amazon.com/eks/latest/userguide/argocd-configure-settings.html).

In October 2026 testing, even the local cluster had to be registered with a cluster Secret using its EKS ARN, and the auto-created access entry could not sync until `AmazonEKSEditPolicy` and `AmazonEKSAdminViewPolicy` were both attached. Default Git polling took 342–697 seconds from commit to Synced; a GitHub webhook brought it to about 7 seconds. Sign-in is IAM Identity Center only, CMP and `argocd admin` are unavailable, and AWS chooses the version. Argo CD Notifications, previously unavailable, is supported since the [November 3, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-argo-cd-notifications/), including Amazon SQS/EventBridge delivery via the IAM Capability Role and third-party tokens referenced from AWS Secrets Manager. For permissions, multi-cluster layouts, version preparedness and the self-managed comparison, see [EKS Capabilities](../../eks/13-eks-capabilities.md).

## Next Steps

1. **[Installation Guide](01-installation.md)**: Set up ArgoCD for production
2. **[Applications Guide](02-applications.md)**: Learn about Application CRD
3. **[ApplicationSets Guide](04-applicationsets.md)**: Multi-cluster deployments

## Resources

- [ArgoCD Official Documentation](https://argo-cd.readthedocs.io/)
- [ArgoCD GitHub Repository](https://github.com/argoproj/argo-cd)
- [Argo Rollouts Documentation](https://argoproj.github.io/argo-rollouts/)
- [CNCF ArgoCD Project Page](https://www.cncf.io/projects/argo/)

## Quiz

To test what you've learned, try the [ArgoCD installation quiz](../../quizzes/gitops/argocd/01-installation-quiz.md).

### Versioned Review Sources

- [Argo CD 3.5.5 tested Kubernetes versions](https://github.com/argoproj/argo-cd/blob/v3.5.5/docs/operator-manual/tested-kubernetes-versions.md)
- [Release support policy](https://github.com/argoproj/argo-cd/blob/v3.5.5/docs/developer-guide/release-process-and-cadence.md)
- [3.5.0 release](https://github.com/argoproj/argo-cd/releases/tag/v3.5.0)
- [3.5.2 release](https://github.com/argoproj/argo-cd/releases/tag/v3.5.2)
- [3.5.3 release](https://github.com/argoproj/argo-cd/releases/tag/v3.5.3)
- [3.5.4 release](https://github.com/argoproj/argo-cd/releases/tag/v3.5.4)
- [Chart 10.10.3 (first chart with Argo CD 3.5.5)](https://github.com/argoproj/argo-helm/releases/tag/argo-cd-10.10.3)
- [HA component behavior](https://github.com/argoproj/argo-cd/blob/v3.5.5/docs/operator-manual/high_availability.md)
