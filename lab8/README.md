# LAB 8 — контейнерный сайт и безопасность

## Стек

Docker Compose/BuildKit, nginx-unprivileged (digest pinned), Python3.13 standard
library, SQLite. Приложение использует код LAB4/5; сторонних runtime Python-пакетов
нет, pip/ensurepip удалены из образа. Анализатор — Trivy0.69.3 с закреплённым digest;
runtime audit — Python + Docker inspect. Образы/кэш используют существующий Docker,
файлы БД и конфигурация — проектную игнорируемую .state.

## Инструкция

Из корня, Docker Desktop Linux engine:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
powershell -ExecutionPolicy Bypass -File scripts/run-labs.ps1 start
.venv/Scripts/python.exe lab8/verify.py
powershell -ExecutionPolicy Bypass -File scripts/scan-labs.ps1
```

Сайт: http://127.0.0.1:4281; объект: `/vulnerabilities/sqli/?id=1`; auth:
`/vulnerabilities/brute/`. Синтетическая пара admin/password; GET сохранён по
условию LAB4, поэтому реальные секреты здесь не используются. Shared start
также запускает выделенный DVWA для сравнительных сканирований LAB5.
Перед первым Semgrep/sqlmap нужен `scripts/setup-lab-tools.ps1`.

Verify пишет уникальный объект99 через SQL, читает его HTTP, пересоздаёт сайт
и повторно читает то же значение. Это реальная проверка сохранности bind mount,
а не вывод из наличия volumes в YAML. Повторение заменяет только учебный объект99.
Остановка с сохранением БД: `scripts/run-labs.ps1 stop`.

## Как устроен код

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

`scan-labs.ps1` сохраняет image tar и export фактического container rootfs,
запускает Trivy image/rootfs/config, сохраняет JSON. Export не включает содержимое
bind-mounted БД. Сканер получает только экспорт/кэш и не получает Docker socket.
Config scan Dockerfile дополнен runtime audit Compose: один не заменяет другой.

## Результаты и ограничения

[Отчёт и снимки](../docs/lab8-report.md), [новый аудит](../docs/audit-2026-10-10.md).
В историческом запуске удаление pip/ensurepip убрало2 HIGH и1 MEDIUM; оставшиеся
системные CVE раскрыты в полном JSON. Новые результаты зависят от даты базы
Trivy и приведены отдельно, без пересчёта прежних чисел задним числом.

Нет требования объявить образ свободным от CVE: вывод должен объяснять severity,
пакет, FixedVersion, область применения и исправления. Отсутствие FixedVersion
в базе сканера не означает, что исправления никогда не появятся.
Namespaces/cgroups используют kernel хоста; контейнер не VM. Volume не backup,
internal network не авторизация, read-only root не защищает writable /data.
Сайт — локальный учебный стенд, а не production hosting.
