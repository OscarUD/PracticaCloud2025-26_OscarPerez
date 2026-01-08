"""
Lambda A: load_inventory
Trigger: S3 PutObject (archivos .csv)

Parsea archivos CSV subidos a S3 e inserta los registros en DynamoDB.
"""
import os
import json
import csv
import io
import boto3

# Inicializar clientes
s3_client = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")

TABLE_NAME = os.environ.get("TABLE_NAME", "Inventory")
table = dynamodb.Table(TABLE_NAME)


def lambda_handler(event, context):
    """
    Procesa eventos S3 PutObject para archivos CSV.
    
    Args:
        event: Evento S3 con información del objeto subido
        context: Contexto de ejecución Lambda
    
    Returns:
        dict: Respuesta con statusCode y body
    """
    print(f"Evento recibido: {json.dumps(event)}")
    
    processed_records = 0
    errors = []
    
    try:
        for record in event.get("Records", []):
            # Obtener información del bucket y objeto
            bucket_name = record["s3"]["bucket"]["name"]
            object_key = record["s3"]["object"]["key"]
            
            # Decodificar la key (puede tener caracteres URL-encoded)
            import urllib.parse
            object_key = urllib.parse.unquote_plus(object_key)
            
            print(f"Procesando: s3://{bucket_name}/{object_key}")
            
            # Verificar que sea un archivo CSV
            if not object_key.lower().endswith(".csv"):
                print(f"Saltando archivo no-CSV: {object_key}")
                continue
            
            # Descargar el archivo CSV
            response = s3_client.get_object(Bucket=bucket_name, Key=object_key)
            csv_content = response["Body"].read().decode("utf-8")
            
            # Parsear CSV
            csv_reader = csv.DictReader(io.StringIO(csv_content))
            
            # Procesar cada fila
            for row in csv_reader:
                try:
                    # Validar campos requeridos
                    store = row.get("Store", "").strip()
                    item = row.get("Item", "").strip()
                    count_str = row.get("Count", "0").strip()
                    
                    if not store or not item:
                        print(f"Fila inválida (falta Store o Item): {row}")
                        errors.append(f"Fila inválida: {row}")
                        continue
                    
                    # Convertir count a número
                    try:
                        count = int(count_str)
                    except ValueError:
                        count = 0
                        print(f"Count inválido '{count_str}', usando 0")
                    
                    # Insertar/actualizar en DynamoDB
                    table.put_item(
                        Item={
                            "Store": store,
                            "Item": item,
                            "Count": count
                        }
                    )
                    
                    processed_records += 1
                    print(f"Insertado: Store={store}, Item={item}, Count={count}")
                    
                except Exception as row_error:
                    error_msg = f"Error procesando fila {row}: {str(row_error)}"
                    print(error_msg)
                    errors.append(error_msg)
        
        result = {
            "statusCode": 200,
            "body": json.dumps({
                "message": "Procesamiento completado",
                "records_processed": processed_records,
                "errors": errors if errors else None
            })
        }
        
        print(f"Resultado: {result}")
        return result
        
    except Exception as e:
        error_response = {
            "statusCode": 500,
            "body": json.dumps({
                "error": str(e),
                "records_processed": processed_records
            })
        }
        print(f"Error: {error_response}")
        return error_response
