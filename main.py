"""
LEC Intelligence OS — root entry point.
Run with: uvicorn main:app --reload
"""
import os
from dotenv import load_dotenv
load_dotenv()

from api.main import app  # noqa: E402

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8000")),
        reload=True,
        log_level=os.environ.get("LOG_LEVEL", "info").lower(),
    )