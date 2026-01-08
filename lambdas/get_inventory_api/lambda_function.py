"""
Lambda B: get_inventory_api
Trigger: API Gateway HTTP API

Endpoints:
    GET /items - Obtiene todo el inventario
    GET /items/{store} - Filtra inventario por tienda
"""
import os
import json
import boto3
from decimal import Decimal

# Inicializar cliente DynamoDB
dynamodb = boto3.resource("dynamodb")
TABLE_NAME = os.environ.get("TABLE_NAME", "Inventory")
table = dynamodb.Table(TABLE_NAME)


class DecimalEncoder(json.JSONEncoder):
    """Encoder para manejar tipos Decimal de DynamoDB"""
    def default(self, obj):
        if isinstance(obj, Decimal):
            # Convertir a int si es entero, sino a float
            if obj % 1 == 0:
                return int(obj)
            return float(obj)
        return super(DecimalEncoder, self).default(obj)


def build_response(status_code, body):
    """Construye respuesta HTTP con headers CORS"""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type"
        },
        "body": json.dumps(body, cls=DecimalEncoder)
    }


def get_all_items():
    """Obtiene todos los items del inventario"""
    items = []
    
    # Usar scan con paginación
    response = table.scan()
    items.extend(response.get("Items", []))
    
    # Manejar paginación si hay más resultados
    while "LastEvaluatedKey" in response:
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
        items.extend(response.get("Items", []))
    
    return items


def get_items_by_store(store):
    """Obtiene items de una tienda específica"""
    response = table.query(
        KeyConditionExpression=boto3.dynamodb.conditions.Key("Store").eq(store)
    )
    return response.get("Items", [])


def lambda_handler(event, context):
    """
    Maneja requests HTTP de API Gateway.
    
    Args:
        event: Evento HTTP API Gateway v2
        context: Contexto de ejecución Lambda
    
    Returns:
        dict: Respuesta HTTP con items del inventario
    """
    print(f"Evento recibido: {json.dumps(event)}")
    
    try:
        # Obtener método HTTP y path
        http_method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
        path = event.get("rawPath", "/items")
        path_parameters = event.get("pathParameters", {}) or {}
        
        print(f"Método: {http_method}, Path: {path}, Params: {path_parameters}")
        
        # Manejar OPTIONS para CORS preflight
        if http_method == "OPTIONS":
            return build_response(200, {"message": "OK"})
        
        # Verificar que sea GET
        if http_method != "GET":
            return build_response(405, {"error": "Método no permitido"})
        
        # Determinar si hay filtro por tienda
        store = path_parameters.get("store")
        
        if store:
            # GET /items/{store}
            print(f"Consultando inventario para tienda: {store}")
            items = get_items_by_store(store)
            
            if not items:
                return build_response(200, {
                    "store": store,
                    "items": [],
                    "message": f"No se encontraron items para la tienda '{store}'"
                })
            
            return build_response(200, {
                "store": store,
                "items": items,
                "count": len(items)
            })
        else:
            # GET /items
            print("Consultando todo el inventario")
            items = get_all_items()
            
            return build_response(200, {
                "items": items,
                "count": len(items)
            })
            
    except Exception as e:
        print(f"Error: {str(e)}")
        return build_response(500, {
            "error": "Error interno del servidor",
            "details": str(e)
        })
