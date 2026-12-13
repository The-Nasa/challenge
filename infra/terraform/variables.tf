variable "aws_profile" {
  description = "AWS CLI named profile to use for provisioning"
  type        = string
  default     = "eks-admin"
}

variable "aws_region" {
  description = "AWS region for EC2 deployment"
  type        = string
  default     = "us-east-2"
}

variable "project_name" {
  description = "Project identifier used for naming and tagging AWS resources"
  type        = string
  default     = "pension-comidas"
}

variable "instance_type" {
  description = "EC2 instance type (Free-Tier friendly)"
  type        = string
  default     = "t3.micro"
}

variable "root_volume_size_gb" {
  description = "Encrypted GP3 root EBS volume size in GiB"
  type        = number
  default     = 20
}

variable "allowed_ssh_cidr" {
  description = "Operator public IP CIDR (/32) allowed for SSH ingress (pass dynamically via -var)"
  type        = string

  validation {
    condition     = can(cidrhost(var.allowed_ssh_cidr, 0))
    error_message = "allowed_ssh_cidr must be a valid IPv4 CIDR block (e.g., x.x.x.x/32)."
  }
}

variable "ssh_public_key_path" {
  description = "Path to the ephemeral ED25519 SSH public key file"
  type        = string
  default     = "pension_ec2.pem.pub"
}
