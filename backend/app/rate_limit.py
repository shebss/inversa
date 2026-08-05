from slowapi import Limiter
from slowapi.util import get_remote_address

# Single shared instance - main.py registers it on the app, api.py decorates routes with it.
limiter = Limiter(key_func=get_remote_address)
