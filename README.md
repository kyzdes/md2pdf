# md2pdf

Минималистичный self-hosted конвертер Markdown → PDF с красивой типографикой.

![Stack](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white)
![Stack](https://img.shields.io/badge/WeasyPrint-blue?style=flat)
![Stack](https://img.shields.io/badge/Docker-2496ED?style=flat&logo=docker&logoColor=white)

## Возможности

- Drag-and-drop загрузка `.md` файлов
- Пакетная конвертация нескольких файлов
- Красивая типографика: заголовки, таблицы, блоки кода, цитаты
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

## Структура

```
md2pdf/
├── app.py              # FastAPI + фронтенд (всё в одном файле)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .dockerignore
```

## Кастомизация стилей PDF

CSS для PDF находится в переменной `CSS` в начале `app.py`. Можно менять шрифты, цвета, отступы — всё стандартный CSS для print.

## Health check

```
GET /health → {"status": "ok"}
```
