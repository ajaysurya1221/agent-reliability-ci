#!/bin/sh
# clean.sh COMMAND...: runs it without any other secret or setting from this shell, because another
# project's code runs here. Only LLM_URL, LLM_MODEL and LLM_API_KEY stay, and what switch.sh needs for
# a second provider.
set -eu
for name in $(env | sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/\1/p'); do
  case $name in
    PATH | HOME | TMPDIR | LLM_URL | LLM_MODEL | LLM_API_KEY | OTHER_LLM_URL | OTHER_LLM_API_KEY | HTTPS_PROXY | NO_PROXY | SSL_CERT_FILE) ;;
    *) unset "$name" ;;
  esac
done
exec "$@"
