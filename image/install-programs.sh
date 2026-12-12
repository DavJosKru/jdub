#!/usr/bin/env bash
# install-programs.sh LIST: put the programs of a list (vars/host-programs.env) on this system with its own package manager, then check each one with command -v.
# The image of JDUB (image/Containerfile) runs it, and says in its log which family it took. Each line of the list is   name=where|what|apt NAME, dnf NAME, apk NAME
# and the packages of the family of this system are the ones installed.
# Settings, as variables of the environment:
#   SKIP         programs (words) that the image gets another way, so they are neither installed nor checked here
#   PYTHON_DNF   the packages (words) that replace the list's python3 on a system that uses dnf: Red Hat's python3 is older than JDUB needs
#   EXTRA        more packages (words) for every family
#   LINK_DIR     the folder that gets the link python3 -> the Python of PYTHON_DNF (default /usr/local/bin)
set -euo pipefail

list="${1:?usage: install-programs.sh LIST}"
skip=" ${SKIP:-} "
family=""
for candidate in apt-get:apt microdnf:dnf dnf:dnf apk:apk; do
    if command -v "${candidate%%:*}" >/dev/null 2>&1; then
        family="${candidate##*:}"
        manager="${candidate%%:*}"
        break
    fi
done
if [ -z "$family" ]; then
    echo "install-programs: this system has no package manager that the list names (apt-get, microdnf, dnf or apk)" >&2
    exit 1
fi

packages=()
names=()
while IFS= read -r line; do
    case "$line" in '' | '#'*) continue ;; esac
    name="${line%%=*}"
    case "$skip" in *" $name "*) continue ;; esac
    found=""
    IFS=',' read -r -a entries <<< "${line##*|}"
    for entry in "${entries[@]}"; do
        entry="${entry# }"
        if [ "${entry%% *}" = "$family" ]; then found="${entry#* }"; fi
    done
    if [ "$name" = python3 ] && [ "$family" = dnf ] && [ -n "${PYTHON_DNF:-}" ]; then found="$PYTHON_DNF"; fi
    if [ -z "$found" ]; then
        echo "install-programs: the list has no $family package for $name" >&2
        exit 1
    fi
    read -r -a words <<< "$found"
    packages+=("${words[@]}")
    names+=("$name")
done < "$list"
if [ -n "${EXTRA:-}" ]; then
    read -r -a more <<< "$EXTRA"
    packages+=("${more[@]}")
fi
echo "install-programs: $family ($manager): ${packages[*]}"

case "$family" in
    apt) apt-get update && apt-get install -y --no-install-recommends "${packages[@]}" && rm -rf /var/lib/apt/lists/* ;;
    dnf) "$manager" install -y --setopt=install_weak_deps=0 --nodocs "${packages[@]}" && "$manager" clean all ;;
    apk) apk add --no-cache "${packages[@]}" ;;
esac
if [ "$family" = dnf ] && [ -n "${PYTHON_DNF:-}" ]; then
    mkdir -p "${LINK_DIR:-/usr/local/bin}"
    ln -sf "$(command -v "${PYTHON_DNF%% *}")" "${LINK_DIR:-/usr/local/bin}/python3"
fi

for name in "${names[@]}"; do
    if ! command -v "$name" >/dev/null 2>&1; then
        echo "install-programs: $name is not on the path after the install" >&2
        exit 1
    fi
done
echo "install-programs: every program of the list is on the path: ${names[*]}"
