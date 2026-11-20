#!/bin/sh
# Read only. Run through `sh -s` from probe.cmd, before and after the distribution is restarted with probe-wsl.conf in place.
sleep 1
echo "-- time and user"
date
id -un
echo "-- did the start command run, and what did it leave"
cat /tmp/probe-boot-ran 2>&1
echo "-- programs the tests use"
for p in nc wget setsid nohup sha256sum head ps netstat; do command -v $p || echo "$p: not found"; done
echo "-- drives: the mount table, and what is under /mnt"
mount | grep -E '9p|drvfs|/mnt' || echo "no Windows drive and nothing under /mnt in the mount table"
ls /mnt 2>&1 | head -n 10
echo "entries in /mnt/c: $(ls /mnt/c 2>/dev/null | wc -l)"
echo "-- Windows programs: the path and the interop entry"
echo "PATH=$PATH"
ls /proc/sys/fs/binfmt_misc 2>&1 | head -n 10
head -n 3 /proc/sys/fs/binfmt_misc/WSLInterop 2>&1
echo "-- ports listening inside"
netstat -ltn 2>&1 | head -n 10
echo "-- the page, asked for from inside"
wget -q -O - -T 3 http://127.0.0.1:18081/ 2>&1 | head -n 3
echo "-- processes"
ps
echo "-- done"
