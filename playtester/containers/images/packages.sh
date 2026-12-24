#!/bin/sh
# Installs Ubuntu packages and leaves no lists behind. Behind a proxy, `https_proxy` is set, and /run/secrets/ca may
# hold the certificates to trust: they are used for this one step and never become a part of the image.
set -eu
list=/etc/apt/sources.list.d/ubuntu.sources
options="-o Acquire::Retries=3 -o APT::Keep-Downloaded-Packages=false"
if [ -n "${https_proxy:-}" ]; then
    cp "$list" /tmp/sources
    # Many such proxies pass on nothing but encrypted connections.
    sed -i 's,http://,https://,g' "$list"
    if [ -f /run/secrets/ca ]; then options="$options -o Acquire::https::CAInfo=/run/secrets/ca"; fi
fi
export DEBIAN_FRONTEND=noninteractive
# shellcheck disable=SC2086 # the options are several words on purpose
{
    apt-get $options update -qq
    apt-get $options install -y -qq --no-install-recommends "$@"
}
if [ -f /tmp/sources ]; then mv /tmp/sources "$list"; fi
rm -rf /var/lib/apt/lists/* /var/log/apt /var/log/dpkg.log /var/cache/debconf/*-old
