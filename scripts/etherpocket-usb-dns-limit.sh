#!/bin/sh
# Reserve dnsmasq TCP worker capacity on the single-peer debug USB link.
set -eu
action=${1:?expected start or stop}
ipv4=/usr/sbin/iptables-legacy
ipv6=/usr/sbin/ip6tables-legacy
rule() {
    tool=$1
    operation=$2
    "$tool" -w 5 "$operation" INPUT -i usb0 -p tcp --dport 53 --syn \
        -m connlimit --connlimit-above 6 --connlimit-mask 0 --connlimit-saddr \
        -m comment --comment etherpocket-usb-dns -j DROP
}
case "$action" in
    start)
        added_v4=false
        if ! rule "$ipv4" -C 2>/dev/null; then
            rule "$ipv4" -I
            added_v4=true
        fi
        if ! rule "$ipv6" -C 2>/dev/null && ! rule "$ipv6" -I; then
            if "$added_v4"; then rule "$ipv4" -D; fi
            exit 1
        fi
        ;;
    stop)
        for tool in "$ipv4" "$ipv6"; do
            if rule "$tool" -C 2>/dev/null; then rule "$tool" -D; fi
        done
        ;;
    *) exit 2 ;;
esac
