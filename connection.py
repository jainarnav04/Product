import asyncio
from .database import create_tables, async_engine

async def test_connection():
    async with async_engine.connect() as conn:
        print("Successfully connected to the database!")
    await create_tables()
    print("Database tables created successfully!")

if __name__ == "__main__":
    asyncio.run(test_connection())