
from sqlalchemy import text
from app.database.connection import engine


def test_database_connection():
    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT version();")
            )
            print("DATABASE CONNECTED SUCCESSFULLY")
            print(result.scalar())

    except Exception as error:
        print("DATABASE CONNECTION FAILED")
        print(error)


if __name__ == "__main__":
    test_database_connection()
