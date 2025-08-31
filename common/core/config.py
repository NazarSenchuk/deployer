import os
from dotenv import load_dotenv
from pathlib import Path

# Construct the path to the .env file located in the repo-server directory
env_path = Path(__file__).resolve().parent.parent.parent / 'repo-server' / '.env'
load_dotenv(dotenv_path=env_path)

class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "FastAPI App")
    DATABASE_URL: str = os.getenv("DATABASE_URL")

settings = Settings()
