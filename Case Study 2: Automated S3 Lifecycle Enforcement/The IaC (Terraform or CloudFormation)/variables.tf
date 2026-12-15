variable "lambda_function_name" {
  description = "Name of the S3 lifecycle audit Lambda function."
  type        = string
  default     = "s3-lifecycle-enforcement"
}

variable "schedule_group_name" {
  description = "EventBridge Scheduler schedule group name."
  type        = string
  default     = "s3-lifecycle-enforcement"
}

variable "schedule_name" {
  description = "EventBridge Scheduler schedule name."
  type        = string
  default     = "nightly-s3-lifecycle-audit"
}

variable "schedule_expression" {
  description = "EventBridge Scheduler cron expression; 2:00 AM every day by default."
  type        = string
  default     = "cron(0 2 * * ? *)"
}

variable "schedule_timezone" {
  description = "IANA timezone used to evaluate the schedule expression, including DST."
  type        = string
  default     = "America/New_York"
}

variable "dry_run" {
  description = "Set true to enable the handler's offline DRY_RUN snapshot mode."
  type        = bool
  default     = false
}

variable "lambda_timeout_seconds" {
  description = "Lambda timeout, capped at AWS's 15-minute maximum."
  type        = number
  default     = 900

  validation {
    condition     = var.lambda_timeout_seconds >= 1 && var.lambda_timeout_seconds <= 900
    error_message = "lambda_timeout_seconds must be between 1 and 900."
  }
}

variable "lambda_memory_size" {
  description = "Lambda memory size in MB."
  type        = number
  default     = 512
}

variable "log_retention_days" {
  description = "CloudWatch Logs retention period."
  type        = number
  default     = 30
}

variable "tags" {
  description = "Tags applied to supported resources."
  type        = map(string)
  default = {
    Application = "s3-lifecycle-enforcement"
    ManagedBy   = "Terraform"
  }
}
