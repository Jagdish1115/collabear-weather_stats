# AWS Deployment Guide

This guide describes how to deploy the Weather Data API to AWS for production use.

## Architecture Overview

```
┌─ Route 53 (DNS)
│
├─ CloudFront (CDN, Optional)
│
├─ Application Load Balancer (ALB)
│
├─ ECS Fargate Cluster
│  ├─ Task 1: FastAPI Service (replicas)
│  ├─ Task 2: FastAPI Service
│  └─ Task 3: FastAPI Service
│  (Auto-scales 2-10 tasks based on CPU/memory)
│
├─ RDS PostgreSQL Database
│  ├─ Primary Instance (us-east-1a)
│  └─ Multi-AZ Standby (us-east-1b)
│
├─ S3 Bucket
│  └─ wx_data files (weather data source)
│
├─ Lambda Function
│  └─ Triggered on S3 events or schedule (cron)
│  └─ Executes ingestion pipeline
│
├─ CloudWatch
│  ├─ Logs (application logs from ECS)
│  ├─ Metrics (custom metrics from Lambda/ECS)
│  └─ Alarms (high CPU, high latency, DB connection errors)
│
└─ SNS Topic
   └─ Notifications for alarms and events
```

## Infrastructure Setup

### 1. Prerequisites

- AWS Account with appropriate permissions
- AWS CLI configured (`aws configure`)
- Terraform or CloudFormation (IaC tools)
- Docker for building container images

### 2. VPC and Networking

Create VPC with public and private subnets:

```
VPC: 10.0.0.0/16

Public Subnets:
  - 10.0.1.0/24 (us-east-1a)
  - 10.0.2.0/24 (us-east-1b)

Private Subnets (for RDS):
  - 10.0.10.0/24 (us-east-1a)
  - 10.0.11.0/24 (us-east-1b)

NAT Gateway in public subnet for private subnet egress
```

### 3. RDS PostgreSQL Database

**Configuration**:
- Engine: PostgreSQL 14+
- Instance Type: db.t3.medium (production) or db.t3.micro (dev)
- Storage: 100GB with autoscaling
- Multi-AZ: Enabled for production
- Backup Retention: 30 days
- Enhanced Monitoring: Enabled

**Security**:
- Security Group: Allow inbound from ECS tasks (port 5432)
- No public accessibility
- Automated backups enabled
- Encryption at rest enabled

**Creation**:

```bash
# Using AWS CLI
aws rds create-db-instance \
  --db-instance-identifier weather-db-prod \
  --db-instance-class db.t3.medium \
  --engine postgres \
  --engine-version 14.6 \
  --allocated-storage 100 \
  --storage-type gp2 \
  --master-username postgres \
  --master-user-password $(openssl rand -base64 32) \
  --db-name weather_db \
  --vpc-security-group-ids sg-xxxx \
  --db-subnet-group-name default \
  --multi-az \
  --backup-retention-period 30 \
  --enable-iam-database-authentication \
  --publicly-accessible false
```

### 4. ECR Repository

Push Docker image to ECR:

```bash
# Create ECR repository
aws ecr create-repository --repository-name weather-api

# Build and push image
docker build -t weather-api:1.0 .
docker tag weather-api:1.0 ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/weather-api:1.0
docker push ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/weather-api:1.0
```

**Dockerfile**:

```dockerfile
FROM python:3.10-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Set environment
ENV PYTHONUNBUFFERED=1
ENV LOG_LEVEL=INFO

# Run application
CMD ["uvicorn", "src.app:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 5. ECS Fargate Service

**Task Definition**:

```json
{
  "family": "weather-api-task",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "256",
  "memory": "512",
  "containerDefinitions": [
    {
      "name": "weather-api",
      "image": "${ECR_IMAGE_URI}",
      "portMappings": [
        {
          "containerPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {
          "name": "DATABASE_URL",
          "value": "postgresql://user:pass@rds-endpoint:5432/weather_db"
        },
        {
          "name": "API_HOST",
          "value": "0.0.0.0"
        },
        {
          "name": "LOG_LEVEL",
          "value": "INFO"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/weather-api",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      },
      "healthCheck": {
        "command": ["CMD-SHELL", "curl -f http://localhost:8000/ || exit 1"],
        "interval": 30,
        "timeout": 5,
        "retries": 3,
        "startPeriod": 60
      }
    }
  ],
  "executionRoleArn": "arn:aws:iam::${AWS_ACCOUNT_ID}:role/ecsTaskExecutionRole"
}
```

**ECS Service**:

```bash
aws ecs create-service \
  --cluster weather-api-cluster \
  --service-name weather-api-service \
  --task-definition weather-api-task:1 \
  --desired-count 2 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[subnet-xxxx,subnet-yyyy],securityGroups=[sg-zzzz],assignPublicIp=ENABLED}" \
  --load-balancers "targetGroupArn=arn:aws:elasticloadbalancing:...,containerName=weather-api,containerPort=8000" \
  --enable-ecs-managed-tags
```

### 6. Application Load Balancer

**ALB Configuration**:

```bash
# Create ALB
aws elbv2 create-load-balancer \
  --name weather-api-alb \
  --subnets subnet-xxxx subnet-yyyy \
  --security-groups sg-xxxx \
  --scheme internet-facing \
  --type application

# Create Target Group
aws elbv2 create-target-group \
  --name weather-api-tg \
  --protocol HTTP \
  --port 8000 \
  --vpc-id vpc-xxxx \
  --target-type ip \
  --health-check-protocol HTTP \
  --health-check-path "/" \
  --health-check-interval-seconds 30 \
  --health-check-timeout-seconds 5 \
  --healthy-threshold-count 2 \
  --unhealthy-threshold-count 3

# Create Listener
aws elbv2 create-listener \
  --load-balancer-arn arn:aws:elasticloadbalancing:... \
  --protocol HTTP \
  --port 80 \
  --default-actions Type=forward,TargetGroupArn=arn:aws:elasticloadbalancing:...
```

### 7. Auto Scaling

**Auto Scaling Policy**:

```bash
# Create autoscaling group
aws autoscaling create-auto-scaling-group \
  --auto-scaling-group-name weather-api-asg \
  --service-namespace ecs \
  --resource-id service/weather-api-cluster/weather-api-service \
  --scalable-dimension ecs:service:DesiredCount \
  --min-capacity 2 \
  --max-capacity 10

# Scale by CPU
aws autoscaling put-scaling-policy \
  --auto-scaling-group-name weather-api-asg \
  --policy-name cpu-scaling \
  --policy-type TargetTrackingScaling \
  --target-tracking-configuration 'TargetValue=70.0,PredefinedMetricSpecification={PredefinedMetricType=ECSServiceAverageCPUUtilization},ScaleOutCooldown=60,ScaleInCooldown=300'
```

### 8. Lambda for Data Ingestion

**Lambda Function**:

```python
# lambda_handler.py
import json
import boto3
import subprocess
from datetime import datetime

s3 = boto3.client('s3')
logs = boto3.client('logs')

def lambda_handler(event, context):
    """Lambda function for running data ingestion."""
    
    start_time = datetime.utcnow()
    
    try:
        # Download data from S3
        s3.download_file(
            'weather-data-bucket',
            'wx_data.tar.gz',
            '/tmp/wx_data.tar.gz'
        )
        
        # Extract
        subprocess.run(['tar', '-xzf', '/tmp/wx_data.tar.gz', '-C', '/tmp/'])
        
        # Run ingestion
        result = subprocess.run(
            ['python', '-m', 'src.main', 'ingest', '--data-dir', '/tmp/wx_data'],
            capture_output=True,
            text=True,
            timeout=3600  # 1 hour timeout
        )
        
        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Ingestion successful',
                'duration': duration,
                'stdout': result.stdout
            })
        }
        
    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e)
            })
        }
```

**Lambda Configuration**:
- Runtime: Python 3.10
- Memory: 3008 MB
- Timeout: 15 minutes
- Environment: Same as ECS tasks
- VPC: Same as RDS (for database access)
- S3 Trigger or EventBridge schedule

**EventBridge Rule** (for scheduled runs):

```bash
aws events put-rule \
  --name weather-ingestion-schedule \
  --schedule-expression "cron(0 2 * * ? *)" \  # Run at 2 AM UTC daily
  --state ENABLED

aws events put-targets \
  --rule weather-ingestion-schedule \
  --targets "Id"="1","Arn"="arn:aws:lambda:...",RoleArn="arn:aws:iam::..."
```

### 9. CloudWatch Monitoring

**Log Group**:

```bash
aws logs create-log-group --log-group-name /ecs/weather-api
aws logs put-retention-policy --log-group-name /ecs/weather-api --retention-in-days 30
```

**Alarms**:

```bash
# High CPU
aws cloudwatch put-metric-alarm \
  --alarm-name weather-api-cpu-high \
  --alarm-description "Alert when CPU is high" \
  --metric-name CPUUtilization \
  --namespace AWS/ECS \
  --statistic Average \
  --period 300 \
  --threshold 80 \
  --comparison-operator GreaterThanThreshold \
  --alarm-actions arn:aws:sns:...

# High Latency
aws cloudwatch put-metric-alarm \
  --alarm-name weather-api-latency-high \
  --metric-name TargetResponseTime \
  --namespace AWS/ApplicationELB \
  --statistic Average \
  --period 300 \
  --threshold 2 \
  --comparison-operator GreaterThanThreshold
```

**Custom Metrics** (from application):

```python
import boto3

cloudwatch = boto3.client('cloudwatch')

# In your application code
cloudwatch.put_metric_data(
    Namespace='WeatherAPI',
    MetricData=[
        {
            'MetricName': 'IngestionDuration',
            'Value': duration_seconds,
            'Unit': 'Seconds'
        },
        {
            'MetricName': 'RecordsInserted',
            'Value': records_count,
            'Unit': 'Count'
        }
    ]
)
```

### 10. Cost Optimization

**Estimated Monthly Costs**:
- RDS (db.t3.medium): ~$80-100
- ECS Fargate (2-10 tasks): ~$80-300
- ALB: ~$20-30
- Lambda (ingestion): ~$2-5
- S3 (if used): ~$1-10
- CloudWatch: ~$10-20
- **Total**: ~$200-500/month

**Cost Reduction**:
- Use db.t3.micro for development (~$15/month)
- Use on-demand ECS tasks instead of Fargate
- Implement data lifecycle policies in S3
- Use reserved instances for predictable workloads

## Deployment Steps

### Using Terraform

```hcl
# main.tf
provider "aws" {
  region = var.aws_region
}

# RDS
resource "aws_db_instance" "weather" {
  identifier     = "weather-db-prod"
  engine         = "postgres"
  engine_version = "14.6"
  instance_class = "db.t3.medium"
  allocated_storage = 100
  # ... more configuration
}

# ECS Cluster
resource "aws_ecs_cluster" "weather_api" {
  name = "weather-api-cluster"
}

# ... more resources
```

Deploy:
```bash
terraform plan
terraform apply
```

### Using CloudFormation

```bash
aws cloudformation create-stack \
  --stack-name weather-api-stack \
  --template-body file://template.yaml \
  --parameters ParameterKey=DBPassword,ParameterValue=xxxxx
```

## Post-Deployment

### 1. Verify Deployment

```bash
# Get ALB URL
aws elbv2 describe-load-balancers --names weather-api-alb

# Test API
curl http://<ALB-DNS>/api/weather
curl http://<ALB-DNS>/docs
```

### 2. Run Initial Ingestion

```bash
# Trigger Lambda
aws lambda invoke \
  --function-name weather-ingestion \
  --payload '{}' \
  response.json

# Check logs
aws logs tail /ecs/weather-api --follow
```

### 3. Setup Monitoring Dashboard

```bash
aws cloudwatch put-dashboard \
  --dashboard-name WeatherAPI \
  --dashboard-body file://dashboard.json
```

### 4. Configure Backups

```bash
# RDS automated backups (already configured)
# Manual backup
aws rds create-db-snapshot \
  --db-instance-identifier weather-db-prod \
  --db-snapshot-identifier weather-db-backup-$(date +%Y%m%d)
```

## Maintenance

### Database Maintenance

```bash
# Create snapshot
aws rds create-db-snapshot \
  --db-instance-identifier weather-db-prod \
  --db-snapshot-identifier weather-db-snapshot-$(date +%Y%m%d-%H%M%S)

# Update maintenance window
aws rds modify-db-instance \
  --db-instance-identifier weather-db-prod \
  --preferred-maintenance-window "sun:03:00-sun:04:00" \
  --apply-immediately
```

### Application Updates

```bash
# Build new image
docker build -t weather-api:2.0 .

# Push to ECR
docker push ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/weather-api:2.0

# Update ECS task definition
aws ecs register-task-definition --family weather-api-task --container-definitions file://task-def.json

# Update service
aws ecs update-service \
  --cluster weather-api-cluster \
  --service weather-api-service \
  --task-definition weather-api-task:2 \
  --force-new-deployment
```

## Scaling Considerations

### Horizontal Scaling

- ECS tasks auto-scale based on metrics
- RDS read replicas for read-heavy workloads
- CloudFront caching for static content

### Vertical Scaling

- Upgrade RDS instance type for more IOPS
- Increase ECS task CPU/memory
- Increase Lambda memory for faster execution

### Database Optimization

- Add indexes for frequently queried columns
- Partition large tables by year
- Archive old data to S3
- Use connection pooling (PgBouncer)

## Security

### IAM Roles

```bash
# ECS Task Execution Role
aws iam create-role \
  --role-name ecsTaskExecutionRole \
  --assume-role-policy-document file://trust-policy.json

aws iam attach-role-policy \
  --role-name ecsTaskExecutionRole \
  --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
```

### Secrets Management

```bash
# Store database password in Secrets Manager
aws secretsmanager create-secret \
  --name weather-db-password \
  --secret-string '{"username":"postgres","password":"xxxx"}'

# Reference in ECS task definition
# ... from_secret:weather-db-password
```

### Network Security

- Security groups restrict inbound/outbound traffic
- VPC endpoints for AWS services
- WAF rules for ALB (optional, higher cost)
- SSL/TLS for all connections

## Disaster Recovery

### Backup Strategy

- Automated daily RDS backups (30-day retention)
- Weekly manual snapshots
- Cross-region backup replication

### Recovery Procedure

```bash
# Restore from snapshot
aws rds restore-db-instance-from-db-snapshot \
  --db-instance-identifier weather-db-restored \
  --db-snapshot-identifier weather-db-snapshot-20240428
```

### RTO and RPO

- **RTO (Recovery Time Objective)**: ~15 minutes
- **RPO (Recovery Point Objective)**: 1 day (with daily snapshots)

## Cost Monitoring

```bash
# Set budget alert
aws budgets create-budget \
  --account-id $(aws sts get-caller-identity --query Account) \
  --budget BudgetName=WeatherAPI-Monthly,BudgetLimit='{Amount=500,Unit=USD}',TimeUnit=MONTHLY,BudgetType=COST \
  --notifications-with-subscribers ...
```

## Support and Troubleshooting

### Common Issues

1. **ECS tasks failing to start**
   - Check CloudWatch logs: `aws logs tail /ecs/weather-api`
   - Verify database connectivity from security group

2. **High latency on API**
   - Check RDS CPU/connections
   - Verify ECS task count and CPU allocation
   - Check ALB target health

3. **Ingestion Lambda timeout**
   - Increase timeout to 15 minutes
   - Reduce data volume or batch size
   - Use multi-threading in Lambda

## Conclusion

This deployment provides a scalable, highly available, and cost-effective solution for the Weather Data API. Monitor CloudWatch metrics regularly and adjust configurations based on performance and cost requirements.
