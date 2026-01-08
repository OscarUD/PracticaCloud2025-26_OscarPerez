"""
create_lambdas.py
Crea y despliega las 3 funciones Lambda del proyecto:
- load_inventory: Procesa CSV de S3 y escribe en DynamoDB
- get_inventory_api: API para consultar inventario
- notify_low_stock: Notifica cuando Count = 0
"""
import os
import io
import zipfile
import time
import boto3
import shelve
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()

RUNTIME = "python3.11"
TIMEOUT = 30
MEMORY = 128

def get_boto3_client(service_name):
    """Crea un cliente boto3 con las credenciales del .env"""
    return boto3.client(
        service_name,
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        aws_session_token=os.getenv("AWS_SESSION_TOKEN"),
        region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
    )

def create_zip_from_file(file_path):
    """Crea un ZIP en memoria con el archivo lambda_function.py"""
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        # Leer el archivo y añadirlo al ZIP como lambda_function.py
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        zf.writestr("lambda_function.py", content)
    zip_buffer.seek(0)
    return zip_buffer.read()

def wait_until_ready(lambda_client, function_name, timeout=300):
    """Espera hasta que la función Lambda esté activa"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            config = lambda_client.get_function_configuration(FunctionName=function_name)
            state = config.get("State")
            update_status = config.get("LastUpdateStatus")
            
            if state == "Active" and update_status in ("Successful", None):
                return config
            if update_status == "Failed":
                raise RuntimeError(f"Lambda update failed: {config.get('LastUpdateStatusReason')}")
            
            time.sleep(3)
        except ClientError as e:
            if e.response["Error"]["Code"] == "ResourceNotFoundException":
                time.sleep(3)
            else:
                raise
    raise TimeoutError(f"Timeout esperando que {function_name} esté lista")

def create_or_update_lambda(lambda_client, function_name, handler, role_arn, zip_code, env_vars=None):
    """Crea o actualiza una función Lambda (idempotente)"""
    
    environment = {"Variables": env_vars} if env_vars else {"Variables": {}}
    
    try:
        # Intentar crear la función
        response = lambda_client.create_function(
            FunctionName=function_name,
            Runtime=RUNTIME,
            Role=role_arn,
            Handler=handler,
            Code={"ZipFile": zip_code},
            Timeout=TIMEOUT,
            MemorySize=MEMORY,
            Environment=environment,
            Publish=True
        )
        print(f"  Lambda {function_name} creada")
        wait_until_ready(lambda_client, function_name)
        return response["FunctionArn"]
        
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code")
        if error_code == "ResourceConflictException":
            # La función ya existe, actualizarla
            print(f"   Lambda {function_name} existe, actualizando...")
            
            # Esperar si hay actualización en progreso
            while True:
                try:
                    lambda_client.update_function_code(
                        FunctionName=function_name,
                        ZipFile=zip_code,
                        Publish=True
                    )
                    break
                except ClientError as ce:
                    if ce.response["Error"]["Code"] == "ResourceConflictException":
                        time.sleep(3)
                    else:
                        raise
            
            wait_until_ready(lambda_client, function_name)
            
            # Actualizar configuración
            while True:
                try:
                    lambda_client.update_function_configuration(
                        FunctionName=function_name,
                        Runtime=RUNTIME,
                        Role=role_arn,
                        Handler=handler,
                        Timeout=TIMEOUT,
                        MemorySize=MEMORY,
                        Environment=environment
                    )
                    break
                except ClientError as ce:
                    if ce.response["Error"]["Code"] == "ResourceConflictException":
                        time.sleep(3)
                    else:
                        raise
            
            config = wait_until_ready(lambda_client, function_name)
            print(f"   Lambda {function_name} actualizada")
            return config["FunctionArn"]
        else:
            raise

def main():
    lambda_client = get_boto3_client("lambda")
    
    # Leer configuración del shelve
    with shelve.open("aws_resources.db", flag="r") as db:
        role_arn = db.get("labrole-arn")
        uploads_bucket = db.get("uploads-bucket")
        sns_topic_arn = db.get("sns-topic-arn")
        dynamodb_table = db.get("dynamodb-table", "Inventory")
    
    if not role_arn:
        raise RuntimeError("Falta 'labrole-arn' en aws_resources.db. Ejecuta get_lab_role_arn.py primero.")
    if not uploads_bucket:
        raise RuntimeError("Falta 'uploads-bucket' en aws_resources.db. Ejecuta create_s3_buckets.py primero.")
    
    print(f"\n Creando funciones Lambda...")
    print(f"   Rol IAM: {role_arn}")
    
    # Ruta base del proyecto
    base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    # Lambda A: load_inventory
    print(f"\n Lambda A: load_inventory")
    load_inventory_code = create_zip_from_file(
        os.path.join(base_path, "lambdas", "load_inventory", "lambda_function.py")
    )
    load_inventory_arn = create_or_update_lambda(
        lambda_client,
        "load_inventory",
        "lambda_function.lambda_handler",
        role_arn,
        load_inventory_code,
        {"TABLE_NAME": dynamodb_table}
    )
    
    # Lambda B: get_inventory_api
    print(f"\n Lambda B: get_inventory_api")
    get_inventory_code = create_zip_from_file(
        os.path.join(base_path, "lambdas", "get_inventory_api", "lambda_function.py")
    )
    get_inventory_arn = create_or_update_lambda(
        lambda_client,
        "get_inventory_api",
        "lambda_function.lambda_handler",
        role_arn,
        get_inventory_code,
        {"TABLE_NAME": dynamodb_table}
    )
    
    # Lambda C: notify_low_stock
    print(f"\n Lambda C: notify_low_stock")
    notify_code = create_zip_from_file(
        os.path.join(base_path, "lambdas", "notify_low_stock", "lambda_function.py")
    )
    notify_arn = create_or_update_lambda(
        lambda_client,
        "notify_low_stock",
        "lambda_function.lambda_handler",
        role_arn,
        notify_code,
        {"SNS_TOPIC_ARN": sns_topic_arn or ""}
    )
    
    # Guardar ARNs en shelve
    with shelve.open("aws_resources.db") as db:
        db["lambda-load-inventory-arn"] = load_inventory_arn
        db["lambda-get-inventory-arn"] = get_inventory_arn
        db["lambda-notify-arn"] = notify_arn
    
    print(f"\n Todas las Lambdas creadas y guardadas en aws_resources.db")

if __name__ == "__main__":
    main()
