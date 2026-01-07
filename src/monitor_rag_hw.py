"""
Langfuse Observability & Performance Audit для Marvel RAG Bot.
Homework DZ: Тестирование RAG системы с метриками cost/latency.
"""

import os
import time
import logging
from typing import Dict, List
from dotenv import load_dotenv

# Langfuse initialization
from langfuse import Langfuse

from rag_orchestrator import MCURAGOrchestrator
import config

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Langfuse
langfuse = Langfuse(
    public_key=config.LANGFUSE_PUBLIC_KEY,
    secret_key=config.LANGFUSE_SECRET_KEY,
    host=config.LANGFUSE_HOST
)


class PerformanceMetrics:
    """Класс для сбора и анализа метрик производительности."""
    
    def __init__(self):
        self.scenarios = []
    
    def add_scenario(self, name: str, question: str, answer: str, 
                    retrieval_time: float, generation_time: float,
                    input_tokens: int, output_tokens: int, embedding_tokens: int):
        """Добавляет результаты сценария."""
        total_time = retrieval_time + generation_time
        
        # Расчёт стоимости
        input_cost = (input_tokens / 1000) * config.COST_PER_1K_INPUT_TOKENS
        output_cost = (output_tokens / 1000) * config.COST_PER_1K_OUTPUT_TOKENS
        embedding_cost = (embedding_tokens / 1000) * config.COST_PER_1K_EMBEDDING_TOKENS
        total_cost = input_cost + output_cost + embedding_cost
        
        self.scenarios.append({
            'name': name,
            'question': question,
            'answer': answer[:100] + '...' if len(answer) > 100 else answer,
            'retrieval_time_ms': round(retrieval_time * 1000, 2),
            'generation_time_ms': round(generation_time * 1000, 2),
            'total_time_ms': round(total_time * 1000, 2),
            'input_tokens': input_tokens,
            'output_tokens': output_tokens,
            'embedding_tokens': embedding_tokens,
            'total_tokens': input_tokens + output_tokens + embedding_tokens,
            'input_cost': round(input_cost, 6),
            'output_cost': round(output_cost, 6),
            'embedding_cost': round(embedding_cost, 6),
            'total_cost': round(total_cost, 6)
        })
    
    def print_summary(self):
        """Выводит детальную сводку по всем сценариям."""
        logger.info("\n" + "="*100)
        logger.info("LANGFUSE OBSERVABILITY & PERFORMANCE AUDIT - HOMEWORK DZ")
        logger.info("="*100)
        
        for i, scenario in enumerate(self.scenarios, 1):
            logger.info(f"\n{'='*100}")
            logger.info(f"СЦЕНАРИЙ #{i}: {scenario['name']}")
            logger.info(f"{'='*100}")
            logger.info(f"Вопрос: {scenario['question']}")
            logger.info(f"Ответ: {scenario['answer']}")
            logger.info(f"\n--- LATENCY ---")
            logger.info(f"  Retrieval Time: {scenario['retrieval_time_ms']} ms")
            logger.info(f"  Generation Time: {scenario['generation_time_ms']} ms")
            logger.info(f"  Total Time: {scenario['total_time_ms']} ms")
            logger.info(f"\n--- TOKEN USAGE ---")
            logger.info(f"  Input Tokens: {scenario['input_tokens']}")
            logger.info(f"  Output Tokens: {scenario['output_tokens']}")
            logger.info(f"  Embedding Tokens: {scenario['embedding_tokens']}")
            logger.info(f"  Total Tokens: {scenario['total_tokens']}")
            logger.info(f"\n--- COST (gpt-4o-mini) ---")
            logger.info(f"  Input Cost: ${scenario['input_cost']}")
            logger.info(f"  Output Cost: ${scenario['output_cost']}")
            logger.info(f"  Embedding Cost: ${scenario['embedding_cost']}")
            logger.info(f"  Total Cost: ${scenario['total_cost']}")
        
        # Общая статистика
        logger.info(f"\n{'='*100}")
        logger.info("ОБЩАЯ СТАТИСТИКА")
        logger.info(f"{'='*100}")
        
        total_scenarios = len(self.scenarios)
        total_time = sum(s['total_time_ms'] for s in self.scenarios)
        total_tokens = sum(s['total_tokens'] for s in self.scenarios)
        total_cost = sum(s['total_cost'] for s in self.scenarios)
        avg_time = total_time / total_scenarios if total_scenarios > 0 else 0
        avg_tokens = total_tokens / total_scenarios if total_scenarios > 0 else 0
        avg_cost = total_cost / total_scenarios if total_scenarios > 0 else 0
        
        logger.info(f"Всего сценариев: {total_scenarios}")
        logger.info(f"Общее время: {round(total_time, 2)} ms")
        logger.info(f"Среднее время: {round(avg_time, 2)} ms")
        logger.info(f"Общее количество токенов: {total_tokens}")
        logger.info(f"Среднее количество токенов: {round(avg_tokens, 2)}")
        logger.info(f"Общая стоимость: ${round(total_cost, 6)}")
        logger.info(f"Средняя стоимость: ${round(avg_cost, 6)}")
        
        logger.info(f"\n{'='*100}")
        logger.info("AUDIT ЗАВЕРШЁН")
        logger.info(f"{'='*100}")
        logger.info(f"\nПросмотрите детальные трейсы в Langfuse: {config.LANGFUSE_HOST}")


def run_homework_scenarios():
    """Запускает все сценарии homework DZ."""
    logger.info("="*100)
    logger.info("ЗАПУСК HOMEWORK DZ: LANGFUSE OBSERVABILITY & PERFORMANCE AUDIT")
    logger.info("="*100)
    
    # Инициализация orchestrator
    logger.info("\nИнициализация RAG Orchestrator...")
    orchestrator = MCURAGOrchestrator()
    logger.info("✓ RAG Orchestrator инициализирован\n")
    
    metrics = PerformanceMetrics()
    
    # ========== PART A: RAG CHAIN TESTING (3 REQUESTS) ==========
    logger.info("\n" + "="*100)
    logger.info("PART A: RAG CHAIN TESTING (3 REQUESTS)")
    logger.info("="*100)
    
    # Scenario 1: Simple Fact
    logger.info("\n[1/5] Simple Fact Query...")
    question1 = "Кто помог Тони Старку собрать первый реактор?"
    
    start_retrieval = time.time()
    search_results = orchestrator.search_context(question1, top_k=10)
    retrieval_time = time.time() - start_retrieval
    
    start_generation = time.time()
    answer1 = orchestrator.generate_response(question1, search_results)
    generation_time = time.time() - start_generation
    
    # Оценка токенов (приблизительно)
    input_tokens = len(question1.split()) * 1.3 + sum(len(r['text'].split()) * 1.3 for r in search_results)
    output_tokens = len(answer1.split()) * 1.3
    embedding_tokens = len(question1.split()) * 1.3
    
    metrics.add_scenario(
        "Simple Fact",
        question1,
        answer1,
        retrieval_time,
        generation_time,
        int(input_tokens),
        int(output_tokens),
        int(embedding_tokens)
    )
    
    # Scenario 2: Complex/Synonym
    logger.info("\n[2/5] Complex/Synonym Query...")
    question2 = "Опиши поединок в аэропорту Лейпцига: кто в нём участвовал?"
    
    start_retrieval = time.time()
    search_results = orchestrator.search_context(question2, top_k=10)
    retrieval_time = time.time() - start_retrieval
    
    start_generation = time.time()
    answer2 = orchestrator.generate_response(question2, search_results)
    generation_time = time.time() - start_generation
    
    input_tokens = len(question2.split()) * 1.3 + sum(len(r['text'].split()) * 1.3 for r in search_results)
    output_tokens = len(answer2.split()) * 1.3
    embedding_tokens = len(question2.split()) * 1.3
    
    metrics.add_scenario(
        "Complex/Synonym",
        question2,
        answer2,
        retrieval_time,
        generation_time,
        int(input_tokens),
        int(output_tokens),
        int(embedding_tokens)
    )
    
    # Scenario 3: Negative Test
    logger.info("\n[3/5] Negative Test Query...")
    question3 = "Как называется заклинание забвения Стрэнджа на латыни?"
    
    start_retrieval = time.time()
    search_results = orchestrator.search_context(question3, top_k=10)
    retrieval_time = time.time() - start_retrieval
    
    start_generation = time.time()
    answer3 = orchestrator.generate_response(question3, search_results)
    generation_time = time.time() - start_generation
    
    input_tokens = len(question3.split()) * 1.3 + sum(len(r['text'].split()) * 1.3 for r in search_results)
    output_tokens = len(answer3.split()) * 1.3
    embedding_tokens = len(question3.split()) * 1.3
    
    metrics.add_scenario(
        "Negative Test",
        question3,
        answer3,
        retrieval_time,
        generation_time,
        int(input_tokens),
        int(output_tokens),
        int(embedding_tokens)
    )
    
    # ========== PART B: AI ASSISTANT TESTING (2 SCENARIOS) ==========
    logger.info("\n" + "="*100)
    logger.info("PART B: AI ASSISTANT TESTING (2 SCENARIOS)")
    logger.info("="*100)
    
    # Scenario 4: Contextual Dialogue (2 turns)
    logger.info("\n[4/5] Contextual Dialogue (Turn 1)...")
    question4a = "Кто такой Капитан Америка?"
    
    start_retrieval = time.time()
    search_results = orchestrator.search_context(question4a, top_k=10)
    retrieval_time = time.time() - start_retrieval
    
    start_generation = time.time()
    answer4a = orchestrator.generate_response(question4a, search_results)
    generation_time = time.time() - start_generation
    
    # Обновляем историю
    orchestrator._update_history(question4a, answer4a)
    
    input_tokens = len(question4a.split()) * 1.3 + sum(len(r['text'].split()) * 1.3 for r in search_results)
    output_tokens = len(answer4a.split()) * 1.3
    embedding_tokens = len(question4a.split()) * 1.3
    
    metrics.add_scenario(
        "Contextual Dialogue (Turn 1)",
        question4a,
        answer4a,
        retrieval_time,
        generation_time,
        int(input_tokens),
        int(output_tokens),
        int(embedding_tokens)
    )
    
    logger.info("\n[4/5] Contextual Dialogue (Turn 2 - with history)...")
    question4b = "В какой команде он был в 2016 году?"
    
    start_retrieval = time.time()
    search_results = orchestrator.search_context(question4b, top_k=10)
    retrieval_time = time.time() - start_retrieval
    
    start_generation = time.time()
    answer4b = orchestrator.generate_response(question4b, search_results)
    generation_time = time.time() - start_generation
    
    # История добавляет токены
    history_tokens = sum(len(turn['user'].split()) * 1.3 + len(turn['assistant'].split()) * 1.3 
                        for turn in orchestrator.conversation_history)
    
    input_tokens = len(question4b.split()) * 1.3 + sum(len(r['text'].split()) * 1.3 for r in search_results) + history_tokens
    output_tokens = len(answer4b.split()) * 1.3
    embedding_tokens = len(question4b.split()) * 1.3
    
    metrics.add_scenario(
        "Contextual Dialogue (Turn 2 + History)",
        question4b,
        answer4b,
        retrieval_time,
        generation_time,
        int(input_tokens),
        int(output_tokens),
        int(embedding_tokens)
    )
    
    # Очищаем историю
    orchestrator.clear_history()
    
    # Scenario 5: Performance Stress (recent movie)
    logger.info("\n[5/5] Performance Stress (Recent Movie)...")
    question5 = "Расскажи про фильм Шан-Чи и легенда десяти колец"
    
    start_retrieval = time.time()
    search_results = orchestrator.search_context(question5, top_k=10)
    retrieval_time = time.time() - start_retrieval
    
    start_generation = time.time()
    answer5 = orchestrator.generate_response(question5, search_results)
    generation_time = time.time() - start_generation
    
    input_tokens = len(question5.split()) * 1.3 + sum(len(r['text'].split()) * 1.3 for r in search_results)
    output_tokens = len(answer5.split()) * 1.3
    embedding_tokens = len(question5.split()) * 1.3
    
    metrics.add_scenario(
        "Performance Stress (Recent Movie)",
        question5,
        answer5,
        retrieval_time,
        generation_time,
        int(input_tokens),
        int(output_tokens),
        int(embedding_tokens)
    )
    
    # Выводим сводку
    metrics.print_summary()
    
    # Flush Langfuse
    langfuse.flush()
    
    return metrics


if __name__ == "__main__":
    try:
        metrics = run_homework_scenarios()
        logger.info("\n✓ Homework DZ завершён успешно!")
        logger.info(f"Просмотрите трейсы в Langfuse: {config.LANGFUSE_HOST}")
    except Exception as e:
        logger.error(f"✗ Ошибка при выполнении homework DZ: {e}")
        import traceback
        traceback.print_exc()
