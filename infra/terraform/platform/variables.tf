variable "aws_profile" {
  description = "AWS CLI named profile for local Terraform execution. Leave empty when using OIDC/env credentials."
  type        = string
  default     = "eks-admin"
}

variable "aws_region" {
  description = "AWS region where the TicketWave EKS platform is provisioned."
  type        = string
  default     = "us-east-2"
}

variable "environment" {
  description = "Deployment environment tag."
  type        = string
  default     = "prod"
}

variable "cluster_name" {
  description = "Amazon EKS cluster name."
  type        = string
  default     = "ticketwave-eks"
}

variable "kubernetes_version" {
  description = "Amazon EKS Kubernetes control plane version."
  type        = string
  default     = "1.31"
}

variable "vpc_cidr" {
  description = "CIDR block for the TicketWave platform VPC."
  type        = string
  default     = "10.20.0.0/16"
}

variable "availability_zones" {
  description = "Two Availability Zones in us-east-2 for public EKS subnets."
  type        = list(string)
  default     = ["us-east-2a", "us-east-2b"]
}

variable "public_subnet_cidrs" {
  description = "CIDR blocks for the two public subnets (zero NAT Gateways for low demo cost)."
  type        = list(string)
  default     = ["10.20.1.0/24", "10.20.2.0/24"]
}

variable "node_instance_types" {
  description = "EC2 instance types for the EKS Managed Node Group (Free-Tier eligible c7i-flex.large: 2 vCPU, 4 GiB RAM, 29 pods/node)."
  type        = list(string)
  default     = ["c7i-flex.large"]
}

variable "node_desired_size" {
  description = "Desired worker node count."
  type        = number
  default     = 2
}

variable "node_min_size" {
  description = "Minimum worker node count."
  type        = number
  default     = 2
}

variable "node_max_size" {
  description = "Maximum worker node count."
  type        = number
  default     = 3
}

variable "node_disk_size" {
  description = "Root EBS volume size (GiB) per EKS worker node."
  type        = number
  default     = 30
}

variable "github_repo" {
  description = "GitHub repository in 'owner/repo' format allowed to assume the GitHub Actions OIDC IAM role."
  type        = string
  default     = "The-Nasa/challenge"
}

variable "create_github_oidc_provider" {
  description = "Set true to create the GitHub Actions IAM OIDC provider; false reuses the existing account-level provider."
  type        = bool
  default     = false
}

variable "ecr_repositories" {
  description = "List of Amazon ECR repositories for TicketWave microservices and frontend."
  type        = list(string)
  default = [
    "ticketwave/auth-service",
    "ticketwave/events-service",
    "ticketwave/tickets-service",
    "ticketwave/payments-analytics-service",
    "ticketwave/frontend",
  ]
}

variable "ingress_nginx_chart_version" {
  description = "Helm chart version for ingress-nginx."
  type        = string
  default     = "4.12.1"
}
