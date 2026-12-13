output "instance_id" {
  description = "EC2 Instance ID"
  value       = aws_instance.app.id
}

output "public_ip" {
  description = "Public IPv4 address of the EC2 instance"
  value       = aws_instance.app.public_ip
}

output "public_dns" {
  description = "Public DNS hostname of the EC2 instance"
  value       = aws_instance.app.public_dns
}

output "app_domain" {
  description = "Automatic sslip.io domain mapped to the EC2 public IP"
  value       = "${replace(aws_instance.app.public_ip, ".", "-")}.sslip.io"
}

output "app_url" {
  description = "Public HTTPS application URL"
  value       = "https://${replace(aws_instance.app.public_ip, ".", "-")}.sslip.io"
}

output "region" {
  description = "AWS region"
  value       = var.aws_region
}

output "instance_type" {
  description = "EC2 instance type"
  value       = aws_instance.app.instance_type
}

output "security_group_id" {
  description = "Security Group ID attached to the EC2 instance"
  value       = aws_security_group.app_sg.id
}
