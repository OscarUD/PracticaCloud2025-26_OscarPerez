"""
deploy_all.py
Script principal que ejecuta todos los scripts de infraestructura en orden.
Despliega la arquitectura completa con un solo comando.
"""
import os
import sys
import subprocess

def run_script(script_name, description):
    """Ejecuta un script Python y maneja errores"""
    print(f"\n{'='*60}")
    print(f"{description}")
    print(f"{'='*60}")
    
    script_path = os.path.join(os.path.dirname(__file__), script_name)
    
    try:
        result = subprocess.run(
            [sys.executable, script_path],
            check=True,
            cwd=os.path.dirname(os.path.dirname(__file__))  # Ejecutar desde la raíz del proyecto
        )
        return True
    except subprocess.CalledProcessError as e:
        print(f"\n Error ejecutando {script_name}")
        return False

def main():
    print("""
╔══════════════════════════════════════════════════════════════╗
║      DESPLIEGUE COMPLETO - Inventory Dashboard AWS         ║
╠══════════════════════════════════════════════════════════════╣
║  Este script creará todos los recursos AWS necesarios:       ║
║  - 2 Buckets S3 (ingesta + web)                              ║
║  - 1 Tabla DynamoDB con Streams                              ║
║  - 3 Funciones Lambda                                        ║
║  - 1 HTTP API (API Gateway)                                  ║
║  - 1 Topic SNS para notificaciones                           ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    scripts = [
        ("get_lab_role_arn.py", "Paso 1/7: Obteniendo ARN del rol IAM"),
        ("create_s3_buckets.py", "Paso 2/7: Creando buckets S3"),
        ("create_dynamodb_table.py", "Paso 3/7: Creando tabla DynamoDB"),
        ("create_sns_topic.py", "Paso 4/7: Creando topic SNS"),
        ("create_lambdas.py", "Paso 5/7: Creando funciones Lambda"),
        ("create_api_gateway.py", "Paso 6/7: Creando API Gateway"),
        ("add_triggers.py", "Paso 6.5/7: Configurando triggers"),
        ("deploy_static_site.py", "Paso 7/7: Desplegando sitio web"),
    ]
    
    failed = []
    for script, description in scripts:
        if not run_script(script, description):
            failed.append(script)
            print(f"\n  Continuando con el siguiente paso...")
    
    print(f"\n{'='*60}")
    print(f" RESUMEN DEL DESPLIEGUE")
    print(f"{'='*60}")
    
    if failed:
        print(f"\n  Algunos scripts fallaron: {', '.join(failed)}")
        print("   Revisa los errores arriba y vuelve a ejecutar si es necesario.")
    else:
        print(f"\n  ¡Despliegue completado exitosamente!")
    
    # Mostrar URLs y recursos creados
    try:
        import shelve
        with shelve.open("aws_resources.db", flag="r") as db:
            print(f"\n  Recursos creados:")
            print(f"   - Bucket uploads: {db.get('uploads-bucket', 'N/A')}")
            print(f"   - Bucket web: {db.get('web-bucket', 'N/A')}")
            print(f"   - Tabla DynamoDB: {db.get('dynamodb-table', 'N/A')}")
            print(f"   - API Gateway: {db.get('api-gateway-endpoint', 'N/A')}")
            print(f"   - SNS Topic: {db.get('sns-topic-arn', 'N/A')}")
            print(f"\n  URL del Dashboard: {db.get('website-url', 'N/A')}")
            print(f"\n  Para subir un CSV de inventario:")
            print(f"   aws s3 cp tu_archivo.csv s3://{db.get('uploads-bucket', 'BUCKET')}/")
    except:
        pass
    
    print(f"\n{'='*60}")

if __name__ == "__main__":
    main()
