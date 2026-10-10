# LAB 8 — самостоятельный репозиторий

## Стек

Docker Compose/BuildKit, nginx-unprivileged (digest pinned), Python3.13 standard
library, SQLite. Приложение использует код LAB4/5; сторонних runtime Python-пакетов
нет, pip/ensurepip удалены из образа. Анализатор — Trivy0.69.3 с закреплённым digest;
runtime audit — Python + Docker inspect. Образы/кэш используют существующий Docker,
файлы БД и конфигурация — проектную игнорируемую .state.

## Запуск

Все команды из корня этого репозитория. Python3.13+, Docker Desktop/Linux engine там, где вызывается Docker. Проектные зависимости не устанавливаются глобально.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
.venv/Scripts/python.exe scripts/test.py
powershell -ExecutionPolicy Bypass -File scripts/run-site.ps1 start
.venv/Scripts/python.exe lab8/verify.py
powershell -ExecutionPolicy Bypass -File scripts/scan-site.ps1
powershell -ExecutionPolicy Bypass -File scripts/run-site.ps1 stop
```

Общий модуль защищённого сайта из LAB4 включён локально. Другие репозитории не требуются. Сайт localhost4281; compose uses fixed lab container names.

## Объяснение кода

`Dockerfile` копирует только shared protected module, удаляет ненужный installer,
получает доступные security-обновления Debian внутри build-контейнера,
задаёт UID10001, HTTP healthcheck и запуск Handler на8000. `compose.yaml`
добавляет nginx UID101 с опубликованным loopback4281; порт приложения не открыт.
nginx.conf проксирует запрос по Docker DNS `app:8000`, отключает access log,
направляет временные файлы в tmpfs. Backend internal=true; frontend необходим
для публикации прокси-порта на Docker Desktop.

БД `/data/site.sqlite3` содержит users/attempts/objects и сохранена в
`.state/site`. Это отдельное persistent хранилище SQLite, не отдельный процесс
SQL-сервера. Read-only root не мешает писать /data. Оба процесса имеют drop ALL,
no-new-privileges, memory/CPU/PID limits и tmpfs /tmp; Docker socket отсутствует.

`verify.py` читает состояние контейнеров: UID, running, rootfs, privileged,
capabilities, security options, ресурсы, точные port bindings, host namespaces,
mount и backend. Затем проверяет internal network и persistence. Это ограниченный
собственный audit, а не полный CIS benchmark.

`scan-site.ps1` сохраняет image tar и export фактического container rootfs,
запускает Trivy image/rootfs/config, сохраняет JSON. Export не включает содержимое
bind-mounted БД. Сканер получает только экспорт/кэш и не получает Docker socket.
Config scan Dockerfile дополнен runtime audit Compose: один не заменяет другой.

## Материалы и ограничения

- [lab8-report.md](docs/lab8-report.md)

Исходный README лабораторной: [lab8/README.md](lab8/README.md). Он сохранён как историческая документация монорепозитория; актуальные самостоятельные команды приведены выше. Evidence относится к исходному аудиту 10.10.2026 и не выдаётся за новый запуск этого репозитория. Свежая проверка разделения — VALIDATION.md.

Уязвимые упражнения/сканеры используются только в собственном loopback-стенде. Не запускать несколько копий Docker-стенда одновременно: порты и имена сервисов фиксированы.
