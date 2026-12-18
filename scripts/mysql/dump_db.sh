#!/bin/bash

set -euo pipefail

echo "=== DEBUG ==="
echo "USER=$(id -un) UID=$(id -u)"
echo "PATH=$PATH"
echo "DOCKER_HOST=${DOCKER_HOST:-<не задан>}"
echo "DOCKER_CONTEXT=${DOCKER_CONTEXT:-<не задан>}"
command -v docker || echo "docker НЕ найден в PATH"
ls -l /var/run/docker.sock 2>&1 || true
docker ps --format '{{.Names}}' 2>&1 || echo "docker ps вернул ошибку"
echo "============="

# ---------- Значения по умолчанию ----------
CONTAINER_NAME="mariadb"
DB_HOST="127.0.0.1"
DB_PORT="33006"
DB_USER="root"
DB_PASS=""
DB_NAME=""
BACKUP_DIR="/backup/mysql"
RETENTION_DAYS=7
ENV_FILE=""
USE_DOCKER_EXEC=false
DUMP_MODE="db"        # db | all

# ---------- Парсинг аргументов ----------
usage() {
    cat <<EOF
Использование: $(basename "$0") [ОПЦИИ]

Опции:
  --env PATH            Путь до .env файла с параметрами
  --container NAME      Имя docker-контейнера (по умолчанию: ${CONTAINER_NAME})
  --host HOST           Хост БД (по умолчанию: ${DB_HOST})
  --port PORT           Порт БД на хосте (по умолчанию: ${DB_PORT})
  -u, --user USER       Пользователь БД (по умолчанию: ${DB_USER})
  -p, --password PASS   Пароль БД
  -d, --database NAME   Имя базы данных
  --all-databases       Дамп всех баз данных
  --backup-dir DIR      Каталог для дампов (по умолчанию: ${BACKUP_DIR})
  --retention DAYS      Хранить дампы N дней (по умолчанию: ${RETENTION_DAYS})
  --docker-exec         Использовать docker exec (mysqldump внутри контейнера)
  -h, --help            Показать эту справку

Примеры:
  $(basename "$0") --container mariadb --port 33006 -u root -p secret -d mydb
  $(basename "$0") --env /etc/dump_db.env
  $(basename "$0") --env .env -d other_db --backup-dir /var/backups

Формат .env файла (KEY=VALUE):
  CONTAINER_NAME=mariadb
  DB_HOST=127.0.0.1
  DB_PORT=33006
  DB_USER=root
  DB_PASS=secret
  DB_NAME=mydb
  BACKUP_DIR=/backup/mysql
  RETENTION_DAYS=7
  USE_DOCKER_EXEC=false
EOF
}

# Переменные, пришедшие из CLI (чтобы .env их не перезаписывал)
CLI_ARGS_SET=()

load_env_file() {
    local file="$1"
    if [[ ! -f "$file" ]]; then
        echo "ОШИБКА: .env файл не найден: $file" >&2
        exit 1
    fi
    # Читаем построчно, игнорируя комментарии и пустые строки
    while IFS='=' read -r key value || [[ -n "$key" ]]; do
        # пропускаем пустые строки и комментарии
        [[ -z "$key" || "$key" =~ ^[[:space:]]*# ]] && continue
        # убираем пробелы вокруг ключа
        key="$(echo "$key" | xargs)"
        # убираем кавычки вокруг значения
        value="${value%\"}"; value="${value#\"}"
        value="${value%\'}"; value="${value#\'}"

        # не перезаписываем значения, заданные через CLI
        if [[ " ${CLI_ARGS_SET[*]:-} " == *" $key "* ]]; then
            continue
        fi

        case "$key" in
            CONTAINER_NAME) CONTAINER_NAME="$value" ;;
            DB_HOST)  DB_HOST="$value" ;;
            DB_PORT)  DB_PORT="$value" ;;
            DB_USER)  DB_USER="$value" ;;
            DB_PASS)  DB_PASS="$value" ;;
            DB_NAME)  DB_NAME="$value" ;;
            MYSQL_HOST) DB_HOST="$value" ;;
            MYSQL_PORT) DB_PORT="$value" ;;
            MYSQL_USER) DB_USER="$value" ;;
            MYSQL_PASS) DB_PASS="$value" ;;
            MYSQL_PASSWORD) DB_PASS="$value" ;;
            MYSQL_NAME) DB_NAME="$value" ;;
            BACKUP_DIR) BACKUP_DIR="$value" ;;
            RETENTION_DAYS) RETENTION_DAYS="$value" ;;
            USE_DOCKER_EXEC)  USE_DOCKER_EXEC="$value" ;;
            *) ;;
        esac
    done < "$file"
}

# Первый проход — ищем только --env и собираем остальные аргументы
# Сначала парсим всё в массив, чтобы .env применился до проверки обязательных
# параметров, но CLI имеет приоритет.
TMP_ARGS=()
ENV_FILE=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --env)
            [[ -z "${2:-}" ]] && { echo "ОШИБКА: --env требует путь" >&2; exit 1; }
            ENV_FILE="$2"
            shift 2
            ;;
        *)
            TMP_ARGS+=("$1")
            shift
            ;;
    esac
done

# Загружаем .env (если задан) — значения станут дефолтами
if [[ -n "$ENV_FILE" ]]; then
    load_env_file "$ENV_FILE"
fi

# Второй проход — парсим остальные CLI аргументы (они перекрывают .env)
set -- "${TMP_ARGS[@]}"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --container)
            CONTAINER_NAME="$2"; CLI_ARGS_SET+=("CONTAINER_NAME"); shift 2 ;;
        --host)
            DB_HOST="$2"; CLI_ARGS_SET+=("DB_HOST"); shift 2 ;;
        --port)
            DB_PORT="$2"; CLI_ARGS_SET+=("DB_PORT"); shift 2 ;;
        -u|--user)
            DB_USER="$2"; CLI_ARGS_SET+=("DB_USER"); shift 2 ;;
        -p|--password)
            DB_PASS="$2"; CLI_ARGS_SET+=("DB_PASS"); shift 2 ;;
        -d|--database)
            DB_NAME="$2"; CLI_ARGS_SET+=("DB_NAME"); shift 2 ;;
        --all-databases)
            DUMP_MODE="all"; shift ;;
        --backup-dir)
            BACKUP_DIR="$2"; CLI_ARGS_SET+=("BACKUP_DIR"); shift 2 ;;
        --retention)
            RETENTION_DAYS="$2"; CLI_ARGS_SET+=("RETENTION_DAYS"); shift 2 ;;
        --docker-exec)
            USE_DOCKER_EXEC=true; shift ;;
        -h|--help)
            usage; exit 0 ;;
        *)
            echo "ОШИБКА: неизвестный аргумент: $1" >&2
            echo "Запустите с --help для справки." >&2
            exit 1
            ;;
    esac
done

# ---------- ВАЛИДАЦИЯ ----------
if [[ -z "$DB_PASS" ]]; then
    echo "ОШИБКА: не задан пароль (--password или DB_PASS в .env)" >&2
    exit 1
fi

if [[ "$DUMP_MODE" == "db" && -z "$DB_NAME" ]]; then
    echo "ОШИБКА: не задано имя базы (--database / DB_NAME) или --all-databases" >&2
    exit 1
fi

# ---------- ПОДГОТОВКА ----------
DATE=$(date +"%Y-%m-%d_%H-%M-%S")
if [[ "$DUMP_MODE" == "all" ]]; then
    FILENAME="all_databases_${DATE}.sql.gz"
    TARGET_DB="--all-databases"
else
    FILENAME="${DB_NAME}_${DATE}.sql.gz"
    TARGET_DB="${DB_NAME}"
fi

FILEPATH="${BACKUP_DIR}/${FILENAME}"
mkdir -p "${BACKUP_DIR}"

# ---------- ПРОВЕРКА КОНТЕЙНЕРА ----------
if [[ "$USE_DOCKER_EXEC" == "true" ]]; then
    echo "DEBUG: CONTAINER_NAME='${CONTAINER_NAME}'"
    docker ps --format '{{.Names}}'
    if ! docker inspect -f '{{.State.Running}}' "${CONTAINER_NAME}" 2>/dev/null | grep -qx 'true'; then
        echo "ОШИБКА: контейнер '${CONTAINER_NAME}' не запущен!" >&2
        exit 1
    fi
fi

# ---------- ДАМП ----------
echo "[$(date '+%F %T')] Начало дампа: ${TARGET_DB}"

DUMP_OPTS=(
    --single-transaction
    --quick
    --lock-tables=false
    --routines
    --triggers
    --events
    --default-character-set=utf8mb4
)

if [[ "$USE_DOCKER_EXEC" == "true" ]]; then
    # mysqldump внутри контейнера
    docker exec -i "${CONTAINER_NAME}" \
        mysqldump -u"${DB_USER}" -p"${DB_PASS}" \
        "${DUMP_OPTS[@]}" \
        ${TARGET_DB} | gzip > "${FILEPATH}"
else
    # mysqldump с хоста через порт
    mysqldump \
        -h "${DB_HOST}" \
        -P "${DB_PORT}" \
        -u "${DB_USER}" \
        -p"${DB_PASS}" \
        "${DUMP_OPTS[@]}" \
        ${TARGET_DB} | gzip > "${FILEPATH}"
fi

# Проверка целостности архива
if ! gzip -t "${FILEPATH}" 2>/dev/null; then
    echo "ОШИБКА: архив повреждён: ${FILEPATH}" >&2
    exit 1
fi

echo "[$(date '+%F %T')] Дамп сохранён: ${FILEPATH} ($(du -h "${FILEPATH}" | cut -f1))"

# ---------- РОТАЦИЯ ----------
if [[ "${RETENTION_DAYS}" =~ ^[0-9]+$ ]] && [[ "${RETENTION_DAYS}" -gt 0 ]]; then
    find "${BACKUP_DIR}" -type f -name "*.sql.gz" -mtime +"${RETENTION_DAYS}" -delete
    echo "[$(date '+%F %T')] Удалены дампы старше ${RETENTION_DAYS} дн."
fi

echo "[$(date '+%F %T')] Готово."