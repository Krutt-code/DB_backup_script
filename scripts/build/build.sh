#!/bin/bash
set -e

app_name=sending-app
base_dir="$( realpath -e ../.. )"

if [ -f "$base_dir/.venv/bin/activate" ]; then
    source "$base_dir/.venv/bin/activate"
else
    echo "ОШИБКА: Виртуальное окружение по ожидаемому пути $base_dir/.venv не найдено!"
    pause
    exit 1
fi

if ! python3 -c "import PyInstaller" 2>/dev/null; then
    echo "PyInstaller не найден в окружении."
    pause
    exit 1
fi

echo "Запуск сборки приложения..."
echo "Это может занять несколько минут..."
echo ""
pyinstaller --noconfirm \
            --clean \
            --name "$app_name" \
            --onefile \
            --additional-hooks-dir "$base_dir/pyinstaller_hooks" \
            --distpath "$base_dir/dist" \
            --workpath "$base_dir/build" \
            --specpath "$base_dir" \
            --paths src \
            "$base_dir/src/sending_app/__main__.py"
