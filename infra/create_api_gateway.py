"""
create_api_gateway.py
Crea una HTTP API en API Gateway para exponer la Lambda get_inventory_api.
Endpoints:
  - GET /items - Obtener todo el inventario
  - GET /items/{store} - Filtrar por tienda
"""
import os
import time
import boto3
import shelve
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()

API_NAME = "InventoryAPI"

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
    apigateway = get_boto3_client("apigatewayv2")
    lambda_client = get_boto3_client("lambda")
    region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
    
    # Leer configuración del shelve
    with shelve.open("aws_resources.db", flag="r") as db:
        lambda_arn = db.get("lambda-get-inventory-arn")
        account_id = db.get("account-id")
    
    if not lambda_arn:
        raise RuntimeError("Falta 'lambda-get-inventory-arn' en aws_resources.db. Ejecuta create_lambdas.py primero.")
    if not account_id:
        raise RuntimeError("Falta 'account-id' en aws_resources.db. Ejecuta get_lab_role_arn.py primero.")
    
    print(f"\n Creando API Gateway HTTP API...")
    
    # Verificar si la API ya existe
    existing_api_id = None
    try:
        apis = apigateway.get_apis()
        for api in apis.get("Items", []):
            if api["Name"] == API_NAME:
                existing_api_id = api["ApiId"]
                print(f" API {API_NAME} ya existe (ID: {existing_api_id})")
                break
    except ClientError:
        pass
    
    if existing_api_id:
        api_id = existing_api_id
        api_endpoint = apigateway.get_api(ApiId=api_id)["ApiEndpoint"]
    else:
        # Crear HTTP API con integración Lambda
        response = apigateway.create_api(
            Name=API_NAME,
            ProtocolType="HTTP",
            CorsConfiguration={
                "AllowOrigins": ["*"],
                "AllowMethods": ["GET", "OPTIONS"],
                "AllowHeaders": ["Content-Type", "Authorization"],
                "MaxAge": 300
            }
        )
        api_id = response["ApiId"]
        api_endpoint = response["ApiEndpoint"]
        print(f" API creada: {api_id}")
    
    # Crear integración con Lambda
    print(f"   Configurando integración con Lambda...")
    
    # Verificar si la integración ya existe
    integrations = apigateway.get_integrations(ApiId=api_id).get("Items", [])
    integration_id = None
    for integ in integrations:
        if integ.get("IntegrationUri") == lambda_arn:
            integration_id = integ["IntegrationId"]
            break
    
    if not integration_id:
        integration = apigateway.create_integration(
            ApiId=api_id,
            IntegrationType="AWS_PROXY",
            IntegrationUri=lambda_arn,
            IntegrationMethod="POST",
            PayloadFormatVersion="2.0"
        )
        integration_id = integration["IntegrationId"]
        print(f"   Integración creada: {integration_id}")
    else:
        print(f"   Integración ya existe: {integration_id}")
    
    # Crear rutas
    routes_config = [
        {"path": "/items", "method": "GET"},
        {"path": "/items/{store}", "method": "GET"}
    ]
    
    existing_routes = apigateway.get_routes(ApiId=api_id).get("Items", [])
    existing_route_keys = {r["RouteKey"] for r in existing_routes}
    
    for route in routes_config:
        route_key = f"{route['method']} {route['path']}"
        if route_key not in existing_route_keys:
            apigateway.create_route(
                ApiId=api_id,
                RouteKey=route_key,
                Target=f"integrations/{integration_id}"
            )
            print(f"   Ruta creada: {route_key}")
        else:
            print(f"   Ruta ya existe: {route_key}")
    
    # Crear o verificar stage por defecto
    try:
        apigateway.get_stage(ApiId=api_id, StageName="$default")
        print(f"   Stage $default ya existe")
    except ClientError:
        apigateway.create_stage(
            ApiId=api_id,
            StageName="$default",
            AutoDeploy=True
        )
        print(f"   Stage $default creado con AutoDeploy")
    
    # Añadir permiso para que API Gateway invoque la Lambda
    try:
        lambda_client.add_permission(
            FunctionName="get_inventory_api",
            StatementId=f"apigateway-{api_id}",
            Action="lambda:InvokeFunction",
            Principal="apigateway.amazonaws.com",
            SourceArn=f"arn:aws:execute-api:{region}:{account_id}:{api_id}/*/*"
        )
        print(f"   Permiso Lambda añadido para API Gateway")
    except ClientError as e:
        if "ResourceConflictException" in str(e):
            print(f"   Permiso Lambda ya existe")
        else:
            print(f"   No se pudo añadir permiso: {e}")
    
    # Guardar en shelve
    with shelve.open("aws_resources.db") as db:
        db["api-gateway-id"] = api_id
        db["api-gateway-endpoint"] = api_endpoint
    
    print(f"\n API Gateway configurada:")
    print(f"   - API ID: {api_id}")
    print(f"   - Endpoint: {api_endpoint}")
    print(f"   - GET {api_endpoint}/items")
    print(f"   - GET {api_endpoint}/items/{{store}}")

if __name__ == "__main__":
    main()
