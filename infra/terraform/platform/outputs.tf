output "cluster_name" {
  description = "Provisioned Amazon EKS cluster name."
  value       = aws_eks_cluster.main.name
}

output "cluster_endpoint" {
  description = "Amazon EKS Kubernetes API server endpoint."
  value       = aws_eks_cluster.main.endpoint
}

output "aws_region" {
  description = "AWS region of the EKS platform."
  value       = var.aws_region
}

output "ecr_registry" {
  description = "Amazon ECR registry hostname for docker login and Helm image overrides."
  value       = "${data.aws_caller_identity.current.account_id}.dkr.ecr.${var.aws_region}.amazonaws.com"
}

output "ecr_repository_urls" {
  description = "Map of Amazon ECR repository names to full URLs."
  value       = { for name, repo in aws_ecr_repository.services : name => repo.repository_url }
}

output "github_actions_role_arn" {
  description = "IAM Role ARN to configure as GitHub Actions repository variable AWS_ROLE_ARN."
  value       = aws_iam_role.github_actions.arn
}

output "update_kubeconfig_command" {
  description = "AWS CLI command to configure local kubectl access."
  value       = "aws eks update-kubeconfig --name ${aws_eks_cluster.main.name} --region ${var.aws_region}${var.aws_profile != "" ? " --profile ${var.aws_profile}" : ""}"
}
