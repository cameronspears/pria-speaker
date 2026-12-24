#!/bin/sh
# One owner for the setup network. Never put either password on a command line.
set -eu
umask 077
folder=/etc/Wireless/RT2860
profile=$folder/RT2860.dat
pending=$folder/RT2860.tmp
settings=/etc_ro/pria-radio.conf
fallback=/etc_ro/Wireless/RT2860AP/RT2860_default_vlan
lock=$folder/pria.lock
build=$folder/pria.$$
# Use the same filter to remove old settings and check the resulting profile.
fields='
/^[[:space:]]*SSID[0-9]*[[:space:]]*=/p
/^[[:space:]]*AuthMode[0-9]*[[:space:]]*=/p
/^[[:space:]]*EncrypType[0-9]*[[:space:]]*=/p
/^[[:space:]]*WPAPSK[0-9]*[[:space:]]*=/p
/^[[:space:]]*DefaultKeyID[0-9]*[[:space:]]*=/p
/^[[:space:]]*HideSSID[0-9]*[[:space:]]*=/p
/^[[:space:]]*WscConfMode[0-9]*[[:space:]]*=/p
/^[[:space:]]*WscModeOption[0-9]*[[:space:]]*=/p'

# The sealed policy has exactly eight ordered fields.
valid() {
    [ -s "$1" ] || return 1
    [ "$(grep -c '^Default$' "$1")" = 1 ] || return 1
    [ "$(grep '^[[:space:]]*BssidNum[[:space:]]*=' "$1")" = BssidNum=1 ] || return 1
    actual=$(sed -n "$fields" "$1") || return 1
    expected=$(sed "s/^HideSSID=0$/HideSSID=$2/" "$settings") || return 1
    # This BusyBox runs [ as an external applet. Match within the shell.
    case "$actual" in "$expected") ;; *) return 1 ;; esac
    {
        read -r name && read -r auth && read -r cipher && read -r key &&
        read -r hidden && read -r index && read -r wps && read -r option || return 1
        if read -r extra; then return 1; fi
    } < "$settings"
    case "$name" in SSID1=Pria-[A-F0-9][A-F0-9][A-F0-9][A-F0-9]) ;; *) return 1 ;; esac
    case "$key" in WPAPSK1=*) key=${key#WPAPSK1=} ;; *) return 1 ;; esac
    case "$key" in *[!0-9a-f]*) return 1 ;; esac
    [ "${#key}" = 64 ] && [ "$auth" = AuthMode=WPA2PSK ] && [ "$cipher" = EncrypType=AES ] &&
    [ "$hidden" = HideSSID=0 ] && [ "$index" = DefaultKeyID=2 ] &&
    [ "$wps" = WscConfMode=0 ] && [ "$option" = WscModeOption=0 ]
}

lock_profile() {
    mkdir "$lock" 2>/dev/null || return 1
    trap 'rm -f "$pending" "$build" "$build.conf"; rm -r "$lock"' 0
    trap 'exit 1' 1 2 15
}

publish() {
    # Only this service can replace the live file. Leave ApCli* lines alone.
    delete=$(echo "$fields" | sed 's/p$/d/') || return 1
    sed "s/^HideSSID=0$/HideSSID=$2/" "$settings" > "$build.conf" || return 1
    sed -e "$delete" -e "/^Default$/r $build.conf" "$1" > "$build" || return 1
    valid "$build" "$2" && mv "$build" "$profile"
}

configure() {
    mkdir -p "$folder" || return 1
    lock_profile || return 1
    # Start with the locked name visible, even without the watcher. Only an
    # established connection can carry a hidden name across a refresh.
    if ! valid "$profile" 1 && ! valid "$profile" 0; then
        if [ ! -s "$profile" ] || ! publish "$profile" 0; then
            publish "$fallback" 0 || return 1
        fi
    fi
    state=0
    if grep -q '^HideSSID=1$' "$profile"; then
        if online; then state=1; else publish "$profile" 0 || return 1; fi
    fi
    rm -f "$pending"
    /bin/ralink_init make_wireless_config rt2860 || return 1
    [ -s "$pending" ] && grep -q '^Channel=' "$pending" &&
        grep -q '^ApCliEnable=' "$pending" && grep -q '^ApCliEncrypType=' "$pending" || return 1
    publish "$pending" "$state"
}

online() {
    # A DHCP lease can expire before the route disappears. Require the
    # station's own link and address as well as a gateway.
    while read -r iface destination gateway flags rest; do
        [ "$iface" = apcli0 ] && [ "$destination" = 00000000 ] &&
            [ "$gateway" != 00000000 ] && [ "$((0x$flags & 3))" = 3 ] || continue
        [ -r /sys/class/net/apcli0/carrier ] && [ "$(cat /sys/class/net/apcli0/carrier)" = 1 ] || continue
        /sbin/ifconfig apcli0 | grep -q 'inet addr:[1-9]' && return 0
    done < /proc/net/route
    return 1
}

visibility() (
    lock_profile || exit 1
    if ! grep -q "^HideSSID=$1$" "$profile"; then
        publish "$profile" "$1" || exit 1
    fi
    valid "$profile" "$1" && /bin/iwpriv ra0 set "HideSSID=$1"
)

# Arylic can clear the setup address and stop ra0 as well as hiding its
# name. Never wake a sleeping station, replace a connection or change a route.
offline_station() {
    reason=maintenance
    [ ! -e /tmp/factory_resetting ] && [ ! -e /tmp/factory_restore_flag ] &&
        [ ! -e /tmp/upgrade.type ] || return 1
    reason=station
    read -r sta < /sys/class/net/apcli0/flags && [ "$((sta & 1))" = 1 ] || return 1
    reason=link
    read -r link < /sys/class/net/apcli0/carrier || return 1
    # The virtual interface can report carrier without a router.
    case "$link" in
        0) delay=30 ;;
        1) address_state apcli0 || return 1; delay=60 ;;
        *) return 1 ;;
    esac
    reason=wired
    read -r lan < /sys/class/net/eth2/flags || return 1
    if [ "$((lan & 1))" = 1 ]; then
        read -r wired < /sys/class/net/eth2/carrier || return 1
        # The internal switch can report a link with no cable. Require
        # a full minute without an address or default route.
        case "$wired" in
            0) ;;
            1) address_state eth2 || return 1; delay=60 ;;
            *) return 1 ;;
        esac
    fi
    reason=route
    read -r label rest < /proc/net/route && [ "$label" = Iface ] || return 1
    while read -r iface destination rest; do
        [ "$destination" != 00000000 ] || return 1
    done < /proc/net/route
    return 0
}

# The A31's BusyBox prints both counters after any address. An empty or
# partial reply cannot tell us whether an address is already in use.
address_state() {
    summary=$(/sbin/ifconfig "$1") || return 1
    case "$summary" in
        "$1 "*'Link encap:Ethernet'*' MTU:'*'RX packets:'*'TX packets:'*' carrier:'[0-9]*) ;;
        *) return 1 ;;
    esac
    # BusyBox lists the automatic IPv6 link-local address even with
    # no router. Strip only a complete EUI-64 line from this driver.
    case "$summary" in
        *'inet6 addr: fe80::'*)
            word='[0-9a-f]\{1,4\}'
            summary=$(echo "$summary" | sed "/^[[:space:]]*inet6 addr: fe80::$word:$word:$word:$word\/64 Scope:Link[[:space:]]*$/d") || return 1 ;;
    esac
    case "$summary" in
        *inet*inet*) return 1 ;;
        *'inet addr:10.10.10.254 '*'Mask:255.255.255.0'*) [ "$1" = ra0 ] || return 1; addr=own ;;
        *inet*) return 1 ;;
        *) addr=none ;;
    esac
}

restore_setup() (
    lock_profile || exit 75
    valid "$profile" 0 || valid "$profile" 1 || exit 1
    address_state apcli0 && address_state ra0 &&
        [ "$addr" = "$3" ] || exit 1
    offline_station && [ "$link" = "$4" ] && read -r clock rest < /proc/uptime &&
        [ "${clock%%.*}" -ge "$((window+60))" ] && [ "${clock%%.*}" -lt "$((window+120))" ] || exit 1
    read -r current < /sys/class/net/ra0/ifindex && [ "$current" = "$1" ] &&
        read -r flag < /sys/class/net/ra0/flags && [ "$((flag & 1))" = "$2" ] || exit 1
    # One attempt per boot, even if the helper restarts or the driver refuses.
    mkdir /tmp/pria-ap-once 2>/dev/null || exit 1
    if ! valid "$profile" 0; then publish "$profile" 0 || exit 1; fi
    /sbin/ifconfig ra0 10.10.10.254 netmask 255.255.255.0 up &&
        read -r flag < /sys/class/net/ra0/flags && [ "$((flag & 1))" = 1 ] &&
        /sbin/ifconfig ra0 | grep -q 'inet addr:10[.]10[.]10[.]254 ' || exit 1
)

boot_check() {
    # Give the factory service a minute. Only intervene in the second
    # minute after 30 seconds of failure, or 60 with carrier.
    if [ ! -r /proc/uptime ] || ! read -r clock rest < /proc/uptime || [ "${clock%%.*}" -ge "$((window+120))" ]; then
        startup=finished
    elif ! offline_station; then
        startup=$reason
    elif ! address_state ra0; then
        startup=address
    elif [ "$((flags & 1))" = 1 ] && [ "$addr" = own ]; then
        startup=assigned
    elif [ "$startup" != "fault:$link:$id:$((flags & 1)):$addr" ]; then
        startup=fault:$link:$id:$((flags & 1)):$addr
        since=${clock%%.*}
    elif [ "${clock%%.*}" -ge "$((window+delay+30))" ] && [ "$((${clock%%.*}-since))" -ge "$delay" ]; then
        # A concurrent profile refresh did not spend the one attempt.
        if restore_setup "$id" "$((flags & 1))" "$addr" "$link"; then
            result=restored
            startup=finished
        elif [ "$?" != 75 ]; then
            result=refused
            startup=finished
        fi
    fi
}

# Store the first 48 decisions in RAM. Expose only fixed labels, never the
# profile, addresses, network names or shell output. A missing web directory
# must not stop the watcher.
record_boot() {
    case "$startup" in
        connected) event=finished ;;
        fault:*:0:own) event=retained ;;
        fault:*:1:none) event=lostip ;;
        fault:*:0:none) event=down ;;
        waiting|finished|maintenance|station|link|wired|route|address|assigned|missing) event=$startup ;;
        *) event=unknown ;;
    esac
    # Sample independently even when a virtual link blocks recovery.
    # Use a subshell so these reads cannot change the recovery decision.
    case "$event" in
        station|link|wired|route|assigned|address)
            if [ "$ticks" -lt 48 ] && [ "$((ticks % 5))" = 0 ]; then
                event=$(
                    address_state ra0 || addr=unknown
                    if valid "$profile" 0; then mode=visible
                    elif valid "$profile" 1; then mode=hidden
                    else mode=unknown; fi
                    echo "$event:$((flags & 1)):$addr:$mode"
                )
            fi ;;
    esac
    if [ "$ticks" -lt 48 ]; then
        history="$history $event"
        ticks=$((ticks+1))
    fi
    if [ -d /tmp/web ] && [ ! -L /tmp/web ] && [ ! -d /tmp/web/pria-boot.txt ]; then
        echo "$result$history" > "$folder/pria.watch/report" &&
            mv -f "$folder/pria.watch/report" /tmp/web/pria-boot.txt &&
            [ "$ticks" = 48 ] && ticks=49
    fi
    return 0
}

watch() {
    mkdir "$folder/pria.watch" 2>/dev/null || return 1
    trap 'rm -r "$folder/pria.watch"' 0
    trap 'exit 1' 1 2 15
    previous=unknown
    samples=0
    startup=waiting
    window=0
    ticks=0
    history=
    result=untouched
    while :; do
        # Only hide the name after five connected checks. Require three
        # offline checks before reversing a successful join.
        if online; then
            startup=connected
            if [ "$samples" -lt 0 ]; then samples=0; fi
            if [ "$samples" -lt 5 ]; then samples=$((samples+1)); fi
        else
            if [ "$samples" -gt 0 ]; then samples=0; fi
            if [ "$samples" -gt -3 ]; then samples=$((samples-1)); fi
        fi
        # After a router change, allow one new observation window. Never
        # reset the per-boot limit on bringing up the setup interface.
        if [ "$startup" = connected ] && [ "$samples" = -3 ]; then
            startup=finished
            if [ ! -d /tmp/pria-ap-once ] && [ -r /proc/uptime ] && read -r clock rest < /proc/uptime; then
                window=${clock%%.*}
                startup=waiting
            fi
        fi
        if [ ! -r /sys/class/net/ra0/ifindex ] || ! read -r id < /sys/class/net/ra0/ifindex ||
            ! read -r flags < /sys/class/net/ra0/flags; then
            previous=unknown
            case "$startup" in connected|finished) ;; *) startup=missing ;; esac
        elif [ "$((flags & 1))" = 0 ]; then
            previous=unknown
            case "$startup" in connected|finished) ;; *) boot_check ;; esac
        elif [ "$samples" = 5 ] || [ "$samples" = -3 ]; then
            case "$startup" in connected|finished) ;; *) boot_check ;; esac
            if [ "$samples" = 5 ]; then next=1; else next=0; fi
            # A profile refresh during a short disconnect can expose the
            # name without changing the interface number or the last command.
            if [ "$previous" != "$id:$next" ] || ! grep -q "^HideSSID=$next$" "$profile"; then
                previous=unknown
                if visibility "$next"; then previous=$id:$next; fi
            fi
        elif [ "$startup" != finished ] && [ "$startup" != connected ]; then
            startup=waiting
        fi
        if [ "$ticks" -le 48 ]; then record_boot || :; fi
        sleep 3
    done
}

case "$1" in
    config) configure ;;
    ready) valid "$profile" 1 || valid "$profile" 0 ;;
    watch) watch ;;
    *) exit 2 ;;
esac
