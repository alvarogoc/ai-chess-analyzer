#!/usr/bin/env python3
"""
Archivo de configuración para el Analizador de Ajedrez
=====================================================

Configuración actualizada para el sistema de análisis de ajedrez.
"""

# Configuración de Stockfish
STOCKFISH_CONFIG = {
    'elo': 3190,                    # ELO máximo de Stockfish
    'default_depth': 30,            # Profundidad por defecto del análisis
    'multipv_count': 5,             # Número de variantes principales a analizar
    'time_limit_normal': 5.0,       # Límite de tiempo para análisis normal (segundos)
    'time_limit_critical': 25.0,    # Límite de tiempo para análisis crítico (segundos)
    'force_depth': True,            # Forzar profundidad especificada
}

# Configuración de Ollama
OLLAMA_CONFIG = {
    'model_name': 'llama3:8b',      # Modelo por defecto
    'base_url': 'http://localhost:11434',  # URL del servidor Ollama
    'temperature': 0.7,             # Temperatura para generación
    'max_tokens': 500,              # Máximo de tokens por explicación
    'timeout': 60,                  # Timeout para requests (segundos)
}

# Configuración del Analizador
ANALYZER_CONFIG = {
    'evaluation_threshold': 120,    # Umbral para detectar errores (centipawns)
    'max_workers': 4,               # Número máximo de workers para procesamiento paralelo
}

# Configuración de Logging
LOGGING_CONFIG = {
    'level': 'WARNING',             # Nivel de logging (WARNING para suprimir INFO)
    'format': '%(levelname)s - %(message)s',
}

# Configuración de Prompts del LLM
LLM_PROMPTS = {
    'spanish_expert': """Eres un experto en ajedrez que explica posiciones críticas. 

POSICIÓN ACTUAL (FEN): {fen}
JUGADA REALIZADA: {actual_move}
MEJOR JUGADA SUGERIDA: {best_move}
EVALUACIÓN: {evaluation}

Por favor, explica en español de manera clara y didáctica (nivel jugador intermedio ELO 1400-1800):

1. ¿Por qué la jugada sugerida es mejor que la jugada realizada?
2. ¿Qué ventaja estratégica o táctica proporciona?
3. ¿Cuáles son los principales conceptos de ajedrez involucrados?

Tu explicación debe ser clara, concisa y educativa. Limítate a 3-4 oraciones bien estructuradas.""",
}

# Función para obtener configuración completa
def get_config():
    """Retorna la configuración completa del sistema"""
    return {
        'stockfish': STOCKFISH_CONFIG,
        'ollama': OLLAMA_CONFIG,
        'analyzer': ANALYZER_CONFIG,
        'logging': LOGGING_CONFIG,
        'llm_prompts': LLM_PROMPTS,
    }

# Función para validar configuración
def validate_config(config):
    """Valida que la configuración sea correcta"""
    errors = []
    
    # Validar configuración de Stockfish
    if config['stockfish']['elo'] > 3190:
        errors.append("ELO máximo de Stockfish es 3190")
    
    if config['stockfish']['default_depth'] <= 0:
        errors.append("La profundidad debe ser positiva")
    
    if config['stockfish']['time_limit_normal'] <= 0:
        errors.append("El tiempo límite normal debe ser positivo")
    
    if config['stockfish']['time_limit_critical'] <= 0:
        errors.append("El tiempo límite crítico debe ser positivo")
    
    # Validar configuración de Ollama
    if not config['ollama']['model_name']:
        errors.append("Debe especificar un modelo de Ollama")
    
    # Validar umbrales
    if config['analyzer']['evaluation_threshold'] <= 0:
        errors.append("El umbral de evaluación debe ser positivo")
    
    if config['analyzer']['max_workers'] <= 0:
        errors.append("El número de workers debe ser positivo")
    
    return errors

# Función para obtener configuración por defecto
def get_default_config():
    """Retorna la configuración por defecto del sistema"""
    return get_config()
