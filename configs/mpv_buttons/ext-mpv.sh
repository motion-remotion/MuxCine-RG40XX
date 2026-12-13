#!/bin/sh

. /opt/muos/script/var/func.sh

NAME=$1
CORE=$2
FILE=${3%/}

LOG_INFO "$0" 0 "Content Launch" "DETAIL"
LOG_INFO "$0" 0 "NAME" "$NAME"
LOG_INFO "$0" 0 "CORE" "$CORE"
LOG_INFO "$0" 0 "FILE" "$FILE"

HOME="$(GET_VAR "device" "board/home")"
export HOME

SETUP_STAGE_OVERLAY
SETUP_SDL_ENVIRONMENT

MPV_BIN="mpv"
SET_VAR "system" "foreground_process" "$MPV_BIN"

GPTOKEYB "$MPV_BIN" "$CORE"

MPV_VIDEO_OPTS="--fullscreen --keepaspect=yes --panscan=1.0 --resume-playback=yes --save-position-on-quit --watch-later-directory=/mnt/mmc/MUOS/mpv/watch_later --input-gamepad=no --input-conf=/mnt/mmc/MUOS/mpv/input.conf --include=/mnt/mmc/MUOS/mpv/mpv.conf --video-align-x=0 --video-align-y=0"

if [ "$CORE" = "ext-mpv-general" ]; then
	$MPV_BIN $MPV_VIDEO_OPTS "$FILE"
elif [ "$CORE" = "ext-mpv-livetv" ]; then
	$MPV_BIN $MPV_VIDEO_OPTS "$(cat "$FILE")"
elif [ "$CORE" = "ext-mpv-radio" ]; then
	$MPV_BIN --no-video "$(cat "$FILE")"
fi
