# LAB 8 — запуск

Команды выполняются в PowerShell из корня репозитория. Требуется Python 3.13+.
Для контейнеров нужен запущенный Docker Desktop с Linux engine.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
powershell -ExecutionPolicy Bypass -File scripts/run-site.ps1 start
```

Откройте http://127.0.0.1:4281. Учебный вход: `admin` / `password`. Стенды LAB 4, 5 и 8 запускайте по одному.

Проверка и сканирование:

```powershell
.venv/Scripts/python.exe lab8/verify.py
powershell -ExecutionPolicy Bypass -File scripts/scan-site.ps1
.venv/Scripts/python.exe scripts/test.py
```

Результаты сохраняются в `artifacts/labs4-8`. Остановка с сохранением базы данных:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run-site.ps1 stop
```
