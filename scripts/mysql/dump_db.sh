#!/bin/bash

set -euo pipefail
shopt -s extglob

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
  --env PATH            Путь до .env файла (можно указывать несколько раз;
                        загружаются в порядке указания, каждый следующий
                        перекрывает предыдущий)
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

Приоритет значений (от меньшего к большему):
  1. Значения по умолчанию в скрипте
  2. .env файлы (в порядке указания --env)
  3. Аргументы командной строки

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
# Ключи, заданные через CLI — .env их не перезаписывает
declare -A CLI_KEYS=()

# Список .env файлов в порядке указания
ENV_FILES=()

load_env_file() {
    local file="$1"
    if [[ ! -f "$file" ]]; then
        echo "ОШИБКА: .env файл не найден: $file" >&2
        exit 1
    fi

    local lineno=0
    while IFS='=' read -r key value || [[ -n "$key" ]]; do
        lineno=$((lineno + 1))
        # пропускаем пустые строки и комментарии
        [[ -z "$key" || "$key" =~ ^[[:space:]]*# ]] && continue
        # убираем пробелы вокруг ключа
        key="$(echo "$key" | xargs)"
        # убираем пробелы в начале значения и кавычки
        value="${value#"${value%%[![:space:]]*}"}"
        if [[ "$value" =~ ^\".*\"$ ]]; then
            value="${value:1:${#value}-2}"
        elif [[ "$value" =~ ^\'.*\'$ ]]; then
            value="${value:1:${#value}-2}"
        fi

        # CLI имеет наивысший приоритет
        if [[ -n "${CLI_KEYS[$key]:-}" ]]; then
            continue
        fi

        case "$key" in
            CONTAINER_NAME)                       CONTAINER_NAME="$value" ;;
            @(DB|MYSQL|MARIADB)_HOST)             DB_HOST="$value" ;;
            @(DB|MYSQL|MARIADB)_PORT)             DB_PORT="$value" ;;
            @(DB|MYSQL|MARIADB)_USER)             DB_USER="$value" ;;
            @(DB|MYSQL|MARIADB)_@(PASS|PASSWORD)) DB_PASS="$value" ;;
            @(DB|MYSQL|MARIADB)_@(NAME|DATABASE)) DB_NAME="$value" ;;
            BACKUP_DIR)                           BACKUP_DIR="$value" ;;
            RETENTION_DAYS)                       RETENTION_DAYS="$value" ;;
            USE_DOCKER_EXEC)                      USE_DOCKER_EXEC="$value" ;;
            *) ;;
        esac
    done < "$file"
}

# ---------- ПЕРВЫЙ ПРОХОД: собираем --env и остальные аргументы ----------
# Это нужно, чтобы:
#   a) загрузить .env до разбора CLI (но CLI всё равно имеет приоритет)
#   b) явно зафиксировать, какие ключи заданы через CLI
TMP_ARGS=()
while [[ $# -gt 0 ]]; do
    case "$1" in
        --env)
            [[ -z "${2:-}" ]] && { echo "ОШИБКА: --env требует путь" >&2; exit 1; }
            ENV_FILES+=("$2")
            shift 2
            ;;
        --container)   CLI_KEYS[CONTAINER_NAME]=1;  TMP_ARGS+=("$1" "$2"); shift 2 ;;
        --host)        CLI_KEYS[DB_HOST]=1;         TMP_ARGS+=("$1" "$2"); shift 2 ;;
        --port)        CLI_KEYS[DB_PORT]=1;         TMP_ARGS+=("$1" "$2"); shift 2 ;;
        -u|--user)     CLI_KEYS[DB_USER]=1;         TMP_ARGS+=("$1" "$2"); shift 2 ;;
        -p|--password) CLI_KEYS[DB_PASS]=1;         TMP_ARGS+=("$1" "$2"); shift 2 ;;
        -d|--database) CLI_KEYS[DB_NAME]=1;         TMP_ARGS+=("$1" "$2"); shift 2 ;;
        --backup-dir)  CLI_KEYS[BACKUP_DIR]=1;      TMP_ARGS+=("$1" "$2"); shift 2 ;;
        --retention)   CLI_KEYS[RETENTION_DAYS]=1;  TMP_ARGS+=("$1" "$2"); shift 2 ;;
        --docker-exec) CLI_KEYS[USE_DOCKER_EXEC]=1; TMP_ARGS+=("$1");        shift   ;;
        --all-databases)                            TMP_ARGS+=("$1");        shift   ;;
        -h|--help)     usage; exit 0 ;;
        *)
            echo "ОШИБКА: неизвестный аргумент: $1" >&2
            echo "Запустите с --help для справки." >&2
            exit 1
            ;;
    esac
done

# ---------- ЗАГРУЗКА .env ФАЙЛОВ В ПОРЯДКЕ УКАЗАНИЯ ----------
for f in "${ENV_FILES[@]}"; do
    load_env_file "$f"
done

# ---------- ВТОРОЙ ПРОХОД: применяем CLI-аргументы ----------
set -- "${TMP_ARGS[@]}"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --container)     CONTAINER_NAME="$2";  shift 2 ;;
        --host)          DB_HOST="$2";         shift 2 ;;
        --port)          DB_PORT="$2";         shift 2 ;;
        -u|--user)       DB_USER="$2";         shift 2 ;;
        -p|--password)   DB_PASS="$2";         shift 2 ;;
        -d|--database)   DB_NAME="$2";         shift 2 ;;
        --backup-dir)    BACKUP_DIR="$2";      shift 2 ;;
        --retention)     RETENTION_DAYS="$2";  shift 2 ;;
        --docker-exec)   USE_DOCKER_EXEC=true; shift   ;;
        --all-databases) DUMP_MODE="all";      shift   ;;
    esac
done

# ---------- ВАЛИДАЦИЯ ----------
if [[ -z "$DB_PASS" ]]; then
    echo "ОШИБКА: не задан пароль (--password / DB_PASS в .env)" >&2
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

BACKUP_DIR="${BACKUP_DIR/#\~/$HOME}"
ABS_BACKUP_DIR=$(realpath -m "$BACKUP_DIR")

FILEPATH="${ABS_BACKUP_DIR}/${FILENAME}"
mkdir -p "${ABS_BACKUP_DIR}"

# ---------- ПРОВЕРКА КОНТЕЙНЕРА ----------
if [[ "$USE_DOCKER_EXEC" == "true" ]]; then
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
    find "${ABS_BACKUP_DIR}" -type f -name "*.sql.gz" -mtime +"${RETENTION_DAYS}" -delete
    echo "[$(date '+%F %T')] Удалены дампы старше ${RETENTION_DAYS} дн."
fi

echo "[$(date '+%F %T')] Готово."
