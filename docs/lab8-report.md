# LAB 8 — сайт, хранение, сеть и безопасность контейнеров

Ермилов, БСБО-01-23. Проверено 26.09.2026.
Условие: https://sdlc.yonote.ru/share/SDLC_Lab_8.

## Стенд и последовательность

1. Docker Desktop уже установлен; сторонние библиотеки в ОС не устанавливались.
2. `scripts/run-labs.ps1 start` собирает `lab8/Dockerfile` и запускает compose.
3. nginx принимает только `127.0.0.1:4281`, отправляет запросы в Python-приложение
   по внутренней сети backend. Порт приложения не опубликован. Frontend-сеть
   нужна Docker Desktop для публикации порта; backend имеет internal=true.
4. Приложение LAB4/5 предоставляет HTML-сайт и поиск объектов в SQLite. БД —
   полноценный SQLite-файл, не отдельный DB-server. Условие не требует отдельного
   сервиса СУБД. bind-mount `.state/site:/data` хранит БД вне слоя контейнера.
5. `lab8/verify.py` записывает уникальную строку №99 в БД, получает её по HTTP,
   пересоздаёт оба контейнера и повторно получает ту же строку. Проверка пройдена.
6. `scripts/scan-labs.ps1` сканирует сохранённый образ и export файловой системы
   работающего контейнера, затем Dockerfile. Сканеру не передаётся Docker socket.

## Изоляция

Оба контейнера запускаются с числовым non-root UID, read_only rootfs,
cap_drop ALL, no-new-privileges, лимитами памяти/CPU/PID и tmpfs /tmp.
Только /data приложения сохраняет записи; конфиг nginx смонтирован read-only.
Секреты и данные лежат в игнорируемой `.state`, не попадают в build context.
Пароль `password` намеренно синтетический для сравнения с DVWA; реальные пароли
не следует использовать с заданным GET-интерфейсом.

Runtime audit (`lab8/verify.py`) проверил по 10 условий у app и proxy.
Это собственный ограниченный аудит Docker inspect, не полный CIS benchmark.
Trivy config нашёл один Dockerfile и не выдал провальных проверок; compose
не был интерпретирован как полный runtime audit, поэтому он проверен отдельно.

## Результаты Trivy 0.69.3

Версия закреплена digest; 0.69.3 указана разработчиком как безопасная относительно
[инцидента цепочки поставки марта 2026](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23).
Это не утверждение, что сам сканер не имеет других дефектов. База обновлена при
запуске 26.09.2026; повторный scan позднее может дать другие результаты.

| Severity | Исходный образ | Финальный образ | Файловая система контейнера |
| --- | ---: | ---: | ---: |
| CRITICAL | 0 | 0 | 0 |
| HIGH | 46 | 44 | 44 |
| MEDIUM | 54 | 53 | 53 |
| LOW | 57 | 57 | 57 |
| UNKNOWN | 2 | 2 | 2 |

Это количество записей package/CVE, а не уникальных CVE. Один CVE встречается
в нескольких пакетах. Удаление ненужных runtime pip/ensurepip устранило находки
в msgpack/setuptools: 2 HIGH и 1 MEDIUM. Приложение работает на стандартной
библиотеке и не требует установки пакетов в запущенном контейнере.

Оставшиеся HIGH относятся к Debian-пакетам (в частности util-linux, ncurses,
systemd-библиотеки, perl-base); поле FixedVersion пусто. Это не означает, что
исправлений никогда нет: значит, используемая база сканера не дала версии.
Нужно обновлять закреплённый digest после выхода исправлений, пересобирать и
повторять regression/scan. Отсутствие systemd-daemon и drop capabilities снижают
доступность части путей, но не доказывают неэксплуатируемость каждой находки.
Полный CVE-by-CVE exploitability audit не заявляется.

Контейнеризация использует namespaces/cgroups и общий kernel хоста; это не VM.
read_only не защищает writable БД, volume не является резервной копией, internal
network не заменяет авторизацию. Docker daemon не выдаётся приложению.

## Скриншоты и первичные доказательства

Реальная страница объекта после пересоздания:

![SQLite persistence](evidence/labs4-8/site-persistence.png)

Представление реальных JSON-отчётов (не имитация интерфейса Trivy):

![Container results](evidence/labs4-8/container-scan.png)

`docs/evidence/labs4-8/`: trivy-image.json, trivy-container.json, trivy-config.json,
lab8-verify.json, summary.json. Полные tar-экспорты и кэш — в игнорируемых artifacts/.cache.

```
powershell -ExecutionPolicy Bypass -File scripts/run-labs.ps1 start
powershell -ExecutionPolicy Bypass -File scripts/scan-labs.ps1
powershell -ExecutionPolicy Bypass -File scripts/run-labs.ps1 stop
```

Остановка сохраняет данные. Намеренно уязвимый DVWA используется только на loopback;
он не относится к защищённому образу и не объявляется исправленным.
