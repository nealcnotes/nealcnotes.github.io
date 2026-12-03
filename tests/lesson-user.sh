#!/bin/bash
# Runs inside the container as the new user, playing the student:
# every bash/fish block of the lesson, in page order, from the folder
# she'd be in. Interactive lines become their non-interactive twins.
# Blocks are in /lesson/blocks (extract_blocks.py). DEBUG=1 for detail.
set -uo pipefail
B=/lesson/blocks
PW=$1
log() { [ -n "${DEBUG:-}" ] && echo "  [debug] $*" >&2; return 0; }
fails=()
cwd=$HOME

# Files she types in nvim, taken from the lesson's own python/lean blocks.
next_block() {  # next_block <blockfile> <lang> : first <lang> block after it
  ls $B/*."$2" | awk -v me="$1" '$0 > me' | head -1
}
seed() {  # seed <file> <current blockfile> : what she'd have typed into it
  case $1 in
    hello.txt)  echo hello ;;
    list.txt)   printf 'flour\nsugar\neggs\n' ;;  # what she types before the edit keys
    *.py)       cat "$(next_block "$2" python)" ;;  # the code shown right after
    *) echo "no seed for $1" >&2; return 1 ;;
  esac
}

# Translate one block's lines into what we can run unattended.
translate() {  # translate <blockfile>
  while IFS= read -r line; do
    case $line in
      "nvim "*) f=${line#nvim }; log "nvim $f -> seeded"
                # base64, because fish has no heredocs
                echo "echo $(seed "$f" "$1" | base64 -w0) | base64 -d > $f" ;;
      claude)   log "claude -> claude --version"; echo "claude --version" ;;
      "python3 "*.py) log "$line -> fed 6"  # the servings the lesson asks about
                echo "echo 6 | $line" ;;
      python3)  py=$(next_block "$1" python)
                log "python3 REPL -> fed $py"; echo "python3 -q -i < $py" ;;
      *)        echo "$line" ;;
    esac
  done < "$1"
}

for f in $(ls $B | sort); do
  lang=${f##*.}
  [[ $lang == bash || $lang == fish ]] || { log "skip $f ($lang)"; continue; }
  code=$(translate $B/$f)
  echo "=== $f (in ${cwd/#$HOME/~})" >&2
  # Stop at the first failing line, like her reading an error.
  # Login shells: each block is like a fresh pane (Alt+Shift+D).
  if [[ $lang == bash ]]; then
    printf 'set -e\ncd %q\n%s\npwd > /tmp/cwd\n' "$cwd" "$code" > /tmp/blk
    run="bash -l /tmp/blk"
  else
    { printf 'cd %q\n' "$cwd"; sed 's/$/; or exit $status/' <<<"$code"
      echo 'pwd > /tmp/cwd'; } > /tmp/blk
    run="fish -l /tmp/blk"
  fi
  log "$(cat /tmp/blk)"
  if [[ $code == *sudo* ]] && ! sudo -n true 2>/dev/null; then
    # sudo-rs (Ubuntu 26.04) reads the password from a terminal only:
    # give it a pseudo-terminal and type her password into it.
    log "$f: sudo still wants a password, typing it via script(1)"
    out=$(printf '%s\n' "$PW" | script -qec "$run" /dev/null 2>&1); rc=$?
  else
    out=$($run 2>&1); rc=$?
  fi
  echo "$out" | tail -4 | sed 's/^/    /' >&2
  [[ -s /tmp/cwd ]] && cwd=$(cat /tmp/cwd)
  if (( rc != 0 )); then echo "    FAIL rc=$rc" >&2; fails+=("$f"); fi
done

# What the lesson promises, checked.
check() {  # check <description> <command> <expected substring>
  out=$(cd ~/course && fish -l -c "$2" 2>&1)
  if [[ $out == *"$3"* ]]; then echo "ok   $1" >&2
  else echo "FAIL $1: wanted '$3', got: $(echo "$out" | tail -3)" >&2; fails+=("$1"); fi
}
check "login shell is fish" "getent passwd $USER" "/usr/bin/fish"
check "sudo asks no password" "sudo -n true; and echo nopw" "nopw"
check "CLAUDE.md is in course/" "head -1 CLAUDE.md" "# Tutor mode"
check "hello.txt says hello" "cat hello.txt" "hello"
check "recipe.py: flour for 6" "echo 6 | python3 recipe.py" "Flour: 750.0 g"
check "cp left recipe.py without sugar" "grep -c sugar recipe.py" "0"
check "extra.py is gone" "test -e extra.py; or echo gone" "gone"
check "claude is on fish's PATH" "command -v claude" ".local/bin/claude"
echo >&2
if (( ${#fails[@]} )); then echo "FAILED: ${fails[*]}" >&2; exit 1; fi
echo "ALL OK" >&2
