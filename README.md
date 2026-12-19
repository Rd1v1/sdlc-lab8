# ЛР 8. Безопасность Docker-контейнеров

Сайт заметок на Flask хранит записи в PostgreSQL. Стенд позволяет проверить, как изоляция сети, права пользователя и том данных влияют на работу приложения. Актуальная версия находится в [labs4-8/lab8](labs4-8/lab8). Корневые каталоги `lab4`, `lab8` и `scripts` содержат ранний вариант работы. Все команды ниже относятся к сайту заметок.

[Отчёт и матрица проверок](REPORT.md) · [Скриншоты по этапам](evidence/screenshots/README.md) · [Ответы на 22 вопроса](ANSWERS.md) · [Задание](https://sdlc.yonote.ru/share/SDLC_Lab_8)

## Запуск с чистого клона

Понадобятся PowerShell, Python 3.13 или 3.14 и Docker Desktop с Linux-контейнерами и Compose. Первый запуск скачивает пакеты и образы. Выполните из корня репозитория.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s labs4-8/lab8 -v
powershell -NoProfile -ExecutionPolicy Bypass -File labs4-8/lab8/setup.ps1
```

Откройте [сайт](http://127.0.0.1:18088/) и добавьте заметку. Маршрут [/health](http://127.0.0.1:18088/health) возвращает `{"status":"ok"}` после успешного чтения таблицы. Сайт доступен любому пользователю этого ПК, который может подключиться к локальному порту.

## Проверка

```powershell
docker compose -f labs4-8/lab8/compose.yml ps
powershell -NoProfile -ExecutionPolicy Bypass -File labs4-8/lab8/verify.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File labs4-8/lab8/scan.ps1
```

`verify.ps1` проверяет работающие контейнеры, отправляет тестовую заметку и пересоздаёт контейнер PostgreSQL. Во время проверки БД кратковременно недоступна. Сценарий завершится с ошибкой, если ID контейнера не изменился или заметка исчезла.

`scan.ps1` сверяет установленные пакеты в двух образах с базой Trivy и проверяет оба Dockerfile. Локальные отчёты попадут в `artifacts/after`. Для повторного сравнения с уже скачанной базой добавьте `-Offline`. Публикуемая сводка содержит версии, контрольные суммы, номера и уровни находок. Файлы паролей остаются в `labs4-8/lab8/.secrets`. Сохраните их для повторного подключения к существующему тому.

## Повторный прогон и остановка

По умолчанию используется проект `sdlc8-audit`. Для параллельного прогона из отдельного чистого клона задайте в его окне PowerShell уникальные имя и свободный порт **до запуска** команд выше.

```powershell
$env:COMPOSE_PROJECT_NAME = "sdlc8-clean"
$env:LAB8_PORT = "18089"
```

Команда остановки для выбранного проекта сохраняет том PostgreSQL.

```powershell
docker compose -f labs4-8/lab8/compose.yml down
```
