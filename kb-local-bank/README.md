Base de Conocimiento Automática para Código Legacy Bancario
Descripción

Este proyecto permite analizar automáticamente código fuente de sistemas bancarios legacy (COBOL, Pro*C, PL/SQL y scripts batch) y generar documentación técnica estructurada en Markdown.

La documentación generada está diseñada para ser utilizada en:

bases de conocimiento internas

herramientas como NotebookLM

análisis de impacto

transferencia de conocimiento

mantenimiento de sistemas legacy

El pipeline utiliza:

análisis estático del código

modelos LLM ejecutados localmente

generación estructurada de documentación técnica

Todo el procesamiento se ejecuta localmente, sin enviar código fuente a servicios externos.

Arquitectura del Pipeline

El flujo general del sistema es:

Código Fuente
      │
      ▼
Análisis Estático (Python)
      │
      ▼
Extracción de estructuras
- tablas SQL
- CALL
- PERFORM
- ENTRY
- variables
      │
      ▼
Análisis LLM fase 1
(resumen técnico por bloques)
      │
      ▼
Análisis LLM fase 2
(documentación consolidada)
      │
      ▼
Generación Markdown
      │
      ▼
Base de conocimiento
(Notion / NotebookLM / Wiki)
Estructura del Proyecto

El proyecto tiene la siguiente estructura:

kb-local-bank/
│
├── input/
│   Código fuente a analizar
│
├── output/
│   Documentación generada en Markdown
│
├── logs/
│   Logs de ejecución del pipeline
│
├── cache/
│   Resultados intermedios para acelerar ejecuciones
│
├── prompts/
│   Prompts utilizados por el modelo
│
│   └── system_prompt.txt
│
├── scripts/
│   Scripts de ejecución
│
│   └── generate_md.py
│
└── README.md
Requisitos
Hardware recomendado

Para análisis de código legacy grande:

Recurso	Recomendado
RAM	32 GB
GPU	RTX 3060 / superior
Disco	20 GB libres

El sistema también puede funcionar solo CPU, pero será más lento.

Instalación
1 Instalar Python

Recomendado:

Python 3.10+

Verificar instalación:

python --version
2 Instalar dependencias

Instalar la librería necesaria:

pip install requests
Instalación de Ollama

Ollama permite ejecutar modelos LLM localmente.

Descargar desde:

https://ollama.com

Instalar normalmente.

Verificar instalación:

ollama list
Instalación de modelos

Para este pipeline se utilizan dos modelos.

Modelo rápido

Utilizado para análisis preliminar.

ollama pull qwen2.5-coder:3b
Modelo principal (alta calidad)

Utilizado para generar la documentación final.

ollama pull deepseek-coder:33b

Este modelo ofrece mejor comprensión de código complejo.

Configuración del Script

En el archivo:

scripts/generate_md.py

los modelos se configuran así:

FAST_MODEL = "qwen2.5-coder:3b"
DOC_MODEL = "deepseek-coder:33b"
Configuración del Prompt

El prompt principal está en:

prompts/system_prompt.txt

Este prompt define:

reglas de análisis

estructura del documento

restricciones de seguridad

formato final

El prompt está optimizado para:

COBOL

Pro*C

PL/SQL

scripts batch

Tipos de Archivos Soportados

El sistema detecta automáticamente:

Tipo	Extensiones
COBOL	.cbl .cob .src
Pro*C	.pco
PL/SQL	.sql .pks .pkb
Scripts	.sh .bat .cmd
Uso del Sistema
1 Colocar archivos fuente

Copiar los archivos a analizar dentro de:

input/

Ejemplo:

input/
FSPAGOS01.pco
CAB002.src
FS3601UPDATE.cbl
2 Ejecutar el pipeline

Desde la carpeta del proyecto ejecutar:

python scripts/generate_md.py
3 Proceso de análisis

El sistema realizará automáticamente:

1 Análisis estático

Detecta:

tablas SQL

programas llamados

estructuras internas

entry points

2 Segmentación del código

Divide el código en bloques analizables.

3 Análisis LLM preliminar

El modelo pequeño genera observaciones técnicas por bloque.

4 Consolidación final

El modelo grande genera la documentación completa.

Resultado

Los documentos generados aparecen en:

output/

Ejemplo:

output/FSPAGOS01.md
output/CAB002.md
Ejemplo de estructura generada

Cada documento incluye:

Análisis del Programa

Información General

Propósito del Programa

Estructuras Internas

Tablas de Base de Datos

Programas Relacionados

Flujo de Procesamiento

Funcionalidades

Validaciones

Manejo de Errores

Consideraciones Técnicas

Riesgos de Mantenimiento

Historial de Cambios

Interpretación Arquitectónica

Resumen Ejecutivo
Uso en NotebookLM

Para crear la base de conocimiento:

1 Subir todos los archivos .md generados
2 Crear colección de documentos
3 Usar NotebookLM para consultas semánticas

Ejemplos de consultas:

Cómo funciona el proceso de pagos

Qué programas actualizan FS3601CUENTAS

Qué validaciones existen para pagos anticipados
Sistema de Cache

Para acelerar ejecuciones repetidas el sistema guarda resultados en:

cache/

Si se modifica:

el código

el prompt

el modelo

se recomienda limpiar el cache:

rm -r cache
Logs de ejecución

Cada ejecución genera un log en:

logs/

Ejemplo:

logs/FSPAGOS01.json

Incluye:

modelo usado

tiempo de ejecución

estructuras detectadas

tablas encontradas

Rendimiento esperado

Con hardware típico:

Archivo	Tiempo
1000 líneas	2–5 min
5000 líneas	5–10 min
9000 líneas	10–25 min
Limitaciones

Los modelos locales pueden:

inferir reglas incorrectas

omitir lógica compleja

interpretar parcialmente SQL embebido

Por esta razón la documentación generada debe ser considerada:

asistencia técnica
no documentación oficial definitiva
Buenas prácticas

Recomendaciones:

1 Analizar primero módulos críticos
2 Validar manualmente resultados importantes
3 Ajustar prompts según el dominio del sistema
4 Mantener versiones del prompt

Posibles mejoras futuras

El pipeline puede ampliarse para:

generar diagramas de flujo automáticos

construir mapas de dependencias entre programas

detectar reglas de negocio automáticamente

crear grafos del sistema completo

indexar toda la base para búsqueda semántica

Autoría

Este sistema fue diseñado para facilitar:

documentación de sistemas legacy

análisis de impacto

transferencia de conocimiento en entornos bancarios