import asyncio
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import Connection

from app.core.session import engine

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = None


# run the migrations on an open connection, inside one transaction
def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


# connect with the app's async engine and hand the connection to alembic
async def run_migrations_online() -> None:
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline mode is not supported.")
connection = config.attributes.get("connection")
if connection is not None:
    do_run_migrations(connection)
else:
    # Psycopg async connections require a selector loop on Windows.
    loop_factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    asyncio.run(run_migrations_online(), loop_factory=loop_factory)
