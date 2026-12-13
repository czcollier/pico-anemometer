# Modern task runner for pico-anemometer (uses `uv` + `just` + `mpremote`)
# Dependency on `pico-wifi-ota` is declared in pyproject.toml ([tool.uv.sources]).

root_dir := justfile_directory()

default:
    @just --list

# Compile pico-wifi-ota (.py -> .mpy) and stage binaries into lib/ (+ boot.py)
build:
    uv run pico-wifi-ota stage "{{root_dir}}"

# Build & deploy Pico runtime files, lib/, boot.py (and wifi.json if present) to a connected Pico 2 W
deploy: build
    #!/usr/bin/env bash
    set -euo pipefail
    cd "{{root_dir}}"
    files=(
        boot.py
        main.py
        sensor.py
        dial.py
        firebase.py
        frequency_counter.py
        moving_average.py
        jwt_auth.py
        ntp.py
        pubsub.py
        timestamp.py
        secrets.py
    )
    existing=()
    for f in "${files[@]}"; do
        [[ -f "$f" ]] && existing+=("$f")
    done
    [[ -f wifi.json ]] && existing+=(wifi.json)
    [[ -f settings.json ]] && existing+=(settings.json)
    uv run mpremote fs cp "${existing[@]}" :
    uv run mpremote fs cp -r lib :
    uv run mpremote reset

# Open a live serial REPL on the connected Pico 2 W (Ctrl+] to exit)
repl:
    uv run mpremote repl

# Remove staged build artifacts (lib/ and boot.py)
clean:
    rm -rf "{{root_dir}}/lib" "{{root_dir}}/boot.py"
