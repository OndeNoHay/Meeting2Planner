# Teams Task Extractor

Sistema on-premise de extracción automática de tareas desde reuniones de Microsoft Teams usando IA local.

## Descripción

Teams Task Extractor es un sistema que detecta automáticamente cuando finaliza una reunión de Microsoft Teams, descarga su transcripción, analiza el contenido con un LLM local (Ollama + Llama3) para identificar action items, y crea las tareas automáticamente en Microsoft Planner asignadas a las personas mencionadas.

### Características Principales

- ✅ **100% On-Premise**: Todo el procesamiento de IA se realiza localmente con Ollama
- 🔄 **Polling Automático**: Monitoriza reuniones de Teams cada 5 minutos (configurable)
- 🤖 **IA Local**: Usa Llama3 u otros modelos locales para análisis de transcripciones
- 📋 **Integración con Planner**: Crea tareas automáticamente con asignaciones
- 🔐 **Seguro**: Sin envío de datos confidenciales a servicios cloud de IA
- 🚀 **Fácil Despliegue**: Docker Compose para instalación rápida
- 📊 **API REST**: Control manual y monitoreo del servicio

## Requisitos Previos

### Software Necesario

- **Docker** y **Docker Compose** (recomendado)
- O alternativamente:
  - Python 3.11+
  - Ollama instalado localmente

### Servicios Microsoft

- Microsoft 365 con Teams
- Azure AD (Entra ID) con permisos para crear una aplicación
- Microsoft Planner habilitado

## Configuración de Azure AD

### Paso 1: Crear Aplicación en Azure AD

1. Accede al [Portal de Azure](https://portal.azure.com)
2. Ve a **Azure Active Directory** → **App registrations** → **New registration**
3. Configura:
   - **Name**: `Teams Task Extractor`
   - **Supported account types**: `Accounts in this organizational directory only`
   - **Redirect URI**: Dejar vacío (no necesario para Client Credentials Flow)
4. Haz clic en **Register**

### Paso 2: Configurar Permisos de API

1. En la aplicación creada, ve a **API permissions**
2. Haz clic en **Add a permission** → **Microsoft Graph** → **Application permissions**
3. Agrega los siguientes permisos:
   - `OnlineMeetings.Read.All`
   - `OnlineMeetingTranscript.Read.All`
   - `Calendars.Read`
   - `User.Read.All`
   - `Tasks.ReadWrite`
   - `Group.ReadWrite.All`

4. **IMPORTANTE**: Haz clic en **Grant admin consent for [tu organización]**

### Paso 3: Crear Client Secret

1. Ve a **Certificates & secrets**
2. Haz clic en **New client secret**
3. Configura:
   - **Description**: `Teams Task Extractor Secret`
   - **Expires**: `24 months` (recomendado)
4. **COPIA EL SECRET INMEDIATAMENTE** (no se podrá ver de nuevo)

### Paso 4: Obtener IDs Necesarios

Necesitarás estos valores para configurar la aplicación:

- **Tenant ID**: En la página Overview de Azure AD
- **Client ID**: En la página Overview de la aplicación
- **Client Secret**: El que copiaste en el paso anterior

### Paso 5: Obtener IDs de Planner

1. Ve a [Microsoft Planner](https://tasks.office.com)
2. Abre el plan donde quieres crear tareas
3. Para obtener los IDs, usa [Graph Explorer](https://developer.microsoft.com/graph/graph-explorer):
   - **Plan ID**: `GET /me/planner/plans`
   - **Bucket ID**: `GET /planner/plans/{planId}/buckets`
   - **Group ID**: `GET /groups?$filter=displayName eq 'Tu Grupo'`

### Paso 6: Obtener User IDs a Monitorizar

Usa Graph Explorer para obtener IDs de usuarios:

```
GET /users?$filter=mail eq 'usuario@company.com'
```

## Instalación y Configuración

### Opción 1: Docker Compose (Recomendado)

1. **Clonar el repositorio**:
```bash
git clone <repository-url>
cd Meeting2Planner
```

2. **Configurar variables de entorno**:
```bash
cp .env.example .env
```

Edita `.env` con tus valores:

```env
# Azure AD
AZURE_TENANT_ID=tu-tenant-id
AZURE_CLIENT_ID=tu-client-id
AZURE_CLIENT_SECRET=tu-client-secret

# Usuarios a monitorizar (separados por coma)
MONITORED_USER_IDS=user-id-1,user-id-2,user-id-3

# Planner
PLANNER_PLAN_ID=tu-plan-id
PLANNER_DEFAULT_BUCKET_ID=tu-bucket-id
PLANNER_GROUP_ID=tu-group-id

# Ollama (dejar por defecto si usas Docker Compose)
OLLAMA_BASE_URL=http://ollama:11434
OLLAMA_MODEL=llama3.1:8b
```

3. **Descargar modelo Ollama**:
```bash
# Iniciar solo Ollama primero
docker-compose up -d ollama

# Descargar el modelo
docker exec -it ollama-server ollama pull llama3.1:8b

# O usa otro modelo:
# docker exec -it ollama-server ollama pull llama3.2
# docker exec -it ollama-server ollama pull mistral
```

4. **Iniciar todos los servicios**:
```bash
docker-compose up -d
```

5. **Verificar estado**:
```bash
# Ver logs
docker-compose logs -f teams-task-extractor

# Verificar health
curl http://localhost:8000/api/v1/health
```

### Opción 2: Instalación Local (Sin Docker)

1. **Instalar Ollama**:
```bash
# Linux
curl https://ollama.ai/install.sh | sh

# macOS
brew install ollama

# Windows: descargar desde ollama.ai
```

2. **Descargar modelo**:
```bash
ollama pull llama3.1:8b
```

3. **Instalar dependencias Python**:
```bash
python -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate
pip install -r requirements.txt
```

4. **Configurar .env** (como en la Opción 1)

5. **Ejecutar la aplicación**:
```bash
# Asegúrate que Ollama está corriendo
ollama serve &

# Iniciar la aplicación
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000
```

## Uso

### API REST

La aplicación expone los siguientes endpoints:

#### Health Check
```bash
GET /api/v1/health
```

Respuesta:
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "ollama_available": true
}
```

#### Estado del Servicio
```bash
GET /api/v1/status
```

Respuesta:
```json
{
  "polling_service": {
    "is_running": true,
    "total_cycles": 42,
    "total_meetings_processed": 15,
    "total_tasks_created": 47,
    "last_cycle_time": "2024-11-26T12:30:00Z",
    "polling_interval_seconds": 300
  },
  "ollama_available": true
}
```

#### Control de Polling

**Iniciar polling**:
```bash
POST /api/v1/polling/start
```

**Detener polling**:
```bash
POST /api/v1/polling/stop
```

#### Procesar Reunión Manualmente

```bash
POST /api/v1/process/meeting/{meeting_id}?user_id={user_id}
```

Ejemplo:
```bash
curl -X POST "http://localhost:8000/api/v1/process/meeting/MSo1N2Y5ZGFjYy03MWJmLTQ3NDMtYjQxMy01M2EdFGkdRWHJlckB0aHJlYWQ?user_id=user-id-123"
```

#### Ver Reuniones Procesadas

```bash
GET /api/v1/meetings/processed
```

#### Ver Configuración

```bash
GET /api/v1/config
```

### Documentación Interactiva

FastAPI proporciona documentación interactiva automática:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Arquitectura

```
┌─────────────────────────────────────────────────────────────────┐
│                     RED CORPORATIVA (ON-PREMISE)                │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────┐     ┌─────────────────────────────────────┐   │
│  │   Ollama    │     │     Contenedor Docker / Servicio    │   │
│  │   Server    │◄────┤                                     │   │
│  │  (Llama3)   │     │  FastAPI Application                │   │
│  │  Port 11434 │     │  - Polling Service (Background)     │   │
│  └─────────────┘     │  - Task Extraction Engine           │   │
│                      │  - Planner Integration              │   │
│                      │  - API REST para control manual     │   │
│                      └─────────────────────────────────────┘   │
│                                     │                           │
│                                     │ HTTPS (OAuth 2.0)         │
│                                     ▼                           │
└─────────────────────────────────────────────────────────────────┘
                                      │
                    ┌─────────────────┼─────────────────┐
                    │      MICROSOFT 365 CLOUD          │
                    │  Teams │ Graph API │ Planner      │
                    └───────────────────────────────────┘
```

## Estructura del Proyecto

```
Meeting2Planner/
├── src/
│   ├── auth/
│   │   └── microsoft_auth.py    # Autenticación OAuth2 con MSAL
│   ├── services/
│   │   ├── graph_client.py      # Cliente Microsoft Graph API
│   │   ├── transcript_service.py # Gestión de transcripciones
│   │   ├── ollama_service.py    # Integración con Ollama
│   │   ├── planner_service.py   # Creación de tareas en Planner
│   │   └── polling_service.py   # Servicio de polling background
│   ├── models/
│   │   ├── meeting.py           # Modelos de reunión
│   │   ├── task.py              # Modelos de tareas
│   │   └── transcript.py        # Modelos de transcripción
│   ├── api/
│   │   └── routes.py            # Endpoints REST
│   ├── utils/
│   │   ├── logger.py            # Logging estructurado
│   │   └── vtt_parser.py        # Parser de archivos VTT
│   ├── config.py                # Configuración desde .env
│   └── main.py                  # Entry point FastAPI
├── tests/                       # Tests unitarios
├── prompts/
│   └── task_extraction.txt      # Prompt para el LLM
├── data/
│   └── processed_meetings.json  # Reuniones procesadas
├── .env.example                 # Plantilla de configuración
├── requirements.txt             # Dependencias Python
├── Dockerfile                   # Imagen Docker
├── docker-compose.yml           # Orquestación de servicios
└── README.md                    # Esta documentación
```

## Testing

Ejecutar tests:

```bash
# Con pytest
pytest

# Con cobertura
pytest --cov=src --cov-report=html

# Tests específicos
pytest tests/test_vtt_parser.py
pytest tests/test_task_extraction.py
pytest tests/test_planner_integration.py
pytest tests/test_auth.py
```

## Troubleshooting

### Error: "Ollama not available"

**Solución**:
```bash
# Verificar que Ollama está corriendo
curl http://localhost:11434/api/tags

# Si usa Docker:
docker-compose logs ollama

# Reiniciar Ollama
docker-compose restart ollama
```

### Error: "Authentication failed: invalid_client"

**Solución**:
- Verifica que `AZURE_CLIENT_ID` y `AZURE_CLIENT_SECRET` son correctos
- Asegúrate que el secret no ha expirado
- Verifica que el `AZURE_TENANT_ID` es correcto

### Error: "Insufficient permissions"

**Solución**:
- Verifica que todos los permisos están agregados en Azure AD
- **IMPORTANTE**: Asegúrate de hacer clic en "Grant admin consent"
- Los permisos deben ser de tipo **Application**, no Delegated

### No se encuentran transcripciones

**Causas comunes**:
- La transcripción no está habilitada en Teams
- La reunión debe haber terminado para que la transcripción esté disponible
- Puede haber un retraso de varios minutos después de terminar la reunión

**Solución**:
- Habilita transcripción en configuración de Teams
- Espera al menos 5-10 minutos después de finalizar la reunión
- Verifica que el usuario tiene permisos para ver transcripciones

### Las tareas no se asignan correctamente

**Solución**:
- Verifica que los nombres en la transcripción coinciden exactamente con los nombres en Azure AD
- Revisa los logs para ver si hay errores de resolución de usuarios
- Prueba usar emails en lugar de nombres en el prompt si hay ambigüedad

### Rendimiento lento del LLM

**Solución**:
- Considera usar un modelo más pequeño: `llama3.2` en lugar de `llama3.1:8b`
- Si tienes GPU NVIDIA, habilita GPU en docker-compose.yml
- Aumenta `OLLAMA_TIMEOUT` en .env si las transcripciones son muy largas

## Configuración Avanzada

### Usar GPU para Ollama

Edita `docker-compose.yml` y descomenta la sección de GPU:

```yaml
ollama:
  # ...
  deploy:
    resources:
      reservations:
        devices:
          - driver: nvidia
            count: 1
            capabilities: [gpu]
```

Requiere: NVIDIA Docker toolkit instalado.

### Cambiar Modelo LLM

En `.env`:
```env
OLLAMA_MODEL=mistral          # Modelo más rápido
# OLLAMA_MODEL=llama3.2        # Modelo ligero
# OLLAMA_MODEL=deepseek-coder  # Especializado en código
```

Luego descarga el modelo:
```bash
docker exec -it ollama-server ollama pull mistral
```

### Ajustar Intervalo de Polling

En `.env`:
```env
POLLING_INTERVAL_SECONDS=180  # 3 minutos (más frecuente)
# POLLING_INTERVAL_SECONDS=600  # 10 minutos (menos frecuente)
```

### Personalizar Prompt de Extracción

Edita `prompts/task_extraction.txt` para ajustar cómo el LLM identifica tareas.

## Seguridad

### Mejores Prácticas

1. **No compartas el archivo `.env`**: Contiene credenciales sensibles
2. **Rota los secrets periódicamente**: Especialmente `AZURE_CLIENT_SECRET`
3. **Usa certificados en producción**: Más seguro que client secrets
4. **Limita acceso a la API**: Implementa autenticación si expones fuera de localhost
5. **Revisa logs regularmente**: Detecta accesos no autorizados

### Logging Seguro

El sistema **nunca** registra en logs:
- Tokens de acceso
- Client secrets
- Contenido completo de transcripciones (solo longitud)

## Contribución

1. Fork el repositorio
2. Crea una rama para tu feature: `git checkout -b feature/nueva-funcionalidad`
3. Commit tus cambios: `git commit -am 'Agregar nueva funcionalidad'`
4. Push a la rama: `git push origin feature/nueva-funcionalidad`
5. Crea un Pull Request

## Licencia

[Especificar licencia aquí]

## Soporte

Para reportar bugs o solicitar features, abre un issue en el repositorio.

## Roadmap

- [ ] Soporte para múltiples idiomas en prompts
- [ ] Integración con otros sistemas de tareas (Jira, Azure DevOps)
- [ ] Dashboard web para visualización de estadísticas
- [ ] Notificaciones por email/Teams cuando se crean tareas
- [ ] Filtros avanzados para qué reuniones procesar
- [ ] Soporte para reuniones recurrentes

## Notas de Versión

### v1.0.0 (2024-11-26)
- Versión inicial
- Polling automático de reuniones Teams
- Extracción de tareas con Llama3
- Integración con Microsoft Planner
- API REST para control manual
- Docker Compose para despliegue fácil
