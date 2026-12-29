# User part: every command must give the same result as stock Git, also when
# the device is missing or fails at any time.
set -euo pipefail
export LC_ALL=C TZ=UTC GIT_PAGER=cat GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_DATE='2025-01-01T12:00:00Z' GIT_COMMITTER_DATE='2025-01-01T12:00:00Z'
work=/work
lib=/usr/lib/tuxigami/codec
cd "$HOME"
git config --global user.name Tester
git config --global user.email local@example.invalid
git config --global advice.detachedHead false
git config --global gc.auto 0
git config --global protocol.file.allow always
ways=(DEVICE= DEVICE=missing DEVICE=1 DEVICE=2 DEVICE=7)
bad=0

"$work/states" >expected
for way in "${ways[@]}"; do
    env "$way" LD_LIBRARY_PATH="$lib" "$work/states" >actual
    cmp expected actual && echo "Stream states with '$way': same, $(wc -l <actual) calls" || bad=1
done

mkdir -p .local/share/tuxigami/codec bin
if "$lib/launch" --tuxigami-activate; then echo 'Activated without host approval'; exit 1; fi
"$work/standin" --tuxigami-activate
"$work/standin" --tuxigami-check
ln -s "$work/standin" bin/git
fast=$HOME/bin/git

# History with deltas, small and large files, data that does not compress,
# an empty file and names that need quoting.
git init -q -b main seed
cd seed
awk 'BEGIN { for (i = 0; i < 90; i++) { f = sprintf("part-%02d.txt", i); for (n = 0; n < 40 + i * 9; n++) print i, n, (n * i * 7919) % 65521, "words that repeat in every line" > f; close(f) } }'
openssl enc -aes-128-ctr -K 00 -iv 00 -in /dev/zero 2>/dev/null | head -c 700000 >noise.bin || :
head -c 3000000 /dev/zero >zeros.bin
: >empty
echo quoted >'na me "x"'
git add .
git commit -qm first
for i in $(seq 40); do
    sed -i "$((i % 30 + 1))s/\$/ change $i/" part-$(printf %02d $((i * 7 % 90))).txt part-$(printf %02d $((i * 11 % 90))).txt
    git commit -qam "change $i"
done
cd ..
git clone -q --bare seed packed.git
git -C packed.git repack -adfq --depth=50

# Print how much the device decoded, and require at least $1 streams in $2 processes.
used() {
    local streams=0 processes=0 refused=0 good failed _
    [[ -f $HOME/log ]] && while read -r _ good failed; do
        streams=$((streams + good)) refused=$((refused + failed))
        [[ $good == 0 ]] || processes=$((processes + 1))
    done <"$HOME/log"
    rm -f "$HOME/log"
    echo "$3: $streams streams decoded by the device in $processes processes, $refused refused"
    (( streams >= $1 && processes >= $2 )) || { bad=1; echo "NOT ACCELERATED: $3"; }
}
read_only() {
    local streams=$1 name=$2 way; shift 2
    git -C work "$@" >expected 2>expected.err && echo 0 >>expected || echo $? >>expected
    for way in "${ways[@]}"; do
        ( export "$way"; [[ $way != DEVICE= ]] || export DEVICE_LOG=$HOME/log
          "$fast" -C work "$@" >actual 2>actual.err && echo 0 >>actual || echo $? >>actual )
        cmp expected actual && cmp expected.err actual.err || { bad=1; echo "DIFFERENT: $name with '$way'"; }
    done
    used "$streams" $((streams > 0)) "$name"
}
# What a command leaves behind: files, index, objects and their integrity.
state() { (cd "$1"; git rev-parse HEAD; git status --porcelain; git ls-files -s; git fsck --full --no-progress 2>&1; git cat-file --batch-all-objects --batch-check; find . -path ./.git -prune -o -type f -print0 | sort -z | xargs -0 sha256sum); }
writes() {
    local streams=$1 processes=$2 name=$3 way; shift 3
    for way in stock "${ways[@]}"; do
        rm -rf result
        if [[ $way == stock ]]; then
            GIT=git "$@"
            state result >expected
        else
            ( export "$way" GIT=$fast; [[ $way != DEVICE= ]] || export DEVICE_LOG=$HOME/log; "$@" )
            state result >actual
            cmp expected actual || { bad=1; echo "DIFFERENT: $name with '$way'"; }
        fi
    done
    used "$streams" "$processes" "$name"
}
git clone -q packed.git work
read_only 150 'log -p' log -p
read_only 90 archive archive --format=tar HEAD
read_only 50 blame blame part-07.txt
read_only 50 diff diff HEAD~40 HEAD
read_only 150 cat-file cat-file --batch-all-objects --batch
read_only 200 fsck fsck --full --no-progress
read_only 0 'missing object' show nothing
read_only 1 'large file' show HEAD:zeros.bin

local_clone() { $GIT clone -q --no-hardlinks packed.git result; }
pipe_clone() { $GIT clone -q "file://$HOME/packed.git" result; }
http_clone() { $GIT clone -q http://127.0.0.1:8017/git/packed.git result; }
edit() { $GIT clone -q packed.git result; cd result; echo new >part-01.txt; $GIT add part-01.txt; $GIT commit -qm edit; cd ..; }
switch() { $GIT clone -q packed.git result; cd result; $GIT checkout -q HEAD~30; $GIT checkout -q -b topic HEAD; echo t >topic; $GIT add topic; $GIT commit -qm topic; $GIT merge -q --no-edit main; cd ..; }
collect() { git clone -q seed result; cd result; $GIT repack -adfq; cd ..; }
loose() { git init -q result; cd result; for i in 1 2 3; do seq $((i * 9000)) >numbers; $GIT add .; $GIT commit -qm $i; done; $GIT checkout -q HEAD~2; cd ..; }
hook() { git clone -q packed.git result; cd result; printf '#!/bin/sh\ngit cat-file -p HEAD~3^{tree} >seen\n' >.git/hooks/pre-commit; chmod +x .git/hooks/pre-commit; $GIT commit -q --allow-empty -m hook; cd ..; }
mkdir -p www/cgi-bin
printf '#!/bin/sh\nexec env GIT_PROJECT_ROOT=%s GIT_HTTP_EXPORT_ALL=1 PATH_INFO="$PATH_INFO" /usr/bin/git http-backend\n' "$HOME" >www/cgi-bin/git
chmod +x www/cgi-bin/git
python3 - "$HOME/www" <<'P' 2>/dev/null &
import http.server, os, sys
os.chdir(sys.argv[1])
class Handler(http.server.CGIHTTPRequestHandler):
    def is_cgi(self):
        if not self.path.startswith('/git/'): return False
        self.cgi_info = 'cgi-bin', self.path[1:]
        return True
http.server.ThreadingHTTPServer(('127.0.0.1', 8017), Handler).serve_forever()
P
server=$!
trap 'kill $server' EXIT
for _ in $(seq 50); do (: </dev/tcp/127.0.0.1/8017) 2>/dev/null && break; sleep .1; done
writes 90 1 'local clone' local_clone
writes 300 2 'clone over a pipe' pipe_clone
writes 300 2 'clone over HTTP' http_clone
writes 90 1 'clone, edit and commit' edit
writes 200 2 'switch and merge' switch
writes 0 0 repack collect
writes 0 0 'loose objects' loose
writes 1 1 'commit with a hook' hook

# The launcher uses the library only while nothing has changed since activation.
way_taken() {
    DEVICE_LOG=$HOME/log "$@" "$fast" -C work cat-file -p HEAD >actual || { bad=1; echo "The launcher fails: $*"; return; }
    cmp actual <(git -C work cat-file -p HEAD) || bad=1
    if [[ -s $HOME/log ]]; then taken=library; else taken=stock; fi
    rm -f "$HOME/log"
}
expect() { local want=$1; shift; way_taken "$@"; [[ $taken == "$want" ]] || { bad=1; echo "Expected $want: $*"; }; }
expect library env
expect stock env LD_LIBRARY_PATH=/tmp
expect stock env HOME=/nonexistent
"$fast" --version | cmp - <(git --version)
"$fast" no-such-command 2>/dev/null && bad=1 || [[ $? == 1 ]]
mark=.local/share/tuxigami/codec/enabled
cp "$mark" saved
printf x | dd of="$mark" conv=notrunc bs=1 seek=9 status=none
! "$work/standin" --tuxigami-check || { bad=1; echo 'A changed mark passes'; }
expect stock env
cp saved "$mark"
"$work/standin" --tuxigami-check
! "$work/standin" --tuxigami-activate || { bad=1; echo 'Activation replaces a mark'; }
[[ $bad == 0 ]] && echo PASS || { echo FAIL; exit 1; }
