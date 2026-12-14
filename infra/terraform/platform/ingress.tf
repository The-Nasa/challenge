# NGINX Ingress Controller installed via Terraform Helm provider with internet-facing AWS NLB

resource "helm_release" "ingress_nginx" {
  name             = "ingress-nginx"
  repository       = "https://kubernetes.github.io/ingress-nginx"
  chart            = "ingress-nginx"
  version          = var.ingress_nginx_chart_version
  namespace        = "ingress-nginx"
  create_namespace = true
  wait             = true
  timeout          = 600

  values = [
    yamlencode({
      controller = {
        replicaCount            = 1
        allowSnippetAnnotations = true
        config = {
          "annotations-risk-level" = "Critical"
          "proxy-body-size"        = "10m"
          "use-forwarded-headers"  = "true"
        }
        ingressClassResource = {
          name    = "nginx"
          enabled = true
          default = true
        }
        service = {
          type = "LoadBalancer"
          annotations = {
            "service.beta.kubernetes.io/aws-load-balancer-type"                              = "nlb"
            "service.beta.kubernetes.io/aws-load-balancer-scheme"                            = "internet-facing"
            "service.beta.kubernetes.io/aws-load-balancer-cross-zone-load-balancing-enabled" = "true"
          }
        }
        resources = {
          requests = {
            cpu    = "100m"
            memory = "128Mi"
          }
          limits = {
            cpu    = "300m"
            memory = "256Mi"
          }
        }
      }
    })
  ]

  depends_on = [
    aws_eks_node_group.main,
    aws_eks_access_policy_association.caller,
    aws_eks_addon.vpc_cni,
    aws_eks_addon.coredns,
    aws_eks_addon.kube_proxy,
  ]
}
