# hedgedcurl.py

import argparse
import aiohttp
import asyncio
from aiohttp.resolver import AsyncResolver
import sys


class CustomTimeoutError(Exception):
    """Кастомное исключение для таймаутов."""

    def __init__(self, code=228, message="timeout"):
        self.code = code
        super().__init__(f"Code {code}: {message}")

parser = argparse.ArgumentParser()
parser.add_argument("files", nargs="+")
parser.add_argument("-t", "--timeout", type=int, help="секунды общего таймаута")
args = parser.parse_args()

items = args.files
# print("Обрабатываю запросы:", items)


async def fetch(n, session, url):
    # print(f"Запрос {n} -> {url} ...")
    try:
        # здесь уже используется общий таймаут из сессии
        async with session.get(url) as response:
            # Получаем статус-код
            status_code = response.status
            # Получаем заголовки
            headers = response.headers
            # Получаем тело ответа
            body = await response.text()

            # Выводим информацию
            print(f"HTTP Статус: {status_code}")
            print(f"Заголовки: {headers}")
            print(
                f"Тело ответа:\n{body[:]}"
            )  # выводим первые 500 символов тела для примера
            return url
    except asyncio.CancelledError:
        # отмена — нормальная ситуация, просто выйти
        # print(f"Запрос {n} отменён: {url}")
        raise
    except asyncio.TimeoutError as e:
        # print('Ошибка 228')
        raise CustomTimeoutError()
    except Exception as e:
        print(f"Запрос {n} ошибка: {url} -> {e}")
        raise


async def main():
    resolver = AsyncResolver()
    connector = aiohttp.TCPConnector(
        resolver=resolver, force_close=True, enable_cleanup_closed=True
    )

    # Если передали -t, используем как общий таймаут (total), иначе дефолт
    default_timeout = 15
    timeout = (
        aiohttp.ClientTimeout(total=args.timeout)
        if args.timeout is not None
        else aiohttp.ClientTimeout(default_timeout)
    )

    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        tasks = [
            asyncio.create_task(fetch(i, session, url)) for i, url in enumerate(items)
        ]
        success = None

        # ждём, пока какая-то задача не завершится (успех или ошибка)
        while tasks:
            done, pending = await asyncio.wait(
                tasks, return_when=asyncio.FIRST_COMPLETED
            )
            for d in done:
                try:
                    res = d.result()
                    # успех — отменяем все ожидающие и выходим
                    success = res
                    break
                except CustomTimeoutError:
                    for p in pending:
                        p.cancel()
                    await asyncio.gather(*pending, return_exceptions=True)
                    sys.exit(228)
                except Exception as e:
                    # завершилась с ошибкой — просто игнорируем и продолжаем ждать
                    continue

            if success:
                # отменяем оставшиеся
                for p in pending:
                    p.cancel()
                # # даём время на корректную отмену и собираем исключения
                await asyncio.gather(*pending, return_exceptions=True)
                print("Success:", success)
                print("HWDJJDEWW DJEWIDWBED WIKD WD W")
                return

            # если достигли сюда и нет pending — значит все задачи завершились с ошибками
            if not pending:
                print("Ни один запрос не удался.")
                sys.exit(1)

            # иначе продолжим цикл с оставшимися задачами
            tasks = list(pending)


asyncio.run(main())
