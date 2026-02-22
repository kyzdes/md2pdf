# md2pdf

Минималистичный self-hosted конвертер документов: MD, Word (DOCX) и PDF.

![Stack](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white)
![Stack](https://img.shields.io/badge/WeasyPrint-blue?style=flat)
![Stack](https://img.shields.io/badge/PyMuPDF-green?style=flat)
![Stack](https://img.shields.io/badge/Docker-2496ED?style=flat&logo=docker&logoColor=white)

## Возможности

- **MD → PDF** — Markdown в красивый PDF с типографикой
- **DOCX → PDF** — Word-документы в PDF
- **PDF → DOCX** — PDF в редактируемый Word
- **PDF → MD** — PDF в Markdown с распознаванием заголовков
- Drag-and-drop загрузка файлов
- Пакетная конвертация нескольких файлов
- Поддержка кириллицы из коробки
- Одностраничный UI, один контейнер

## Быстрый старт

```bash
docker compose up -d --build
# Открыть → http://localhost:3000
```

## Деплой через Dokploy

### Вариант 1 — из Git-репозитория

1. Залить проект в GitHub/GitLab
2. В Dokploy: **Create Project → Application → Docker (из Git)**
3. Указать репозиторий и ветку
4. Build Path: `/` (корень)
5. Порт: `3000`
6. Нажать **Deploy**

### Вариант 2 — из docker-compose

1. В Dokploy: **Create Project → Compose**
2. Вставить содержимое `docker-compose.yml`
3. В настройках добавить домен или использовать порт
4. Deploy

### Настройка домена

В Dokploy после деплоя:

1. Перейти во вкладку **Domains**
2. Добавить домен, например `pdf.example.com`
3. Dokploy автоматически настроит Traefik + Let's Encrypt

## API

| Endpoint | Метод | Параметры | Описание |
|----------|-------|-----------|----------|
| `/convert?to=pdf` | POST | `file` (.md или .docx) | Конвертация в PDF |
| `/convert?to=docx` | POST | `file` (.pdf) | Конвертация PDF в Word |
| `/convert?to=md` | POST | `file` (.pdf) | Конвертация PDF в Markdown |
| `/health` | GET | — | Health check |

## Структура

```
md2pdf/
├── app.py              # FastAPI + фронтенд (всё в одном файле)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .dockerignore
```

## Зависимости

- **WeasyPrint** — рендеринг HTML → PDF
- **mammoth** — конвертация DOCX → HTML
- **PyMuPDF** — чтение и извлечение данных из PDF
- **python-docx** — создание DOCX-файлов
- **markdown** — парсинг Markdown

## Кастомизация стилей PDF

CSS для PDF находится в переменной `CSS` в начале `app.py`. Можно менять шрифты, цвета, отступы — всё стандартный CSS для print.

## Health check

```
GET /health → {"status": "ok"}
```
