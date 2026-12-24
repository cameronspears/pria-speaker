"""Run the shipped access point script against a temporary folder and fake radio."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from secrets import token_hex


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def check_ap():
    with TemporaryDirectory() as scratch:
        folder = Path(scratch)
        script = Path(__file__).with_name("access.sh").read_text()
        for source, fixture in (
            ("/etc/Wireless/RT2860", "."), ("/etc_ro/pria-radio.conf", "policy"),
            ("/etc_ro/Wireless/RT2860AP/RT2860_default_vlan", "fallback"),
            ("/bin/ralink_init", "./generate"), ("/bin/iwpriv", "./record"),
            ("/sbin/ifconfig", "./address"), ("/sys/class/net/apcli0/carrier", "carrier"),
            ("/sys/class/net/ra0/ifindex", "index"), ("/sys/class/net/ra0/flags", "flags"),
            ("/sys/class/net/apcli0/flags", "wifi"), ("/sys/class/net/eth2/flags", "lan"),
            ("/sys/class/net/eth2/carrier", "wired"), ("/proc/uptime", "uptime"), ("/tmp/", "tmp/"),
            ("/proc/net/route", "route"), ("sleep 3", "tick")
        ):
            require(source in script, "Radio test is stale")
            script = script.replace(source, fixture)
        for name, body in (
            ("generate", '[ "$*" = "make_wireless_config rt2860" ] && [ ! -f fail ] && cp fixture RT2860.tmp'),
            ("record", 'echo "$*" >> attempts\n[ -f ready ] || exit 1\necho "$*" >> result'),
            ("address", '[ "$*" = apcli0 ] && cat station'),
        ):
            (folder/name).write_text("#!/bin/sh\n"+body+"\n")
            (folder/name).chmod(0o700)
        (folder/"ap").write_text(script)
        (folder/"tmp").mkdir()

        def run(*args, ok=True):
            out = subprocess.run(["/bin/sh", *args], cwd=folder, env={"PATH":"/bin:/usr/bin","LC_ALL":"C"},
                                 timeout=15, capture_output=True)
            require(not out.stdout and not out.stderr and (out.returncode==0)==ok, "Setup script failed")

        data = (b"SSID1=Pria-AAAA\nAuthMode=WPA2PSK\nEncrypType=AES\nWPAPSK1=" + token_hex(32).encode()
                + b"\nHideSSID=0\nDefaultKeyID=2\nWscConfMode=0\nWscModeOption=0\n")
        # Read the name and security straight from the boot file, before the
        # watcher can issue a command. The driver may reload it between ticks.
        require(b"\nAuthMode=WPA2PSK\nEncrypType=AES\n" in data and b"\nHideSSID=0\n" in data,
                "The first profile must already be visible and locked")
        policy = folder/"policy"
        live = folder/"RT2860.dat"
        fixture = folder/"fixture"
        station = b"ApCliEnable=1\nApCliAuthMode=WPA2PSK\nApCliEncrypType=AES\nApCliSsid=Example\nChannel=6\n"
        prefix = b"# sample\nDefault\nBssidNum=1\n"
        unsafe = b"SSID1=Old\nWscConfMode=7\nWscModeOption=1\nHideSSID=1\nWPAPSK1=dummy-value\n"
        policy.write_bytes(data)
        (folder/"fallback").write_bytes(prefix+data)
        (folder/"fail").touch()
        (folder/"RT2860.tmp").write_bytes(prefix+unsafe+station)
        run("ap","ready",ok=False)
        run("ap","config",ok=False)
        run("ap","ready")
        startup=b"# sample\nDefault\n"+data+b"BssidNum=1\n"
        require(live.read_bytes()==startup, "The boot fallback must be visible and locked")
        live.write_bytes(prefix+unsafe+b"AuthMode=OPEN\nEncrypType=NONE\n"+station)
        run("ap","config",ok=False)
        run("ap","ready")
        require(station in live.read_bytes() and b"OPEN" not in live.read_bytes(),
                "An old open profile survived a failed refresh")
        (folder/"fail").unlink()
        for mode, cipher in (("OPEN","NONE"), ("WPAPSKWPA2PSK","AES"), ("WPA2PSK","TKIP")):
            for suffix in ("","1"):
                row = f"AuthMode{suffix}={mode}\nEncrypType{suffix}={cipher}\n".encode()
                fixture.write_bytes(prefix+unsafe+row+row+station)
                run("ap","config")
                run("ap","ready")
                require(live.read_bytes()==startup+station,
                        "Unsafe values survived or station settings changed")
                require(live.stat().st_mode&0o077==0, "World-readable profile")
        prior = live.read_bytes()
        for bad, settings in (
            (b"",data), (prefix+prefix+station,data), (prefix.replace(b"=1",b"=2")+station,data),
            (prefix,data), (prefix+station,b""), (prefix+station,data.replace(b"WPA2PSK",b"OPEN")),
            (prefix+station,data.replace(b"WPAPSK1",b"Missing")), (prefix+station,data+b"AuthMode=OPEN\n"),
            (prefix+station,data.replace(b"WscConfMode=0",b"WscConfMode=7"))
        ):
            fixture.write_bytes(bad)
            policy.write_bytes(settings)
            run("ap","config",ok=False)
            require(live.read_bytes()==prior, "Damaged settings replaced a working profile")
        policy.write_bytes(data)
        live.write_bytes(prior+b"AuthMode=OPEN\n")
        run("ap","ready",ok=False)
        live.write_bytes(prior)
        lock = folder/"pria.lock"
        lock.mkdir()
        run("ap","config",ok=False)
        lock.rmdir()
        fixture.write_bytes(prefix+unsafe+station)
        (folder/"route").write_text("")
        live.write_bytes(prior.replace(b"HideSSID=0",b"HideSSID=1"))
        run("ap","config")
        require(live.read_bytes()==prior, "An offline refresh kept the old hidden name")
        # Each tick models 3 seconds, with no Wi-Fi for the first 10 minutes.
        # Simulate missing DHCP, failed associations, renewals and an AP restart.
        ticks = """
        n=0
        tick() {
            n=$((n+1))
            case "$n" in
                1) [ ! -f result ] || exit 10 ;;
                3) : > ready ;;
                10) sh ap config && grep -q '^HideSSID=0$' RT2860.dat || exit 11 ;;
                11) cp fallback RT2860.dat && grep -q '^HideSSID=0$' RT2860.dat || exit 15 ;;
                12) sh ap config && grep -q '^HideSSID=0$' RT2860.dat || exit 16 ;;
                201) echo 'apcli0 00000000 01010101 0003' > route ;;
                208) echo 1 > carrier ;;
                215) echo ' inet addr:192.0.2.5  Mask:255.255.255.0' > station ;;
                219) echo 0 > carrier ;;
                220) echo 1 > carrier ;;
                224) [ "$(wc -l < result)" -eq 1 ] || exit 12 ;;
                226) [ "$(wc -l < result)" -eq 2 ] || exit 13 ;;
                227) sh ap config && grep -q '^HideSSID=1$' RT2860.dat || exit 14 ;;
                228) echo 0 > carrier; sh ap config && grep -q '^HideSSID=0$' RT2860.dat || exit 17 ;;
                229) echo 1 > carrier ;;
                235) grep -q '^HideSSID=1$' RT2860.dat || exit 18 ;;
                236) echo 0 > carrier ;;
                240) echo 1 > carrier ;;
                248) echo 3 > index ;;
                252) echo 0x1002 > flags ;;
                253) echo 0x1003 > flags ;;
                260) exit 0 ;;
            esac
        }
        echo 'ra0 00000000 01010101 0003' > route
        echo 0 > carrier
        echo 2 > index
        echo 0x1003 > flags
        echo ' inet addr:0.0.0.0' > station
        . ./ap watch
        """
        run("-c",ticks,"test","watch")
        run("-c",'tick() { n=$((n+1)); [ "$n" -lt 8 ] || exit 0; }; n=0; . ./ap watch',"test","watch")
        changes = (folder/"result").read_text().splitlines()
        require(changes==["ra0 set HideSSID="+v for v in "01101111"], "Unexpected visibility change")
        require(len((folder/"attempts").read_text().splitlines())==9, "Unexpected control traffic")
        print("Six locked rewrites, nine rejected updates, boot fallback and 268 simulated checks passed.")

        # Model what the driver shows, independently of what the service asked
        # for. A reload between polls can keep the same interface number.
        (folder/"record").write_text("""#!/bin/sh
            [ "$1 $2" = 'ra0 set' ] || exit 1
            if [ -f ignore ]; then mv ignore ignored; exit 0; fi
            echo "$3" > beacon
        """)
        (folder/"address").write_text("""#!/bin/sh
            case "$*" in
                apcli0|ra0|eth2)
                    echo "$1   Link encap:Ethernet"
                    case "$1" in apcli0) cat station ;; ra0) cat ip ;; eth2) cat ethernet ;; esac
                    case "$(cat response)" in
                        local6) echo '          inet6 addr: fe80::222:6cff:fe00:1/64 Scope:Link' ;;
                        global6) echo '          inet6 addr: 2001:db8::1/64 Scope:Global' ;;
                        malformed6) echo '          inet6 addr: fe80::222:6cff:fe00:1/64 Scope:Link inet addr:192.0.2.1' ;;
                    esac
                    echo ' BROADCAST MULTICAST  MTU:1500  Metric:1'
                    echo ' RX packets:0 errors:0 dropped:0 overruns:0 frame:0'
                    case "$(cat response):$1" in
                        partial:apcli0|broken:ra0) exit 0 ;;
                        sleep:ra0) echo 0x1002 > wifi ;;
                        stalled:ra0) echo '120.00 0' > uptime ;;
                    esac
                    echo ' TX packets:0 errors:0 dropped:0 overruns:0 carrier:0' ;;
                'ra0 10.10.10.254 netmask 255.255.255.0 up')
                    cat uptime >> wakes
                    [ ! -f refused ] || exit 1
                    echo 0x1003 > flags
                    echo ' inet addr:10.10.10.254  Mask:255.255.255.0' > ip
                    grep '^HideSSID=' RT2860.dat > beacon ;;
                *) echo 'Unknown radio command' >&2; exit 1 ;;
            esac
        """)
        cold="""
        n=0
        scenario=$2
        case "$scenario" in move|moveip) end=200 ;; *) end=150 ;; esac
        tick() {
            n=$((n+1))
            echo "$((n*3)).00 0" > uptime
            case "$n:$scenario" in
                1:move|1:recover|1:moveip|70:recover)
                    echo 1 > carrier
                    echo ' inet addr:192.0.2.5  Mask:255.255.255.0' > station
                    echo 'apcli0 00000000 01010101 0003' >> route ;;
                50:move|50:recover|50:moveip)
                    grep -q '^HideSSID=1$' RT2860.dat || exit 20
                    echo 'Iface Destination Gateway Flags' > route
                    : > station; : > ip
                    if [ "$scenario" != moveip ]; then echo 0x1002 > flags; fi ;;
                4:reset) grep '^HideSSID=' fallback > beacon ;;
                4:refresh) cp fallback RT2860.dat; sh ap config; grep '^HideSSID=' RT2860.dat > beacon ;;
                4:slow) echo 0x1003 > flags ;;
                4:lostip) : > ip ;;
                4:retained) echo 0x1002 > flags ;;
                6:virtual|6:lease|6:flap) echo 0x1002 > flags; : > ip ;;
                25:lease) echo ' inet addr:192.0.2.7  Mask:255.255.255.0' > station ;;
                28:cable) echo ' inet addr:192.0.2.4  Mask:255.255.255.0' > ethernet ;;
                26:flap) echo 0 > carrier ;;
                27:flap) echo 1 > carrier ;;
                4:disabled) echo 0x1002 > flags; : > ip ;;
                19:late) echo 0x1002 > flags; : > ip ;;
                25:late) echo 19 > index ;;
                33:late) echo 20 > index ;;
                20:locked) mkdir pria.lock ;;
                21:locked) rmdir pria.lock ;;
            esac
            case "$scenario" in
                active|cable|badlan|flap|lease|unreadable|global6|malformed6|standby|wired|route|carrier|resetting|upgrade|existing|refused|unsafe|late|unknown|sleep|stalled|partial|broken)
                    if [ "$n" = 45 ]; then exit 0; fi
                    return 0 ;;
            esac
            case "$scenario" in
                recover) if [ "$n" = 105 ]; then exit 0; fi; return 0 ;;
                move|moveip) if [ "$n" -lt 90 ]; then return 0; fi ;;
            esac
            if [ "$n" -ge 40 ]; then
                read -r state < beacon
                read -r hardware < flags
                [ "$state" = HideSSID=0 ] && [ "$hardware" = 0x1003 ] && [ -s ip ] || exit 15
            fi
            if [ "$n" = "$end" ]; then exit 0; fi
        }
        echo 'Iface Destination Gateway Flags' > route
        echo '0.0 0' > uptime
        echo ' inet addr:10.10.10.254  Mask:255.255.255.0' > ip
        : > ethernet
        : > station
        : > wakes
        echo "$scenario" > response
        echo 0 > carrier
        echo 0 > wired
        echo 0x1003 > wifi
        echo 0x1002 > lan
        echo 0x1003 > flags
        rm -f tmp/factory_resetting tmp/upgrade.type refused
        if [ -d tmp/pria-ap-once ]; then rmdir tmp/pria-ap-once; fi
        sh ap config || exit 16
        grep '^HideSSID=' RT2860.dat > beacon
        case "$scenario" in
            absent) while :; do tick; done ;;
            ignored) : > ignore ;;
            virtual|lease|flap|move|moveip|recover|normal|reset|refresh|disabled|late|retained|lostip) ;;
            slow) echo 0x1002 > flags ;;
            *) echo 0x1002 > flags; : > ip ;;
        esac
        case "$scenario" in
            standby) echo 0x1002 > wifi ;;
            wired) echo 0x1003 > lan; echo 1 > wired; echo ' inet addr:192.0.2.2  Mask:255.255.255.0' > ethernet ;;
            switch) echo 0x1003 > lan; echo 1 > wired; echo 1 > carrier ;;
            active) echo 0x1003 > lan; echo 1 > wired; echo 1 > carrier; echo 'eth2 00000000 01010101 0003' >> route ;;
            badlan) echo 0x1003 > lan; : > wired ;;
            cable) echo 0x1003 > lan; echo 1 > wired; echo 1 > carrier ;;
            route) echo 'eth2 00000000 01010101 0003' >> route ;;
            carrier) echo 1 > carrier; echo ' inet addr:192.0.2.7  Mask:255.255.255.0' > station ;;
            virtual|lease|flap) echo 1 > carrier ;;
            unreadable) : > carrier ;;
            resetting) : > tmp/factory_resetting ;;
            upgrade) : > tmp/upgrade.type ;;
            existing) echo ' inet addr:192.0.2.3' > ip ;;
            refused) : > refused ;;
            unsafe) echo 'AuthMode=OPEN' >> RT2860.dat ;;
            unknown) : > wifi ;;
        esac
        . ./ap watch
        """
        (folder/"tmp/web").mkdir()
        starts=("normal","absent","reset","refresh","ignored","slow","down","disabled","locked","lostip","retained","local6","virtual","switch","move","moveip")
        guards=("active","cable","badlan","recover","lease","flap","unreadable","global6","malformed6","standby","wired","route","carrier","resetting","upgrade","existing","refused",
                "unknown","late","partial","broken","sleep","stalled","unsafe")
        reasons={"normal":"assigned","standby":"station","wired":"wired","route":"route",
                 "carrier":"link","resetting":"maintenance","upgrade":"maintenance",
                 "existing":"address","broken":"address","unknown":"station"}
        for case in starts+guards:
            run("-c",cold,"test","watch",case)
            expected=["60.00 0"] if case in ("down","disabled","refused","lostip","retained","local6") else []
            if case in ("move","moveip"): expected=["246.00 0"]
            if case in ("virtual","switch"): expected=["90.00 0"]
            if case=="locked": expected=["63.00 0"]
            require((folder/"wakes").read_text().splitlines()==expected, "Unexpected recovery in "+case)
            if case in reasons:
                events=(folder/"tmp/web/pria-boot.txt").read_text().split()[1:]
                require(reasons[case] in events, "Missing startup reason for "+case)
                if case not in ("resetting","upgrade"):
                    radio={"normal":"1:own","broken":"0:unknown","existing":"0:unknown"}.get(case,"0:none")
                    require(f"{reasons[case]}:{radio}:visible" in events, "Missing radio snapshot for "+case)
            if case in ("lostip","retained","normal","down"):
                report=(folder/"tmp/web/pria-boot.txt").read_text().split()
                require(len(report)==49 and set(report)<=set("untouched restored retained lostip down finished waiting assigned assigned:1:own:visible".split()),
                        "Unexpected boot report")
                require((report[0]=="untouched" if case=="normal" else report[0]=="restored" and case in report),
                        "Wrong recovery report")
            extra=b"AuthMode=OPEN\n" if case=="unsafe" else b""
            visible=startup.replace(b"HideSSID=0",b"HideSSID=1") if case=="recover" else startup
            require(live.read_bytes()==visible+station+extra, "Startup changed radio security or station settings")
        print(f"{len(starts)} simulated starts kept the setup interface up with its address and visible profile for 330 seconds. {len(guards)} recovery guards passed.")


if __name__=="__main__":
    check_ap()
