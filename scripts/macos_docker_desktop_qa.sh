#!/usr/bin/env bash
# Explicit developer experiment on one disposable public GitHub Intel host.
# Never called by the consumer launcher, API, Runner or ordinary native checks.
set -euo pipefail
umask 077

qa_stage=transport
if [[ "$#" != 0 ]]; then
    [[ "$#" == 1 && "$1" == --consumer ]]
    [[ "${AI_STATION_REAL_MAC_CONSUMER_TESTS:-}" == 1 ]]
    qa_stage=consumer
fi

[[ "${AI_STATION_REAL_MAC_DOCKER_TESTS:-}" == 1 ]]
[[ "${GITHUB_ACTIONS:-}" == true && "${GITHUB_REPOSITORY:-}" == localune/localune ]]
[[ "${GITHUB_ACTOR:-}" == jahu && "${RUNNER_OS:-}" == macOS && "${RUNNER_ARCH:-}" == X64 ]]
[[ "$(/usr/bin/uname -m)" == x86_64 && "$(/usr/bin/id -u)" != 0 ]]
[[ ! -e /Applications/Docker.app && ! -L /Applications/Docker.app ]]
[[ ! -e "$HOME/Applications/Docker.app" && ! -L "$HOME/Applications/Docker.app" ]]
[[ ! -e "$HOME/.docker" && ! -L "$HOME/.docker" ]]
[[ ! -e "$HOME/Library/Containers/com.docker.docker" && ! -L "$HOME/Library/Containers/com.docker.docker" ]]
[[ ! -e '/Library/Application Support/com.docker.docker' && ! -L '/Library/Application Support/com.docker.docker' ]]
[[ ! -e /Library/PrivilegedHelperTools/com.docker.vmnetd && ! -L /Library/PrivilegedHelperTools/com.docker.vmnetd ]]

qa_python="$(command -v python)"
qa_user="$(/usr/bin/id -un)"
qa_root="$PWD/.native-mac"
mkdir -m 700 "$qa_root"
qa_cli=/Applications/Docker.app/Contents/Resources/bin/docker

desktop_cli() {
    /usr/bin/env -i HOME="$HOME" USER="$qa_user" LOGNAME="$qa_user" \
        PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C "$qa_cli" "$@"
}

publish_stage() {
    if [[ "$qa_stage" == consumer ]]; then
        # Same bounded, owner-dispatched status context as the later probe.
        # Survives a lost hosted VM before the application probe can start.
        "$qa_python" -IB scripts/macos_qa_status.py "$1"
    fi
}

cleanup() {
    qa_status=$?
    trap - EXIT
    set +e
    if [[ "$qa_status" != 0 ]]; then
        # Only this newly installed, account-free developer Desktop's logs.
        for qa_log in "$HOME/Library/Containers/com.docker.docker/Data/log/host/com.docker.backend.log" \
            "$HOME/Library/Containers/com.docker.docker/Data/log/host/Docker Desktop.log"; do
            if [[ -f "$qa_log" ]]; then /usr/bin/tail -n 30 "$qa_log"; fi
        done
    fi
    if [[ -f "$qa_root/desktop-installed" ]]; then
        desktop_cli desktop stop --timeout 60
        if [[ "$?" != 0 && "$qa_status" == 0 ]]; then qa_status=1; fi
    fi
    if [[ -f "$qa_root/mounted" ]]; then
        /usr/bin/hdiutil detach "$qa_root/mount"
        if [[ "$?" != 0 && "$qa_status" == 0 ]]; then qa_status=1; fi
    fi
    exit "$qa_status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

publish_stage hypervisor
/usr/bin/xcrun clang -Wall -Wextra -Werror -framework Hypervisor \
    packaging/macos/hypervisor-probe.c -o "$qa_root/hypervisor"
/usr/bin/codesign --force --sign - --entitlements packaging/macos/hypervisor-probe.entitlements \
    "$qa_root/hypervisor"
/usr/bin/codesign --verify --strict "$qa_root/hypervisor"
"$qa_root/hypervisor" > "$qa_root/hypervisor.json"
"$qa_python" -I -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["empty_vm_created"] and d["empty_vm_destroyed"]' \
    "$qa_root/hypervisor.json"

# Exact publisher 4.97.0 Intel DMG and its published checksum, never "latest".
publish_stage download_desktop
/usr/bin/curl --fail --location --proto '=https' --tlsv1.2 --connect-timeout 15 --max-time 300 \
    https://desktop.docker.com/mac/main/amd64/244584/Docker.dmg -o "$qa_root/Docker.dmg"
publish_stage verify_desktop
printf '%s  %s\n' 98da1a82dac734ba6a14c3e0379f5655ce0bd52a04cf8bb47f4e4642c914f695 \
    "$qa_root/Docker.dmg" | /usr/bin/shasum -a 256 -c -
publish_stage mount_desktop
mkdir -m 700 "$qa_root/mount"
/usr/bin/hdiutil attach -readonly -nobrowse -mountpoint "$qa_root/mount" "$qa_root/Docker.dmg"
touch "$qa_root/mounted"
publish_stage verify_desktop_signature
/usr/bin/codesign --verify --deep --strict "$qa_root/mount/Docker.app"

# Docker's documented prerequisite install requires administrator setup. This
# acts only inside the throwaway developer VM; it does not install on the user's
# workstation. License acceptance here is confined to this explicit QA operation.
publish_stage install_desktop
(
    # The vendor creates root-owned shared application configuration. Inheriting
    # our private QA umask makes it unreadable by its ordinary-user backend.
    # Limit the ordinary installation umask to this one documented installer;
    # all AI Station proof directories and subsequent operations stay private.
    umask 022
    /usr/bin/sudo -n /usr/bin/env -i HOME="$HOME" USER="$qa_user" LOGNAME="$qa_user" \
        PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C \
        "$qa_root/mount/Docker.app/Contents/MacOS/install" --accept-license --user="$qa_user"
)
"$qa_python" -I - "$qa_root/desktop-installed" <<'PY'
import json,os,sys
with open(sys.argv[1], 'x') as target:
    json.dump({'run_id':os.environ['GITHUB_RUN_ID'], 'uid':os.geteuid(),
               'installer_sha256':'98da1a82dac734ba6a14c3e0379f5655ce0bd52a04cf8bb47f4e4642c914f695'}, target)
PY
[[ -x '/Library/Application Support/com.docker.docker' ]]
/usr/bin/stat -f '%Sp %Su:%Sg %N' '/Library/Application Support/com.docker.docker'
if [[ -e '/Library/Application Support/com.docker.docker/install-settings.json' ]]; then
    [[ -r '/Library/Application Support/com.docker.docker/install-settings.json' ]]
    /usr/bin/stat -f '%Sp %Su:%Sg %N' '/Library/Application Support/com.docker.docker/install-settings.json'
fi
/usr/bin/hdiutil detach "$qa_root/mount"
rm "$qa_root/mounted"
# The verified installer belongs only to this fresh QA VM. The signed installed
# app and checksum evidence are retained; do not carry a second multi-GB copy
# into the actual image/package/model experiment.
rm "$qa_root/Docker.dmg"
# Launch once through Launch Services. A second CLI startup can wait on
# the same cold VM. Only a verified engine response admits the next step.
publish_stage start_desktop
/usr/bin/env -i HOME="$HOME" USER="$qa_user" LOGNAME="$qa_user" \
    PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C /usr/bin/open -a /Applications/Docker.app
publish_stage waiting_for_linux_engine
/usr/bin/env -i HOME="$HOME" USER="$qa_user" LOGNAME="$qa_user" \
    PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C \
    "$qa_python" -IB scripts/macos_desktop_qa_ready.py | /usr/bin/tee "$qa_root/engine-ready.json"
publish_stage desktop_engine_ready
if [[ "$qa_stage" == consumer ]]; then
    # Fixed fresh-host developer experiment. Actual package/engine/model; its
    # explicit console path is NOT a complete consumer GUI qualification.
    "$qa_python" -IB scripts/macos_consumer_probe.py
    exit 0
fi
mkdir -m 700 "$qa_root/Chosen data, Żółw"
if /usr/bin/env -i HOME="$HOME" USER="$qa_user" LOGNAME="$qa_user" \
    PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C \
    "$qa_python" -IB scripts/macos_transport_probe.py --prepare-image \
    --data-directory "$qa_root/Chosen data, Żółw" --output "$qa_root/bridge-proof"; then
    qa_direct_status=0
else
    qa_direct_status=$?
fi
# A specific observed unsupported direct mount is a negative control, never
# qualification. Other failures remain fatal. The alternative MUST pass below.
"$qa_python" -IB - "$qa_root/bridge-proof/result.json" "$qa_direct_status" <<'PY'
import json,sys
from pathlib import Path
r=json.loads(Path(sys.argv[1]).read_text());code=int(sys.argv[2])
assert r['platform']=='Darwin' and r['cleanup_complete'] is True
assert (code==0 and r['transport_passed'] is True) or (
 code==1 and r['transport_passed'] is False and r['error_type']=='TimeoutError'
 and r.get('client_failures')==[{'probe_client_error':'OSError','errno':95}]
), 'Unexpected direct-socket failure; do not continue or waive it'
PY
if /usr/bin/env -i HOME="$HOME" USER="$qa_user" LOGNAME="$qa_user" \
    PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C \
    "$qa_python" -IB scripts/macos_transport_probe.py --authenticated-link \
    --data-directory "$qa_root/Chosen data, Żółw" --output "$qa_root/bridge-tls-proof"; then
    qa_bind_status=0
else
    qa_bind_status=$?
fi
# Keep the observed unsafe bind-mount writer exclusion as a negative control.
# Unknown errors, WAL/visibility failures and incomplete cleanup remain fatal.
"$qa_python" -IB - "$qa_root/bridge-tls-proof/result.json" "$qa_bind_status" <<'PY'
import json,sys
from pathlib import Path
r=json.loads(Path(sys.argv[1]).read_text());code=int(sys.argv[2])
assert r['platform']=='Darwin' and r['cleanup_complete'] is True
assert (code==0 and r['transport_passed'] is True) or (
 code==1 and r['transport_passed'] is False and r['error_type']=='ValueError'
 and r.get('first_writer_verified_held') is True
 and r['error']=='The second container did not confirm SQLite writer exclusion'
 and len(r.get('database_contenders',[]))==1
 and r['database_contenders'][0]['failure_summary']==[{'probe_client_error':'SQLiteWriterNotExcluded','errno':None}]
), 'Unexpected shared-filesystem failure; do not continue or waive it'
PY
# The selected persistent-filesystem alternative MUST pass the same database tests.
/usr/bin/env -i HOME="$HOME" USER="$qa_user" LOGNAME="$qa_user" \
    PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C \
    "$qa_python" -IB scripts/macos_transport_probe.py --authenticated-link --native-database \
    --data-directory "$qa_root/Chosen data, Żółw" --output "$qa_root/bridge-native-db-proof"
