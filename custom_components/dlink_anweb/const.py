from datetime import timedelta

DOMAIN = "dlink_anweb"

CONF_CONSIDER_HOME = "consider_home"
CONF_POLL_INTERVAL = "poll_interval"

DEFAULT_HOST = "192.168.0.1"
DEFAULT_USERNAME = "admin"
DEFAULT_POLL_INTERVAL = 30
DEFAULT_CONSIDER_HOME = 180

MIN_POLL_INTERVAL = timedelta(seconds=10)
