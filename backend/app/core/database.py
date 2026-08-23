import psycopg

from backend.app.core.config import settings


def _psycopg_url() -> str:
    """
    Convert a SQLAlchemy database URL into a form psycopg3 accepts.

    SQLAlchemy URLs carry a driver suffix (e.g. postgresql+psycopg2://)
    that raw psycopg cannot parse. Strip it so the health check works
    regardless of which driver the SQLAlchemy engine uses.
    """
    url = settings.database_url

    if "://" in url:
        scheme, rest = url.split("://", 1)
        scheme = scheme.split("+", 1)[0]
        return f"{scheme}://{rest}"

    return url


def check_database_connection() -> bool:
    try:
        with psycopg.connect(
            _psycopg_url(),
            connect_timeout=3,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()

        return result == (1,)

    except psycopg.Error:
        return False