# Inventory Dashboard Serverless - AWS

Dashboard serverless para gestión de inventario mediante CSV, desplegado completamente con código (Python + boto3).

---

## Requisitos Previos

### Software necesario
- **Python 3.11+** instalado
- **AWS CLI** configurado (opcional, para verificaciones)
- **pip** para instalar dependencias

### Credenciales AWS
Necesitas credenciales de AWS Academy Lab con permisos para:
- S3
- Lambda
- DynamoDB
- API Gateway
- SNS
- IAM (lectura)

---

## Inicio Rápido

### 1. Clonar/Descargar el proyecto

```bash
cd practicaAWSReal
```

### 2. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 3. Configurar credenciales

Crear el archivo .env y edítalo con tus credenciales (puedes copiar la pantilla de abajo), no te olvides del archivo *credentials* que tienes que tener en C:\Users\TU_USUARIO\.aws:

.env
```
# Configuración de credenciales AWS

[default]
aws_access_key_id=
aws_secret_access_key=
aws_session_token=
aws_default_region=us-east-1

# Email para notificaciones SNS de stock bajo Escriba su email aqui:
NOTIFICATION_EMAIL=Email
'''

Edita `.env` con tus credenciales de AWS Academy:

```ini
[default]
aws_access_key_id=TU_ACCESS_KEY
aws_secret_access_key=TU_SECRET_KEY
aws_session_token=TU_SESSION_TOKEN
aws_default_region=us-east-1

# Email para alertas de stock bajo (opcional)
NOTIFICATION_EMAIL=tu_email@ejemplo.com
```

> **IMPORTANTE**: Las credenciales de AWS Academy expiran cada 4 horas. Actualiza el `.env` cuando inicies una nueva sesión.

### 4. Desplegar TODO con un comando

```bash
python infra/deploy_all.py
```

Este comando ejecuta automáticamente:
1. Obtiene el ARN del rol IAM
2. Crea buckets S3 (uploads + web)
3. Crea tabla DynamoDB con Streams
4. Crea topic SNS para notificaciones
5. Despliega las 3 funciones Lambda
6. Crea API Gateway HTTP API
7. Configura triggers (S3 → Lambda, DynamoDB Streams → Lambda)
8. Despliega el sitio web estático

Al finalizar, verás las URLs de acceso:
```
URL del Dashboard: http://inventory-web-XXXXX.s3-website-us-east-1.amazonaws.com
Para subir un CSV: aws s3 cp archivo.csv s3://inventory-uploads-XXXXX/
```

---

## Uso del Sistema

### Subir inventario (CSV)

Crea un archivo CSV con el formato:

```csv
Store,Item,Count
berlin,laptop,50
berlin,mouse,200
madrid,keyboard,0
madrid,monitor,35
```

Súbelo al bucket de ingesta:

```bash
# Opción 1: Con AWS CLI
aws s3 cp sample_inventory.csv s3://inventory-uploads-XXXXX/


### Ver el Dashboard

Abre la URL del sitio web en tu navegador:
```
http://inventory-web-XXXXX.s3-website-us-east-1.amazonaws.com
```

### Consultar la API directamente

```bash
# Obtener todo el inventario
curl https://XXXXX.execute-api.us-east-1.amazonaws.com/items

# Filtrar por tienda
curl https://XXXXX.execute-api.us-east-1.amazonaws.com/items/berlin
```

### Recibir alertas de stock bajo

1. Configura `NOTIFICATION_EMAIL` en `.env`
2. Re-ejecuta `python infra/create_sns_topic.py`
3. **Confirma la suscripción** en tu email (recibirás un email de AWS)
4. Cuando subas un CSV con `Count=0`, recibirás un email de alerta

---

## Teardown (Eliminar Todo)

Para eliminar **todos** los recursos AWS creados:

```bash
python teardown.py --confirm
```

Este comando elimina:
- Buckets S3 (vaciándolos primero)
- Funciones Lambda
- Tabla DynamoDB
- API Gateway
- Topic SNS
- Archivos locales de estado

---

## Estructura del Proyecto

```
practicaAWSReal/
├── .env                        # Tu configuración 
├── requirements.txt            # Dependencias Python
├── README.md                   # Este archivo
├── teardown.py                 # Script de limpieza
│
├── infra/                      # Scripts de infraestructura
│   ├── deploy_all.py           # Despliegue completo
│   ├── get_lab_role_arn.py     # Obtener rol IAM
│   ├── create_s3_buckets.py    # Crear buckets S3
│   ├── create_dynamodb_table.py# Crear tabla DynamoDB
│   ├── create_sns_topic.py     # Crear topic SNS
│   ├── create_lambdas.py       # Crear funciones Lambda
│   ├── create_api_gateway.py   # Crear HTTP API
│   ├── add_triggers.py         # Configurar triggers
│   └── deploy_static_site.py   # Desplegar web
│
├── lambdas/                    # Código de las Lambdas
│   ├── load_inventory/         # Lambda A: Procesa CSV
│   │   └── lambda_function.py
│   ├── get_inventory_api/      # Lambda B: API REST
│   │   └── lambda_function.py
│   └── notify_low_stock/       # Lambda C: Alertas SNS
│       └── lambda_function.py
│
└── web/
    └── index.html              # Dashboard web
```

---

## Ejecución Individual de Scripts

Si necesitas ejecutar scripts individualmente:

```bash
# 1. Obtener ARN del rol (siempre primero)
python infra/get_lab_role_arn.py

# 2. Crear buckets S3
python infra/create_s3_buckets.py

# 3. Crear tabla DynamoDB
python infra/create_dynamodb_table.py

# 4. Crear topic SNS
python infra/create_sns_topic.py

# 5. Crear Lambdas
python infra/create_lambdas.py

# 6. Crear API Gateway
python infra/create_api_gateway.py

# 7. Configurar triggers
python infra/add_triggers.py

# 8. Desplegar sitio web
python infra/deploy_static_site.py
```

---

## Verificar Recursos en AWS

### Ver buckets S3
```bash
aws s3 ls
```

### Ver tablas DynamoDB
```bash
aws dynamodb list-tables
```

### Ver funciones Lambda
```bash
aws lambda list-functions --query 'Functions[*].FunctionName'
```

### Ver APIs
```bash
aws apigatewayv2 get-apis --query 'Items[*].[Name,ApiEndpoint]'
```

## Ejemplo de CSV de Prueba

Archivo `test_inventory.csv`:

```csv
Store,Item,Count
berlin,laptop,50
berlin,mouse,200
berlin,keyboard,0
madrid,monitor,35
madrid,laptop,0
madrid,headphones,75
london,webcam,120
london,mouse,0
```

Para probarlo:
```bash
aws s3 cp test_inventory.csv s3://inventory-uploads-XXXXX/
```

---

## Arquitectura AWS

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   S3 Bucket  │────▶│   Lambda A   │────▶│  DynamoDB    │
│   (uploads)  │     │load_inventory│     │  Inventory   │
└──────────────┘     └──────────────┘     └──────┬───────┘
                                                  │ Streams
                                                  ▼
                                          ┌──────────────┐
                                          │   Lambda C   │────▶ SNS ────▶ 📧
                                          │notify_low_   │
                                          │    stock     │
                                          └──────────────┘

┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   Browser    │◀───▶│ API Gateway  │◀───▶│   Lambda B   │
│   (web)      │     │  HTTP API    │     │get_inventory │
└──────┬───────┘     └──────────────┘     │    _api      │
       │                                   └──────────────┘
       │ Static files
       ▼
┌──────────────┐
│   S3 Bucket  │
│   (web)      │
└──────────────┘
```

---

## Notas Adicionales

- **Idempotencia**: Todos los scripts pueden re-ejecutarse sin errores
- **CORS**: API Gateway configurado para permitir requests desde cualquier origen
- **Región**: Por defecto `us-east-1`, modificable en `.env`

---

## Autor

Oscar Pérez Ledezma - Práctica Cloud Computing 2025-26
