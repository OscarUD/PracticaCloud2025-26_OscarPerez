"""
add_triggers.py
Configura los triggers para las Lambdas:
- S3 PutObject -> load_inventory
- DynamoDB Streams -> notify_low_stock
"""
import os
import json
import time
import boto3
import shelve
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()

def get_boto3_client(service_name):
    """Crea un cliente boto3 con las credenciales del .env"""
    return boto3.client(
        service_name,
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        aws_session_token=os.getenv("AWS_SESSION_TOKEN"),
        region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
    )

def add_s3_trigger():
    """Configura el trigger de S3 para load_inventory"""
    s3 = get_boto3_client("s3")
    lambda_client = get_boto3_client("lambda")
    region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
    
    with shelve.open("aws_resources.db", flag="r") as db:
        uploads_bucket = db.get("uploads-bucket")
        lambda_arn = db.get("lambda-load-inventory-arn")
        account_id = db.get("account-id")
    
    if not uploads_bucket or not lambda_arn:
        raise RuntimeError("Faltan recursos en aws_resources.db")
    
    print(f"\n Configurando trigger S3 -> load_inventory")
    print(f"   Bucket: {uploads_bucket}")
    
    # Añadir permiso para que S3 invoque la Lambda
    try:
        lambda_client.add_permission(
            FunctionName="load_inventory",
            StatementId=f"s3-trigger-{uploads_bucket}",
            Action="lambda:InvokeFunction",
            Principal="s3.amazonaws.com",
            SourceArn=f"arn:aws:s3:::{uploads_bucket}",
            SourceAccount=account_id
        )
        print(f"   Permiso Lambda añadido para S3")
    except ClientError as e:
        if "ResourceConflictException" in str(e):
            print(f"  Permiso ya existe")
        else:
            print(f"   Error añadiendo permiso: {e}")
    
    # Configurar notificación de S3
    notification_config = {
        "LambdaFunctionConfigurations": [
            {
                "Id": "CSVUploadTrigger",
                "LambdaFunctionArn": lambda_arn,
                "Events": ["s3:ObjectCreated:*"],
                "Filter": {
                    "Key": {
                        "FilterRules": [
                            {"Name": "suffix", "Value": ".csv"}
                        ]
                    }
                }
            }
        ]
    }
    
    try:
        s3.put_bucket_notification_configuration(
            Bucket=uploads_bucket,
            NotificationConfiguration=notification_config
        )
        print(f"   Trigger S3 configurado (solo archivos .csv)")
    except ClientError as e:
        print(f"   Error configurando trigger S3: {e}")
        raise

def add_dynamodb_stream_trigger():
    """Configura el trigger de DynamoDB Streams para notify_low_stock"""
    lambda_client = get_boto3_client("lambda")
    
    with shelve.open("aws_resources.db", flag="r") as db:
        stream_arn = db.get("dynamodb-stream-arn")
        lambda_arn = db.get("lambda-notify-arn")
    
    if not stream_arn:
        print(f"   No hay Stream ARN en aws_resources.db, saltando...")
        return
    if not lambda_arn:
        raise RuntimeError("Falta 'lambda-notify-arn' en aws_resources.db")
    
    print(f"\n Configurando trigger DynamoDB Streams -> notify_low_stock")
    print(f"   Stream: {stream_arn[:80]}...")
    
    # Verificar si el event source mapping ya existe
    try:
        mappings = lambda_client.list_event_source_mappings(
            FunctionName="notify_low_stock"
        )
        
        for mapping in mappings.get("EventSourceMappings", []):
            if mapping.get("EventSourceArn") == stream_arn:
                print(f"  Trigger ya existe (UUID: {mapping['UUID']})")
                return
    except ClientError:
        pass
    
    # Crear event source mapping
    try:
        response = lambda_client.create_event_source_mapping(
            EventSourceArn=stream_arn,
            FunctionName="notify_low_stock",
            Enabled=True,
            BatchSize=100,
            StartingPosition="LATEST",
            MaximumRetryAttempts=3
        )
        print(f"  Trigger DynamoDB Streams configurado (UUID: {response['UUID']})")
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code")
        if error_code == "ResourceConflictException":
            print(f"  Trigger ya existe")
        else:
            print(f"   Error configurando trigger: {e}")
            raise

def main():
    print(f"\n Configurando triggers para las Lambdas...")
    
    add_s3_trigger()
    add_dynamodb_stream_trigger()
    
    print(f"\n Todos los triggers configurados")

if __name__ == "__main__":
    main()
