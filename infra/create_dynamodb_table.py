"""
create_dynamodb_table.py
Crea la tabla DynamoDB 'Inventory' con DynamoDB Streams habilitados.
Schema:
  - PK: Store (String)
  - SK: Item (String)
  - Attribute: Count (Number)
"""
import os
import boto3
import shelve
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()

TABLE_NAME = "Inventory"

def get_boto3_client(service_name):
    """Crea un cliente boto3 con las credenciales del .env"""
    return boto3.client(
        service_name,
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        aws_session_token=os.getenv("AWS_SESSION_TOKEN"),
        region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
    )

def wait_for_table_active(dynamodb, table_name, timeout=120):
    """Espera hasta que la tabla esté activa"""
    import time
    start = time.time()
    while time.time() - start < timeout:
        try:
            response = dynamodb.describe_table(TableName=table_name)
            status = response["Table"]["TableStatus"]
            if status == "ACTIVE":
                return response["Table"]
            print(f"   Estado de la tabla: {status}... esperando")
            time.sleep(3)
        except ClientError as e:
            if e.response["Error"]["Code"] == "ResourceNotFoundException":
                time.sleep(3)
            else:
                raise
    raise TimeoutError(f"Timeout esperando que la tabla {table_name} esté activa")

def main():
    dynamodb = get_boto3_client("dynamodb")
    
    print(f"\n Creando tabla DynamoDB: {TABLE_NAME}")
    
    try:
        # Intentar crear la tabla
        response = dynamodb.create_table(
            TableName=TABLE_NAME,
            KeySchema=[
                {"AttributeName": "Store", "KeyType": "HASH"},   # Partition key
                {"AttributeName": "Item", "KeyType": "RANGE"}    # Sort key
            ],
            AttributeDefinitions=[
                {"AttributeName": "Store", "AttributeType": "S"},
                {"AttributeName": "Item", "AttributeType": "S"}
            ],
            BillingMode="PAY_PER_REQUEST",  # On-demand capacity
            StreamSpecification={
                "StreamEnabled": True,
                "StreamViewType": "NEW_AND_OLD_IMAGES"  # Para detectar cambios en Count
            }
        )
        print(f" Tabla {TABLE_NAME} creándose...")
        
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code")
        if error_code == "ResourceInUseException":
            print(f" Tabla {TABLE_NAME} ya existe")
        else:
            raise
    
    # Esperar a que la tabla esté activa
    table_info = wait_for_table_active(dynamodb, TABLE_NAME)
    
    # Obtener el ARN del stream
    stream_arn = table_info.get("LatestStreamArn", "")
    table_arn = table_info.get("TableArn", "")
    
    # Guardar en shelve
    with shelve.open("aws_resources.db") as db:
        db["dynamodb-table"] = TABLE_NAME
        db["dynamodb-table-arn"] = table_arn
        db["dynamodb-stream-arn"] = stream_arn
    
    print(f"\n Tabla DynamoDB configurada:")
    print(f"   - Nombre: {TABLE_NAME}")
    print(f"   - ARN: {table_arn}")
    print(f"   - Stream ARN: {stream_arn}")
    print(f"   - Guardado en aws_resources.db")

if __name__ == "__main__":
    main()
