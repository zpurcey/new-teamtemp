from __future__ import absolute_import
from django.core.wsgi import get_wsgi_application

# Runtime environment variables are injected via app.yaml at deploy time
# (generated from app.yaml.template by deploy.sh using Secret Manager).

application = get_wsgi_application()
