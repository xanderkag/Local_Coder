# LocalBrain Server Prototype

Минимальный локальный сервер-оркестратор поверх Ollama. Это не финальная архитектура,
а проверяемый MVP: роутинг по простым правилам, вызов локальной модели и журнал запусков в SQLite.

## Запуск

```bash
cd ~/Desktop/ЛокалБрейн/localbrain_server
python3 -m localbrain.server
```

По умолчанию сервер слушает `http://127.0.0.1:8787`, Ollama ожидается на
`http://localhost:11434`.

## Проверка

```bash
curl http://127.0.0.1:8787/health
curl http://127.0.0.1:8787/models
```

Проверить только решение роутера:

```bash
curl -s http://127.0.0.1:8787/route \
  -H 'Content-Type: application/json' \
  -d '{"input":"переименуй функцию add в sum","file_count":1,"estimated_diff_lines":8}'
```

Проверить workspace-сигналы:

```bash
curl -s http://127.0.0.1:8787/workspace/inspect \
  -H 'Content-Type: application/json' \
  -d '{"workspace":"../sandbox"}'
```

Передать workspace прямо в роутер:

```bash
curl -s http://127.0.0.1:8787/route \
  -H 'Content-Type: application/json' \
  -d '{"input":"посмотри, насколько задача большая","workspace":"../sandbox"}'
```

Спросить локальную модель:

```bash
curl -s http://127.0.0.1:8787/task \
  -H 'Content-Type: application/json' \
  -d '{"input":"Предложи маленький план проверки этого локального сервера"}'
```

Спросить локальную модель с контекстом workspace:

```bash
curl -s http://127.0.0.1:8787/task \
  -H 'Content-Type: application/json' \
  -d '{"input":"Что тут лучше сделать следующим маленьким шагом?","workspace":"../sandbox"}'
```

Попросить agent-harness предложить план и diff без применения:

```bash
curl -s http://127.0.0.1:8787/agent/propose \
  -H 'Content-Type: application/json' \
  -d '{
    "workspace":"../sandbox",
    "model":"qwen3-coder:30b",
    "task":"Добавь историю последних вычислений в веб-калькулятор"
  }'
```

Применить diff после ручной проверки:

```bash
curl -s http://127.0.0.1:8787/agent/apply \
  -H 'Content-Type: application/json' \
  -d '{"workspace":"../sandbox","diff":"--- app.js\n+++ app.js\n..."}'
```

Посмотреть журнал:

```bash
curl http://127.0.0.1:8787/runs
```

## Настройки

Переменные окружения:

- `LOCALBRAIN_HOST` — хост, по умолчанию `127.0.0.1`.
- `LOCALBRAIN_PORT` — порт, по умолчанию `8787`.
- `OLLAMA_URL` — адрес Ollama, по умолчанию `http://localhost:11434`.
- `LOCALBRAIN_MODEL` — основная модель, по умолчанию `qwen2.5-coder:14b`.
- `LOCALBRAIN_WEAK_MODEL` — слабая модель, по умолчанию `qwen2.5-coder:7b`.
- `LOCALBRAIN_DB` — путь к SQLite-файлу, по умолчанию `localbrain.sqlite3`.
