#!/bin/bash
# Roda um comando num cgroup limitado e mede CPU/RAM.
# uso: bin/measure.sh <rótulo> <comando...>
# Limites (sobrescreva por env): MEM_MAX=400M CPU_QUOTA=50%
# Saída: tempo, CPU média, pico de RSS (time), pico do cgroup (memory.peak) e amostras de 1s.
set -u
LABEL=$1; shift
MEM_MAX=${MEM_MAX:-400M}; CPU_QUOTA=${CPU_QUOTA:-50%}
UNIT="codegraph-test-${LABEL}-$$"
LOG=/tmp/claude-0/s/022782558118/scratchpad/measure-${LABEL}.log
mkdir -p "$(dirname "$LOG")"

/usr/bin/time -f "wall=%es user=%Us sys=%Ss cpu_avg=%P max_rss=%MKB" -o "$LOG.time" \
  systemd-run --quiet --scope --unit="$UNIT" \
    -p MemoryMax="$MEM_MAX" -p MemorySwapMax=0 -p CPUQuota="$CPU_QUOTA" \
    -p CPUWeight=20 -p IOWeight=20 \
    nice -n 15 "$@" > "$LOG" 2>&1 &
PID=$!
CG=""; PEAK=0; SAMPLES=""
while kill -0 $PID 2>/dev/null; do
  [ -z "$CG" ] && CG=$(systemctl show -p ControlGroup --value "$UNIT.scope" 2>/dev/null)
  if [ -n "$CG" ] && [ -r "/sys/fs/cgroup$CG/memory.current" ]; then
    CUR=$(cat "/sys/fs/cgroup$CG/memory.current")
    P=$(cat "/sys/fs/cgroup$CG/memory.peak" 2>/dev/null || echo 0)
    [ "$P" -gt "$PEAK" ] && PEAK=$P
    SAMPLES="$SAMPLES $((CUR/1048576))"
  fi
  sleep 1
done
wait $PID; RC=$?
tail -n 25 "$LOG"
echo "---- medição [$LABEL] limites: MemoryMax=$MEM_MAX CPUQuota=$CPU_QUOTA nice=15"
cat "$LOG.time" | tail -1
echo "cgroup memory.peak=$((PEAK/1048576))MB  amostras_MB(1s):$(echo $SAMPLES | tr ' ' '\n' | tail -n 30 | tr '\n' ' ')"
echo "exit=$RC"
exit $RC
