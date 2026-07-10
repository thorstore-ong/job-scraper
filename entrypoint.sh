#!/bin/sh
printenv | grep -E '^(ADZUNA_APP_ID|ADZUNA_APP_KEY|EMAIL_ADDRESS|EMAIL_APP_PASSWORD|EMAIL_TO)' >> /etc/environment
cron -f
