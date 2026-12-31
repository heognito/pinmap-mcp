#!/bin/sh
# Install and check a package. Run it in a throwaway container:
#   docker run --rm -v "$PWD:/src:ro" debian:12 /src/packaging/linux/test.sh /src/dist/<package>
set -eu
here=$(dirname -- "$0")

case $1 in
  *.deb)
    apt-get update -qq
    DEBIAN_FRONTEND=noninteractive apt-get install -yqq --no-install-recommends "$1" >/dev/null
    pinmap-mcp --version
    /opt/pinmap-mcp/python/bin/python3 -I "$here/smoke.py" pinmap-mcp
    # A user without write access can run it, and removing it leaves nothing in /opt
    su -s /bin/sh nobody -c 'pinmap-mcp --version'
    test -f /etc/pinmap-mcp/config.toml
    apt-get purge -yqq pinmap-mcp >/dev/null
    test ! -e /opt/pinmap-mcp && test ! -e /etc/pinmap-mcp
    ;;
  *.tgz)
    npm install -g --silent "$1"
    pinmap-mcp --version
    "$(npm root -g)"/pinmap-mcp-linux-*/python/bin/python3 -I "$here/smoke.py" npx -y "file:$1"
    ;;
esac
