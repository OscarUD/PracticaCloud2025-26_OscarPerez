"""
create_s3_buckets.py
Crea los buckets S3 necesarios para el proyecto:
- inventory-uploads-<sufijo>: Para subir archivos CSV
- inventory-web-<sufijo>: Para el sitio web estático
"""
import os
import boto3
import uuid
import time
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

def create_bucket_if_not_exists(s3_client, bucket_name, region):
    """Crea un bucket si no existe (idempotente)"""
    try:
        # Verificar si el bucket ya existe
        s3_client.head_bucket(Bucket=bucket_name)
        print(f" Bucket {bucket_name} ya existe")
        return True
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code")
        if error_code == "404":
            # El bucket no existe, crearlo
            try:
                if region == "us-east-1":
                    s3_client.create_bucket(Bucket=bucket_name)
                else:
                    s3_client.create_bucket(
                        Bucket=bucket_name,
                        CreateBucketConfiguration={"LocationConstraint": region}
                    )
                print(f" Bucket {bucket_name} creado")
                return True
            except ClientError as create_error:
                print(f" Error creando bucket {bucket_name}: {create_error}")
                return False
        else:
            print(f" Error verificando bucket {bucket_name}: {e}")
            return False

def main():
    s3 = get_boto3_client("s3")
    region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
    
    # Generar sufijo único
    suffix = f"{time.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}"
    
    # Verificar si ya hay buckets en shelve
    try:
        with shelve.open("aws_resources.db", flag="r") as db:
            existing_uploads = db.get("uploads-bucket")
            existing_web = db.get("web-bucket")
            if existing_uploads and existing_web:
                print(f"  Usando buckets existentes de shelve:")
                print(f"   - uploads: {existing_uploads}")
                print(f"   - web: {existing_web}")
                # Verificar que existan
                try:
                    s3.head_bucket(Bucket=existing_uploads)
                    s3.head_bucket(Bucket=existing_web)
                    return
                except:
                    print("  Buckets en shelve no existen, creando nuevos...")
    except:
        pass  # No hay shelve o está vacío
    
    # Nombres de los buckets
    uploads_bucket = f"inventory-uploads-{suffix}"
    web_bucket = f"inventory-web-{suffix}"
    
    print(f"\n Creando buckets S3...")
    print(f"   Region: {region}")
    
    # Crear buckets
    create_bucket_if_not_exists(s3, uploads_bucket, region)
    create_bucket_if_not_exists(s3, web_bucket, region)
    
    # Guardar en shelve
    with shelve.open("aws_resources.db") as db:
        db["uploads-bucket"] = uploads_bucket
        db["web-bucket"] = web_bucket
    
    print(f"\n Buckets guardados en aws_resources.db:")
    print(f"   - uploads-bucket: {uploads_bucket}")
    print(f"   - web-bucket: {web_bucket}")

if __name__ == "__main__":
    main()
