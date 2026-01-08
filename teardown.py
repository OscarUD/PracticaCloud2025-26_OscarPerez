"""
teardown.py
Script para eliminar TODOS los recursos AWS creados por el proyecto.
Limpia completamente la infraestructura para evitar costes.

ADVERTENCIA: Este script elimina permanentemente todos los recursos.
"""
import os
import sys
import shelve
import time
import boto3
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

def empty_and_delete_bucket(s3, bucket_name):
    """Vacía y elimina un bucket S3"""
    print(f"   Eliminando bucket: {bucket_name}")
    
    try:
        # Verificar que el bucket existe
        s3.head_bucket(Bucket=bucket_name)
    except ClientError as e:
        if e.response["Error"]["Code"] == "404":
            print(f"     Bucket no existe")
            return True
        raise
    
    # Eliminar todos los objetos (incluyendo versiones)
    try:
        # Listar y eliminar objetos
        paginator = s3.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket_name):
            objects = page.get("Contents", [])
            if objects:
                delete_keys = [{"Key": obj["Key"]} for obj in objects]
                s3.delete_objects(
                    Bucket=bucket_name,
                    Delete={"Objects": delete_keys, "Quiet": True}
                )
                print(f"      Eliminados {len(delete_keys)} objetos")
        
        # Listar y eliminar versiones (si el bucket tiene versionado)
        try:
            paginator = s3.get_paginator("list_object_versions")
            for page in paginator.paginate(Bucket=bucket_name):
                versions = page.get("Versions", [])
                delete_markers = page.get("DeleteMarkers", [])
                
                objects_to_delete = []
                for v in versions:
                    objects_to_delete.append({"Key": v["Key"], "VersionId": v["VersionId"]})
                for m in delete_markers:
                    objects_to_delete.append({"Key": m["Key"], "VersionId": m["VersionId"]})
                
                if objects_to_delete:
                    s3.delete_objects(
                        Bucket=bucket_name,
                        Delete={"Objects": objects_to_delete, "Quiet": True}
                    )
        except ClientError:
            pass  # El bucket puede no tener versionado
        
        # Eliminar el bucket
        s3.delete_bucket(Bucket=bucket_name)
        print(f"      Bucket eliminado")
        return True
        
    except ClientError as e:
        print(f"      Error: {e}")
        return False

def delete_lambda(lambda_client, function_name):
    """Elimina una función Lambda"""
    print(f"   Eliminando Lambda: {function_name}")
    
    try:
        lambda_client.delete_function(FunctionName=function_name)
        print(f"      Lambda eliminada")
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceNotFoundException":
            print(f"      Lambda no existe")
            return True
        print(f"      Error: {e}")
        return False

def delete_dynamodb_table(dynamodb, table_name):
    """Elimina una tabla DynamoDB"""
    print(f"   Eliminando tabla DynamoDB: {table_name}")
    
    try:
        dynamodb.delete_table(TableName=table_name)
        
        # Esperar a que se elimine
        waiter = dynamodb.get_waiter("table_not_exists")
        waiter.wait(TableName=table_name, WaiterConfig={"Delay": 5, "MaxAttempts": 24})
        
        print(f"      Tabla eliminada")
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceNotFoundException":
            print(f"      Tabla no existe")
            return True
        print(f"      Error: {e}")
        return False

def delete_api_gateway(apigateway, api_id):
    """Elimina una HTTP API"""
    print(f"   Eliminando API Gateway: {api_id}")
    
    try:
        apigateway.delete_api(ApiId=api_id)
        print(f"      API eliminada")
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "NotFoundException":
            print(f"      API no existe")
            return True
        print(f"      Error: {e}")
        return False

def delete_sns_topic(sns, topic_arn):
    """Elimina un topic SNS"""
    print(f"   Eliminando topic SNS: {topic_arn}")
    
    try:
        sns.delete_topic(TopicArn=topic_arn)
        print(f"      Topic eliminado")
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "NotFoundException":
            print(f"      Topic no existe")
            return True
        print(f"      Error: {e}")
        return False

def delete_event_source_mappings(lambda_client, function_name):
    """Elimina los event source mappings de una Lambda"""
    try:
        mappings = lambda_client.list_event_source_mappings(FunctionName=function_name)
        for mapping in mappings.get("EventSourceMappings", []):
            lambda_client.delete_event_source_mapping(UUID=mapping["UUID"])
            print(f"      Event source mapping eliminado: {mapping['UUID']}")
    except ClientError:
        pass

def main():
    print("""
╔══════════════════════════════════════════════════════════════╗
║       TEARDOWN - Eliminar todos los recursos AWS             ║
╠══════════════════════════════════════════════════════════════╣
║  ADVERTENCIA: Este script eliminará permanentemente:         ║
║  - Buckets S3 y todos sus contenidos                         ║
║  - Funciones Lambda                                          ║
║  - Tabla DynamoDB                                            ║
║  - API Gateway                                               ║
║  - Topic SNS                                                 ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    # Confirmación
    if len(sys.argv) < 2 or sys.argv[1] != "--confirm":
        print("   Para ejecutar el teardown, usa: python teardown.py --confirm")
        print("   Esto eliminará TODOS los recursos AWS del proyecto.")
        return
    
    # Cargar recursos del shelve
    try:
        with shelve.open("aws_resources.db", flag="r") as db:
            resources = dict(db)
    except:
        print("   No se encontró aws_resources.db")
        print("   No hay recursos para eliminar.")
        return
    
    print(f"   Recursos encontrados en aws_resources.db:")
    for key, value in resources.items():
        print(f"   - {key}: {value[:60]}..." if len(str(value)) > 60 else f"   - {key}: {value}")
    
    print(f"\n   Iniciando eliminación de recursos...\n")
    
    # Inicializar clientes
    s3 = get_boto3_client("s3")
    lambda_client = get_boto3_client("lambda")
    dynamodb = get_boto3_client("dynamodb")
    apigateway = get_boto3_client("apigatewayv2")
    sns = get_boto3_client("sns")
    
    success_count = 0
    error_count = 0
    
    # 1. Eliminar event source mappings primero
    print("   Paso 1/6: Eliminando event source mappings...")
    for func_name in ["load_inventory", "get_inventory_api", "notify_low_stock"]:
        delete_event_source_mappings(lambda_client, func_name)
    
    # 2. Eliminar Lambdas
    print("\n   Paso 2/6: Eliminando funciones Lambda...")
    for func_name in ["load_inventory", "get_inventory_api", "notify_low_stock"]:
        if delete_lambda(lambda_client, func_name):
            success_count += 1
        else:
            error_count += 1
    
    # 3. Eliminar API Gateway
    print("\n   Paso 3/6: Eliminando API Gateway...")
    api_id = resources.get("api-gateway-id")
    if api_id:
        if delete_api_gateway(apigateway, api_id):
            success_count += 1
        else:
            error_count += 1
    
    # 4. Eliminar tabla DynamoDB
    print("\n   Paso 4/6: Eliminando tabla DynamoDB...")
    table_name = resources.get("dynamodb-table")
    if table_name:
        if delete_dynamodb_table(dynamodb, table_name):
            success_count += 1
        else:
            error_count += 1
    
    # 5. Eliminar buckets S3
    print("\n   Paso 5/6: Eliminando buckets S3...")
    for bucket_key in ["uploads-bucket", "web-bucket"]:
        bucket_name = resources.get(bucket_key)
        if bucket_name:
            if empty_and_delete_bucket(s3, bucket_name):
                success_count += 1
            else:
                error_count += 1
    
    # 6. Eliminar topic SNS
    print("\n   Paso 6/6: Eliminando topic SNS...")
    topic_arn = resources.get("sns-topic-arn")
    if topic_arn:
        if delete_sns_topic(sns, topic_arn):
            success_count += 1
        else:
            error_count += 1
    
    # Eliminar archivo shelve
    print("\n   Limpiando archivos locales...")
    for ext in ["", ".db", ".dir", ".bak", ".dat"]:
        try:
            os.remove(f"aws_resources{ext}")
            print(f"   Eliminado: aws_resources{ext}")
        except FileNotFoundError:
            pass
    
    # Resumen
    print(f"\n{'='*60}")
    print(f"   RESUMEN DEL TEARDOWN")
    print(f"{'='*60}")
    print(f"   Recursos eliminados: {success_count}")
    print(f"   Errores: {error_count}")
    
    if error_count == 0:
        print(f"\n   ¡Teardown completado exitosamente!")
        print(f"   Todos los recursos AWS han sido eliminados.")
    else:
        print(f"\n   Teardown completado con errores.")
        print(f"   Revisa los errores arriba y elimina los recursos manualmente si es necesario.")

if __name__ == "__main__":
    main()
