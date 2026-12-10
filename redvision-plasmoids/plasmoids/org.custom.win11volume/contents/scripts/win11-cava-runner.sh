#!/usr/bin/env bash
UID_NUM=$(id -u)
CONF_FILE="/tmp/win11_cava_${UID_NUM}.conf"
FRAME_FILE="/tmp/win11_cava_frame_${UID_NUM}.txt"
PID_FILE="/tmp/win11_cava_${UID_NUM}.pid"

if [ "$1" = "stop" ]; then
    if [ -f "$PID_FILE" ]; then
        kill "$(cat "$PID_FILE")" 2>/dev/null || true
        rm -f "$PID_FILE"
    fi
    pkill -f "win11_cava_${UID_NUM}.conf" 2>/dev/null || true
    rm -f "$FRAME_FILE"
    exit 0
fi

# Останавливаем предыдущий экземпляр, если был
"$0" stop

cat << 'CONF' > "$CONF_FILE"
[general]
framerate = 25
bars = 24
sensitivity = 120

[input]
method = pipewire
source = auto

[output]
method = raw
raw_target = /dev/stdout
data_format = ascii
ascii_max_range = 100
bar_delimiter = 59
frame_delimiter = 10

[smoothing]
monstercat = 1
waves = 0
gravity = 120
CONF

# Запускаем cava в фоне с построчной буферизацией
(
    stdbuf -oL cava -p "$CONF_FILE" 2>/dev/null | while IFS= read -r line; do
        printf '%s' "$line" > "${FRAME_FILE}.tmp" && mv -f "${FRAME_FILE}.tmp" "$FRAME_FILE"
    done
) &

echo $! > "$PID_FILE"
