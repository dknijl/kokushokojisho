#!/usr/bin/env bash
# Ubuntu 26.04. Run from any directory with sudo. --plan requires no privileges.
set -euo pipefail
umask 022
export LC_ALL=C
here=$(cd -- "$(dirname -- "$0")" && pwd)
root=$(dirname "$here")
archive=$here/data/kojimaru-pg19.tar.xz
sample_sha=9536856c9c0ea8135265f56ffee661779ab08c92fdf5ce40e616ed8b6d10b0e3
pgbin=/usr/lib/postgresql/19/bin
state=/var/lib/kojimaru/collection
conf=/etc/kojimaru

fail() { echo "$*" >&2; exit 1; }

ask() {
    local value
    while true; do
        printf '%s (%s-%s): ' "$1" "$2" "$3" >&2
        IFS= read -r value || fail "Both values are required."
        if [[ $value =~ ^[1-9][0-9]{0,4}$ ]] && (( value >= $2 && value <= $3 )); then
            echo "$value"
            return
        fi
        echo "Enter a whole number in the indicated range." >&2
    done
}

min() { if (( $1 < $2 )); then echo "$1"; else echo "$2"; fi; }

tune() {
    cores=$(ask "CPU cores available to the example" 1 1024)
    gb=$(ask "Available memory in GB" 2 65536)
    # Leave room for Groonga's mapped files, the OS and concurrent sort/hash nodes.
    pool=$(min 32 "$(min "$((cores * 2))" "$((gb * 2))")")
    workers=$(min 32 "$((cores - 1))")
    work=$(min 32 "$((gb * 1024 / (32 * pool)))")
}

postgres_config() {
    cat <<EOF
listen_addresses = ''
unix_socket_directories = '/run/kojimaru-db'
port = 5419
shared_buffers = $(min 8192 "$((gb * 256))")MB
effective_cache_size = $((gb * 640))MB
maintenance_work_mem = $(min 512 "$((gb * 32))")MB
work_mem = ${work}MB
max_parallel_workers = $workers
max_parallel_workers_per_gather = $(min 4 "$workers")
max_parallel_maintenance_workers = $(min 4 "$workers")
# Recovery requires at least the original cluster's worker and connection limits.
max_worker_processes = $((workers + 8))
max_connections = 100
log_min_error_statement = panic
log_parameter_max_length_on_error = 0
EOF
}

postgrest_config() {
    cat <<EOF
db-uri = "postgresql:///kokusho?host=/run/kojimaru-db&port=5419"
db-schemas = "api"
db-anon-role = "kokusho_anon"
db-pre-request = "api.request_settings"
db-tx-end = "rollback"
db-max-rows = 101
db-pool = $pool
server-unix-socket = "/run/kojimaru-api/postgrest.sock"
server-unix-socket-mode = "660"
log-level = "warn"
EOF
}

download() {
    curl -fsSL --proto '=https' --retry 3 "$1" -o "$2"
    echo "$3  $2" | sha256sum -c -
}

install_packages() {
    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    apt-get install -y --no-install-recommends ca-certificates curl xz-utils postgresql-common nginx
    if ! dpkg-query -W -f='${Status}' groonga-apt-source 2>/dev/null | grep -q 'install ok installed'; then
        download https://packages.groonga.org/ubuntu/groonga-apt-source-latest-resolute.deb \
            groonga.deb 39d64a4c6ea2f90dba3a5820cab98e5b355a76a77df5d8487cc5701a7ab360ad
        apt-get install -y ./groonga.deb
    fi
    if [[ ! -f /etc/apt/sources.list.d/pgdg.sources ]]; then
        /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y
    fi
    apt-get update
    # Suppress the package's extra empty 19/main cluster for this install only.
    mkdir -p /etc/postgresql-common/createcluster.d
    override=$(mktemp /etc/postgresql-common/createcluster.d/kojimaru-XXXXXXXX.conf)
    echo 'create_main_cluster = false' > "$override"
    apt-get install -y --no-install-recommends postgresql-19 postgresql-19-pgdg-pgroonga
    rm -f -- "$override"
    override=''
}

install_tools() {
    local node_version
    node_version=$(<"$root/.nvmrc")
    case $(dpkg --print-architecture) in
        amd64)
            rest=x86-64
            rest_sha=b71a3d14938c9539d04080d14ecfb21bf2ee010feb8f20261abd38eabcaf2fac
            node=x64
            node_sha=8cca2e7a67e8e7d21ba7929638b18c5ad1c77a3229c1105b687dd1522b7c3fc6 ;;
        arm64)
            rest=aarch64
            rest_sha=1503b44f19e306e1419360db2c3ad2cf114f4b5bab64b269b87ed1e9b7ee3d38
            node=arm64
            node_sha=9e5b85bcf94d014fa1790a3215f9d72974ad5832fa9f9b9459fa01d415fd30af ;;
        *) fail "Use amd64 or arm64 Ubuntu." ;;
    esac
    download "https://github.com/PostgREST/postgrest/releases/download/v16.8/postgrest-v16.8-linux-static-$rest.tar.xz" postgrest.tar.xz "$rest_sha"
    tar -xJf postgrest.tar.xz postgrest
    install -Dm755 postgrest /usr/local/lib/kojimaru/postgrest
    download "https://nodejs.org/dist/v$node_version/node-v$node_version-linux-$node.tar.xz" node.tar.xz "$node_sha"
    mkdir node
    tar -xJf node.tar.xz -C node --strip-components=1
    [[ $(node/bin/node --version) == "v$node_version" ]] || fail "Unexpected Node.js version."
}

build_frontend() {
    mkdir build
    (
        cd "$root"
        inputs=(frontend/{package*.json,*.ts,index.html,src,public} packages data/editorial scripts/sdk-manifest.mjs)
        if [[ -d frontend/docs ]]; then inputs+=(frontend/docs); fi
        tar -cf - "${inputs[@]}"
    ) | tar -xf - -C build
    chown -R nobody:nogroup build
    runuser -u nobody -- env HOME="$tmp/build" PATH="$tmp/node/bin:/usr/bin:/bin" bash -ec '
        cd build/frontend
        npm ci --no-audit --no-fund
        npm run build
        npm run build:sdk
    '
    install -d /var/www/kojimaru/docs
    cp -R build/frontend/dist/. /var/www/kojimaru/
    install -m644 "$root"/docs/{openapi-v1.yaml,api.md,integration.md,privacy.md} /var/www/kojimaru/docs/
}

restore_sample() {
    install -d -m755 "$state" "$conf"
    if [[ -e $state/pgdata ]]; then
        [[ -f $state/sample.sha256 && $(cat "$state/sample.sha256") == "$sample_sha" &&
           $(cat "$state/pgdata/PG_VERSION") == 19 ]] ||
            fail "Unrecognized data in $state. Refusing to replace it."
        echo "Keeping the existing indexed database."
    else
        staging=$(mktemp -d "$state/restore-XXXXXXXX")
        chown postgres:postgres "$staging"
        runuser -u postgres -- tar -xJf - --no-same-owner -C "$staging" < "$archive"
        runuser -u postgres -- "$pgbin/pg_verifybackup" "$staging"
        printf 'local all postgres peer\nlocal kokusho kokusho_authenticator peer\n' > "$staging/pg_hba.conf"
        touch "$staging/pg_ident.conf"
        chown postgres:postgres "$staging"/pg_{hba,ident}.conf
        mv -T "$staging" "$state/pgdata"
        echo "$sample_sha" > "$state/sample.sha256"
    fi
    postgres_config > "$conf/postgresql.conf"
    postgrest_config > "$conf/postgrest.conf"
}

start_services() {
    if ! id -u kokusho_authenticator >/dev/null 2>&1; then
        useradd --system --no-create-home --shell /usr/sbin/nologin kokusho_authenticator
    fi
    install -m644 "$here"/kojimaru-*.service /etc/systemd/system/
    systemctl daemon-reload
    systemctl enable kojimaru-db.service kojimaru-api.service nginx.service
    systemctl restart kojimaru-db.service
    # The bundled physical backup includes migrations through 046. Apply the
    # same idempotent access policy on first install and on existing samples.
    runuser -u postgres -- "$pgbin/psql" -X -v ON_ERROR_STOP=1 -1 \
        -h /run/kojimaru-db -p 5419 -d kokusho -f - \
        < "$root/db/migrations/047_anonymous_read_only.sql"
    systemctl restart kojimaru-api.service
    # Reuse the application's RPC allowlist, privacy headers and route rewrites.
    sed 's|http://api:3000|http://unix:/run/kojimaru-api/postgrest.sock|' \
        "$root/config/api-proxy.conf" > "$conf/api-proxy.conf"
    sed -n '/^  limit_req_zone/,$ {
        /^}/d
        /access_log/d
        s|listen 8080;|listen 127.0.0.1:8080;\n    access_log off;|
        s|/usr/share/nginx/html|/var/www/kojimaru|
        s|/etc/nginx/api-proxy.conf|/etc/kojimaru/api-proxy.conf|
        p
    }' "$root/config/nginx.conf" > /etc/nginx/conf.d/kojimaru.conf
    nginx -t
    systemctl reload-or-restart nginx.service
}

smoke_test() {
    local url=http://127.0.0.1:8080
    curl -fsS --retry 10 --retry-connrefused --retry-delay 1 "$url/search" -o index.html
    grep -q '/assets/' index.html || fail "Svelte frontend unavailable."
    # Each dictionary has an exact 春 headword in the sample.
    local source
    for source in 2606770 2586892 1182105 2538644 1286982 863016 992954 1870700; do
        if ! curl -fs --retry 10 --retry-delay 1 "$url/api/rpc/search_entries" \
            -H 'Content-Type: application/json' \
            -d "{\"q\":\"春\",\"query_mode\":\"literal\",\"source_ids\":[\"$source\"],\"page_size\":5}" \
            -o result.json || ! grep -Eq '"headword":[[:space:]]*"春"' result.json; then
            fail "国書古辞書 search failed for source $source. Check journalctl -u kojimaru-api."
        fi
    done
    # A direct POST to the VOLATILE hook would require a writable transaction.
    # Check PostgREST itself, independent of the Nginx route allowlist.
    local status
    status=$(curl -sS --unix-socket /run/kojimaru-api/postgrest.sock \
        -H 'Content-Type: application/json' -d '{}' -o denied.json -w '%{http_code}' \
        http://localhost/rpc/request_settings)
    if [[ $status != 405 ]] || ! grep -q '"25006"' denied.json; then
        fail "PostgREST anonymous read-only check failed."
    fi
    echo "国書古辞書 · 8 dictionaries ready! Open $url/search?q=春 or $url/read"
    echo "Svelte connects with POST /api/rpc/search_entries on the same origin."
}

case ${1:-} in
    --plan) tune; postgres_config; postgrest_config; exit ;;
    '') ;;
    *) fail "Usage: $0 [--plan]" ;;
esac
[[ $EUID == 0 ]] || fail "Run with sudo or use --plan."
# shellcheck source=/dev/null
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 26.04 && -d /run/systemd/system ]] ||
    fail "Requires Ubuntu 26.04 with systemd."
tune
echo "$sample_sha  $archive" | sha256sum -c -
tmp=$(mktemp -d)
override=''
trap 'rm -rf -- "$tmp"; if [[ -n $override ]]; then rm -f -- "$override"; fi' EXIT
chmod 755 "$tmp"
cd "$tmp"
install_packages
install_tools
build_frontend
restore_sample
start_services
smoke_test
