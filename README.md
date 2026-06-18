# Threads Auto-Poster

Автоматический постинг в Threads с анализом трендов и AI-генерацией контента.

## Установка

```bash
pip install -r requirements.txt
playwright install chromium
```

## Настройка

1. Отредактируй `config.json`:
   - `groq_api_key` — ключ Groq API (бесплатный на console.groq.com)
   - `posts_per_day` — количество постов в день
   - `min_delay_minutes` — минимальная задержка между постами
   - `max_delay_minutes` — максимальная задержка

2. Извлеки куки из Chrome:
```bash
python bot.py cookies
```

3. Протестируй генерацию:
```bash
python bot.py test
```

4. Запусти автопостинг:
```bash
python bot.py run
```

## Как работает

1. Бот берёт куки из твоего Chrome (ты должен быть залогинен в Threads)
2. Генерирует пост через AI на заданную тему
3. Публикует в Threads через браузер
4. Ждёт 2-4 часа, повторяет
5. Ночью (до 8:00) не постит

## Команды

| Команда | Описание |
|---------|----------|
| `python bot.py cookies` | Извлечь куки из Chrome |
| `python bot.py test` | Тест генерации поста |
| `python bot.py run` | Запустить автопостинг |
