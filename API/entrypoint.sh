#!/bin/bash
set -e

wait_for_database() {
    local max_attempts="${DB_WAIT_MAX_ATTEMPTS:-30}"
    local attempt=1

    echo "Aguardando o banco de dados ficar disponível..."
    until python manage.py shell -c \
        "from django.db import connection; connection.ensure_connection()" \
        >/dev/null 2>&1; do
        if [ "$attempt" -ge "$max_attempts" ]; then
            echo "Banco de dados indisponível apó $max_attempts tentativas."
            exit 1
        fi

        echo "Banco ainda indisponível (tentativa $attempt/$max_attempts)."
        attempt=$((attempt + 1))
        sleep 2
    done
    echo "Banco de dados disponível."
}

if [ "${WAIT_FOR_DATABASE:-true}" = "true" ]; then
    wait_for_database
fi

if [ "${COLLECT_STATIC:-false}" = "true" ]; then
    echo "Coletando arquivos estáticos..."
    python manage.py collectstatic --noinput --clear
fi

if [ "$RUN_MIGRATIONS" = "true" ]; then
    echo "Aplicando migrações ao banco de dados..."
    python manage.py migrate --noinput

    echo "Migrações concluídas."
else
    echo "Não executando migrações neste serviço."
fi

exec "$@"
