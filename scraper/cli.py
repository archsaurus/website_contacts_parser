import argparse

from config import ScraperConfig


def parse() -> ScraperConfig:
    """Задайте список аргументов командной строки,
        возвращает контейнер именованных аргументов.
    """
    parser = argparse.ArgumentParser(
        description="Асинхронный веб‑краулер для поиска e‑mail и телефонов"
    )

    arguments = [
        {
            'name': ('--url', '-u'),
            'kwargs': {
                'dest': 'url',
                'type': str,
                'required': True,
                'help': 'Ссылка на корень сайта'
            }
        },
        {
            'name': ('--timeout', '-t'),
            'kwargs': {
                'dest': 'request_timeout',
                'type': float,
                'default': 15.0,
                'help': 'Максимальное время ожидания ответа'
            }
        },
        {
            'name': ('--depth', '-d'),
            'kwargs': {
                'dest': 'depth',
                'type': int,
                'default': 4,
                'help': 'Максимальное число переходов по ссылкам от корня'
            }
        },
        {
            'name': ('--max-workers', '-w'),
            'kwargs': {
                'dest': 'max_workers',
                'type': int,
                'default': 10,
                'help':
                    'Максимальное число параллельно выполняемых запросов'
            }
        },
        {
            'name': ('--user-agent', '-U'),
            'kwargs': {
                'dest': 'user_agent',
                'type': str,
                'default': 'ContactScraper/1.0',
                'help': 'Информация о клиентском приложении'
            }
        },
        {
            'name': ('--save-binary', '-B'),
            'kwargs': {
                'dest': 'save_binary',
                'action': 'store_true',
                'help': 'Сохранять полученные бинарные файлы'
            }
        },
        {
            'name': ('--output-pretty', '-p'),
            'kwargs': {
                'dest': 'output_pretty',
                'action': 'store_false',
                'help': 'Вывести результат выполнения на консоль'
            }
        },
        {
            'name': ('--retry-count', '-c'),
            'kwargs': {
                'dest': 'retry_count',
                'type': int,
                'default': 4,
                'help': 'Количество попыток повторонго соединения'
            }
        },
        {
            'name': ('--retry-backoff', '-b'),
            'kwargs': {
                'dest': 'retry_backoff',
                'type': float,
                'default': 1.5,
                'help': 'Множетель времени повторного подключения.'
                        'Если соединение не удаётся установить '
                        'после n-й попытки, на n+1 попытку даётся '
                        'в указанное число раз больше времени '
                        'на ожидания ответа.'
            }
        },
        {
            'name': ('--output-file', '-o'),
            'kwargs': {
                'dest': 'output_file',
                'type': str,
                'required': False,
                'help': 'Путь к целевому файлу'
            }
        },
    ]

    for arg in arguments:
        parser.add_argument(*arg['name'], **arg['kwargs'])

    namespace = parser.parse_args()

    return ScraperConfig(
        url=namespace.url,
        request_timeout=namespace.request_timeout,
        depth=namespace.depth,
        workers_count=namespace.max_workers,
        user_agent=namespace.user_agent,
        save_binary=namespace.save_binary,
        output_pretty=namespace.output_pretty,
        output_file=namespace.output_file,
        retry_count=namespace.retry_count,
        retry_backoff=namespace.retry_backoff,
    )
