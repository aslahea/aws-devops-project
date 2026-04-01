import os
import boto3
import json
from flask import Flask, render_template, request, jsonify, redirect, url_for
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# --- AWS Configuration ---
AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
DYNAMODB_TABLE = os.getenv('DYNAMODB_TABLE', 'VisitorCount')
SQS_QUEUE_URL = os.getenv('SQS_QUEUE_URL', '')
SNS_TOPIC_ARN = os.getenv('SNS_TOPIC_ARN', '')
APPCONFIG_APP = os.getenv('APPCONFIG_APP', 'MyFlaskConfig')
APPCONFIG_ENV = os.getenv('APPCONFIG_ENV', 'Production')
APPCONFIG_PROF = os.getenv('APPCONFIG_PROF', 'MaintenanceMode')
SECRETS_NAME = os.getenv('SECRETS_NAME', 'AppSecretKeys')

# Clients
dynamodb = boto3.resource('dynamodb', region_name=AWS_REGION)
sqs = boto3.client('sqs', region_name=AWS_REGION)
sns = boto3.client('sns', region_name=AWS_REGION)
appconfig_data = boto3.client('appconfigdata', region_name=AWS_REGION)
secrets_manager = boto3.client('secretsmanager', region_name=AWS_REGION)

@app.context_processor
def inject_aws_region():
    return dict(aws_region=AWS_REGION)

def get_app_config():
    """Fetches dynamic application configuration from AWS AppConfig."""
    try:
        # Start a configuration session (Simplified version)
        session = appconfig_data.start_configuration_session(
            ApplicationIdentifier=APPCONFIG_APP,
            EnvironmentIdentifier=APPCONFIG_ENV,
            ConfigurationProfileIdentifier=APPCONFIG_PROF
        )
        response = appconfig_data.get_latest_configuration(
            ConfigurationToken=session['InitialConfigurationToken']
        )
        config_data = response['Configuration'].read().decode('utf-8')
        return json.loads(config_data) if config_data else {}
    except Exception as e:
        print(f"Error fetching AppConfig: {e}")
        return {"maintenance_mode": False}

def get_secret():
    """Fetches sensitive configuration from AWS Secrets Manager."""
    try:
        response = secrets_manager.get_secret_value(SecretId=SECRETS_NAME)
        return json.loads(response['SecretString'])
    except Exception as e:
        print(f"Error fetching Secret: {e}")
        return {"api_key": "DEVELOPMENT_KEY"}

@app.route('/')
def index():
    # 1. Check Maintenance Mode (AppConfig)
    config = get_app_config()
    if config.get('maintenance_mode', False):
        return render_template('maintenance.html'), 503

    # 2. Update and Fetch Visitor Count (DynamoDB)
    visitor_count = 0
    try:
        table = dynamodb.Table(DYNAMODB_TABLE)
        # Using an atomic counter for the visitor count
        response = table.update_item(
            Key={'id': 'global_stats'},
            UpdateExpression='ADD visitor_count :inc',
            ExpressionAttributeValues={':inc': 1},
            ReturnValues="UPDATED_NEW"
        )
        visitor_count = int(response['Attributes']['visitor_count'])
    except Exception as e:
        print(f"DynamoDB Error: {e}")
        visitor_count = "N/A (Provisioning Needed)"

    return render_template('index.html', visitor_count=visitor_count)

@app.route('/send-task', methods=['POST'])
def send_task():
    """Simulates background task processing by sending to SQS."""
    task_data = request.form.get('task_message', 'No message provided')
    try:
        if SQS_QUEUE_URL:
            sqs.send_message(
                QueueUrl=SQS_QUEUE_URL,
                MessageBody=json.dumps({"task": task_data, "user_agent": request.headers.get('User-Agent')})
            )
            return redirect(url_for('index', status='Task Sent to SQS'))
        else:
            return redirect(url_for('index', status='SQS Not Configured'))
    except Exception as e:
        print(f"SQS Error: {e}")
        return redirect(url_for('index', status='SQS Failure'))

@app.route('/trigger-alert', methods=['POST'])
def trigger_alert():
    """Triggers an alert via AWS SNS."""
    try:
        if SNS_TOPIC_ARN:
            sns.publish(
                TopicArn=SNS_TOPIC_ARN,
                Message=f"Security Alert from App: {request.remote_addr} triggered an alert!",
                Subject="App Security Notification"
            )
            return redirect(url_for('index', status='SNS Alert Triggered'))
        else:
            return redirect(url_for('index', status='SNS Not Configured'))
    except Exception as e:
        print(f"SNS Error: {e}")
        return redirect(url_for('index', status='SNS Failure'))

@app.route('/health')
def health():
    return jsonify({"status": "healthy", "service": "Cloud-Integrated Flask App"})

if __name__ == "__main__":
    # In AWS/Production, we'll use a production server like Gunicorn
    app.run(host='0.0.0.0', port=8080, debug=True)
