#!/bin/sh
# Stops a batch run when the host runs low on memory: docker build has no memory bound, and the
# kernel would otherwise kill other processes of the host (the desktop, or the SSH session of a
# remote machine). Logs the lowest MemAvailable of each minute.
#
#     memory-guard.sh <pid of the run> <log> [lowest MemAvailable in kB, default 1200000]
#
# When MemAvailable falls below the bound, the run and its children get SIGTERM and every container
# of the pilot (name tcc-c18-*) is killed; the guard then exits with 1. It ends by itself, with 0,
# when the run ends.
pid=$1
log=$2
bound=${3:-1200000}
tick=0
lowest=999999999
while kill -0 "$pid" 2>/dev/null; do
    available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
    [ "$available" -lt "$lowest" ] && lowest=$available
    if [ "$available" -lt "$bound" ]; then
        echo "[guard $(date +%H:%M:%S)] MemAvailable ${available} kB below ${bound} kB: stopping the run" >> "$log"
        pkill -TERM -P "$pid" 2>/dev/null
        kill -TERM "$pid" 2>/dev/null
        for container in $(docker ps -q --filter name=tcc-c18-); do docker kill "$container" >/dev/null 2>&1; done
        exit 1
    fi
    tick=$((tick + 1))
    if [ "$tick" -ge 12 ]; then
        echo "[memory $(date +%H:%M:%S)] lowest MemAvailable in the last minute: $((lowest / 1024)) MB" >> "$log"
        tick=0
        lowest=999999999
    fi
    sleep 5
done
exit 0
