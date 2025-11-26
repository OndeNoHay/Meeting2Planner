# PROMPT PARA CLAUDE CODE: Sistema de Extracción Automática de Tareas desde Reuniones Teams

## ROL
Eres un experto desarrollador Python especializado en integraciones con Microsoft Graph API, procesamiento de lenguaje natural con LLMs locales, y arquitectura de microservicios.

## CONTEXTO DEL PROYECTO
Necesito crear un sistema on-premise que:
1. Detecte cuando finaliza una reunión de Microsoft Teams (mediante polling)
2. Descargue automáticamente la transcripción de la reunión
3. Analice la transcripción con un LLM local (Ollama + Llama3) para identificar action items
4. Cree las tareas automáticamente en Microsoft Planner, asignadas a las personas mencionadas

**RESTRICCIÓN CRÍTICA DE SEGURIDAD:** Todo el procesamiento debe ser local/on-premise. No se pueden usar servicios de IA en la nube (OpenAI, Azure AI, etc.) debido a la confidencialidad de las reuniones corporativas.

## ARQUITECTURA REQUERIDA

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

## ESTRUCTURA DE PROYECTO REQUERIDA

```
teams-task-extractor/
├── .env.example                 # Plantilla de variables de entorno
├── .gitignore
├── README.md                    # Documentación completa
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── src/
│   ├── __init__.py
│   ├── main.py                  # Entry point FastAPI
│   ├── config.py                # Configuración desde .env
│   ├── auth/
│   │   ├── __init__.py
│   │   └── microsoft_auth.py    # Autenticación MSAL OAuth2
│   ├── services/
│   │   ├── __init__.py
│   │   ├── graph_client.py      # Cliente Microsoft Graph
│   │   ├── transcript_service.py # Descarga y parseo transcripciones
│   │   ├── ollama_service.py    # Integración con Ollama
│   │   ├── planner_service.py   # Creación de tareas en Planner
│   │   └── polling_service.py   # Servicio de polling en background
│   ├── models/
│   │   ├── __init__.py
│   │   ├── meeting.py           # Modelos de reunión
│   │   ├── task.py              # Modelos de tarea extraída
│   │   └── transcript.py        # Modelos de transcripción
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py            # Endpoints REST
│   └── utils/
│       ├── __init__.py
│       ├── logger.py            # Configuración logging
│       └── vtt_parser.py        # Parser de archivos VTT
├── tests/
│   ├── __init__.py
│   ├── test_transcript_parser.py
│   ├── test_task_extraction.py
│   └── test_planner_integration.py
├── prompts/
│   └── task_extraction.txt      # Prompt para el LLM
└── data/
    └── processed_meetings.json  # Registro de reuniones procesadas
```

## ARCHIVO .env.example

```env
# ============================================
# MICROSOFT AZURE AD / ENTRA ID
# ============================================
AZURE_TENANT_ID=your-tenant-id-here
AZURE_CLIENT_ID=your-client-id-here
AZURE_CLIENT_SECRET=your-client-secret-here
# Alternativa más segura: usar certificado
# AZURE_CLIENT_CERTIFICATE_PATH=/path/to/certificate.pem

# ============================================
# MICROSOFT GRAPH API
# ============================================
GRAPH_API_BASE_URL=https://graph.microsoft.com/v1.0
GRAPH_API_BETA_URL=https://graph.microsoft.com/beta

# ============================================
# USUARIOS Y RECURSOS A MONITOREAR
# ============================================
# IDs de usuarios cuyas reuniones se monitorizarán (separados por coma)
MONITORED_USER_IDS=user-id-1,user-id-2,user-id-3
# ID del Plan de Planner donde crear las tareas
PLANNER_PLAN_ID=your-planner-plan-id
# ID del Bucket por defecto para nuevas tareas
PLANNER_DEFAULT_BUCKET_ID=your-bucket-id
# ID del Grupo M365 asociado al Plan
PLANNER_GROUP_ID=your-group-id

# ============================================
# OLLAMA - LLM LOCAL
# ============================================
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
# Alternativas: llama3.2, mistral, deepseek-coder
OLLAMA_TIMEOUT=120
# Temperatura para generación (0.0 = determinista, 1.0 = creativo)
OLLAMA_TEMPERATURE=0.3

# ============================================
# CONFIGURACIÓN DEL SERVICIO
# ============================================
# Intervalo de polling en segundos (300 = 5 minutos)
POLLING_INTERVAL_SECONDS=300
# Puerto del servidor FastAPI
API_PORT=8000
# Nivel de logging: DEBUG, INFO, WARNING, ERROR
LOG_LEVEL=INFO
# Ruta para almacenar datos persistentes
DATA_PATH=/app/data

# ============================================
# CONFIGURACIÓN OPCIONAL
# ============================================
# Zona horaria para fechas
TIMEZONE=Europe/Madrid
# Idioma principal de las reuniones (para optimizar prompts)
PRIMARY_LANGUAGE=es
# Máximo de reuniones a procesar por ciclo de polling
MAX_MEETINGS_PER_CYCLE=10
```

## ESPECIFICACIONES TÉCNICAS DETALLADAS

### 1. AUTENTICACIÓN MICROSOFT (src/auth/microsoft_auth.py)

Implementar autenticación OAuth 2.0 Client Credentials Flow usando MSAL:

```python
# Referencia de implementación
from msal import ConfidentialClientApplication

# Scopes necesarios (Application permissions, NO delegated):
SCOPES = ["https://graph.microsoft.com/.default"]

# Permisos requeridos en Azure AD (tipo Application):
# - OnlineMeetings.Read.All
# - OnlineMeetingTranscript.Read.All  
# - Calendars.Read
# - User.Read.All
# - Tasks.ReadWrite.All
# - Group.ReadWrite.All
```

**Funcionalidades requeridas:**
- `get_access_token()`: Obtener token con caché automática
- `refresh_token_if_needed()`: Renovar token antes de expirar
- Manejo de errores de autenticación con reintentos
- Logging de eventos de autenticación (sin exponer secrets)

### 2. CLIENTE MICROSOFT GRAPH (src/services/graph_client.py)

Implementar cliente para las siguientes operaciones:

**a) Listar reuniones recientes de un usuario:**
```
GET /users/{userId}/onlineMeetings
```

**b) Obtener transcripciones de una reunión:**
```
GET /users/{userId}/onlineMeetings/{meetingId}/transcripts
GET /users/{userId}/onlineMeetings/{meetingId}/transcripts/{transcriptId}/content
```
- El contenido viene en formato VTT
- Usar header `Accept: text/vtt` o `Accept: application/vnd.openxmlformats-officedocument.wordprocessingml.document`

**c) Obtener participantes de la reunión:**
```
GET /users/{userId}/onlineMeetings/{meetingId}/attendanceReports
```

**d) Resolver ID de usuario desde nombre/email:**
```
GET /users?$filter=displayName eq '{name}' or mail eq '{email}'
```

**e) Crear tarea en Planner:**
```
POST /planner/tasks
{
    "planId": "{planId}",
    "bucketId": "{bucketId}",
    "title": "{taskTitle}",
    "assignments": {
        "{userId}": {
            "@odata.type": "#microsoft.graph.plannerAssignment",
            "orderHint": " !"
        }
    },
    "dueDateTime": "2024-12-31T17:00:00Z"
}
```

**f) Actualizar detalles de tarea (descripción):**
```
PATCH /planner/tasks/{taskId}/details
If-Match: {etag}
{
    "description": "{taskDescription}"
}
```

**Importante:** Las operaciones de Planner requieren el header `If-Match` con el ETag del recurso para updates.

### 3. PARSER DE TRANSCRIPCIONES VTT (src/utils/vtt_parser.py)

El formato VTT de Teams tiene esta estructura:
```
WEBVTT

00:00:00.000 --> 00:00:05.500
<v Juan García>Bueno, empezamos la reunión de seguimiento del proyecto.</v>

00:00:05.500 --> 00:00:12.300
<v María López>Sí, tengo pendiente revisar los requisitos del cliente.</v>
```

**Implementar:**
- Parsear archivo VTT a lista de objetos `TranscriptEntry(speaker, text, start_time, end_time)`
- Extraer lista única de participantes/speakers
- Generar texto plano consolidado para enviar al LLM
- Generar texto con marcas de speaker para contexto

### 4. SERVICIO OLLAMA (src/services/ollama_service.py)

Integración con Ollama REST API:

**Endpoint principal:**
```
POST http://localhost:11434/api/generate
{
    "model": "llama3.1:8b",
    "prompt": "{prompt}",
    "stream": false,
    "format": "json",
    "options": {
        "temperature": 0.3,
        "num_predict": 2048
    }
}
```

**También soportar chat para conversaciones multi-turn:**
```
POST http://localhost:11434/api/chat
{
    "model": "llama3.1:8b",
    "messages": [
        {"role": "system", "content": "{system_prompt}"},
        {"role": "user", "content": "{user_message}"}
    ],
    "stream": false,
    "format": "json"
}
```

**Funcionalidades:**
- Health check de Ollama antes de procesar
- Timeout configurable (transcripciones largas pueden tardar)
- Reintentos con backoff exponencial
- Validación de respuesta JSON

### 5. PROMPT PARA EXTRACCIÓN DE TAREAS (prompts/task_extraction.txt)

```
Eres un asistente experto en análisis de reuniones corporativas. Tu tarea es identificar TODOS los action items (tareas pendientes) mencionados en la transcripción.

INSTRUCCIONES CRÍTICAS:
1. Identifica SOLO tareas concretas y accionables, NO comentarios generales
2. Una tarea debe tener un verbo de acción (revisar, enviar, preparar, contactar, etc.)
3. Asocia cada tarea al responsable EXACTO mencionado en la reunión
4. Si no se menciona responsable explícito, usa "Sin asignar"
5. Extrae fechas límite si se mencionan (hoy, mañana, próxima semana, día específico)
6. Infiere prioridad del contexto (urgente, importante, normal)

PARTICIPANTES DE LA REUNIÓN:
{participants_list}

TRANSCRIPCIÓN:
{transcript_text}

RESPONDE ÚNICAMENTE CON UN OBJETO JSON VÁLIDO (sin explicaciones adicionales):
{
    "meeting_summary": "Resumen breve de la reunión en 2-3 frases",
    "main_topics": ["tema1", "tema2"],
    "tasks": [
        {
            "title": "Título conciso de la tarea (máx 100 caracteres)",
            "description": "Descripción detallada incluyendo contexto de la reunión",
            "assignee_name": "Nombre exacto del responsable tal como aparece en participantes",
            "due_date": "YYYY-MM-DD o null si no se especifica",
            "priority": "alta|media|baja",
            "mentioned_by": "Nombre de quien asignó/mencionó la tarea",
            "context_quote": "Frase textual de la transcripción donde se menciona"
        }
    ],
    "decisions_made": ["decisión1", "decisión2"],
    "follow_up_meeting_needed": true/false
}
```

### 6. SERVICIO DE POLLING (src/services/polling_service.py)

Implementar como BackgroundTask de FastAPI o usando APScheduler:

```python
# Pseudocódigo del flujo
async def polling_cycle():
    for user_id in monitored_users:
        meetings = await get_recent_ended_meetings(user_id)
        for meeting in meetings:
            if not is_already_processed(meeting.id):
                transcript = await download_transcript(meeting)
                if transcript:
                    tasks = await extract_tasks_with_llm(transcript)
                    for task in tasks:
                        assignee_id = await resolve_user_id(task.assignee_name)
                        await create_planner_task(task, assignee_id)
                    mark_as_processed(meeting.id)
```

**Consideraciones:**
- Mantener registro de reuniones ya procesadas (JSON o SQLite)
- No reprocesar reuniones
- Manejar reuniones sin transcripción habilitada
- Log detallado de cada ciclo

### 7. API REST (src/api/routes.py)

Endpoints para control y monitoreo:

```
GET  /health                    - Health check del servicio
GET  /status                    - Estado del polling y última ejecución
POST /process/meeting/{id}      - Procesar reunión manualmente
GET  /meetings/processed        - Listar reuniones procesadas
GET  /meetings/pending          - Listar reuniones pendientes
POST /polling/start             - Iniciar servicio de polling
POST /polling/stop              - Detener servicio de polling
GET  /config                    - Ver configuración actual (sin secrets)
```

### 8. DOCKERFILE

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Instalar dependencias del sistema
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copiar requirements primero para cachear dependencias
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar código fuente
COPY src/ ./src/
COPY prompts/ ./prompts/

# Crear directorio para datos persistentes
RUN mkdir -p /app/data

# Variables de entorno por defecto
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Puerto de la API
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Comando de inicio
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 9. DOCKER-COMPOSE.YML

```yaml
version: '3.8'

services:
  teams-task-extractor:
    build: .
    container_name: teams-task-extractor
    restart: unless-stopped
    ports:
      - "${API_PORT:-8000}:8000"
    env_file:
      - .env
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
    networks:
      - teams-network
    depends_on:
      ollama:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  ollama:
    image: ollama/ollama:latest
    container_name: ollama-server
    restart: unless-stopped
    ports:
      - "11434:11434"
    volumes:
      - ollama_data:/root/.ollama
    networks:
      - teams-network
    # Para GPU NVIDIA, descomentar:
    # deploy:
    #   resources:
    #     reservations:
    #       devices:
    #         - driver: nvidia
    #           count: 1
    #           capabilities: [gpu]
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:11434/api/tags"]
      interval: 30s
      timeout: 10s
      retries: 3

networks:
  teams-network:
    driver: bridge

volumes:
  ollama_data:
```

### 10. REQUIREMENTS.TXT

```
# Web Framework
fastapi>=0.104.0
uvicorn[standard]>=0.24.0

# Microsoft Authentication
msal>=1.24.0

# HTTP Client
httpx>=0.25.0
aiohttp>=3.9.0

# Data Validation
pydantic>=2.5.0
pydantic-settings>=2.1.0

# Background Tasks
apscheduler>=3.10.0

# Utilities
python-dotenv>=1.0.0
python-dateutil>=2.8.2
pytz>=2023.3

# Logging
structlog>=23.2.0

# Testing
pytest>=7.4.0
pytest-asyncio>=0.21.0
pytest-cov>=4.1.0

# Development
black>=23.11.0
isort>=5.12.0
mypy>=1.7.0
```

## MANEJO DE ERRORES Y LOGGING

Implementar logging estructurado con los siguientes niveles:

```python
# Ejemplos de logs esperados:
logger.info("polling_cycle_started", cycle_number=42, users_count=3)
logger.info("meeting_found", meeting_id="abc123", subject="Sprint Planning")
logger.info("transcript_downloaded", meeting_id="abc123", length_chars=15420)
logger.info("tasks_extracted", meeting_id="abc123", tasks_count=5)
logger.info("planner_task_created", task_id="xyz789", title="Revisar requisitos")
logger.warning("transcript_not_available", meeting_id="abc123", reason="not_enabled")
logger.error("ollama_connection_failed", error="Connection refused", retry_count=3)
logger.error("graph_api_error", status_code=403, error="Insufficient permissions")
```

## TESTS REQUERIDOS

1. **test_vtt_parser.py**: Parseo correcto de diferentes formatos VTT
2. **test_task_extraction.py**: Mock de Ollama para validar extracción
3. **test_planner_integration.py**: Mock de Graph API para validar creación de tareas
4. **test_auth.py**: Validar flujo de autenticación y refresh de tokens

## DOCUMENTACIÓN README.MD

El README debe incluir:
1. Descripción del proyecto
2. Requisitos previos (Azure AD App registration, Ollama, Docker)
3. Guía paso a paso de configuración Azure AD con screenshots
4. Permisos exactos necesarios y cómo otorgarlos
5. Configuración del archivo .env
6. Instrucciones de despliegue (Docker y sin Docker)
7. Uso de la API REST
8. Troubleshooting común
9. Contribución y licencia

## CONSIDERACIONES DE SEGURIDAD

1. NUNCA loguear tokens, secrets o contenido de transcripciones
2. El archivo .env debe estar en .gitignore
3. Validar que Ollama no esté expuesto a internet
4. Usar HTTPS si la API se expone fuera de localhost
5. Implementar rate limiting en la API
6. Rotar client secrets periódicamente

## ENTREGABLES ESPERADOS

1. Código completo y funcional siguiendo la estructura definida
2. Todos los archivos de configuración (.env.example, Dockerfile, docker-compose.yml)
3. README.md completo con instrucciones de despliegue
4. Tests unitarios básicos
5. El sistema debe poder ejecutarse con `docker-compose up` después de configurar el .env

## NOTAS ADICIONALES

- Priorizar código limpio, tipado y bien documentado
- Usar async/await donde sea posible para mejor rendimiento
- Implementar graceful shutdown para el servicio de polling
- El sistema debe ser resiliente a fallos temporales de Graph API u Ollama
- Considerar que las transcripciones pueden ser muy largas (limitar contexto al LLM si es necesario)
