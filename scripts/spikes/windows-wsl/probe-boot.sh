#!/bin/sh
# Started by WSL as root each time the throwaway distribution starts (wsl.conf, boot, command).
echo "boot command ran at $(date)" > /tmp/probe-boot-ran
# serve - Answer one web request after another on one port with a fixed page, until the distribution is stopped.
#   Inputs:  the options nc needs: the port, and optionally the address to listen on.
#   Returns: nothing; it loops until the distribution stops.
#   Calls:   printf and nc.
serve() {
  while true; do
    printf 'HTTP/1.0 200 OK\r\nContent-Length: 15\r\n\r\nhello-from-wsl\n' | nc -l "$@" >/dev/null 2>&1 || sleep 1
  done
}
serve -p 18081 &
serve -s 127.0.0.1 -p 18082 &
