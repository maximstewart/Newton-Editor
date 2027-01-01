#!/usr/bin/env bash

# . CONFIG.sh

# set -o xtrace       ## To debug scripts
# set -o errexit      ## To exit on error
# set -o errunset     ## To exit if a variable is referenced but not set

set -euo pipefail



ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GRAMMARS_DIR="$ROOT/grammars"
BUILD_DIR="$ROOT/build"
OUTPUT="$ROOT/compiled"
JOBS="${JOBS:-4}"

# Note: Repository, commit, and where its parsers are. The commits are fixed, as the
#       'queries' of the syntax_theme plugin go by what each grammar calls things.
GRAMMARS=(
    "tree-sitter/tree-sitter-python 26855eabccb19c6abf499fbc5b8dc7cc9ab8bc64 src"
    "tree-sitter/tree-sitter-javascript 58404d8cf191d69f2674a8fd507bd5776f46cb11 src"
    "tree-sitter/tree-sitter-html 73a3947324f6efddf9e17c0ea58d454843590cc0 src"
    "tree-sitter/tree-sitter-css dda5cfc5722c429eaba1c910ca32c2c0c5bb1a3f src"
    "tree-sitter/tree-sitter-json 254c42a6476413b776221e03982ac8ae159eeb72 src"
    "tree-sitter/tree-sitter-java e10607b45ff745f5f876bfa3e94fbcc6b44bdc11 src"
    "tree-sitter/tree-sitter-c d15369af3cb6031badc69eb02c809f5894bd6234 src"
    "tree-sitter/tree-sitter-cpp 70095df84e82f9d022ed884aaf6d002dca0cc11d src"
    "tree-sitter/tree-sitter-go 2346a3ab1bb3857b48b29d779a1ef9799a248cd7 src"
    "tree-sitter/tree-sitter-bash a06c2e4415e9bc0346c6b86d401879ffb44058f7 src"
    "tree-sitter-grammars/tree-sitter-markdown a17750cc77a990ed1995a148dc1fc32acc6929eb tree-sitter-markdown/src tree-sitter-markdown-inline/src"
    "tree-sitter-grammars/tree-sitter-xml e1c7ecca3858f3b014a5ac010eb297dea3d931f7 xml/src"
    "tree-sitter-grammars/tree-sitter-yaml 53883504a69172b4d9e94684ebeacf0b53dc1d83 src"
    "tree-sitter-grammars/tree-sitter-toml 3aed5691e5643ab85f524a36a3f9c825d3c89a4f src"
)

sync_grammars() {
    echo "==> Syncing grammars"

    for GRAMMAR in "${GRAMMARS[@]}"; do
        read -r REPO COMMIT _ <<< "$GRAMMAR"
        TARGET="$GRAMMARS_DIR/$(basename "$REPO")"

        if [[ "$(git -C "$TARGET" rev-parse HEAD 2>/dev/null)" == "$COMMIT" ]]; then
            echo "Using cached $REPO"
            continue
        fi

        echo "Fetching $REPO"
        git init -q "$TARGET"
        git -C "$TARGET" fetch -q --depth 1 "https://github.com/$REPO" "$COMMIT"
        git -C "$TARGET" checkout -q FETCH_HEAD
    done
}

list_sources() {
    for GRAMMAR in "${GRAMMARS[@]}"; do
        read -r REPO _ FOLDERS <<< "$GRAMMAR"

        for FOLDER in $FOLDERS; do
            for NAME in parser scanner; do
                SOURCE="$GRAMMARS_DIR/$(basename "$REPO")/$FOLDER/$NAME.c"
                if [[ -f "$SOURCE" ]]; then echo "$SOURCE"; fi
            done
        done
    done
}

compile() {
    OBJECT="$BUILD_DIR/$(echo "${1#"$GRAMMARS_DIR"/}" | tr "/" "_").o"
    echo "==> Compiling ${1#"$GRAMMARS_DIR"/}"
    gcc -c -O2 -fPIC -w -I "$(dirname "$1")" -o "$OBJECT" "$1"
}

build_lib() {
    echo "==> Building Tree-sitter library"

    rm -f "$BUILD_DIR"/*.o
    export -f compile
    export BUILD_DIR GRAMMARS_DIR
    list_sources | xargs -P "$JOBS" -I {} bash -c 'compile "$1"' _ {}
    gcc -shared -o "$OUTPUT/languages.so" "$BUILD_DIR"/*.o

    echo "==> Output: $OUTPUT/languages.so"
    echo "Move it to $ROOT to use it."
}

main() {
    mkdir -p "$GRAMMARS_DIR" "$BUILD_DIR" "$OUTPUT"
    sync_grammars
    build_lib
}

main "$@"
