#!/bin/sh
set -eu

export PORT="${PORT:-80}"
if [ "${ENVIRONMENT:-production}" = "production" ]; then
    export HSTS_VALUE="max-age=31536000"
else
    export HSTS_VALUE=""
fi

envsubst '${PORT} ${HSTS_VALUE}' < /etc/nginx/default.conf.template > /etc/nginx/conf.d/default.conf
