> [한국어 버전](https://www.atomai.click/kubernetes-docs/ko/)

# Kubernetes and Amazon EKS Training Content
[![GitBook](https://img.shields.io/static/v1?message=Documented%20on%20GitBook&logo=gitbook&logoColor=ffffff&label=%20&labelColor=5c5c5c&color=3F89A1)](https://www.gitbook.com/preview?utm_source=gitbook_readme_badge&utm_medium=organic&utm_campaign=preview_documentation&utm_content=link)

This repository is a comprehensive cloud guidebook covering Linux and container fundamentals, Kubernetes and Amazon EKS, networking, service mesh, storage, databases, data pipelines, AI/ML, and security & operations. Alongside the learning materials it provides benchmark data measured on real AWS environments, plus topic quizzes and selected hands-on labs.

## Learning Materials and Quizzes

This training content provides quizzes for each topic along with the learning materials. You can test and reinforce what you've learned through the quizzes. Each quiz is designed with toggle-style answers that are hidden, allowing you to attempt the questions first before revealing the answers.

- [Learning Materials Table of Contents](#table-of-contents) - Learning materials by topic
- [Quiz Collection](./quizzes/README.md) - Quizzes by topic
- [Guidebook Roadmap](./roadmap.md) - The full learning map and recommended learning paths | [Quiz](./quizzes/roadmap-quiz.md)
- [Reading with LLMs](./llm-guide.md) - Find and read source material through llms.txt, the manifest and MCP | [Quiz](./quizzes/llm-guide-quiz.md)

## Table of Contents

### News
- [Weekly News](./news/README.md) - Latest Kubernetes/EKS ecosystem news digests

### Linux & Container
1. [Linux Basics](./basics/01-linux-basics.md) | [Quiz](./quizzes/basics/01-linux-basics-quiz.md) | [Lab](./labs/basics/01-linux-basics-lab.md)
2. [Linux Operations Skills](./basics/02-linux-advanced.md) | [Quiz](./quizzes/basics/02-linux-advanced-quiz.md) | [Lab](./labs/basics/02-linux-advanced-lab.md)
3. [Container Technology](./basics/03-container-technology.md) | [Quiz](./quizzes/basics/03-container-technology-quiz.md) | [Lab](./labs/basics/03-container-technology-lab.md)
4. [eBPF Fundamentals and Practical Applications](./basics/05-ebpf-fundamentals.md) | [Quiz](./quizzes/basics/05-ebpf-fundamentals-quiz.md)
5. [Principles of systemd Autostart and File Origin](./basics/07-systemd-autostart-file-origin.md) | [Quiz](./quizzes/basics/07-systemd-autostart-file-origin-quiz.md) | [Lab](./labs/basics/07-systemd-autostart-file-origin-lab.md)

### Linux Kernel
1. [Linux Kernel Overview](./kernel/README.md)
2. [What the Kernel Does When cat Reads a File](./kernel/00-cat-system-calls.md) | [Quiz](./quizzes/kernel/00-cat-system-calls-quiz.md)
3. [Kernel Features Behind Containers](./kernel/01-container-primitives.md) | [Quiz](./quizzes/kernel/01-container-primitives-quiz.md)
4. [Kernel Networking Stack](./kernel/02-network-stack.md) | [Quiz](./quizzes/kernel/02-network-stack-quiz.md)
5. [EKS Node Kernel Tuning](./kernel/03-eks-node-tuning.md) | [Quiz](./quizzes/kernel/03-eks-node-tuning-quiz.md)
6. [Kernel-Sharing Containers](./kernel/04-containers-share-kernel.md) | [Quiz](./quizzes/kernel/04-containers-share-kernel-quiz.md)
7. [Principles of ConfigMap Volume Updates and File References](./kernel/05-configmap-volume-file-reference.md) | [Quiz](./quizzes/kernel/05-configmap-volume-file-reference-quiz.md) | [Lab](./labs/kernel/05-configmap-volume-file-reference-lab.md)
8. [Principles of Installed and Running Kernels](./kernel/06-installed-vs-running-kernel.md) | [Quiz](./quizzes/kernel/06-installed-vs-running-kernel-quiz.md) | [Lab](./labs/kernel/06-installed-vs-running-kernel-lab.md)

### Kubernetes Core Concepts
1. [Introduction to Kubernetes](./basics/04-kubernetes-introduction.md) | [Quiz](./quizzes/basics/04-kubernetes-introduction-quiz.md)
2. [Cluster Architecture](./core/01-cluster-architecture.md) | [Quiz](./quizzes/core/01-cluster-architecture-quiz.md)
3. [Pods and Workloads](./core/02-pods-and-workloads.md) | [Quiz](./quizzes/core/02-pods-and-workloads-quiz.md)
4. [Services and Networking](./core/03-services-networking.md) | [Quiz](./quizzes/core/03-services-networking-quiz.md)
5. [Storage](./core/04-storage.md) | [Quiz](./quizzes/core/04-storage-quiz.md)
6. [Configuration](./core/05-configuration-secrets.md) | [Quiz](./quizzes/core/05-configuration-secrets-quiz.md)
7. [Security](./core/06-security.md) | [Quiz](./quizzes/core/06-security-quiz.md)
8. [Policies](./core/07-policies.md) | [Quiz](./quizzes/core/07-policies-quiz.md)
9. [Scheduling, Preemption and Eviction](./core/08-scheduling-preemption-eviction.md) | [Quiz](./quizzes/core/08-scheduling-preemption-eviction-quiz.md) | [Lab](./labs/core/08-scheduling-preemption-eviction-lab.md)
10. [Cluster Administration](./core/09-cluster-administration.md) | [Quiz](./quizzes/core/09-cluster-administration-quiz.md)
11. [Windows in Kubernetes](./core/10-windows-in-kubernetes.md) | [Quiz](./quizzes/core/10-windows-in-kubernetes-quiz.md)
12. [Extending Kubernetes](./core/11-extending-kubernetes.md) | [Quiz](./quizzes/core/11-extending-kubernetes-quiz.md)
13. Custom Scheduler
   - [Part 1: Custom Scheduler Basics](./scheduling/01-custom-scheduler-part1.md) | [Quiz](./quizzes/scheduling/02-custom-scheduler-part1-quiz.md)
   - [Part 2: Scheduler Extensions and Framework](./scheduling/02-custom-scheduler-part2.md) | [Quiz](./quizzes/scheduling/02-custom-scheduler-part2-quiz.md)
   - [Part 3: Custom Scheduler Implementation Examples and Monitoring](./scheduling/03-custom-scheduler-part3.md) | [Quiz](./quizzes/scheduling/02-custom-scheduler-part3-quiz.md)
14. Autoscaling
   - [KEDA](./autoscaling/01-keda.md) | [Quiz](./quizzes/autoscaling/05-keda-quiz.md)
   - [Karpenter](./autoscaling/02-karpenter.md) | [Quiz](./quizzes/autoscaling/06-karpenter-quiz.md)
   - [Knative](./autoscaling/03-knative.md) | [Quiz](./quizzes/autoscaling/03-knative-quiz.md)
1. [Setting a CPU Target Tracking Threshold by Measurement](./autoscaling/04-cpu-target-tracking-threshold.md) | [Quiz](./quizzes/autoscaling/04-cpu-target-tracking-threshold-quiz.md)

### Amazon EKS
1. [Introduction to EKS](./eks/01-eks-introduction.md) | [Quiz](./quizzes/eks/01-eks-introduction-quiz.md)
2. EKS Cluster Creation
   - [Part 1: Prerequisites](./eks/02-eks-cluster-creation-part1.md) | [Quiz](./quizzes/eks/02-eks-cluster-creation-part1-quiz.md)
   - [Part 2: Creating Clusters with eksctl](./eks/02-eks-cluster-creation-part2.md) | [Quiz](./quizzes/eks/02-eks-cluster-creation-part2-quiz.md)
   - [Part 3: Creating Clusters with AWS Management Console and CLI](./eks/02-eks-cluster-creation-part3.md) | [Quiz](./quizzes/eks/02-eks-cluster-creation-part3-quiz.md)
   - [Part 4: Creating Clusters with Terraform and CDK](./eks/02-eks-cluster-creation-part4.md) | [Quiz](./quizzes/eks/02-eks-cluster-creation-part4-quiz.md)
   - [Part 5: Cluster Access, Validation, Upgrade and Deletion](./eks/02-eks-cluster-creation-part5.md) | [Quiz](./quizzes/eks/02-eks-cluster-creation-part5-quiz.md)
3. EKS Networking
   - [Part 1: Basic Concepts and VPC Configuration](./eks/03-eks-networking-part1.md) | [Quiz](./quizzes/eks/03-eks-networking-part1-quiz.md)
   - [Part 2: Services and Load Balancing, Network Policies](./eks/03-eks-networking-part2.md) | [Quiz](./quizzes/eks/03-eks-networking-part2-quiz.md)
   - [Part 3: Performance Optimization, Troubleshooting, Advanced Use Cases](./eks/03-eks-networking-part3.md) | [Quiz](./quizzes/eks/03-eks-networking-part3-quiz.md)
4. EKS Storage
   - [Part 1: Basic Concepts, EBS, EFS](./eks/04-eks-storage-part1.md) | [Quiz](./quizzes/eks/04-eks-storage-part1-quiz.md)
   - [Part 2: FSx for Lustre, S3, Snapshots, Volume Expansion, Performance Optimization](./eks/04-eks-storage-part2.md) | [Quiz](./quizzes/eks/04-eks-storage-part2-quiz.md)
   - [Part 3: Monitoring, Troubleshooting, Cost Optimization, Security](./eks/04-eks-storage-part3.md) | [Quiz](./quizzes/eks/04-eks-storage-part3-quiz.md)
5. [EKS Security](./eks/05-eks-security.md) | [Quiz](./quizzes/eks/05-eks-security-quiz.md)
   - [Cluster Access Authentication: IAM and Access Entries](./eks/05-eks-security-cluster-access.md) | [Quiz](./quizzes/eks/05-eks-security-cluster-access-quiz.md)
   - [IRSA and the OIDC Provider](./eks/05-eks-security-irsa-oidc.md) | [Quiz](./quizzes/eks/05-eks-security-irsa-oidc-quiz.md)
   - [EKS Pod Identity](./eks/05-eks-security-pod-identity.md) | [Quiz](./quizzes/eks/05-eks-security-pod-identity-quiz.md)
6. [EKS Monitoring and Logging](./eks/06-eks-monitoring-logging.md) | [Quiz](./quizzes/eks/06-eks-monitoring-logging-quiz.md)
7. [EKS Cost Optimization](./eks/07-eks-cost-optimization.md) | [Quiz](./quizzes/eks/07-eks-cost-optimization-quiz.md)
8. [EKS Upgrades](./eks/08-eks-upgrades.md) | [Quiz](./quizzes/eks/08-eks-upgrades-quiz.md)
9. [EKS Troubleshooting](./eks/09-eks-troubleshooting.md) | [Quiz](./quizzes/eks/09-eks-troubleshooting-quiz.md)
10. [EKS Resiliency and High Availability](./eks/10-eks-resiliency.md) | [Quiz](./quizzes/eks/10-eks-resiliency-quiz.md)
11. [EKS Advanced Debugging](./eks/11-eks-advanced-debugging.md) | [Quiz](./quizzes/eks/11-eks-advanced-debugging-quiz.md)
12. [Kubernetes Version Features and Roadmap](./eks/12-kubernetes-version-roadmap.md) | [Quiz](./quizzes/eks/12-kubernetes-version-roadmap-quiz.md)
13. [EKS Capabilities: Managed Argo CD, kro and ACK](./eks/13-eks-capabilities.md) | [Quiz](./quizzes/eks/13-eks-capabilities-quiz.md)

### EKS Hybrid Nodes
1. [EKS Hybrid Nodes Introduction](./eks-hybrid-nodes/README.md)
2. [Prerequisites](./eks-hybrid-nodes/01-prerequisites.md) | [Quiz](./quizzes/eks-hybrid-nodes/01-prerequisites-quiz.md)
3. [Network Configuration](./eks-hybrid-nodes/02-network-configuration.md) | [Quiz](./quizzes/eks-hybrid-nodes/02-network-configuration-quiz.md)
4. [Restricted-Internet Setup](./eks-hybrid-nodes/03-airgap-setup.md) | [Quiz](./quizzes/eks-hybrid-nodes/03-airgap-setup-quiz.md)
5. [Node Bootstrap](./eks-hybrid-nodes/04-node-bootstrap.md) | [Quiz](./quizzes/eks-hybrid-nodes/04-node-bootstrap-quiz.md)
6. [GPU Server Integration](./eks-hybrid-nodes/05-gpu-integration.md) | [Quiz](./quizzes/eks-hybrid-nodes/05-gpu-integration-quiz.md)
7. [Workload Placement Strategies](./eks-hybrid-nodes/06-workload-placement.md) | [Quiz](./quizzes/eks-hybrid-nodes/06-workload-placement-quiz.md)
8. [Node Lifecycle Management](./eks-hybrid-nodes/07-node-lifecycle.md) | [Quiz](./quizzes/eks-hybrid-nodes/07-node-lifecycle-quiz.md)
9. [Operations and Maintenance](./eks-hybrid-nodes/08-operations.md) | [Quiz](./quizzes/eks-hybrid-nodes/08-operations-quiz.md)
10. [Bare Metal OS Setup](./eks-hybrid-nodes/09-bare-metal-os-setup.md) | [Quiz](./quizzes/eks-hybrid-nodes/09-bare-metal-os-setup-quiz.md)
11. [Hybrid Nodes Gateway](./eks-hybrid-nodes/10-hybrid-nodes-gateway.md) | [Quiz](./quizzes/eks-hybrid-nodes/10-hybrid-nodes-gateway-quiz.md)
12. [Network Separation Security Review](./eks-hybrid-nodes/11-network-separation-security.md) | [Quiz](./quizzes/eks-hybrid-nodes/11-network-separation-security-quiz.md)
13. [Pod Connectivity Without SNAT and PrivateLink](./eks-hybrid-nodes/12-connectivity-validation.md) | [Quiz](./quizzes/eks-hybrid-nodes/12-connectivity-validation-quiz.md)

### EKS Auto Mode
1. [EKS Auto Mode Introduction](./eks-auto-mode/README.md)
2. [Getting Started](./eks-auto-mode/01-getting-started.md) | [Quiz](./quizzes/eks-auto-mode/01-getting-started-quiz.md)
3. [NodePool Configuration](./eks-auto-mode/02-nodepool-configuration.md) | [Quiz](./quizzes/eks-auto-mode/02-nodepool-configuration-quiz.md)
4. [Scaling Behavior](./eks-auto-mode/03-scaling-behavior.md) | [Quiz](./quizzes/eks-auto-mode/03-scaling-behavior-quiz.md)
5. [Spot Instance Strategies](./eks-auto-mode/04-spot-strategies.md) | [Quiz](./quizzes/eks-auto-mode/04-spot-strategies-quiz.md)
6. [Operations and Management](./eks-auto-mode/05-operations.md) | [Quiz](./quizzes/eks-auto-mode/05-operations-quiz.md)
7. [Cost Management](./eks-auto-mode/06-cost-management.md) | [Quiz](./quizzes/eks-auto-mode/06-cost-management-quiz.md)
8. [Node Lifecycle](./eks-auto-mode/07-node-lifecycle.md) | [Quiz](./quizzes/eks-auto-mode/07-node-lifecycle-quiz.md)
9. [Workload Optimization](./eks-auto-mode/08-workload-optimization.md) | [Quiz](./quizzes/eks-auto-mode/08-workload-optimization-quiz.md)
10. [Migration Guide](./eks-auto-mode/09-migration-guide.md) | [Quiz](./quizzes/eks-auto-mode/09-migration-guide-quiz.md)

### Networking

1. [Linux Networking from the Beginning](./networking/beginner/README.md)
   - [1. Linux and the CLI](./networking/beginner/01-linux-cli.md) | [Quiz](./quizzes/networking/beginner/01-linux-cli-quiz.md)
   - [2. Addresses and Interfaces](./networking/beginner/02-addressing-interfaces.md) | [Quiz](./quizzes/networking/beginner/02-addressing-interfaces-quiz.md)
   - [3. Persistent Network Configuration](./networking/beginner/03-persistent-configuration.md) | [Quiz](./quizzes/networking/beginner/03-persistent-configuration-quiz.md)
   - [4. DNS and Connectivity](./networking/beginner/04-dns-connectivity.md) | [Quiz](./quizzes/networking/beginner/04-dns-connectivity-quiz.md)
   - [5. Remote Access with SSH](./networking/beginner/05-ssh-access.md) | [Quiz](./quizzes/networking/beginner/05-ssh-access-quiz.md)
     - [Principles of SSH Key Exchange, Host Keys and User Keys](./networking/beginner/05-ssh-access-key-principles.md) | [Quiz](./quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md) | [Lab](./labs/networking/beginner/05-ssh-access-key-principles-lab.md)
   - [6. Firewalls and Host Security](./networking/beginner/06-firewalls-host-security.md) | [Quiz](./quizzes/networking/beginner/06-firewalls-host-security-quiz.md)
   - [7. Monitoring and Performance](./networking/beginner/07-monitoring-performance.md) | [Quiz](./quizzes/networking/beginner/07-monitoring-performance-quiz.md)
   - [8. Capstone and Cloud Connections](./networking/beginner/08-container-cloud-capstone.md) | [Quiz](./quizzes/networking/beginner/08-container-cloud-capstone-quiz.md)
2. [Expert Networking Path](./networking/expert/README.md)
   - [1. Protocol Projects](./networking/expert/01-protocol-projects.md) | [Quiz](./quizzes/networking/expert/01-protocol-projects-quiz.md)
   - [2. Routing Policy and Convergence](./networking/expert/02-routing-policy-convergence.md) | [Quiz](./quizzes/networking/expert/02-routing-policy-convergence-quiz.md)
   - [3. Data-Center EVPN/VXLAN](./networking/expert/03-datacenter-evpn.md) | [Quiz](./quizzes/networking/expert/03-datacenter-evpn-quiz.md)
   - [4. Linux Packet Paths and Performance](./networking/expert/04-linux-performance.md) | [Quiz](./quizzes/networking/expert/04-linux-performance-quiz.md)
   - [5. Cloud and CNI Design](./networking/expert/05-cloud-cni-design.md) | [Quiz](./quizzes/networking/expert/05-cloud-cni-design-quiz.md)
   - [6. Automation and Final Assessment](./networking/expert/06-automation-capstone.md) | [Quiz](./quizzes/networking/expert/06-automation-capstone-quiz.md)
   - [7. WAN and Hybrid Connectivity Design](./networking/expert/07-wan-hybrid-connectivity.md) | [Quiz](./quizzes/networking/expert/07-wan-hybrid-connectivity-quiz.md)
   - [8. CDN and Edge Delivery Design](./networking/expert/08-cdn-edge-delivery.md) | [Quiz](./quizzes/networking/expert/08-cdn-edge-delivery-quiz.md)
   - [9. Edge Security: WAF and DDoS Defense](./networking/expert/09-edge-security-waf-ddos.md) | [Quiz](./quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md)
   - [10. L3 Switches and L4 Switches: Forwarding Hardware and Load Balancing](./networking/expert/10-l3-l4-switching-load-balancing.md) | [Quiz](./quizzes/networking/expert/10-l3-l4-switching-load-balancing-quiz.md)
   - [11. WAF Rule Engineering: Rule Anatomy, OWASP CRS and AWS WAF Tuning](./networking/expert/11-waf-rule-engineering.md) | [Quiz](./quizzes/networking/expert/11-waf-rule-engineering-quiz.md)
3. [Kubernetes Networking Overview](./networking/README.md) | [Quiz](./quizzes/networking/00-networking-overview-quiz.md)
4. [Network Fundamentals: 25 Protocols](./basics/06-network-fundamentals-part1.md)
   - [Part 1: The Layer Model, Link and Routing Layers](./basics/06-network-fundamentals-part1.md) | [Quiz](./quizzes/basics/06-network-fundamentals-part1-quiz.md)
   - [Part 2: The Transport Layer and TLS](./basics/06-network-fundamentals-part2.md) | [Quiz](./quizzes/basics/06-network-fundamentals-part2-quiz.md)
   - [Part 3: Application Protocols](./basics/06-network-fundamentals-part3.md) | [Quiz](./quizzes/basics/06-network-fundamentals-part3-quiz.md)
   - [Part 4: A Request's Journey and the Cloud](./basics/06-network-fundamentals-part4.md) | [Quiz](./quizzes/basics/06-network-fundamentals-part4-quiz.md)
   - [Part 5: Network Devices, LAN and WAN Basics](./basics/06-network-fundamentals-part5.md) | [Quiz](./quizzes/basics/06-network-fundamentals-part5-quiz.md)
5. [Linux Network Diagnostics Practice](./networking/07-linux-network-diagnostics.md) | [Quiz](./quizzes/networking/07-linux-network-diagnostics-quiz.md)
6. [VPC CNI](./networking/01-vpc-cni.md) | [Quiz](./quizzes/networking/01-vpc-cni-quiz.md)
7. **Cilium Deep Dive**
   - [Cilium Introduction](./networking/cilium/README.md)
   - [Part 1: Introduction](./networking/cilium/01-introduction.md) | [Quiz](./quizzes/networking/cilium/01-introduction-quiz.md)
   - [Part 2: eBPF](./networking/cilium/02-ebpf.md) | [Quiz](./quizzes/networking/cilium/02-ebpf-quiz.md)
   - [Part 3: Networking](./networking/cilium/03-networking.md) | [Quiz](./quizzes/networking/cilium/03-networking-quiz.md)
   - [Part 4: IPAM and Policies](./networking/cilium/04-ipam-policy.md) | [Quiz](./quizzes/networking/cilium/04-ipam-policy-quiz.md)
   - [Part 5: L2-L7 Networking](./networking/cilium/05-l2-l7-networking.md) | [Quiz](./quizzes/networking/cilium/05-l2-l7-networking-quiz.md)
   - [Part 6: Security and Visibility](./networking/cilium/06-security-visibility.md) | [Quiz](./quizzes/networking/cilium/06-security-visibility-quiz.md)
   - [Part 7: Advanced Topics](./networking/cilium/07-advanced-topics.md) | [Quiz](./quizzes/networking/cilium/07-advanced-topics-quiz.md)
   - [Part 8: eBPF Datapath Internals](./networking/cilium/08-ebpf-datapath-internals.md) | [Quiz](./quizzes/networking/cilium/08-ebpf-datapath-internals-quiz.md)
   - [Part 9: Overlay and Native Routing](./networking/cilium/09-overlay-native-routing.md) | [Quiz](./quizzes/networking/cilium/09-overlay-native-routing-quiz.md)
   - [Part 10: IPAM Deep Dive](./networking/cilium/10-ipam-deep-dive.md) | [Quiz](./quizzes/networking/cilium/10-ipam-deep-dive-quiz.md)
   - [Part 11: BGP, Load Balancer IPs and Egress](./networking/cilium/11-bgp-lb-egress-edge.md) | [Quiz](./quizzes/networking/cilium/11-bgp-lb-egress-edge-quiz.md)
   - [Part 12: mTLS, Encryption and Identity](./networking/cilium/12-mtls-encryption-identity.md) | [Quiz](./quizzes/networking/cilium/12-mtls-encryption-identity-quiz.md)
   - [Part 13: Versions, Install/Upgrade and Cluster Mesh](./networking/cilium/13-clustermesh-install-upgrade.md) | [Quiz](./quizzes/networking/cilium/13-clustermesh-install-upgrade-quiz.md)
   - [Networking Concepts](./networking/cilium/networking-concepts.md) | [Quiz](./quizzes/networking/cilium/networking-concepts-quiz.md)
   - [Glossary](./networking/cilium/glossary.md) | [Quiz](./quizzes/networking/cilium/glossary-quiz.md)
8. **Calico Deep Dive**
   - [Calico Introduction](./networking/calico/README.md)
   - [Part 1: Introduction](./networking/calico/01-introduction.md) | [Quiz](./quizzes/networking/calico/01-introduction-quiz.md)
   - [Part 2: Architecture](./networking/calico/02-architecture.md) | [Quiz](./quizzes/networking/calico/02-architecture-quiz.md)
   - [Part 3: Networking Modes](./networking/calico/03-networking-modes.md) | [Quiz](./quizzes/networking/calico/03-networking-modes-quiz.md)
   - [Part 4: BGP Deep Dive](./networking/calico/04-bgp-deep-dive.md) | [Quiz](./quizzes/networking/calico/04-bgp-deep-dive-quiz.md)
   - [Part 5: Network Policy](./networking/calico/05-network-policy.md) | [Quiz](./quizzes/networking/calico/05-network-policy-quiz.md)
   - [Part 6: eBPF Dataplane](./networking/calico/06-ebpf-dataplane.md) | [Quiz](./quizzes/networking/calico/06-ebpf-dataplane-quiz.md)
   - [Part 7: Advanced Topics](./networking/calico/07-advanced-topics.md) | [Quiz](./quizzes/networking/calico/07-advanced-topics-quiz.md)
   - [Part 8: EKS Integration](./networking/calico/08-eks-integration.md) | [Quiz](./quizzes/networking/calico/08-eks-integration-quiz.md)
   - [Part 9: Operations](./networking/calico/09-operations.md) | [Quiz](./quizzes/networking/calico/09-operations-quiz.md)
   - [Glossary](./networking/calico/glossary.md) | [Quiz](./quizzes/networking/calico/glossary-quiz.md)
9. [VPC Lattice](./networking/02-vpc-lattice.md) | [Quiz](./quizzes/networking/02-vpc-lattice-quiz.md)
10. [AWS Load Balancer Controller](./networking/03-aws-lb-controller.md) | [Quiz](./quizzes/networking/03-aws-lb-controller-quiz.md)
11. [Gateway API](./networking/04-gateway-api.md) | [Quiz](./quizzes/networking/04-gateway-api-quiz.md)
12. [ELB for Envoy](./networking/08-elb-for-envoy.md) | [Quiz](./quizzes/networking/08-elb-for-envoy-quiz.md)
13. [Cross-Org VPC Connectivity](./networking/05-cross-org-vpc-connectivity.md) | [Quiz](./quizzes/networking/05-cross-org-vpc-connectivity-quiz.md)
14. AWS IPv6 and VPC Connectivity
    - [Part 1: IPv6 Addressing and Protocols](./networking/09-aws-ipv6-vpc-part1.md) | [Quiz](./quizzes/networking/09-aws-ipv6-vpc-part1-quiz.md)
    - [Part 2: IPv6 in a VPC](./networking/09-aws-ipv6-vpc-part2.md) | [Quiz](./quizzes/networking/09-aws-ipv6-vpc-part2-quiz.md)
    - [Part 3: VPC, Hybrid and Service Connectivity](./networking/09-aws-ipv6-vpc-part3.md) | [Quiz](./quizzes/networking/09-aws-ipv6-vpc-part3-quiz.md)
    - [Part 4: EKS IPv6 Clusters](./networking/09-aws-ipv6-vpc-part4.md) | [Quiz](./quizzes/networking/09-aws-ipv6-vpc-part4-quiz.md)
15. [Pod Network Benchmark](./networking/06-pod-network-benchmark.md) | [Quiz](./quizzes/networking/06-pod-network-benchmark-quiz.md)

### Service Mesh
1. [Istio](./service-mesh/istio/README.md) | [Quiz](./quizzes/service-mesh/02-istio-quiz.md)
2. **Linkerd**
   - [Linkerd Introduction](./service-mesh/linkerd/README.md)
   - [Installation](./service-mesh/linkerd/01-installation.md) | [Quiz](./quizzes/service-mesh/linkerd/installation.md)
   - [Architecture](./service-mesh/linkerd/02-architecture.md) | [Quiz](./quizzes/service-mesh/linkerd/architecture.md)
   - [Traffic Management](./service-mesh/linkerd/03-traffic-management.md) | [Quiz](./quizzes/service-mesh/linkerd/traffic-management.md)
   - [Security](./service-mesh/linkerd/04-security.md) | [Quiz](./quizzes/service-mesh/linkerd/security.md)
   - [Observability](./service-mesh/linkerd/05-observability.md) | [Quiz](./quizzes/service-mesh/linkerd/observability.md)
   - [Multi-cluster](./service-mesh/linkerd/06-multi-cluster.md) | [Quiz](./quizzes/service-mesh/linkerd/multi-cluster.md)
   - [Best Practices](./service-mesh/linkerd/07-best-practices.md)
3. **Cilium Service Mesh**
   - [Cilium Service Mesh Introduction](./service-mesh/cilium-service-mesh/README.md)
   - [Architecture](./service-mesh/cilium-service-mesh/01-architecture.md) | [Quiz](./quizzes/service-mesh/cilium-service-mesh/architecture.md)
   - [Traffic Management](./service-mesh/cilium-service-mesh/02-traffic-management.md) | [Quiz](./quizzes/service-mesh/cilium-service-mesh/traffic-management.md)
   - [Security](./service-mesh/cilium-service-mesh/03-security.md) | [Quiz](./quizzes/service-mesh/cilium-service-mesh/security.md)
   - [Observability](./service-mesh/cilium-service-mesh/04-observability.md) | [Quiz](./quizzes/service-mesh/cilium-service-mesh/observability.md)
   - [Ingress Gateway](./service-mesh/cilium-service-mesh/05-ingress-gateway.md) | [Quiz](./quizzes/service-mesh/cilium-service-mesh/ingress-gateway.md)
   - [Best Practices](./service-mesh/cilium-service-mesh/06-best-practices.md)

4. **VPC Lattice Deep Dive**
   - [VPC Lattice Deep Dive Overview](./service-mesh/vpc-lattice/README.md)
   - [App Mesh vs VPC Lattice Architecture](./service-mesh/vpc-lattice/01-appmesh-vs-lattice.md) | [Quiz](./quizzes/service-mesh/vpc-lattice/01-appmesh-vs-lattice-quiz.md)
   - [Latency Impact Analysis](./service-mesh/vpc-lattice/02-latency.md) | [Quiz](./quizzes/service-mesh/vpc-lattice/02-latency-quiz.md)
   - [IAM Authentication Flow](./service-mesh/vpc-lattice/03-auth-flow.md) | [Quiz](./quizzes/service-mesh/vpc-lattice/03-auth-flow-quiz.md)
   - [Foundations: Link-Local and SNI](./service-mesh/vpc-lattice/04-networking-basics.md) | [Quiz](./quizzes/service-mesh/vpc-lattice/04-networking-basics-quiz.md)
   - [Workload Identity Migration](./service-mesh/vpc-lattice/05-spiffe-to-iam.md) | [Quiz](./quizzes/service-mesh/vpc-lattice/05-spiffe-to-iam-quiz.md)
   - [Constraints and Decision Points](./service-mesh/vpc-lattice/06-constraints.md) | [Quiz](./quizzes/service-mesh/vpc-lattice/06-constraints-quiz.md)
   - [Kernel Datapath](./service-mesh/vpc-lattice/07-kernel-datapath.md) | [Quiz](./quizzes/service-mesh/vpc-lattice/07-kernel-datapath-quiz.md)

### Storage
1. [Storage Overview](./storage/README.md)
2. [EBS gp2 vs gp3 Measured Benchmark](./storage/01-ebs-gp2-gp3-benchmark.md) | [Quiz](./quizzes/storage/01-ebs-gp2-gp3-benchmark-quiz.md)
3. [Amazon S3 Files Mounts: Sync, Read Path, Concurrency and Cost](./storage/02-s3-files-mount.md) | [Quiz](./quizzes/storage/02-s3-files-mount-quiz.md)
4. [Failover for Self-Managed Databases on EC2 with EBS Multi-AZ Volumes](./storage/03-ebs-multi-az-db-failover.md) | [Quiz](./quizzes/storage/03-ebs-multi-az-db-failover-quiz.md)
5. [Chunked File Storage on S3 and DynamoDB](./storage/04-chunked-file-storage.md) | [Quiz](./quizzes/storage/04-chunked-file-storage-quiz.md)

### Database
1. [Databases on Kubernetes Overview](./database/README.md)
2. [ClickHouse on EKS Measured Benchmark](./database/01-clickhouse-on-eks.md) | [Quiz](./quizzes/database/01-clickhouse-on-eks-quiz.md)
3. [Recall, Latency and Cost of DynamoDB Vector Search and S3 Vectors](./database/02-vector-search-recall.md) | [Quiz](./quizzes/database/02-vector-search-recall-quiz.md)
4. [Buffer Cache and Cluster Cache Management After Aurora PostgreSQL Failover](./database/03-aurora-failover-cold-cache.md) | [Quiz](./quizzes/database/03-aurora-failover-cold-cache-quiz.md)

### Serverless
1. [AWS Lambda Overview](./serverless/README.md)
2. [Concurrency, Global State and Cost in Lambda Web Functions](./serverless/01-lambda-web-functions-concurrency.md) | [Quiz](./quizzes/serverless/01-lambda-web-functions-concurrency-quiz.md)
3. [Break-Even for Lambda Managed Instances](./serverless/02-lambda-managed-instances-break-even.md) | [Quiz](./quizzes/serverless/02-lambda-managed-instances-break-even-quiz.md)

### Blockchain
1. [Blockchain Overview](./blockchain/README.md)
2. [Blockchain Fundamentals](./blockchain/01-fundamentals.md) | [Quiz](./quizzes/blockchain/01-fundamentals-quiz.md)
3. [Running Blockchain Nodes on EKS](./blockchain/02-nodes-on-eks.md) | [Quiz](./quizzes/blockchain/02-nodes-on-eks-quiz.md)
4. [Amazon Managed Blockchain](./blockchain/03-managed-blockchain.md) | [Quiz](./quizzes/blockchain/03-managed-blockchain-quiz.md)
5. [Financial Services Perspective](./blockchain/04-financial-services.md) | [Quiz](./quizzes/blockchain/04-financial-services-quiz.md)

### Data Pipeline
1. [Data on EKS Overview](./data-on-eks/README.md)
   - [Anatomy of a Modern Data Pipeline](./data-on-eks/01-data-pipeline-anatomy.md) | [Quiz](./quizzes/data-on-eks/01-data-pipeline-anatomy-quiz.md)
   - [SageMaker Unified Studio Governance](./data-on-eks/sagemaker-unified-studio/README.md)
   - [Part 4: Domain, Project, and Membership Governance](./data-on-eks/sagemaker-unified-studio/01-domains-projects-governance.md) | [Quiz](./quizzes/data-on-eks/sagemaker-unified-studio/01-domains-projects-governance-quiz.md)
2. **Kafka on EKS Deep Dive**
   - [Kafka on EKS Introduction](./data-on-eks/kafka/README.md)
   - [Part 1: Kafka Fundamentals](./data-on-eks/kafka/01-kafka-fundamentals.md) | [Quiz](./quizzes/data-on-eks/kafka/01-kafka-fundamentals-quiz.md)
   - [Part 2: Strimzi Operator](./data-on-eks/kafka/02-strimzi-operator.md) | [Quiz](./quizzes/data-on-eks/kafka/02-strimzi-operator-quiz.md)
   - [Part 3: Kafka Operations](./data-on-eks/kafka/03-kafka-operations.md) | [Quiz](./quizzes/data-on-eks/kafka/03-kafka-operations-quiz.md)
   - [Part 4: Schema Registry](./data-on-eks/kafka/04-schema-registry.md) | [Quiz](./quizzes/data-on-eks/kafka/04-schema-registry-quiz.md)
   - [Part 5: Kafka Connect and MirrorMaker](./data-on-eks/kafka/05-kafka-connect-mirrormaker.md) | [Quiz](./quizzes/data-on-eks/kafka/05-kafka-connect-mirrormaker-quiz.md)
   - [Part 6: MSK Integration](./data-on-eks/kafka/06-msk-integration.md) | [Quiz](./quizzes/data-on-eks/kafka/06-msk-integration-quiz.md)
   - [Part 7: Monitoring](./data-on-eks/kafka/07-monitoring.md) | [Quiz](./quizzes/data-on-eks/kafka/07-monitoring-quiz.md)
   - [Part 8: Best Practices](./data-on-eks/kafka/08-best-practices.md) | [Quiz](./quizzes/data-on-eks/kafka/08-best-practices-quiz.md)
   - [Part 9: Kafka Measured Benchmark](./data-on-eks/kafka/09-kafka-benchmark.md) | [Quiz](./quizzes/data-on-eks/kafka/09-kafka-benchmark-quiz.md)
3. **Spark on EKS Deep Dive**
   - [Spark on EKS Introduction](./data-on-eks/spark/README.md)
   - [Part 1: Spark on Kubernetes Fundamentals](./data-on-eks/spark/01-spark-fundamentals.md) | [Quiz](./quizzes/data-on-eks/spark/01-spark-fundamentals-quiz.md)
   - [Part 2: Spark Operator](./data-on-eks/spark/02-spark-operator.md) | [Quiz](./quizzes/data-on-eks/spark/02-spark-operator-quiz.md)
   - [Part 3: Amazon EMR on EKS](./data-on-eks/spark/03-emr-on-eks.md) | [Quiz](./quizzes/data-on-eks/spark/03-emr-on-eks-quiz.md)
   - [Part 4: Performance and Cost Tuning](./data-on-eks/spark/04-performance-tuning.md) | [Quiz](./quizzes/data-on-eks/spark/04-performance-tuning-quiz.md)
   - [Part 5: Best Practices and Security](./data-on-eks/spark/05-best-practices.md) | [Quiz](./quizzes/data-on-eks/spark/05-best-practices-quiz.md)
4. **Airflow on EKS Deep Dive**
   - [Airflow on EKS Introduction](./data-on-eks/airflow/README.md)
   - [Part 1: Airflow Architecture on Kubernetes](./data-on-eks/airflow/01-architecture.md) | [Quiz](./quizzes/data-on-eks/airflow/01-architecture-quiz.md)
   - [Part 2: Helm Deployment and Executor Choice](./data-on-eks/airflow/02-helm-deployment.md) | [Quiz](./quizzes/data-on-eks/airflow/02-helm-deployment-quiz.md)
   - [Part 3: DAG Patterns and KubernetesPodOperator](./data-on-eks/airflow/03-dag-patterns.md) | [Quiz](./quizzes/data-on-eks/airflow/03-dag-patterns-quiz.md)
   - [Part 4: Amazon MWAA Integration](./data-on-eks/airflow/04-mwaa-integration.md) | [Quiz](./quizzes/data-on-eks/airflow/04-mwaa-integration-quiz.md)
   - [Part 5: Operations and Security](./data-on-eks/airflow/05-operations.md) | [Quiz](./quizzes/data-on-eks/airflow/05-operations-quiz.md)
5. **Flink on EKS Deep Dive**
   - [Flink on EKS Introduction](./data-on-eks/flink/README.md)
   - [Part 1: Flink Architecture on Kubernetes](./data-on-eks/flink/01-architecture.md) | [Quiz](./quizzes/data-on-eks/flink/01-architecture-quiz.md)
   - [Part 2: Flink Kubernetes Operator](./data-on-eks/flink/02-flink-kubernetes-operator.md) | [Quiz](./quizzes/data-on-eks/flink/02-flink-kubernetes-operator-quiz.md)
   - [Part 3: State, Checkpointing, and Streaming Patterns](./data-on-eks/flink/03-state-checkpointing-streaming.md) | [Quiz](./quizzes/data-on-eks/flink/03-state-checkpointing-streaming-quiz.md)
   - [Part 4: Operations, High Availability, and Managed Flink](./data-on-eks/flink/04-operations-ha.md) | [Quiz](./quizzes/data-on-eks/flink/04-operations-ha-quiz.md)

### AI/ML
1. [AI/ML Workloads](./ai-ml/01-ai-ml-workloads.md) | [Quiz](./quizzes/ai-ml/03-ai-ml-workloads-quiz.md)
2. [AI Infrastructure](./ai-ml/06-ai-infrastructure.md) | [Quiz](./quizzes/ai-ml/06-ai-infrastructure-quiz.md)
3. [Model Training on EKS](./ai-ml/05-model-training.md) | [Quiz](./quizzes/ai-ml/05-model-training-quiz.md)
4. [Inference Frameworks](./ai-ml/04-inference-frameworks.md) | [Quiz](./quizzes/ai-ml/04-inference-frameworks-quiz.md)
5. [vLLM Deployment & Optimization](./ai-ml/02-vllm-deployment.md) | [Quiz](./quizzes/ai-ml/04-vllm-deployment-quiz.md)
6. [Agentic AI Platform on EKS](./ai-ml/03-agentic-ai-platform.md) | [Quiz](./quizzes/ai-ml/08-agentic-ai-platform-quiz.md)
7. [AI/ML Best Practices](./ai-ml/07-ai-ml-best-practices.md) | [Quiz](./quizzes/ai-ml/07-ai-ml-best-practices-quiz.md)
8. **Ray on EKS Deep Dive**
   - [Ray on EKS Introduction](./ai-ml/ray/README.md)
   - [Part 1: Ray Architecture](./ai-ml/ray/01-architecture.md) | [Quiz](./quizzes/ai-ml/ray/01-architecture-quiz.md)
   - [Part 2: The KubeRay Operator](./ai-ml/ray/02-kuberay-operator.md) | [Quiz](./quizzes/ai-ml/ray/02-kuberay-operator-quiz.md)
   - [Part 3: Ray Train and Ray Tune](./ai-ml/ray/03-ray-train-tune.md) | [Quiz](./quizzes/ai-ml/ray/03-ray-train-tune-quiz.md)
   - [Part 4: Ray Serve](./ai-ml/ray/04-ray-serve.md) | [Quiz](./quizzes/ai-ml/ray/04-ray-serve-quiz.md)
9. **Kubeflow on EKS Deep Dive**
   - [Kubeflow on EKS Introduction](./ai-ml/kubeflow/README.md)
   - [Part 1: Kubeflow Architecture and Installation on EKS](./ai-ml/kubeflow/01-architecture-installation.md) | [Quiz](./quizzes/ai-ml/kubeflow/01-architecture-installation-quiz.md)
   - [Part 2: Kubeflow Pipelines](./ai-ml/kubeflow/02-pipelines.md) | [Quiz](./quizzes/ai-ml/kubeflow/02-pipelines-quiz.md)
   - [Part 3: Kubeflow Notebooks](./ai-ml/kubeflow/03-notebooks.md) | [Quiz](./quizzes/ai-ml/kubeflow/03-notebooks-quiz.md)
   - [Part 4: Katib (Hyperparameter Tuning and AutoML)](./ai-ml/kubeflow/04-katib.md) | [Quiz](./quizzes/ai-ml/kubeflow/04-katib-quiz.md)
   - [Part 5: Kubeflow Trainer and Distributed Training](./ai-ml/kubeflow/05-training-operator.md) | [Quiz](./quizzes/ai-ml/kubeflow/05-training-operator-quiz.md)
   - [Part 6: KServe (Model Serving on Kubernetes)](./ai-ml/kubeflow/06-kserve.md) | [Quiz](./quizzes/ai-ml/kubeflow/06-kserve-quiz.md)
10. **MLflow on EKS Deep Dive**
   - [MLflow on EKS Introduction](./ai-ml/mlflow/README.md)
   - [Part 1: MLflow Tracking](./ai-ml/mlflow/01-tracking.md) | [Quiz](./quizzes/ai-ml/mlflow/01-tracking-quiz.md)
   - [Part 2: MLflow Model Registry](./ai-ml/mlflow/02-model-registry.md) | [Quiz](./quizzes/ai-ml/mlflow/02-model-registry-quiz.md)
   - [Part 3: Deploying MLflow on EKS](./ai-ml/mlflow/03-eks-deployment.md) | [Quiz](./quizzes/ai-ml/mlflow/03-eks-deployment-quiz.md)
11. **SageMaker AI Qwen PII Guidebook**
   - [Guidebook Introduction](./ai-ml/sagemaker-ai/README.md)
   - [Part 1: Platform Architecture](./ai-ml/sagemaker-ai/01-platform-architecture.md) | [Quiz](./quizzes/ai-ml/sagemaker-ai/01-platform-architecture-quiz.md)
   - [Part 2: Synthetic PII Data and Tokenization](./ai-ml/sagemaker-ai/02-pii-data-tokenization.md) | [Quiz](./quizzes/ai-ml/sagemaker-ai/02-pii-data-tokenization-quiz.md)
   - [Part 3: SageMaker AI and MLflow Execution](./ai-ml/sagemaker-ai/03-sagemaker-mlflow-execution.md) | [Quiz](./quizzes/ai-ml/sagemaker-ai/03-sagemaker-mlflow-execution-quiz.md)
   - [Part 4: Unified Studio Governance](./data-on-eks/sagemaker-unified-studio/01-domains-projects-governance.md) | [Quiz](./quizzes/data-on-eks/sagemaker-unified-studio/01-domains-projects-governance-quiz.md)
   - [Part 5: Factual Validation Results](./ai-ml/sagemaker-ai/04-validation-results.md) | [Quiz](./quizzes/ai-ml/sagemaker-ai/04-validation-results-quiz.md)
12. [LLM Gateway (Inference Gateway) Deep Dive](./ai-ml/08-llm-gateway.md) | [Quiz](./quizzes/ai-ml/08-llm-gateway-quiz.md)
13. [Agent Sandbox on EKS](./ai-ml/09-agent-sandbox.md) | [Quiz](./quizzes/ai-ml/09-agent-sandbox-quiz.md)
14. [Integration Points and Limits of a Prompt Injection Check API](./ai-ml/10-prompt-injection-detection.md) | [Quiz](./quizzes/ai-ml/10-prompt-injection-detection-quiz.md)
15. [Authorizing AI Agent Tool Calls Outside the Model](./ai-ml/11-agent-tool-call-authorization.md) | [Quiz](./quizzes/ai-ml/11-agent-tool-call-authorization-quiz.md)
16. [Choosing a Fraud Detection Threshold by Error Cost](./ai-ml/12-fraud-threshold-selection.md) | [Quiz](./quizzes/ai-ml/12-fraud-threshold-selection-quiz.md)
17. [Verifying Output Equivalence of AI-Migrated Legacy Code](./ai-ml/13-legacy-code-migration-verification.md) | [Quiz](./quizzes/ai-ml/13-legacy-code-migration-verification-quiz.md)
18. [Assessing and Verifying Readiness for AI Agent API Calls](./ai-ml/14-agent-readiness-assessment.md) | [Quiz](./quizzes/ai-ml/14-agent-readiness-assessment-quiz.md)
19. [Agent Skill Catalog Size and Selection Accuracy](./ai-ml/15-agent-skill-catalog-selection.md) | [Quiz](./quizzes/ai-ml/15-agent-skill-catalog-selection-quiz.md)
20. [Sentence-Level Grounding Check for AI Customer Replies](./ai-ml/16-reply-grounding-check.md) | [Quiz](./quizzes/ai-ml/16-reply-grounding-check-quiz.md)

### Security & Policy
1. [Policy Management with Kyverno](./security/01-kyverno-policy-management.md) | [Quiz](./quizzes/security/01-kyverno-policy-management-quiz.md)
2. [Kubernetes Authentication and Authorization](./security/02-kubernetes-auth-authz.md) | [Quiz](./quizzes/security/02-kubernetes-auth-authz-quiz.md)
3. [Pod Security Standards](./security/03-pod-security-standards.md) | [Quiz](./quizzes/security/03-pod-security-standards-quiz.md)
4. [Network Policies](./security/04-network-policies.md) | [Quiz](./quizzes/security/04-network-policies-quiz.md)
5. [Secrets Management](./security/05-secrets-management.md) | [Quiz](./quizzes/security/05-secrets-management-quiz.md)
6. [EKS Security Best Practices](./security/06-eks-security-best-practices.md) | [Quiz](./quizzes/security/06-eks-security-best-practices-quiz.md)
7. [Image Security](./security/07-image-security.md) | [Quiz](./quizzes/security/07-image-security-quiz.md)
8. [Runtime Security](./security/08-runtime-security.md) | [Quiz](./quizzes/security/08-runtime-security-quiz.md)
9. [OPA Gatekeeper](./security/09-opa-gatekeeper.md) | [Quiz](./quizzes/security/09-opa-gatekeeper-quiz.md)
10. [cert-manager](./security/10-cert-manager.md) | [Quiz](./quizzes/security/10-cert-manager-quiz.md)
11. [Kubescape](./security/11-kubescape.md) | [Quiz](./quizzes/security/11-kubescape-quiz.md)
12. [SPIFFE/SPIRE](./security/12-spiffe-spire.md) | [Quiz](./quizzes/security/12-spiffe-spire-quiz.md)
13. [Incident-driven Defense in Depth and Response](./security/13-defense-in-depth-incident-response.md) | [Quiz](./quizzes/security/13-defense-in-depth-incident-response-quiz.md)
14. [WAF, Edge, API and Origin Protection](./security/14-waf-edge-api-security.md) | [Quiz](./quizzes/security/14-waf-edge-api-security-quiz.md)
15. [Palo Alto and Fortinet NGFW](./security/15-ngfw-paloalto-fortinet.md) | [Quiz](./quizzes/security/15-ngfw-paloalto-fortinet-quiz.md)
16. [GWLB and GENEVE Paths and Failure Validation](./security/16-gwlb-geneve-inspection.md) | [Quiz](./quizzes/security/16-gwlb-geneve-inspection-quiz.md)
17. [Migrate EKS node IAM permissions to IRSA and Pod Identity](./security/17-eks-workload-identity-migration.md) | [Quiz](./quizzes/security/17-eks-workload-identity-migration-quiz.md) | [Lab](./labs/security/17-eks-workload-identity-migration-lab.md)
18. [AWS Continuum: Validated Exposure Management for EKS Teams](./security/18-aws-continuum.md) | [Quiz](./quizzes/security/18-aws-continuum-quiz.md)
19. [Principles of Package Lists in Container Images](./security/19-image-package-records.md) | [Quiz](./quizzes/security/19-image-package-records-quiz.md) | [Lab](./labs/security/19-image-package-records-lab.md)
20. [Isolation Boundary Selection for Untrusted Code Execution](./security/20-code-execution-isolation.md) | [Quiz](./quizzes/security/20-code-execution-isolation-quiz.md)
21. [Guarantee Scope of Formally Verified VM Isolation](./security/21-verified-vm-isolation.md) | [Quiz](./quizzes/security/21-verified-vm-isolation-quiz.md)
22. [EKS Workload Identity: Issuance, Access Control and External API Authentication](./security/22-eks-workload-identity-for-agents.md) | [Quiz](./quizzes/security/22-eks-workload-identity-for-agents-quiz.md)
23. [Criteria for Auto-Approving IAM Policy Changes](./security/23-iam-policy-auto-approval.md) | [Quiz](./quizzes/security/23-iam-policy-auto-approval-quiz.md)
24. [AI Agent Inventory and Ownership Management](./security/24-ai-agent-inventory.md) | [Quiz](./quizzes/security/24-ai-agent-inventory-quiz.md)
25. [Vulnerability Patch Prioritization with CVSS, EPSS and KEV](./security/25-patch-prioritization.md) | [Quiz](./quizzes/security/25-patch-prioritization-quiz.md)
26. [Blocking and Detecting Data Exfiltration Through DNS Lookups](./security/26-dns-exfiltration-firewall.md) | [Quiz](./quizzes/security/26-dns-exfiltration-firewall-quiz.md)
27. [Blocking SNI Spoofing with Route 53 Resolved IP Validation](./security/27-sni-egress-control.md) | [Quiz](./quizzes/security/27-sni-egress-control-quiz.md)
28. [GuardDuty From Detection to Alert: Latency, Aggregation and Gap Checks](./security/28-guardduty-detection-alerting.md) | [Quiz](./quizzes/security/28-guardduty-detection-alerting-quiz.md)
29. [Verifying Post-Quantum TLS on ALB and AWS APIs](./security/29-post-quantum-tls-alb.md) | [Quiz](./quizzes/security/29-post-quantum-tls-alb-quiz.md)
30. [Blocking Pod Access to Node Credentials and Revoking Sessions](./security/30-node-credential-exposure-response.md) | [Quiz](./quizzes/security/30-node-credential-exposure-response-quiz.md)

### GitOps
1. [GitOps Overview](./gitops/README.md)
2. **ArgoCD**
   - [ArgoCD Introduction](./gitops/argocd/README.md) | [Quiz](./quizzes/gitops/01-argocd-quiz.md)
   - [Installation](./gitops/argocd/01-installation.md) | [Quiz](./quizzes/gitops/argocd/01-installation-quiz.md)
   - [Applications](./gitops/argocd/02-applications.md) | [Quiz](./quizzes/gitops/argocd/02-applications-quiz.md)
   - [Sync Strategies](./gitops/argocd/03-sync-strategies.md) | [Quiz](./quizzes/gitops/argocd/03-sync-strategies-quiz.md)
   - [ApplicationSets](./gitops/argocd/04-applicationsets.md) | [Quiz](./quizzes/gitops/argocd/04-applicationsets-quiz.md)
   - [Traffic Management](./gitops/argocd/05-traffic-management.md) | [Quiz](./quizzes/gitops/argocd/05-traffic-management-quiz.md)
   - [Projects & RBAC](./gitops/argocd/06-projects-rbac.md) | [Quiz](./quizzes/gitops/argocd/06-projects-rbac-quiz.md)
   - [Security](./gitops/argocd/07-security.md) | [Quiz](./quizzes/gitops/argocd/07-security-quiz.md)
   - [Notifications](./gitops/argocd/08-notifications.md) | [Quiz](./quizzes/gitops/argocd/08-notifications-quiz.md)
   - [Best Practices](./gitops/argocd/09-best-practices.md) | [Quiz](./quizzes/gitops/argocd/09-best-practices-quiz.md)
   - [Rollouts Experiments Deep Dive](./gitops/argocd/10-rollouts-experiment.md) | [Quiz](./quizzes/gitops/argocd/10-rollouts-experiment-quiz.md)
3. [FluxCD](./gitops/02-fluxcd.md) | [Quiz](./quizzes/gitops/02-fluxcd-quiz.md)
4. [GitOps Tools Comparison](./gitops/03-gitops-comparison.md) | [Quiz](./quizzes/gitops/03-gitops-comparison-quiz.md)
5. [Flagger Progressive Delivery](./gitops/04-flagger.md) | [Quiz](./quizzes/gitops/04-flagger-quiz.md)
6. [Feature Flags and OpenFeature](./gitops/05-feature-flags.md) | [Quiz](./quizzes/gitops/05-feature-flags-quiz.md)

### Enterprise Cloud Governance
1. [Governance Overview](./governance/00-governance-overview.md) | [Quiz](./quizzes/governance/00-governance-overview-quiz.md)
2. [Landing Zone, OUs, and Organizational Control](./governance/01-landing-zone-and-ou.md) | [Quiz](./quizzes/governance/01-landing-zone-and-ou-quiz.md)
3. [Account Structure and IAM Boundaries](./governance/02-account-and-iam.md) | [Quiz](./quizzes/governance/02-account-and-iam-quiz.md)
4. [Multi-Account, Multi-Cluster EKS Architecture](./governance/03-eks-multi-account-multi-cluster.md) | [Quiz](./quizzes/governance/03-eks-multi-account-multi-cluster-quiz.md)
5. [Shared VPC and Connectivity](./governance/04-shared-vpc-and-connectivity.md) | [Quiz](./quizzes/governance/04-shared-vpc-and-connectivity-quiz.md)
6. [Data and Security Boundaries](./governance/05-data-security-boundaries.md) | [Quiz](./quizzes/governance/05-data-security-boundaries-quiz.md)
7. [Decision Framework and PoC Design](./governance/06-decision-framework-and-poc.md) | [Quiz](./quizzes/governance/06-decision-framework-and-poc-quiz.md)

### Platform Engineering
0. [Platform Engineering Overview](./platform-engineering/00-platform-engineering-overview.md) | [Quiz](./quizzes/platform-engineering/00-platform-engineering-overview-quiz.md)
1. [Helm](./platform-engineering/01-helm.md) | [Quiz](./quizzes/platform-engineering/01-helm-quiz.md)
2. [AWS Controllers for Kubernetes (ACK)](./platform-engineering/02-ack.md) | [Quiz](./quizzes/platform-engineering/02-ack-quiz.md)
3. [Kubernetes Resource Operator (KRO)](./platform-engineering/03-kro.md) | [Quiz](./quizzes/platform-engineering/03-kro-quiz.md)
4. [Kubernetes Extension Mechanisms](./platform-engineering/04-kubernetes-extensions.md) | [Quiz](./quizzes/platform-engineering/04-kubernetes-extensions-quiz.md)
5. [ExampleCorp: ACK + KRO Integration Example](./platform-engineering/05-example-corp-app.md)
6. [Backstage IDP](./platform-engineering/06-backstage-idp.md) | [Quiz](./quizzes/platform-engineering/06-backstage-idp-quiz.md)
7. [Crossplane](./platform-engineering/07-crossplane.md) | [Quiz](./quizzes/platform-engineering/07-crossplane-quiz.md)
8. [vCluster](./platform-engineering/08-vcluster.md) | [Quiz](./quizzes/platform-engineering/08-vcluster-quiz.md)

### Container Registry
1. [Container Registry Overview](./container-registry/README.md)
2. [Docker Hub](./container-registry/01-docker-hub.md) | [Quiz](./quizzes/container-registry/01-docker-hub-quiz.md)
3. [Amazon ECR](./container-registry/02-amazon-ecr.md) | [Quiz](./quizzes/container-registry/02-amazon-ecr-quiz.md)
4. [Harbor](./container-registry/03-harbor.md) | [Quiz](./quizzes/container-registry/03-harbor-quiz.md)
5. [Container Registry Best Practices](./container-registry/04-best-practices.md) | [Quiz](./quizzes/container-registry/04-best-practices-quiz.md)

### Observability
1. [Observability Overview](./observability/README.md)
2. **Metrics**
   - [Metrics Overview](./observability/metrics/README.md) | [Quiz](./quizzes/observability/metrics/00-metrics-overview-quiz.md)
   - [Prometheus](./observability/metrics/01-prometheus.md) | [Quiz](./quizzes/observability/metrics/01-prometheus-quiz.md)
   - [VictoriaMetrics](./observability/metrics/02-victoriametrics.md) | [Quiz](./quizzes/observability/metrics/02-victoriametrics-quiz.md)
   - [Grafana Mimir](./observability/metrics/03-mimir.md) | [Quiz](./quizzes/observability/metrics/03-mimir-quiz.md)
   - [CloudWatch Metrics](./observability/metrics/04-cloudwatch-metrics.md) | [Quiz](./quizzes/observability/metrics/04-cloudwatch-metrics-quiz.md)
   - [Datadog](./observability/metrics/05-datadog.md) | [Quiz](./quizzes/observability/metrics/05-datadog-quiz.md)
3. **Logging**
   - [Logging Overview](./observability/logging/README.md) | [Quiz](./quizzes/observability/logging/README-quiz.md)
   - [Grafana Loki](./observability/logging/01-loki.md) | [Quiz](./quizzes/observability/logging/01-loki-quiz.md)
   - [OpenSearch](./observability/logging/02-opensearch.md) | [Quiz](./quizzes/observability/logging/02-opensearch-quiz.md)
   - [CloudWatch Logs](./observability/logging/03-cloudwatch-logs.md) | [Quiz](./quizzes/observability/logging/03-cloudwatch-logs-quiz.md)
   - [ClickHouse](./observability/logging/04-clickhouse.md) | [Quiz](./quizzes/observability/logging/04-clickhouse-quiz.md)
   - [Log Collectors](./observability/logging/05-collectors.md) | [Quiz](./quizzes/observability/logging/05-collectors-quiz.md)
4. **Tracing**
   - [Tracing Overview](./observability/tracing/README.md)
   - [Grafana Tempo](./observability/tracing/01-tempo.md) | [Quiz](./quizzes/observability/tracing/01-tempo-quiz.md)
   - [AWS X-Ray](./observability/tracing/02-xray.md) | [Quiz](./quizzes/observability/tracing/02-xray-quiz.md)
   - [OpenTelemetry](./observability/tracing/03-opentelemetry.md) | [Quiz](./quizzes/observability/tracing/03-opentelemetry-quiz.md)
   - [Dynatrace](./observability/tracing/04-dynatrace.md) | [Quiz](./quizzes/observability/tracing/04-dynatrace-quiz.md)
5. **Alerting**
   - [Alerting Overview](./observability/alerting/README.md)
   - [Alertmanager](./observability/alerting/01-alertmanager.md) | [Quiz](./quizzes/observability/alerting/01-alertmanager-quiz.md)
   - [CloudWatch Alarms](./observability/alerting/02-cloudwatch-alarms.md) | [Quiz](./quizzes/observability/alerting/02-cloudwatch-alarms-quiz.md)
   - [Grafana OnCall](./observability/alerting/03-grafana-oncall.md) | [Quiz](./quizzes/observability/alerting/03-grafana-oncall-quiz.md)
6. [Grafana](./observability/grafana/README.md) | [Quiz](./quizzes/observability/grafana/grafana-quiz.md)
7. [Observability Optimization Guide](./observability/09-observability-optimization.md) | [Quiz](./quizzes/observability/09-observability-optimization-quiz.md)

### Operations Guide
1. [Infrastructure Setup](./ops/01-infrastructure-setup.md) | [Quiz](./quizzes/ops/01-infrastructure-setup-quiz.md)
2. [Infrastructure Advanced](./ops/02-infrastructure-advanced.md) | [Quiz](./quizzes/ops/02-infrastructure-advanced-quiz.md)
3. [CI Pipelines](./ops/03-ci-pipelines.md) | [Quiz](./quizzes/ops/03-ci-pipelines-quiz.md)
4. [GitOps Multi-Cluster](./ops/04-gitops-multi-cluster.md) | [Quiz](./quizzes/ops/04-gitops-multi-cluster-quiz.md)
5. [GitOps Automation](./ops/05-gitops-automation.md) | [Quiz](./quizzes/ops/05-gitops-automation-quiz.md)
6. [Scaling Strategies](./ops/06-scaling-strategies.md) | [Quiz](./quizzes/ops/06-scaling-strategies-quiz.md)
7. [Observability Alerts](./ops/07-observability-alerts.md) | [Quiz](./quizzes/ops/07-observability-alerts-quiz.md)
8. [Observability Analysis](./ops/08-observability-analysis.md) | [Quiz](./quizzes/ops/08-observability-analysis-quiz.md)
9. [Observability Stack](./ops/09-observability-stack.md) | [Quiz](./quizzes/ops/09-observability-stack-quiz.md)
10. [Resource Optimization](./ops/10-resource-optimization.md) | [Quiz](./quizzes/ops/10-resource-optimization-quiz.md)
11. [Upgrade Operations](./ops/11-upgrade-operations.md) | [Quiz](./quizzes/ops/11-upgrade-operations-quiz.md)
12. [Event Capacity Planning Playbook](./ops/12-event-capacity-planning.md) | [Quiz](./quizzes/ops/12-event-capacity-planning-quiz.md)
13. [FinOps Cost Visibility Platform](./ops/13-finops-cost-platform.md) | [Quiz](./quizzes/ops/13-finops-cost-platform-quiz.md)
14. [Tekton Pipelines](./ops/14-tekton-pipelines.md) | [Quiz](./quizzes/ops/14-tekton-pipelines-quiz.md)
15. [Zonal Cluster Operations](./ops/15-zonal-operations-guide.md) | [Quiz](./quizzes/ops/15-zonal-operations-guide-quiz.md)
16. [Troubleshooting Playbook](./ops/16-troubleshooting-playbook.md) | [Quiz](./quizzes/ops/16-troubleshooting-playbook-quiz.md)
17. [EKS Spot Production Experiments and Result Assessment](./ops/17-spot-production-experiments.md) | [Quiz](./quizzes/ops/17-spot-production-experiments-quiz.md)

## Lab Guides

We provide hands-on lab guides for practicing in real environments after learning the theory.

- [Lab Guides List](./labs/README.md)
- Basics: Linux Basics, Linux Operations, Container Labs
- Core: Pod, Service, Storage, ConfigMap Labs
- EKS: Cluster Creation Lab

### Observability End-to-End Labs
1. [Lab Series Introduction](./labs/observability/README.md)
2. [Part 1: Infrastructure Setup](./labs/observability/01-infrastructure-setup-lab.md) | [Quiz](./quizzes/observability/labs/01-infrastructure-setup-quiz.md)
3. [Part 2: Observability Stack](./labs/observability/02-observability-stack-lab.md) | [Quiz](./quizzes/observability/labs/02-observability-stack-quiz.md)
4. [Part 3: MSA Deployment and Canary](./labs/observability/03-msa-deployment-lab.md) | [Quiz](./quizzes/observability/labs/03-msa-deployment-quiz.md)
5. [Part 4: Load Testing and Autoscaling](./labs/observability/04-load-testing-scaling-lab.md) | [Quiz](./quizzes/observability/labs/04-load-testing-scaling-quiz.md)
6. [Part 5: Alerting and AIOps](./labs/observability/05-alerting-aiops-lab.md) | [Quiz](./quizzes/observability/labs/05-alerting-aiops-quiz.md)
7. [Part 6: Distributed Tracing Analysis](./labs/observability/06-distributed-tracing-lab.md) | [Quiz](./quizzes/observability/labs/06-distributed-tracing-quiz.md)

## Learning Guide

### Learning Path for Beginners
1. Study in this order: **Linux & Container** -> **Kubernetes Core Concepts** -> **Amazon EKS**
2. After reading each chapter, take the corresponding quiz to check your understanding
3. Execute commands and example code hands-on in a practice environment

### Learning Path for Advanced Users
1. Study in this order: **Amazon EKS** -> **AI/ML** -> **Service Mesh** -> **Security & Policy**
2. Deep dive into networking with the **Cilium** section
3. Focus on specific tools or technologies for in-depth learning

### How to Use Quizzes
- Click the quiz link at the end of each document to check your learning
- Think about the toggle-style answers first before revealing them
- Review the corresponding document for any questions you got wrong

## Contributing

If you'd like to contribute to this project:
1. Submit an issue when you find typos or content errors
2. Suggest new topics or improvements
3. Suggest additions or improvements to quiz questions

## License

This training material is free to use for learning purposes.
