

from __future__ import annotations

import uvicorn

from app import config


def main() -> None:
    # allow PORT env override for hosted / preview environments
    import os
    port = int(os.getenv("PORT") or config.PORT)
    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST", config.HOST),
        port=port,
        reload=False,
    )


if __name__ == "__main__":
    main()
