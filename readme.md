# Team Finder — вариант 2

Сервис для поиска команды в pet-проект. Владелец профиля добавляет и удаляет
навыки без перезагрузки страницы. Участников можно фильтровать по навыку.

## 1. Виртуальное окружение

Для запуска нужны Python 3.12, uv, Docker с Compose и системный шрифт
с кириллицей (см. раздел об аватарах). В корне проекта выполните

```bash
uv sync --frozen
```

Команда создаёт окружение `.venv` по `uv.lock`. Зависимости приложения
также перечислены в `requirements.txt`.

## 2. Создание `.env`

Если файла `.env` ещё нет, скопируйте пример. Не добавляйте `.env` в Git.

```bash
cp .env_example .env
```

Откройте `.env` и заполните параметры. Для `DJANGO_SECRET_KEY` сгенерируйте
отдельный ключ для каждого окружения и сохраните его в кавычках в `.env`.

```bash
uv run python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Для локальной разработки оставьте адреса из примера. На сервере задайте
`DJANGO_DEBUG=False` и перечислите хосты без схемы и порта, например
`DJANGO_ALLOWED_HOSTS=example.org,www.example.org`. Этот список заменяет локальные
адреса. Пустой список и отдельное значение `*` вызывают ошибку при запуске.
Перед публикацией выполните `uv run python manage.py check --deploy` и проверьте
[рекомендации Django](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).
Настройки HTTPS и защищённых cookies зависят от окружения развёртывания.


| Переменная            | Назначение                                                                                                                                                 |
|-----------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **DJANGO_SECRET_KEY** | Секретный ключ Django, используемый для подписи cookie и токенов. Можно сгенерировать при помощи `get_random_secret_key` из `django.core.management.utils` |
| **DJANGO_DEBUG**      | Режим отладки. Установите `True` во время разработки.                                                                                                      |
| **DJANGO_ALLOWED_HOSTS** | Допустимые хосты через запятую. По умолчанию `.localhost,127.0.0.1,[::1]`. |
| **POSTGRES_DB**       | Имя базы данных PostgreSQL, которую будет использовать Django.                                                                                             |
| **POSTGRES_USER**     | Имя пользователя PostgreSQL.                                                                                                                               |
| **POSTGRES_PASSWORD** | Пароль пользователя PostgreSQL.                                                                                                                            |
| **POSTGRES_HOST**     | Адрес сервера БД. В случае локальной разработки localhost.                                                                                                 |
| **POSTGRES_PORT**     | Порт подключения к БД (по умолчанию `5432`).                                                                                                               |
| **TASK_VERSION**      | Номер варианта вашего задания. Используется для определения набора HTML-шаблонов.                                                                          |

---

## 3. Запуск PostgreSQL

Для работы приложения **TeamFinder** используется база данных **PostgreSQL**.
По условию задания база данных должна запускаться в контейнере Docker.

В проекте уже есть пример файла `docker-compose.yml`. 
Используйте готовый или измените под свои нужды, а дальше запускайте:

```bash
docker compose up -d
```

`-d` значит `detach`, то есть контейнер продолжит работать в фоне. Чтобы его остановить, надо будет ввести

```bash
docker compose down
```

Если возникает ошибка "permission denied while trying to connect to the Docker daemon socket", то может потребоваться добавить `sudo` перед командой.

---

PostgreSQL доступен на `localhost:5436`. Внутри контейнера используется порт
`5432`. Если меняете внешний порт, обновите также `POSTGRES_PORT` в `.env`.
Данные хранятся в именованном томе `postgres_data`.

## 4. Запуск Django

После заполнения `.env` и запуска PostgreSQL выполните следующие команды из корня проекта.

```bash
uv run python manage.py migrate
uv run python manage.py seed_demo
uv run python manage.py runserver
```

Команда `seed_demo` необязательна. Она создаёт три демонстрационных профиля
без паролей, у каждого есть навык и открытый проект. Повторный запуск
пропускает уже занятые адреса. Для входа зарегистрируйте свой аккаунт.

Откройте [список проектов](http://localhost:8000/projects/list) или
[список участников](http://localhost:8000/users/list). Для варианта 2 укажите
`TASK_VERSION=2` в `.env`.

## 5. Проверки и администрирование

```bash
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test
```

Для тестов Django создаёт отдельную базу PostgreSQL. У пользователя базы
должно быть право создавать базы данных. Для входа в [админку](http://localhost:8000/admin/)
создайте администратора командой `uv run python manage.py createsuperuser`.

## Аватары пользователей

При создании пользователя без загруженного изображения приложение сохраняет PNG
размером 256×256 с первой буквой имени. Для кириллицы установите системный шрифт
DejaVu Sans Bold (в Debian и Ubuntu пакет `fonts-dejavu-core`), Liberation Sans Bold
или Arial Bold. Без этих шрифтов Pillow использует встроенный шрифт с ограниченным
набором символов. Процессу Django нужна возможность записи в `media/avatars/`.
