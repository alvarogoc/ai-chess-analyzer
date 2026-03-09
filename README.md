# Analizador de Partidas de Ajedrez con Stockfish y LLM Local

> **⚠️ Work in Progress:** This project is not ready for use. There are many pending changes and improvements to be made. Expect breaking changes and incomplete functionality.

Este proyecto analiza archivos PGN de partidas de ajedrez, identifica posiciones críticas usando **Stockfish local**, y genera explicaciones usando un modelo LLM local vía Ollama.

## 🎯 Características

- **Análisis automático** de archivos PGN usando Stockfish local
- **Detección de posiciones críticas** con evaluación de jugadas
- **Explicaciones en lenguaje natural** usando LLMs locales (llama3:8b)
- **Generación de imágenes** del tablero con análisis visual
- **Procesamiento paralelo** para múltiples archivos
- **Uso eficiente de memoria** (Stockfish local usa solo ~50-100MB)

## 🚀 Instalación

### Prerrequisitos

1. **Python 3.8+**
2. **Stockfish 17.1+** (motor de ajedrez)
3. **Ollama** (servidor de LLMs locales)

### Instalar Stockfish

```bash
# macOS (con Homebrew)
brew install stockfish

# Ubuntu/Debian
sudo apt-get install stockfish

# Windows
# Descargar desde https://stockfishchess.org/download/
```

### Instalar Ollama

```bash
# Descargar e instalar desde https://ollama.ai/
# Luego descargar el modelo:
ollama pull llama3:8b
```

### Instalar dependencias Python

```bash
# Crear entorno virtual
python3 -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate

# Instalar dependencias
pip install -r requirements.txt
```

## 📁 Estructura del Proyecto

```
chessAi/
├── chess_analyzer.py    # Script principal
├── config.py            # Configuración
├── requirements.txt     # Dependencias Python
├── games/              # Carpeta con archivos PGN
└── output/             # Carpeta de salida (se crea automáticamente)
```

## 🎮 Uso

### Análisis básico

```bash
# Analizar archivos PGN en la carpeta 'games'
python chess_analyzer.py ./games

# Los resultados se guardan en ./output/
```

### Opciones disponibles

```bash
python chess_analyzer.py ./games \
    -o ./output \           # Directorio de salida
    -m llama3:8b \          # Modelo de Ollama
    -w 4 \                  # Número de workers
    -v                      # Modo verbose
```

### Ejemplo de uso

```bash
# 1. Coloca tus archivos PGN en la carpeta 'games'
# 2. Ejecuta el análisis
python chess_analyzer.py ./games -v

# 3. Revisa los resultados en ./output/
```

## 🔧 Configuración

### Stockfish

El script detecta automáticamente Stockfish en tu PATH. Si está en otra ubicación, puedes especificarla:

```python
# En config.py
STOCKFISH_CONFIG = {
    'local_path': '/ruta/a/stockfish',  # Opcional
    'default_depth': 20,
    'multipv_count': 5,
    'time_limit': 30
}
```

### Ollama

```python
# En config.py
OLLAMA_CONFIG = {
    'model_name': 'llama3:8b',
    'base_url': 'http://localhost:11434',
    'temperature': 0.7,
    'top_p': 0.9,
    'max_tokens': 500
}
```

## 📊 Salida

El script genera:

1. **Imágenes del tablero** para cada posición crítica
2. **Resumen del análisis** en formato JSON
3. **Explicaciones detalladas** de cada jugada crítica

### Estructura de salida

```
output/
├── game_partida1/
│   ├── position_15.png    # Jugada 15 crítica
│   ├── position_23.png    # Jugada 23 crítica
│   └── ...
├── game_partida2/
│   └── ...
└── analysis_summary.json  # Resumen completo
```

## 🧠 Cómo Funciona

1. **Lectura PGN**: Parsea archivos PGN y convierte cada jugada a FEN
2. **Análisis Stockfish**: Evalúa cada posición con Stockfish local
3. **Detección crítica**: Identifica posiciones donde se perdió una ventaja significativa
4. **Generación LLM**: Usa llama3:8b para explicar por qué la jugada sugerida es mejor
5. **Renderizado**: Crea imágenes visuales del tablero con análisis

## ⚡ Rendimiento

- **Memoria**: Stockfish local usa solo ~50-100MB de RAM
- **Velocidad**: Análisis local sin latencia de red
- **Escalabilidad**: Procesamiento paralelo de múltiples archivos
- **Eficiencia**: Solo analiza posiciones críticas (no todas las jugadas)

## 🐛 Solución de Problemas

### Stockfish no encontrado

```bash
# Verificar instalación
stockfish --version

# Si no está en PATH, especificar ruta en config.py
```

### Ollama no responde

```bash
# Verificar que Ollama esté ejecutándose
curl http://localhost:11434/api/tags

# Reiniciar Ollama si es necesario
ollama serve
```

### Error de memoria

- Stockfish local es muy eficiente en memoria
- Si tienes problemas, reduce `max_depth` en la configuración

## 📝 Licencia

MIT License - ver [LICENSE](LICENSE) para detalles.

## 🤝 Contribuciones

Las contribuciones son bienvenidas. Por favor:

1. Fork el proyecto
2. Crea una rama para tu feature
3. Commit tus cambios
4. Push a la rama
5. Abre un Pull Request

---

**Desarrollado con ❤️ para la comunidad de ajedrez**
