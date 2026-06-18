import os
import json
import asyncio
import logging
import random
from datetime import datetime, timedelta
from pathlib import Path

from playwright.async_api import async_playwright
from groq import Groq

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

CONFIG_PATH = Path("config.json")
COOKIES_PATH = Path("cookies.json")
POSTS_DB = Path("posts.json")

TOPICS = [
    "телеграм боты",
    "нейросети",
    "AI инструменты",
    "автоматизация",
    "программирование",
    "стартапы",
    "технологии",
    "ChatGPT",
    "мобильные приложения",
    "манибек",
]

COMPETITORS = [
    "t.me/telemetr",
    "t.me/bot_talk",
]


def load_config():
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return {
        "groq_api_key": "",
        "posts_per_day": 6,
        "min_delay_minutes": 120,
        "max_delay_minutes": 240,
        "theme": "телеграм, боты, нейросети, AI, автоматизация",
        "language": "ru",
        "style": "информативный, с эмодзи, короткие абзацы",
    }


def save_config(config):
    CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


def load_cookies():
    if COOKIES_PATH.exists():
        return json.loads(COOKIES_PATH.read_text(encoding="utf-8"))
    return []


def save_cookies(cookies):
    COOKIES_PATH.write_text(json.dumps(cookies, ensure_ascii=False, indent=2), encoding="utf-8")


def load_posts():
    if POSTS_DB.exists():
        return json.loads(POSTS_DB.read_text(encoding="utf-8"))
    return []


def save_posts(posts):
    POSTS_DB.write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8")


async def extract_cookies_from_chrome():
    logger.info("Извлечение куки из Chrome...")
    async with async_playwright() as p:
        browser = await p.chromium.launch_persistent_context(
            user_data_dir=os.path.expanduser(r"~\AppData\Local\Google\Chrome\User Data"),
            channel="chrome",
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = browser.pages[0] if browser.pages else await browser.new_page()
        await page.goto("https://www.threads.net")
        await asyncio.sleep(5)

        cookies = await browser.contexts[0].cookies()
        await browser.close()

        threads_cookies = [c for c in cookies if "threads" in c.get("domain", "")]
        save_cookies(threads_cookies)
        logger.info(f"Сохранено {len(threads_cookies)} куки Threads")
        return threads_cookies


async def login_with_cookies():
    cookies = load_cookies()
    if not cookies:
        logger.warning("Нет куки! Запусти extract_cookies_from_chrome()")
        return False
    return True


async def generate_post(config):
    groq_key = config.get("groq_api_key", "")
    if not groq_key:
        logger.error("Нет GROQ_API_KEY!")
        return None

    client = Groq(api_key=groq_key)

    topic = random.choice(TOPICS)
    prompt = f"""Ты — эксперт по {config.get('theme', 'технологиям')}.

Напиши пост для Threads (Instagram) на тему: {topic}

Требования:
- Стиль: {config.get('style', 'информативный, с эмодзи')}
- Длина: 150-300 символов
- Язык: {config.get('language', 'ru')}
- Добавь 2-3 хэштега в конце
- Начни с цепляющего первого предложения
- Без ссылок
- Без воды, только полезный контент

Только текст поста, без пояснений:"""

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
            temperature=0.8,
        )
        post_text = response.choices[0].message.content.strip()
        logger.info(f"Сгенерирован пост ({len(post_text)} символов): {post_text[:50]}...")
        return post_text
    except Exception as e:
        logger.error(f"Ошибка генерации: {e}")
        return None


async def publish_post(page, text):
    try:
        await page.goto("https://www.threads.net/")
        await asyncio.sleep(3)

        create_btn = page.locator('[aria-label="Создать публикацию"]').first
        if not await create_btn.is_visible():
            create_btn = page.locator('div[role="button"]').filter(has_text="Создать").first

        if await create_btn.is_visible():
            await create_btn.click()
            await asyncio.sleep(2)

        textarea = page.locator('div[contenteditable="true"]').first
        if await textarea.is_visible():
            await textarea.click()
            await asyncio.sleep(0.5)
            await textarea.fill(text)
            await asyncio.sleep(1)

        post_btn = page.locator('div[role="button"]').filter(has_text="Опубликовать").first
        if not await post_btn.is_visible():
            post_btn = page.locator('[aria-label="Опубликовать"]').first

        if await post_btn.is_visible():
            await post_btn.click()
            await asyncio.sleep(3)
            logger.info("Пост опубликован!")
            return True
        else:
            logger.error("Кнопка 'Опубликовать' не найдена")
            return False

    except Exception as e:
        logger.error(f"Ошибка публикации: {e}")
        return False


async def run_scheduler():
    config = load_config()
    posts = load_posts()

    if not await login_with_cookies():
        logger.info("Запуск извлечения куки...")
        await extract_cookies_from_chrome()

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
        ])
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
        )

        cookies = load_cookies()
        if cookies:
            await context.add_cookies(cookies)

        page = await context.new_page()
        await page.goto("https://www.threads.net/")
        await asyncio.sleep(5)

        new_cookies = await context.cookies()
        save_cookies(new_cookies)

        posts_today = 0
        max_posts = config.get("posts_per_day", 6)
        today = datetime.now().date().isoformat()

        for post in posts:
            if post.get("date") == today:
                posts_today += 1

        logger.info(f"Сегодня опубликовано: {posts_today}/{max_posts}")

        while True:
            now = datetime.now()

            if now.hour < 8:
                wait_until = now.replace(hour=8, minute=0, second=0)
                if wait_until <= now:
                    wait_until += timedelta(days=1)
                wait_seconds = (wait_until - now).total_seconds()
                logger.info(f"Ждём до утра: {int(wait_seconds / 60)} мин")
                await asyncio.sleep(wait_seconds)
                posts_today = 0
                today = datetime.now().date().isoformat()

            if posts_today >= max_posts:
                tomorrow = (now + timedelta(days=1)).replace(hour=8, minute=0, second=0)
                wait_seconds = (tomorrow - now).total_seconds()
                logger.info(f"Лимит на сегодня. Ждём до завтра: {int(wait_seconds / 60)} мин")
                await asyncio.sleep(wait_seconds)
                posts_today = 0
                today = datetime.now().date().isoformat()

            post_text = await generate_post(config)
            if post_text:
                success = await publish_post(page, post_text)
                if success:
                    posts_today += 1
                    posts.append({
                        "text": post_text,
                        "date": today,
                        "time": now.isoformat(),
                    })
                    save_posts(posts)
                    logger.info(f"Опубликовано: {posts_today}/{max_posts}")

            delay = random.randint(
                config.get("min_delay_minutes", 120),
                config.get("max_delay_minutes", 240),
            )
            logger.info(f"Следующий пост через {delay} мин")
            await asyncio.sleep(delay * 60)


async def main():
    import sys
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        if cmd == "cookies":
            await extract_cookies_from_chrome()
        elif cmd == "test":
            config = load_config()
            post = await generate_post(config)
            if post:
                print(f"\n{'='*50}\n{post}\n{'='*50}")
        elif cmd == "run":
            await run_scheduler()
        else:
            print("Команды: cookies, test, run")
    else:
        print("Threads Bot")
        print("Команды:")
        print("  python bot.py cookies  - извлечь куки из Chrome")
        print("  python bot.py test     - тест генерации поста")
        print("  python bot.py run      - запустить автопостинг")


if __name__ == "__main__":
    asyncio.run(main())
