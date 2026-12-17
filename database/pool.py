from psycopg_pool import AsyncConnectionPool

from database.config import get_database_url


def create_database_pool(
    min_size: int = 1,
    max_size: int = 5,
) -> AsyncConnectionPool:

    url = get_database_url()

    conninfo = url.set(
        drivername="postgresql"
    ).render_as_string(
        hide_password=False
    )

    return AsyncConnectionPool(
        conninfo=conninfo,
        min_size=min_size,
        max_size=max_size,
        open=False,
        timeout=5.0,
        kwargs={
            "connect_timeout": 5,
        },
    )
