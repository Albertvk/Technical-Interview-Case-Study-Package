output "lambda_function_arn" {
  description = "ARN of the S3 lifecycle audit Lambda function."
  value       = aws_lambda_function.lifecycle_audit.arn
}

output "lambda_execution_role_arn" {
  description = "ARN of the least-privilege Lambda execution role."
  value       = aws_iam_role.lambda.arn
}

output "schedule_arn" {
  description = "ARN of the timezone-aware EventBridge Scheduler schedule."
  value       = aws_scheduler_schedule.lifecycle_audit.arn
}
