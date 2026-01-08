"""
deploy_static_site.py
Despliega el sitio web estático en el bucket S3.
Configura hosting estático y política de acceso público.
"""
import os
import json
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

def main():
    s3 = get_boto3_client("s3")
    region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
    
    # Leer configuración del shelve
    with shelve.open("aws_resources.db", flag="r") as db:
        web_bucket = db.get("web-bucket")
        api_endpoint = db.get("api-gateway-endpoint")
    
    if not web_bucket:
        raise RuntimeError("Falta 'web-bucket' en aws_resources.db. Ejecuta create_s3_buckets.py primero.")
    if not api_endpoint:
        raise RuntimeError("Falta 'api-gateway-endpoint' en aws_resources.db. Ejecuta create_api_gateway.py primero.")
    
    print(f"\nDesplegando sitio web estático...")
    print(f"   Bucket: {web_bucket}")
    print(f"   API Endpoint: {api_endpoint}")
    
    # 1. Desactivar Block Public Access
    print(f"   Configurando acceso público...")
    try:
        s3.put_public_access_block(
            Bucket=web_bucket,
            PublicAccessBlockConfiguration={
                "BlockPublicAcls": False,
                "IgnorePublicAcls": False,
                "BlockPublicPolicy": False,
                "RestrictPublicBuckets": False,
            }
        )
    except ClientError as e:
        print(f"   No se pudo desactivar Block Public Access: {e}")
    
    # 2. Configurar política de bucket para acceso público
    bucket_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "PublicReadGetObject",
                "Effect": "Allow",
                "Principal": "*",
                "Action": "s3:GetObject",
                "Resource": f"arn:aws:s3:::{web_bucket}/*"
            }
        ]
    }
    
    try:
        s3.put_bucket_policy(Bucket=web_bucket, Policy=json.dumps(bucket_policy))
        print(f"   Política de acceso público configurada")
    except ClientError as e:
        print(f"   No se pudo configurar política pública: {e}")
    
    # 3. Leer y modificar index.html para incluir el API endpoint
    base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    index_path = os.path.join(base_path, "web", "index.html")
    
    with open(index_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    
    # Reemplazar placeholder con el endpoint real
    html_content = html_content.replace("{{API_ENDPOINT}}", api_endpoint)
    
    # 4. Subir index.html
    s3.put_object(
        Bucket=web_bucket,
        Key="index.html",
        Body=html_content.encode("utf-8"),
        ContentType="text/html"
    )
    print(f"   index.html subido")
    
    # 5. Configurar hosting estático
    s3.put_bucket_website(
        Bucket=web_bucket,
        WebsiteConfiguration={
            "IndexDocument": {"Suffix": "index.html"},
            "ErrorDocument": {"Key": "index.html"}
        }
    )
    print(f"   Hosting estático configurado")
    
    # 6. Construir URL del sitio
    if region == "us-east-1":
        website_url = f"http://{web_bucket}.s3-website-{region}.amazonaws.com"
    else:
        website_url = f"http://{web_bucket}.s3-website.{region}.amazonaws.com"
    
    # Guardar en shelve
    with shelve.open("aws_resources.db") as db:
        db["website-url"] = website_url
    
    print(f"\n Sitio web desplegado:")
    print(f"   URL: {website_url}")

if __name__ == "__main__":
    main()
