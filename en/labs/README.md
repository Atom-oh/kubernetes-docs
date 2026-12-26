# Lab Guide


> **Last Updated**: December 26, 2026

This section provides hands-on lab guides for practicing Kubernetes and related technologies. Each lab includes step-by-step instructions and verification methods, allowing you to confirm what you learned in theory in a real environment.

## Lab List

| # | Lab | Difficulty | Prerequisites |
|---|-----|------------|---------------|
| 1 | [Linux Basics Lab](basics/01-linux-basics-lab.md) | Beginner | Linux terminal access |
| 2 | [Linux Advanced Skills Lab](basics/02-linux-advanced-lab.md) | Beginner | Linux basics completed |
| 3 | [Container Technology Lab](basics/03-container-technology-lab.md) | Beginner | Docker installed |
| 4 | [Pods and Workloads Lab](core/02-pods-and-workloads-lab.md) | Beginner | kubectl, K8s cluster |
| 5 | [Services and Networking Lab](core/03-services-networking-lab.md) | Intermediate | kubectl, K8s cluster |
| 6 | [Storage Lab](core/04-storage-lab.md) | Intermediate | kubectl, K8s cluster |
| 7 | [ConfigMap and Secret Lab](core/05-configuration-secrets-lab.md) | Beginner | kubectl, K8s cluster |
| 8 | [EKS Cluster Creation Lab](eks/01-eks-cluster-creation-lab.md) | Intermediate | AWS CLI, eksctl |
| 9 | [Observability E2E: Series Introduction](observability/README.md) | Advanced | Approved AWS environment, Helm, Python |
| 10 | [Observability E2E: Infrastructure Setup](observability/01-infrastructure-setup-lab.md) | Intermediate | Series introduction and networking ready |
| 11 | [Observability E2E: Observability Stack](observability/02-observability-stack-lab.md) | Advanced | Part 1 completed |
| 12 | [Observability E2E: MSA Deployment and Canary](observability/03-msa-deployment-lab.md) | Advanced | Part 2 completed |
| 13 | [Observability E2E: Load Testing and Autoscaling](observability/04-load-testing-scaling-lab.md) | Intermediate | Part 3 completed |
| 14 | [Observability E2E: Alerting and AIOps](observability/05-alerting-aiops-lab.md) | Advanced | Part 4 completed |
| 15 | [Observability E2E: Distributed Tracing Analysis](observability/06-distributed-tracing-lab.md) | Advanced | Part 5 completed |
| 16 | [EKS Workload IAM Migration Lab](security/17-eks-workload-identity-migration-lab.md) | Advanced | Existing EKS cluster, AWS CLI, kubectl, jq |
| 17 | [ConfigMap Volume Update and File Reference Lab](kernel/05-configmap-volume-file-reference-lab.md) | Intermediate | Docker, kind, kubectl |
| 18 | [SSH Key Exchange, Host Key and User Key Lab](networking/beginner/05-ssh-access-key-principles-lab.md) | Beginner | Docker |
| 19 | [Installed vs. Running Kernel Lab](kernel/06-installed-vs-running-kernel-lab.md) | Beginner | Docker, kind, kubectl |
| 20 | [Image Package Lists and Pods Lab](security/19-image-package-records-lab.md) | Intermediate | Docker, kind, kubectl, jq |
| 21 | [systemd Autostart and File Origin Lab](basics/07-systemd-autostart-file-origin-lab.md) | Beginner | Docker, kind, kubectl |

## Recommended Learning Path

1. **Basic Labs** (1→2→3→18→21): Learn Linux and container technology. Lab 18 observes an SSH connection between two containers, and lab 21 traces autostarted services and the origin of their files inside a kind node
2. **Core Labs** (4→19→7→17→5→6): Work with Kubernetes core resources. Lab 19 looks at the kernel that Pods and nodes share, and lab 17 at the volume update from lab 7 through inodes and file descriptors
3. **EKS Labs** (8): Operate clusters in a real cloud environment
4. **Observability Labs** (9→10→11→12→13→14→15): Build and operate an end-to-end observability stack
5. **Security Labs** (20→16): Lab 20 connects images that contain a package to running Pods on a local kind cluster, and lab 16 moves EKS workload IAM from the node role to IRSA and Pod Identity

## Lab Environment Setup

### Local Environment (for Basic/Container Labs)
- Linux terminal (WSL2, macOS Terminal, or Linux)
- Docker Desktop or Docker Engine

### Kubernetes Environment (for Core Labs)
Install tools for your OS/CPU architecture and follow each lab’s cluster/version requirements. Do not install a Linux AMD64 binary unchanged on macOS or ARM.

```bash
kubectl version --client
kubectl config current-context
```

### AWS Environment (for EKS Labs)
- AWS account and AWS CLI configured
- eksctl installed

## Lab Tips

- Check the **Prerequisites** for each lab first
- After running commands, compare with the **Expected output** to verify correct operation
- Use **hints** when you get stuck
- After completing the lab, always run the commands in the **Cleanup** section to delete resources
