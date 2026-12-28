# DB_backup_script

Проект представляет из себя несколько инструментов, которые можно использовать для сохранения резервных копий баз данных
в сервисах файлового хранения.

Пример использования:

```bash
FILE=$(./scripts/mysql/dump_db.sh --env /home/kukuruzka/CODE/code_python/GeoAdv/DB_backup_script/tests/mysql/.env --env /home/kukuruzka/CODE/code_python/GeoAdv/DB_backup_script/.env --all-databases) \
     && ./dist/sending-app --env dev --dump-file "$FILE" --newest-dump --yadisk
```

Для реализации этого примера нужно использовать подготовленный скрипт dump_db.sh, который создает дамп базы данных
mysql, а так же бинарный файл самой программы для загрузки дампа в сервисы.

Подробнее о параметрах обоих скриптов можно прочесть используя параметр `-h`.