"""
create_sns_topic.py
Crea el topic SNS 'NoStock' para notificaciones de stock bajo.
Opcionalmente suscribe un email.
"""
import os
import boto3
import shelve
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()

TOPIC_NAME = "NoStock"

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
    sns = get_boto3_client("sns")
    
    print(f"\n Creando topic SNS: {TOPIC_NAME}")
    
    # create_topic es idempotente - si existe, devuelve el ARN existente
    response = sns.create_topic(Name=TOPIC_NAME)
    topic_arn = response["TopicArn"]
    
    print(f" Topic SNS creado/existente: {topic_arn}")
    
    # Guardar en shelve
    with shelve.open("aws_resources.db") as db:
        db["sns-topic-arn"] = topic_arn
        db["sns-topic-name"] = TOPIC_NAME
    
    # Suscribir email si está configurado
    notification_email = os.getenv("NOTIFICATION_EMAIL")
    if notification_email and notification_email != "tu_email@ejemplo.com":
        try:
            # Verificar si ya está suscrito
            subscriptions = sns.list_subscriptions_by_topic(TopicArn=topic_arn)
            already_subscribed = any(
                sub["Endpoint"] == notification_email 
                for sub in subscriptions.get("Subscriptions", [])
            )
            
            if not already_subscribed:
                sns.subscribe(
                    TopicArn=topic_arn,
                    Protocol="email",
                    Endpoint=notification_email
                )
                print(f"  Suscripción creada para: {notification_email}")
                print(f"  IMPORTANTE: Confirma la suscripción en tu email!")
            else:
                print(f"  {notification_email} ya está suscrito")
        except ClientError as e:
            print(f"  No se pudo suscribir email: {e}")
    else:
        print(f"  No se configuró NOTIFICATION_EMAIL en .env")
        print(f"   Puedes suscribirte manualmente al topic: {topic_arn}")
    
    print(f"\n Topic SNS guardado en aws_resources.db")

if __name__ == "__main__":
    main()
