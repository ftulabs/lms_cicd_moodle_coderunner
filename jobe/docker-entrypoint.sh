#!/bin/sh
# Inject API keys at boot, not at build.
#
# Baking keys into a layer makes the image un-shareable and leaks the secret to
# anyone who can pull it. Jobe stores keys in a PHP config file, so patch that
# file on the way up instead. Source order: swarm/compose secret first, env second.
set -eu

CONF=/var/www/html/jobe/app/Config/Jobe.php
SECRET=/run/secrets/api_keys

[ -f "$SECRET" ] && JOBE_API_KEYS="$(tr '\n' ' ' < "$SECRET")"

if [ -n "${JOBE_API_KEYS:-}" ]; then
    sed -i 's/$require_api_keys = false/$require_api_keys = true/' "$CONF"
    sed -i "s/'2AAA7A.*/${JOBE_API_KEYS}/" "$CONF"
    echo "jobe: api keys enabled"
else
    echo "jobe: no api keys supplied, running open"
fi

exec "$@"
