#!/bin/sh
set -e

echo "[Entrypoint] Aguardando disponibilidade do banco de dados..."
python - << 'EOF'
import os
import sys
import time

if os.environ.get("DB_ENGINE") == "postgres":
    import psycopg
    host = os.environ.get("POSTGRES_HOST", "db")
    port = os.environ.get("POSTGRES_PORT", "5432")
    dbname = os.environ.get("POSTGRES_DB", "luderia_db")
    user = os.environ.get("POSTGRES_USER", "luderia_user")
    password = os.environ.get("POSTGRES_PASSWORD", "luderia_pass")

    for tentativa in range(1, 31):
        try:
            conn = psycopg.connect(
                host=host, port=port, dbname=dbname, user=user, password=password, connect_timeout=3
            )
            conn.close()
            print("[Entrypoint] PostgreSQL conectado com sucesso!")
            sys.exit(0)
        except Exception as exc:
            print(f"[Entrypoint] Tentativa {tentativa}/30 aguardando PostgreSQL... ({exc})")
            time.sleep(2)
    sys.exit(1)
EOF

echo "[Entrypoint] Executando migracoes do Django..."
python manage.py migrate --noinput

echo "[Entrypoint] Populando acervo inicial de jogos de tabuleiro..."
python manage.py seed_luderia

echo "[Entrypoint] Iniciando servidor Gunicorn (1 worker, 4 threads para consistencia do Prometheus)..."
exec gunicorn luderia_config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 1 \
    --threads 4 \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
