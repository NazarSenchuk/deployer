import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "FastAPI App")
    DATABASE_URL: str = os.getenv("DATABASE_URL")

settings = Settings()
