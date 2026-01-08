"""
get_lab_role_arn.py
Obtiene el ARN del rol LabRole de la cuenta AWS y lo guarda en shelve.
"""
import boto3
import shelve
import os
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
    role_name = "LabRole"
    sts = get_boto3_client("sts")
    
    # Obtener información de la cuenta
    identity = sts.get_caller_identity()
    account_id = identity["Account"]
    partition = identity["Arn"].split(":")[1]  # "aws", "aws-us-gov", "aws-cn"
    
    # Construir ARN del LabRole
    labrole_arn = f"arn:{partition}:iam::{account_id}:role/{role_name}"
    
    # Guardar en shelve
    with shelve.open("aws_resources.db") as db:
        db["labrole-arn"] = labrole_arn
        db["account-id"] = account_id
        db["region"] = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
    
    print(f" LabRole ARN: {labrole_arn}")
    print(f" Account ID: {account_id}")
    print(" Guardado en aws_resources.db")

if __name__ == "__main__":
    main()
