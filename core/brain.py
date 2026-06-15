import asyncio

async def get_response(prompt, llm, timeout: float = 5.0):
    """Запуск LLM-запроса с таймаутом для быстрой выдачи ответа.

    Аргументы:
    - prompt: входной промпт (строка)
    - llm: объект LLM с методом `generate(prompt)` (асинхронный или совместимый)
    - timeout: максимальное время ожидания в секундах (по умолчанию 5.0)

    Возвращает ответ LLM или короткое уведомление о превышении времени.
    """
    # Запускаем задачу LLM в фоне
    task = asyncio.create_task(llm.generate(prompt))
    try:
        response = await asyncio.wait_for(task, timeout=timeout)
        return response
    except asyncio.TimeoutError:
        # Если LLM не успел — вернём краткий ответ об ошибке времени
        return "Uzr, janob, javob berish uchun qo'shimcha vaqt kerak."
