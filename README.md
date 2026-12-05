# LAB 8 — безопасность Docker-контейнеров

Стенд запускает сайт заметок и PostgreSQL в Docker Compose. Веб-интерфейс доступен локально по адресу [127.0.0.1:8088](http://127.0.0.1:8088/). PostgreSQL находится во внутренней сети Compose и хранит данные в именованном томе.

Для запуска нужен Docker Desktop с Linux Engine. Выполните команды в PowerShell из корня репозитория.

```powershell
powershell -ExecutionPolicy Bypass -File labs4-8/lab8/setup.ps1
powershell -ExecutionPolicy Bypass -File labs4-8/lab8/verify.ps1
```

[Описание стенда, команды остановки и отчёты проверки](labs4-8/lab8/README.md)
