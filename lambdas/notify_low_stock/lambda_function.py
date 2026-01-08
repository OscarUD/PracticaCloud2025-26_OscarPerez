"""
Lambda C: notify_low_stock
Trigger: DynamoDB Streams

Detecta cuando un item tiene Count = 0 y envía notificación a SNS.
"""
import os
import json
import boto3

# Inicializar cliente SNS
sns = boto3.client("sns")
SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "")


def lambda_handler(event, context):
    """
    Procesa eventos de DynamoDB Streams y notifica stock bajo.
    
    Args:
        event: Evento DynamoDB Streams con registros modificados
        context: Contexto de ejecución Lambda
    
    Returns:
        dict: Respuesta con notificaciones enviadas
    """
    print(f"Evento recibido: {json.dumps(event)}")
    
    if not SNS_TOPIC_ARN:
        print("SNS_TOPIC_ARN no configurado, saltando notificaciones")
        return {"statusCode": 200, "body": "SNS no configurado"}
    
    notifications_sent = 0
    
    try:
        for record in event.get("Records", []):
            # Solo procesar INSERT y MODIFY
            event_name = record.get("eventName")
            if event_name not in ["INSERT", "MODIFY"]:
                continue
            
            # Obtener la nueva imagen del item
            new_image = record.get("dynamodb", {}).get("NewImage", {})
            
            if not new_image:
                continue
            
            # Extraer valores (formato DynamoDB)
            store = new_image.get("Store", {}).get("S", "Unknown")
            item = new_image.get("Item", {}).get("S", "Unknown")
            count = int(new_image.get("Count", {}).get("N", "1"))
            
            print(f"Procesando: Store={store}, Item={item}, Count={count}")
            
            # Verificar si el stock es 0
            if count == 0:
                # Preparar mensaje de alerta
                subject = f"Stock Agotado: {item} en {store}"
                message = f"""
ALERTA DE STOCK BAJO 

Se ha detectado un producto sin stock:

Tienda: {store}
Producto: {item}
Stock actual: {count}

Por favor, revisa el inventario y realiza el reabastecimiento necesario.

---
Este mensaje fue generado automáticamente por el sistema de inventario.
                """.strip()
                
                # Enviar notificación SNS
                try:
                    response = sns.publish(
                        TopicArn=SNS_TOPIC_ARN,
                        Subject=subject,
                        Message=message
                    )
                    
                    notifications_sent += 1
                    print(f"Notificación enviada: {subject} (MessageId: {response['MessageId']})")
                    
                except Exception as sns_error:
                    print(f"Error enviando notificación: {sns_error}")
        
        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": "Procesamiento completado",
                "notifications_sent": notifications_sent
            })
        }
        
    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            "statusCode": 500,
            "body": json.dumps({
                "error": str(e)
            })
        }
