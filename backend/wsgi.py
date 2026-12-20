import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Local development server only. The debugger can run arbitrary code, so it is
    # off by default and the server listens on this machine only. Set FLASK_DEBUG=1
    # to turn the debugger on, and HOST=0.0.0.0 only if you need access from another device.
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG", "0") == "1",
    )
