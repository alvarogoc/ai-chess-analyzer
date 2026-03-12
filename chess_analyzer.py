#!/usr/bin/env python3
"""
Analizador de Partidas de Ajedrez con Stockfish y LLM Local
===========================================================

Este script analiza archivos PGN de partidas de ajedrez, identifica posiciones críticas
usando Stockfish, y genera explicaciones usando un modelo LLM local vía Ollama.

Autor: Desarrollador Senior Python
"""

import os
import sys
import json
import argparse
import logging
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
import chess
import chess.pgn
import chess.engine
from PIL import Image, ImageDraw, ImageFont
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

from datetime import datetime

# Configuración de logging
logging.basicConfig(
    level=logging.WARNING,
    format='%(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class StockfishAnalyzer:
    """Clase para analizar posiciones de ajedrez usando Stockfish"""
    
    def __init__(self, stockfish_path: str = None):
        """
        Inicializa el analizador de Stockfish
        
        Args:
            stockfish_path: Ruta al ejecutable de Stockfish (para uso local)
        """
        self.engine = None
        
        if stockfish_path and os.path.exists(stockfish_path):
            try:
                self.engine = chess.engine.SimpleEngine.popen_uci(stockfish_path)
                logger.info(f"Stockfish local inicializado: {stockfish_path}")
            except Exception as e:
                logger.error(f"Error al inicializar Stockfish local: {e}")
                self.engine = None
        
        if not self.engine:
            # Intentar encontrar Stockfish en PATH
            try:
                self.engine = chess.engine.SimpleEngine.popen_uci("stockfish")
                logger.info("Stockfish local encontrado en PATH")
            except Exception as e:
                logger.error(f"Error al inicializar Stockfish local: {e}")
                raise Exception("Stockfish local no disponible. Por favor, instala Stockfish o especifica la ruta correcta.")
    
    def analyze_position(self, board: chess.Board, depth: int = 20, multipv: int = 5, force_depth: bool = False, time_limit: float = 5.0) -> Dict:
        """
        Analiza una posición usando Stockfish local
        
        Args:
            board: Posición del tablero
            depth: Profundidad de análisis
            multipv: Número de variantes principales a analizar
            force_depth: Si True, forzar la profundidad especificada
            time_limit: Tiempo máximo de análisis en segundos
            
        Returns:
            Diccionario con el análisis de la posición
        """
        return self._analyze_local(board, depth, multipv, force_depth, time_limit)
    
    def _analyze_local(self, board: chess.Board, depth: int, multipv: int, force_depth: bool = False, time_limit: float = 5.0) -> Dict:
        """Análisis usando Stockfish local"""
        try:
            # Configurar Stockfish con ELO 3190 y tiempo mínimo de 3 segundos
            if hasattr(self.engine, 'configure'):
                self.engine.configure({"UCI_LimitStrength": True, "UCI_Elo": 3190})
            
            # Configurar límites para análisis de alta calidad
            if force_depth:
                # Forzar profundidad específica con tiempo personalizado
                limit = chess.engine.Limit(
                    depth=depth,           # Profundidad exacta
                    time=time_limit,       # Tiempo personalizado
                    nodes=5000000          # Máximo 5M nodos para mayor precisión
                )
            else:
                # Análisis normal con límites estándar
                limit = chess.engine.Limit(
                    depth=min(depth, 30),  # Máximo profundidad 30
                    time=5.0,              # Máximo 5 segundos
                    nodes=1000000          # Máximo 1M nodos
                )
            
            # Analizar posición
            if multipv > 1:
                # Para multipv > 1, usar el método correcto
                results = self.engine.analyse(board, limit, multipv=multipv)
                if not results or not isinstance(results, list):
                    return {}
                
                # Usar el primer resultado como principal
                main_result = results[0]
                score = main_result.get('score')
                if not score:
                    return {}
                
                # Crear análisis con multipv
                analysis = {
                    'evaluation': score,
                    'best_moves': [],
                    'depth': main_result.get('depth', depth),
                    'multipv': []
                }
                
                # Procesar todas las líneas multipv
                for i, line_result in enumerate(results[:multipv]):
                    if line_result.get('pv'):
                        analysis['multipv'].append({
                            'rank': i + 1,
                            'score': line_result.get('score', score),
                            'pv': [str(move) for move in line_result['pv'][:8]],
                            'depth': line_result.get('depth', depth)
                        })
                
                # Agregar mejor movimiento
                if main_result.get('pv'):
                    best_move = str(main_result['pv'][0])
                    analysis['best_moves'].append(best_move)
                
            else:
                # Para multipv = 1, análisis normal
                result = self.engine.analyse(board, limit)
                if not result:
                    return {}
                
                score = result.get('score')
                if not score:
                    return {}
                
                # Crear análisis simple
                analysis = {
                    'evaluation': score,
                    'best_moves': [],
                    'depth': result.get('depth', depth),
                    'multipv': []
                }
                
                # Agregar mejor movimiento
                if result.get('pv'):
                    best_move = str(result['pv'][0])
                    analysis['best_moves'].append(best_move)
                    
                    # Crear línea principal
                    analysis['multipv'] = [{
                        'rank': 1,
                        'score': score,
                        'pv': [str(move) for move in result['pv'][:8]],
                        'depth': result.get('depth', depth)
                    }]
            
            return analysis
            
        except Exception as e:
            logger.warning(f"Error en análisis local: {e}")
            return {}
    

    
    def close(self):
        """Cierra el engine de Stockfish"""
        if self.engine:
            try:
                self.engine.quit()
            except Exception as e:
                logger.warning(f"Error al cerrar engine: {e}")
    
    def _restart_engine(self):
        """Reinicia el engine de Stockfish si hay problemas"""
        try:
            if self.engine:
                self.engine.quit()
            self.engine = chess.engine.SimpleEngine.popen_uci("stockfish")
            logger.info("Engine de Stockfish reiniciado")
        except Exception as e:
            logger.error(f"Error al reiniciar engine: {e}")
            self.engine = None
    
    def _score_to_centipawns(self, score) -> int:
        """Convierte un score de Stockfish a centipawns"""
        if score is None:
            return 0
        
        try:
            # Para objetos PovScore de Stockfish
            if hasattr(score, 'white'):
                # Siempre usar white() para obtener la evaluación desde el punto de vista de las blancas
                # Esto es más consistente y evita confusión con el turno
                player_score = score.white()
                
                if player_score is None:
                    return 0
                
                # Si es un objeto Cp (centipawns), extraer el valor
                if isinstance(player_score, chess.engine.Cp):
                    try:
                        # Para objetos Cp, usar el método score() o convertir a string
                        if hasattr(player_score, 'score'):
                            result = player_score.score()
                        else:
                            # Convertir a string y extraer el número
                            cp_str = str(player_score)
                            result = int(cp_str.replace('+', '').replace('#', ''))
                        return result
                    except Exception as e:
                        return 0
                # Si es un objeto Mate, devolver un valor muy alto
                elif isinstance(player_score, chess.engine.Mate):
                    mate_moves = player_score.mate()
                    if mate_moves is not None and mate_moves > 0:
                        return 10000  # Mate para blancas
                    elif mate_moves is not None and mate_moves < 0:
                        return -10000  # Mate para negras
                    else:
                        return 0  # Mate en 0
                # Si es un número directo
                else:
                    return int(player_score) if player_score is not None else 0
            
            # Para objetos Score directos
            elif hasattr(score, 'cp'):
                try:
                    cp_value = score.cp()
                    if cp_value is not None:
                        return int(cp_value)
                    else:
                        return 0
                except Exception as e:
                    return 0
            elif hasattr(score, 'mate'):
                mate_moves = score.mate()
                if mate_moves is not None and mate_moves > 0:
                    return 10000  # Mate para blancas
                elif mate_moves is not None and mate_moves < 0:
                    return -10000  # Mate para negras
                else:
                    return 0  # Mate en 0
            # Para números directos
            elif isinstance(score, (int, float)):
                return int(score)
            else:
                return 0
        except Exception as e:
            logger.warning(f"Error convirtiendo score a centipawns: {e}")
            return 0

class OllamaLLM:
    """Clase para interactuar con modelos LLM locales vía Ollama"""
    
    def __init__(self, model_name: str = "llama3", base_url: str = "http://localhost:11434"):
        """
        Inicializa el cliente de Ollama
        
        Args:
            model_name: Nombre del modelo a usar
            base_url: URL base del servidor Ollama
        """
        self.model_name = model_name
        self.base_url = base_url
        self.session = requests.Session()
    
    def generate_explanation(self, position_data: Dict) -> str:
        """
        Genera una explicación de la posición usando el LLM
        
        Args:
            position_data: Datos de la posición a analizar
            
        Returns:
            Explicación generada por el LLM
        """
        try:
            # Construir prompt
            prompt = self._build_prompt(position_data)
            
            # Llamar a Ollama
            url = f"{self.base_url}/api/generate"
            payload = {
                "model": self.model_name,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "max_tokens": 1200
                }
            }
            
            response = self.session.post(url, json=payload, timeout=60)
            response.raise_for_status()
            
            result = response.json()
            explanation = result.get('response', '').strip()
            
            if not explanation:
                explanation = "No se pudo generar explicación con el modelo LLM."
            
            return explanation
            
        except Exception as e:
            logger.error(f"Error al generar explicación con Ollama: {e}")
            return f"Error al generar explicación: {str(e)}"
    
    def _build_prompt(self, position_data: Dict) -> str:
        """Construye el prompt para el LLM usando el archivo Prompt_analizer"""
        try:
            # Leer el prompt desde el archivo
            with open('Prompt_analizer', 'r', encoding='utf-8') as f:
                base_prompt = f.read().strip()
        except FileNotFoundError:
            logger.warning("Archivo Prompt_analizer no encontrado, usando prompt por defecto")
            base_prompt = """Actúa como un entrenador de ajedrez experto y analiza esta posición siguiendo una metodología clara y sistemática."""
        except Exception as e:
            logger.error(f"Error leyendo Prompt_analizer: {e}")
            base_prompt = """Actúa como un entrenador de ajedrez experto y analiza esta posición siguiendo una metodología clara y sistemática."""
        
        # Agregar información específica de la posición
        fen = position_data.get('fen', '')
        best_move = position_data.get('best_move', '')
        actual_move = position_data.get('actual_move', '')
        evaluation = position_data.get('evaluation', '')
        analysis_lines = position_data.get('analysis_lines', [])
        
        # Construir análisis de las 5 mejores líneas con profundidad real
        analysis_text = ""
        if analysis_lines:
            analysis_text = f"ANÁLISIS DE STOCKFISH (5 mejores líneas, profundidad {analysis_lines[0].get('depth', 'N/A')}):\n"
            for line in analysis_lines:
                rank = line.get('rank', 0)
                score = line.get('score', 0)
                pv = line.get('pv', [])
                depth = line.get('depth', 0)
                
                analysis_text += f"Línea {rank}: {score} centipawns, profundidad {depth}\n"
                analysis_text += f"Variante: {' '.join(pv)}\n\n"
        
        prompt = f"""{base_prompt}

POSICIÓN ACTUAL (FEN): {fen}
JUGADA REALIZADA: {actual_move}
MEJOR JUGADA SUGERIDA: {best_move}
EVALUACIÓN: {evaluation}

{analysis_text}

Analiza esta posición crítica siguiendo exactamente la metodología del prompt base. 
Considera las variantes sugeridas por Stockfish en tu análisis.
Sé específico y menciona conceptos concretos de ajedrez."""

        return prompt

class ChessBoardRenderer:
    """Clase para renderizar reportes de texto de análisis de ajedrez"""
    
    def __init__(self):
        """Inicializa el renderizador de texto"""
        pass
    
    def create_text_report(self, critical_positions: List[Dict], output_path: str, game_name: str) -> str:
        """
        Crea un reporte de texto con todas las posiciones críticas de una partida
        
        Args:
            critical_positions: Lista de posiciones críticas
            output_path: Ruta donde guardar el archivo de texto
            game_name: Nombre del juego
            
        Returns:
            Ruta al archivo de texto generado
        """
        # Crear directorio para el archivo si no existe
        text_dir = os.path.dirname(output_path)
        if text_dir:
            os.makedirs(text_dir, exist_ok=True)
        
        # Cambiar extensión a .txt
        text_path = output_path.replace('.pdf', '.txt').replace('.png', '.txt')
        if not text_path.endswith('.txt'):
            text_path += '.txt'
        
        # Crear archivo de texto
        with open(text_path, 'w', encoding='utf-8') as f:
            f.write(f"ANÁLISIS DE PARTIDA: {game_name}\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"Errores encontrados: {len(critical_positions)}\n")
            f.write(f"Umbral de cambio: 120 centipawns o más\n")
            f.write(f"Fecha de análisis: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            
            for i, pos in enumerate(critical_positions):
                f.write(f"ERROR #{i+1}\n")
                f.write("-" * 30 + "\n")
                f.write(f"Movimiento: {pos['move_number']}\n")
                f.write(f"Evaluación: {pos['evaluation']}\n")
                f.write(f"Cambio en evaluación: {pos['evaluation_change']} centipawns\n")
                f.write(f"Mejor movimiento sugerido: {pos['best_move']}\n")
                f.write(f"Movimiento jugado: {pos['actual_move']}\n")
                f.write(f"Posición FEN: {pos['fen']}\n\n")
                
                # Líneas de análisis de Stockfish
                if 'analysis_lines' in pos and pos['analysis_lines']:
                    f.write(f"ANÁLISIS DE STOCKFISH (5 mejores líneas, profundidad {pos['analysis_lines'][0].get('depth', 'N/A')}):\n")
                    for line in pos['analysis_lines']:
                        rank = line.get('rank', 0)
                        score = line.get('score', 0)
                        pv = line.get('pv', [])
                        depth = line.get('depth', 0)
                        f.write(f"Línea {rank}: {score} centipawns, profundidad {depth}\n")
                        f.write(f"Variante: {' '.join(pv)}\n\n")
                
                # Explicación del LLM
                f.write("Trainer: ")
                explanation = pos.get('explanation', 'Sin explicación disponible')
                f.write(explanation)
                f.write("\n\n")
                
                f.write("=" * 50 + "\n\n")
        
        
        return text_path

class ChessGameAnalyzer:
    """Clase principal para analizar partidas de ajedrez"""
    
    def __init__(self, ollama_model: str = "llama3:8b"):
        """
        Inicializa el analizador de partidas
        
        Args:
            ollama_model: Modelo de Ollama a usar
        """
        self.stockfish = StockfishAnalyzer()
        self.llm = OllamaLLM(ollama_model)
        self.renderer = ChessBoardRenderer()
        
        # Configuración de análisis
        self.max_depth = 6
        self.multipv_count = 5
        # Ya no usamos evaluation_threshold, ahora detectamos cambios abruptos de evaluación
        
        logger.info("Analizador de partidas inicializado")
    
    def analyze_pgn_file(self, pgn_file: str, jugada_especifica: int = None, coach: bool = False) -> List[Dict]:
        """
        Analiza un archivo PGN individual
        
        Args:
            pgn_file: Ruta al archivo PGN
            output_dir: Directorio de salida para las imágenes
            
        Returns:
            Lista de posiciones críticas encontradas
        """

        
        try:
            with open(pgn_file, 'r', encoding='utf-8') as f:
                game = chess.pgn.read_game(f)
            
            if not game:
                logger.warning(f"No se pudo leer partida del archivo: {pgn_file}")
                return []
            
            return self._analyze_game(game, os.path.basename(pgn_file), jugada_especifica, coach)
            
        except Exception as e:
            logger.error(f"Error al analizar archivo {pgn_file}: {e}")
            return []
    
    def _analyze_game(self, game: chess.pgn.Game, filename: str, jugada_especifica: int = None, coach: bool = False) -> List[Dict]:
        """Analiza una partida individual jugada por jugada"""
        print(f"\nProcesando: {filename}")
        
        # Mostrar jugada específica si se solicitó
        if jugada_especifica:
            print(f"Analizando jugada: {jugada_especifica}")
        
        # Establecer el nombre del archivo actual para las posiciones críticas
        self._current_filename = filename
        
        critical_positions = []
        board = game.board()
        move_number = 1
        previous_evaluation = 0  # Evaluación antes del primer movimiento
        

        

        
        # Obtener todos los movimientos de la partida
        moves = list(game.mainline_moves())
        total_moves = len(moves)
        
        # En ajedrez, cada "jugada" tiene 2 movimientos (blancas + negras)
        # Excepto la primera jugada que solo tiene el movimiento de las blancas
        total_jugadas = (total_moves + 1) // 2
        
        # Determinar qué movimientos analizar
        if jugada_especifica is not None:
            # Analizar solo la jugada específica
            jugada_start = (jugada_especifica - 1) * 2
            if jugada_start < total_moves:
                moves_to_analyze = range(jugada_start, min(jugada_start + 2, total_moves))
                
                # Recrear el tablero hasta la jugada específica
                board = game.board()
                for j in range(jugada_start):
                    board.push(moves[j])
            else:
                logger.error(f"Jugada {jugada_especifica} no existe. Total de jugadas: {total_jugadas}")
                return []
        else:
            # Analizar todos los movimientos
            moves_to_analyze = range(total_moves)
        
        # Analizar cada movimiento individualmente
        for i in moves_to_analyze:
            jugada_numero = (i // 2) + 1
            sub_jugada = "blancas" if i % 2 == 0 else "negras"
            
            # Convertir movimiento a notación algebraica
            san_move = board.san(moves[i])
            
            # 1. ANALIZAR POSICIÓN ANTES del movimiento (evaluación anterior)
            fen_before = board.fen()
            analysis_before = self.stockfish.analyze_position(board, depth=30, multipv=1, force_depth=True, time_limit=5.0)
            previous_evaluation = self._get_evaluation_from_analysis(analysis_before)
            
            # 2. HACER el movimiento individual
            board.push(moves[i])
            
            # 3. ANALIZAR POSICIÓN DESPUÉS del movimiento (evaluación actual)
            fen_after = board.fen()
            analysis_after = self.stockfish.analyze_position(board, depth=30, multipv=1, force_depth=True, time_limit=5.0)
            current_evaluation = self._get_evaluation_from_analysis(analysis_after)
            
            # Calcular cambio en evaluación
            evaluation_change = abs(current_evaluation - previous_evaluation)
            
            # Crear entrada JSON para esta sub-jugada
            jugada_entry = {
                "jugada_numero": jugada_numero,
                "sub_jugada": sub_jugada,
                "fen_before": fen_before,
                "fen_after": fen_after,
                "evaluacion_before": previous_evaluation,
                "evaluacion_after": current_evaluation,
                "cambio_evaluacion": evaluation_change,
                "movimiento": {
                    "color": sub_jugada,
                    "movimiento": san_move,  # Usar notación algebraica
                    "notacion_san": san_move
                },
                "mejores_movimientos_stockfish": self._extract_stockfish_variants(analysis_after)
            }
            

            
            # Verificar si es un error (cambio >= 120 centipawns)
            if evaluation_change >= 120:
                # Mostrar información de la jugada solo cuando hay error
                print(f"\nJUGADA {jugada_numero}/{total_jugadas} - {sub_jugada.upper()} - Movimiento: {san_move} - Error")
                
                # Para errores, mostrar información detallada en pawns
                previous_pawns = previous_evaluation / 100.0
                current_pawns = current_evaluation / 100.0
                change_pawns = evaluation_change / 100.0
                
                # Obtener el movimiento anterior en notación algebraica
                if i > 0:
                    temp_board_prev = chess.Board()
                    for k in range(i-1):
                        temp_board_prev.push(moves[k])
                    previous_move_san = self._uci_to_san(moves[i-1].uci(), temp_board_prev)
                else:
                    previous_move_san = "inicio"
                
                print("Evaluación:")
                print(f"Movimiento anterior ({previous_move_san}): {previous_pawns:.2f}")
                print(f"Movimiento actual ({san_move}): {current_pawns:.2f}")
                print(f"Cambio: {change_pawns:.2f} pawns")
                
                # Mostrar variantes siempre (análisis rápido sin forzar profundidad)
                print(f"\nVARIANTES:")
                
                # Crear un tablero temporal que retroceda un movimiento para analizar desde la posición anterior
                temp_board = chess.Board()
                # Recrear la posición hasta antes de la jugada crítica
                for j in range(i):  # Hacer todos los movimientos hasta el actual
                    temp_board.push(moves[j])
                
                # Obtener análisis detallado con 5 líneas, profundidad 30 forzada y 25 segundos máximo
                detailed_analysis = self.stockfish.analyze_position(temp_board, depth=30, multipv=5, force_depth=True, time_limit=25.0)
                
                # Mostrar los 5 mejores movimientos sugeridos por Stockfish
                variants = self._extract_stockfish_variants(detailed_analysis)
                for variant in variants:
                    # Convertir toda la variante a notación algebraica
                    san_variants = []
                    temp_board_copy = temp_board.copy()
                    for move_uci in variant['variante']:
                        san_move = self._uci_to_san(move_uci, temp_board_copy)
                        san_variants.append(san_move)
                        # Hacer el movimiento en el tablero temporal para la siguiente conversión
                        try:
                            move_obj = chess.Move.from_uci(move_uci)
                            temp_board_copy.push(move_obj)
                        except:
                            pass
                    
                    # Formato: 1. variante (evaluación en centipawns con 2 decimales)
                    score_decimal = variant['score'] / 100.0  # Convertir centipawns a pawns
                    print(f"  {variant['rank']}. {' '.join(san_variants)} ({score_decimal:.2f})")
                
                # Crear un tablero temporal para la conversión a notación algebraica
                temp_board_for_san = chess.Board()
                for j in range(i):
                    temp_board_for_san.push(moves[j])
                
                # Obtener el movimiento anterior en notación algebraica
                if i > 0:
                    temp_board_prev = chess.Board()
                    for k in range(i-1):
                        temp_board_prev.push(moves[k])
                    previous_move_san = self._uci_to_san(moves[i-1].uci(), temp_board_prev)
                else:
                    previous_move_san = "inicio"
                
                # Establecer valores para la posición crítica
                self._fen_before = fen_before
                self._evaluacion_before = previous_evaluation
                self._evaluacion_after = current_evaluation
                self._cambio_evaluacion = evaluation_change
                self._previous_move_san = previous_move_san
                
                # Preparar datos de la posición solo si se solicita LLM
                if coach:
                    position_data = self._prepare_position_data_with_analysis(
                        temp_board_for_san, detailed_analysis, moves[i], jugada_numero, current_evaluation, evaluation_change
                    )
                    
                    # Generar explicación del LLM
                    self.llm.stockfish = self.stockfish
                    explanation = self.llm.generate_explanation(position_data)
                    position_data['explanation'] = explanation
                    
                    critical_positions.append(position_data)
                else:
                    # Solo agregar información básica sin procesar análisis completo
                    basic_data = {
                        'fen_before': getattr(self, '_fen_before', ''),
                        'actual_move': self._uci_to_san(moves[i].uci(), temp_board_for_san),
                        'evaluation': f"{current_evaluation}",
                        'evaluation_change': f"{evaluation_change}",
                        'move_number': jugada_numero,
                        'filename': getattr(self, '_current_filename', 'Archivo desconocido'),
                        'evaluacion_before': getattr(self, '_evaluacion_before', 0),
                        'evaluacion_after': getattr(self, '_evaluacion_after', 0),
                        'cambio_evaluacion': getattr(self, '_cambio_evaluacion', 0),
                        'previous_move_san': getattr(self, '_previous_move_san', 'inicio')
                    }
                    critical_positions.append(basic_data)
            
            # Actualizar evaluación anterior para la siguiente iteración
            previous_evaluation = current_evaluation
        

        
        return critical_positions
    
    def _uci_to_san(self, uci_move: str, board: chess.Board) -> str:
        """Convierte un movimiento UCI a notación algebraica"""
        try:
            move = chess.Move.from_uci(uci_move)
            return board.san(move)
        except:
            return uci_move  # Fallback si no se puede convertir
    
    def _extract_stockfish_variants(self, analysis: Dict) -> List[Dict]:
        """Extrae los 5 mejores movimientos sugeridos por Stockfish con sus variantes"""
        variants = []
        
        if not analysis or not isinstance(analysis, dict):
            return variants
        
        try:
            if analysis.get('multipv') and len(analysis['multipv']) > 0:
                for line in analysis['multipv'][:5]:  # Top 5 líneas
                    rank = line.get('rank', 0)
                    score = line.get('score', 0)
                    pv = line.get('pv', [])
                    depth = line.get('depth', 0)
                    
                    # Convertir score a centipawns
                    score_cp = self.stockfish._score_to_centipawns(score)
                    
                    variant = {
                        'rank': rank,
                        'score': score_cp,
                        'depth': depth,
                        'variante': [str(move) for move in pv[:8]],  # Primeros 8 movimientos de la variante
                        'variante_san': []  # Para notación algebraica
                    }
                    variants.append(variant)
            
            return variants
            
        except Exception as e:
            logger.warning(f"Error extrayendo variantes de Stockfish: {e}")
            return variants
    
    def _is_critical_position(self, analysis: Dict, move: chess.Move, previous_evaluation: float) -> bool:
        """Determina si una posición es crítica basándose en el cambio de evaluación"""
        
        if not analysis or not isinstance(analysis, dict):
            return False
        
        # Obtener evaluación actual
        current_evaluation = self._get_evaluation_from_analysis(analysis)
        
        # Calcular cambio en la evaluación
        evaluation_change = abs(current_evaluation - previous_evaluation)
        
        # Posición crítica si el cambio es mayor a 120 centipawns
        if evaluation_change > 120:
            logger.info(f"Posición crítica encontrada: cambio de {evaluation_change} centipawns")
            return True
        
        return False
    
    def _get_evaluation_from_analysis(self, analysis: Dict) -> float:
        """Extrae la evaluación del análisis de Stockfish en centipawns"""
        if not analysis or not isinstance(analysis, dict):
            return 0.0
        
        try:
            if analysis.get('multipv') and len(analysis['multipv']) > 0:
                best_line = analysis['multipv'][0]
                score = best_line.get('score', 0)
                # Usar directamente el método del stockfish para convertir
                score_cp = self.stockfish._score_to_centipawns(score)
                return score_cp
            elif analysis.get('evaluation'):
                # Fallback si no hay multipv
                score = analysis['evaluation']
                score_cp = self.stockfish._score_to_centipawns(score)
                return score_cp
            else:
                return 0.0
        except Exception as e:
            return 0.0
    
    def _create_fen_log(self, output_dir: str, filename: str, moves: List[chess.Move], total_jugadas: int):
        """Crea un log detallado de cada jugada con su FEN correspondiente"""
        fen_log_path = os.path.join(output_dir, f"{filename}_fen_log.txt")
        
        try:
            with open(fen_log_path, 'w', encoding='utf-8') as f:
                f.write(f"LOG DETALLADO DE FEN - {filename}\n")
                f.write("=" * 60 + "\n")
                f.write(f"Total de jugadas: {total_jugadas}\n")
                f.write(f"Total de movimientos individuales: {len(moves)}\n\n")
                
                # Crear un tablero limpio para reconstruir la partida
                board = chess.Board()
                
                for i in range(0, len(moves), 2):
                    jugada_numero = (i // 2) + 1
                    
                    # FEN antes de la jugada
                    fen_before = board.fen()
                    
                    # Hacer los movimientos de la jugada
                    if i < len(moves):
                        move_blancas = moves[i]
                        board.push(move_blancas)
                    if i + 1 < len(moves):
                        move_negras = moves[i + 1]
                        board.push(move_negras)
                    
                    # FEN después de la jugada
                    fen_after = board.fen()
                    
                    # Escribir en el log
                    f.write(f"JUGADA {jugada_numero}\n")
                    f.write("-" * 30 + "\n")
                    f.write(f"FEN ANTES: {fen_before}\n")
                    if i < len(moves):
                        f.write(f"Movimiento Blancas: {move_blancas.uci()}\n")
                    if i + 1 < len(moves):
                        f.write(f"Movimiento Negras: {move_negras.uci()}\n")
                    f.write(f"FEN DESPUÉS: {fen_after}\n")
                    f.write("\n")
                

                
        except Exception as e:
            logger.error(f"Error generando log de FEN: {e}")
    

    
    def _prepare_position_data_with_analysis(self, board: chess.Board, analysis: Dict, 
                                           move: chess.Move, move_number: int, current_evaluation: float, evaluation_change: float) -> Dict:
        """Prepara datos de la posición para el LLM incluyendo análisis completo con 3 mejores líneas"""
        best_move = ""
        evaluation = "0.0"
        analysis_lines = []
        
        if analysis.get('multipv'):
            # Obtener las 5 mejores líneas
            for i, line in enumerate(analysis['multipv'][:5]):
                # Convertir score a centipawns para serialización JSON
                score = line.get('score', 0)
                score_cp = self.stockfish._score_to_centipawns(score)
                
                line_data = {
                    'rank': i + 1,
                    'score': score_cp,  # Usar centipawns en lugar del objeto PovScore
                    'pv': line.get('pv', []),
                    'depth': line.get('depth', 0)
                }
                analysis_lines.append(line_data)
                
                # La primera línea es la mejor jugada
                if i == 0:
                    if line.get('pv'):
                        best_move = line['pv'][0] if line['pv'] else ""
                    
                    score = line.get('score', 0)
                    score_cp = self.stockfish._score_to_centipawns(score)
                    evaluation = f"{score_cp}"
        
        return {
            'fen': board.fen(),
            'fen_before': getattr(self, '_fen_before', ''),  # Agregar FEN anterior
            'best_move': best_move,
            'actual_move': self._uci_to_san(move.uci(), board),  # Usar método seguro para notación algebraica
            'evaluation': evaluation,
            'evaluation_change': f"{evaluation_change}",
            'move_number': move_number,
            'analysis_lines': analysis_lines,
            'filename': getattr(self, '_current_filename', 'Archivo desconocido'),  # Agregar nombre del archivo
            'evaluacion_before': getattr(self, '_evaluacion_before', 0),  # Agregar evaluación anterior
            'evaluacion_after': getattr(self, '_evaluacion_after', 0),  # Agregar evaluación actual
            'cambio_evaluacion': getattr(self, '_cambio_evaluacion', 0),  # Agregar cambio de evaluación
            'previous_move_san': getattr(self, '_previous_move_san', 'inicio')  # Agregar movimiento anterior
        }
    
    def analyze_directory(self, input_dir: str, max_workers: int = 4, jugada_especifica: int = None) -> Dict:
        """
        Analiza todos los archivos PGN en un directorio
        
        Args:
            input_dir: Directorio con archivos PGN
            output_dir: Directorio de salida
            max_workers: Número máximo de workers para procesamiento paralelo
            
        Returns:
            Resumen del análisis
        """
        # Encontrar archivos PGN
        pgn_files = list(Path(input_dir).glob("*.pgn"))
        
        if not pgn_files:
            logger.warning(f"No se encontraron archivos PGN en: {input_dir}")
            return {}
        

        

        
        # Procesar archivos en paralelo
        all_critical_positions = []
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_file = {
                executor.submit(self.analyze_pgn_file, str(pgn_file), jugada_especifica): pgn_file
                for pgn_file in pgn_files
            }
            
            for future in as_completed(future_to_file):
                pgn_file = future_to_file[future]
                try:
                    critical_positions = future.result()
                    all_critical_positions.extend(critical_positions)

                except Exception as e:
                    logger.error(f"Error procesando {pgn_file.name}: {e}")
        
        # Generar resumen
        summary = {
            'total_files': len(pgn_files),
            'total_critical_positions': len(all_critical_positions),
            'files_processed': [f.name for f in pgn_files],
            'critical_positions': all_critical_positions
        }
        
        # Generar archivo TXT único con el mismo formato del terminal
        self._create_unified_text_report(all_critical_positions, pgn_files)

        return summary
    
    def _create_unified_text_report(self, all_critical_positions: List[Dict], pgn_files: List[Path]):
        """Crea un archivo TXT único con el mismo formato del terminal para todos los PGN procesados"""
        if not all_critical_positions:
            return
        
        # Guardar en la carpeta raíz de la aplicación
        report_file = "analisis.txt"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write("Análisis\n\n")
            
            # Agrupar errores por archivo
            errors_by_file = {}
            for pos in all_critical_positions:
                filename = pos.get('filename', 'Archivo desconocido')
                if filename not in errors_by_file:
                    errors_by_file[filename] = []
                errors_by_file[filename].append(pos)
            
            # Escribir errores por archivo
            for filename, errors in errors_by_file.items():
                f.write(f"{filename}\n")
                f.write("=" * 50 + "\n")
                
                for pos in errors:
                    # Convertir evaluación de centipawns a pawns
                    evaluation_pawns = float(pos['evaluation']) / 100.0
                    f.write(f"Jugada {pos['move_number']}: {pos['actual_move']} (evaluación: {evaluation_pawns:.2f})\n")
                    
                    # Agregar información detallada de evaluaciones
                    if pos.get('evaluacion_before') is not None and pos.get('evaluacion_after') is not None:
                        f.write("Evaluación:\n")
                        previous_pawns = pos['evaluacion_before'] / 100.0
                        current_pawns = pos['evaluacion_after'] / 100.0
                        change_pawns = pos['cambio_evaluacion'] / 100.0
                        
                        # Obtener el movimiento anterior
                        if pos.get('move_number', 0) > 1:
                            f.write(f"Movimiento anterior ({pos.get('previous_move_san', 'inicio')}): {previous_pawns:.2f}\n")
                        else:
                            f.write(f"Movimiento anterior (inicio): {previous_pawns:.2f}\n")
                        
                        f.write(f"Movimiento actual ({pos.get('actual_move', 'N/A')}): {current_pawns:.2f}\n")
                        f.write(f"Cambio: {change_pawns:.2f} pawns\n\n")
                    
                    # Agregar tablero antes del movimiento actual
                    if pos.get('fen_before'):
                        f.write("Tablero antes del movimiento:\n")
                        try:
                            # Crear tablero desde el FEN anterior
                            board_from_fen = chess.Board(pos['fen_before'])
                            # Generar representación visual del tablero usando Stockfish
                            board_str = str(board_from_fen)
                            # Agregar coordenadas correctamente
                            lines = board_str.strip().split('\n')
                            for i, line in enumerate(lines):
                                rank = 8 - i
                                f.write(f"{rank} {line}\n")
                            f.write("  a b c d e f g h\n\n")
                        except:
                            f.write("  [Error generando tablero]\n\n")
                    
                    # Agregar variantes si están disponibles
                    if pos.get('analysis_lines'):
                        f.write("Variantes:\n")
                        for line in pos['analysis_lines'][:5]:  # Top 5 variantes
                            rank = line.get('rank', 0)
                            score = line.get('score', 0)
                            pv = line.get('pv', [])
                            score_pawns = score / 100.0
                            
                            # Convertir variantes a notación algebraica desde la posición crítica
                            san_variants = []
                            try:
                                temp_board = chess.Board(pos['fen_before']) if pos.get('fen_before') else chess.Board()
                            except Exception:
                                temp_board = chess.Board()
                            for move_uci in pv[:8]:  # Primeros 8 movimientos
                                try:
                                    san_move = self._uci_to_san(move_uci, temp_board)
                                    san_variants.append(san_move)
                                    # Hacer el movimiento en el tablero temporal para la siguiente conversión
                                    move_obj = chess.Move.from_uci(move_uci)
                                    temp_board.push(move_obj)
                                except:
                                    san_variants.append(move_uci)  # Fallback si no se puede convertir
                            
                            f.write(f"  {rank}. {' '.join(san_variants)} ({score_pawns:.2f})\n")
                        f.write("\n")
                
                f.write("\n")
            
            f.write(f"Total de errores encontrados: {len(all_critical_positions)}\n")
            f.write(f"Archivos procesados: {len(pgn_files)}\n")
    
    def close(self):
        """Cierra recursos del analizador"""
        self.stockfish.close()

def main():
    """Función principal del script"""
    # Limpiar terminal
    os.system('clear')
    
    parser = argparse.ArgumentParser(
        description="Analizador de Partidas de Ajedrez con Stockfish y LLM Local"
    )
    
    parser.add_argument(
        "input_dir",
        help="Directorio que contiene archivos PGN para analizar"
    )
    
    parser.add_argument(
        "--coach",
        action="store_true",
        help="Habilitar análisis del LLM y generar archivo de análisis detallado"
    )
    

    
    parser.add_argument(
        "-m", "--ollama-model",
        default="llama3:8b",
        help="Modelo de Ollama a usar (default: llama3:8b)"
    )
    
    parser.add_argument(
        "-w", "--workers",
        type=int,
        default=4,
        help="Número máximo de workers para procesamiento paralelo (default: 4)"
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Habilitar logging verbose"
    )
    
    parser.add_argument(
        "--jugada",
        type=int,
        help="Analizar solo una jugada específica (ej: 20)"
    )
    
    parser.add_argument(
        "--todas",
        action="store_true",
        help="Analizar todas las jugadas (por defecto)"
    )
    
    args = parser.parse_args()
    
    # Configurar logging
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Verificar directorio de entrada
    if not os.path.isdir(args.input_dir):
        logger.error(f"El directorio de entrada no existe: {args.input_dir}")
        sys.exit(1)
    
    # Verificar que hay archivos PGN
    pgn_files = list(Path(args.input_dir).glob("*.pgn"))
    if not pgn_files:
        logger.error(f"No se encontraron archivos PGN en: {args.input_dir}")
        sys.exit(1)
    

    
    # Crear analizador
    analyzer = ChessGameAnalyzer(
        ollama_model=args.ollama_model
    )
    
    try:
        # Determinar si analizar jugada específica o todas
        jugada_especifica = None
        if args.jugada:
            jugada_especifica = args.jugada
        elif args.todas:
            pass
        else:
            # Por defecto analizar todas
            pass
        
        # Analizar directorio
        summary = analyzer.analyze_directory(
            args.input_dir,
            max_workers=args.workers,
            jugada_especifica=jugada_especifica
        )
        
        # Mostrar solo los errores encontrados
        if summary['critical_positions']:
            print("\nErrores encontrados:")
            for pos in summary['critical_positions']:
                # Obtener el nombre del archivo del resumen
                filename = summary.get('files_processed', ['Archivo desconocido'])[0] if summary.get('files_processed') else 'Archivo desconocido'
                # Convertir evaluación de centipawns a pawns
                evaluation_pawns = float(pos['evaluation']) / 100.0
                print(f"  {filename}, Jugada {pos['move_number']}: {pos['actual_move']} (evaluación: {evaluation_pawns:.2f})")
        
    except KeyboardInterrupt:
        logger.info("Análisis interrumpido por el usuario")
    except Exception as e:
        logger.error(f"Error durante el análisis: {e}")
        sys.exit(1)
    finally:
        analyzer.close()

if __name__ == "__main__":
    main()
