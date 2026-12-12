"""Production WSGI entrypoint for Gunicorn / PaaS hosting."""

from app import create_app

application = create_app()
app = application
