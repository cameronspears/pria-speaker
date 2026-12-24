"""Test a disposable speaker on loopback. No hardware, personal details or installation."""
import base64
import struct
import argparse
from contextlib import contextmanager
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import time

from build import ASSETS, HEADERS, ORIGIN, SOURCE, credits, screen, style

SSL = Path("/opt/homebrew/opt/openssl@3")
OPENSSL = SSL/"bin/openssl"
PROBE = b"\x01\x01check-only"
DUMMY = b"\x0cPhone\xe2\x80\x99s APdemo!@# 23"
MOCK_MAC = "02:00:00:00:00:44"


def require(ok, reason):
    if not ok:
        raise AssertionError(reason)


def encode(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=")


def setup_name(card):
    return "Pria-" + hashlib.sha256(card[:256]).hexdigest()[:4].upper()


def keys(tmp, out):
    target = MOCK_MAC
    key = tmp/"receiver.der"
    subprocess.run([OPENSSL,"genpkey","-algorithm","RSA","-pkeyopt","rsa_keygen_bits:2048",
                    "-outform","DER","-out",key], check=True,stderr=subprocess.PIPE)
    public = subprocess.check_output([OPENSSL,"pkey","-in",key,"-inform","DER","-pubout"])
    (out/"public.pem").write_bytes(public)
    mod = subprocess.check_output([OPENSSL,"rsa","-in",key,"-inform","DER","-noout","-modulus"])
    n = bytes.fromhex(mod.split(b"=")[1].decode("ascii"))
    require(len(n)==256,"Wrong public key")
    secret = secrets.token_bytes(32)
    # These disposable keys live only in the temporary directory.
    (out/"card.bin").write_bytes(n+secret)
    fields = dict(private_key=key.read_bytes(),card_key=secret)
    (tmp/"unit.h").write_text('static const char unit_mac[]="'+target+'";\n'+"".join(
        f"static const unsigned char {name}[]={{"+",".join(map(str,data))+"};\n"
        for name,data in fields.items()))
    return secret


def tag(secret, purpose, nonce):
    return hmac.digest(secret, f"Pria 2 {purpose} {nonce}".encode(),"sha256")


def check_response(data, secret):
    mode, nonce, mac = data.decode("ascii").strip().split(" ")
    require(re.fullmatch("[0-9a-f]{48}",nonce) and
            hmac.compare_digest(mac,tag(secret,mode,nonce).hex()),"Invalid receipt")
    return mode,nonce


def encrypt(out, secret, nonce, details=PROBE):
    # Only fictional details or the fixed read-only check in this tool.
    require(details in (PROBE,DUMMY),"This helper accepts only fixtures")
    plain = tag(secret,"submit",nonce)[:24]+details
    box = subprocess.check_output([OPENSSL,"pkeyutl","-encrypt","-pubin","-inkey",out/"public.pem",
        "-pkeyopt","rsa_padding_mode:oaep","-pkeyopt","rsa_oaep_md:sha256",
        "-pkeyopt","rsa_mgf1_md:sha256","-pkeyopt","rsa_oaep_label:"+b"Pria Wi-Fi v1".hex()],input=plain)
    return encode(box)


@contextmanager
def mock_radio(mac):
    class Fake(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def respond(self, data):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(data if isinstance(data,bytes) else json.dumps(data).encode())

        def do_GET(self):
            cmd = self.path.removeprefix("/httpapi.asp?command=")
            if cmd == "getStatusEx":
                self.respond(dict(MAC=mac if radio.case!="foreign" else "bad",firmware="4.6.415145",
                    ssid="SoundSystem_AAAA",essid=radio.name,eth2="",apcli0="172.20.10.2" if radio.name else "0.0.0.0",
                    BSSID="02:00:00:00:00:46" if radio.name else "00:00:00:00:00:00"))
                # Each browser case starts with a fresh speaker. Keep the new
                # address for both association checks before resetting the fixture.
                if radio.case=="browser" and radio.name==DUMMY[1:13].hex():
                    radio.associated+=1
                    if radio.associated%2==0:
                        radio.name=""
            elif cmd == "wlanGetConnectState":
                self.respond(b"PAIRFAIL" if radio.case in ("badpass","retry") else b"OK" if radio.name else b"FAIL")
                if radio.case=="retry":
                    radio.case="browser"
            elif cmd == "wlanGetApListEx":
                radio.scans+=1
                def row(name):
                    return dict(ssid=name,auth="WPA2PSK",encry="AES",channel="6",extch="1")
                valid=row(DUMMY[1:13].hex().upper())
                if radio.case=="delay" and radio.scans==1: valid["ssid"]="ff"
                if radio.case=="security": valid["auth"]="OPEN"
                if radio.case=="overflow": valid["channel"]="13"
                if radio.case=="wrong": valid["ssid"]="ab"
                found=[row("46616b65"),valid]
                if radio.case in ("mesh","reverse"):
                    valid["rssi"]="92"
                    found.extend([dict(valid,channel="3",extch="0",rssi="60"),
                                  dict(valid,channel="11",rssi="100",auth="OPEN"),
                                  dict(valid,channel="1",rssi="101")])
                    if radio.case=="reverse": found.reverse()
                self.respond(dict(aplist=found))
            else:
                self.send_error(404)

        def do_POST(self):
            radio.posts+=1
            expected=(b"command=wlanConnectApEx:ssid="+DUMMY[1:13].hex().encode()+
                      b":ch=6:auth=WPA2PSK:encry=AES:pwd="+DUMMY[13:].hex().encode()+b":chext=1")
            body=self.rfile.read(int(self.headers["Content-Length"]))
            if radio.case=="browser" and body==expected.replace(DUMMY[13:].hex().encode(),b"test incorrect".hex().encode()):
                radio.case="retry"
            elif body!=expected:
                radio.bad=True
                return
            if self.path!="/httpapi.asp" or self.headers.get("Content-Type")!="application/x-www-form-urlencoded":
                radio.bad=True
                return
            if radio.case not in ("badpass","retry","uncertain"):
                radio.name=DUMMY[1:13].hex()
            if radio.case not in ("drop","uncertain"):
                self.respond(b"OK")
    with HTTPServer(("127.0.0.1",0),Fake) as radio:
        radio.case,radio.name,radio.scans,radio.posts,radio.bad = "ok","46616b65",0,0,False
        worker=Thread(target=radio.serve_forever,kwargs={"poll_interval":0.1})
        worker.start()
        try:
            yield radio
        finally:
            radio.shutdown()
            worker.join()


def native(tmp, out, mac, secret, args, browser):
    exe = out/"receiver-mac"
    with mock_radio(mac) as radio:
        subprocess.run(["cc","-I",SSL/"include",*args,"-DRADIO_PORT="+str(radio.server_port),
            SSL/"lib/libcrypto.dylib","/opt/homebrew/opt/json-c/lib/libjson-c.dylib","-o",exe],check=True)
        def result(data):
            return data.split(b"\r\n\r\n")[-1]
        def post(body):
            return result(subprocess.check_output([exe],input=body,cwd=tmp,env={},timeout=9))
        def issued():
            state,nonce=check_response(post(b"BEGIN"),secret)
            require(state=="OPEN","No invitation")
            return nonce
        def wait(want):
            for _ in range(100):
                state,_=check_response(post(b"STATE"),secret)
                if state==want: return
                if state not in ("SEARCHING","JOINING","CHECKING"): break
                time.sleep(.02)
            require(False,"Expected "+want+", got "+state)
        nonce=issued()
        ticket=encrypt(out,secret,nonce)
        require(issued()==nonce,"An unused challenge changed")
        require(all(post(body)==b"NO\n" for body in (ticket[:-1],ticket+b"!",b"",b"GET",
            encrypt(out,bytes(32),nonce),ticket[:80]+b"?"+ticket[81:])),"Accepted invalid request")
        require(issued()==nonce,"A bad request spent a valid invitation")
        # Simulate expiry by changing the monotonic timestamp in our disposable session.
        state=tmp/"pria-receiver-v2.state"
        state.write_bytes((2**32-1).to_bytes(4,"little")+state.read_bytes()[4:])
        require(post(ticket)==b"NO\n","Accepted an expired request")
        nonce=issued()
        ticket=encrypt(out,secret,nonce)
        require(check_response(post(ticket),secret)==("CHECKING",nonce),"Probe was refused")
        wait("AVAILABLE")
        require(post(ticket)==post(encrypt(out,secret,nonce))==b"NO\n" and radio.posts==0,"Replay or probe changed Wi-Fi")
        # A reboot discards the RAM file. A newly opened session must still reject the old ciphertext.
        state.rename(tmp/"previous.state")
        require(post(ticket)==b"NO\n" and issued()!=nonce and post(ticket)==b"NO\n","Power-cycle replay")
        cases=[("ok","JOINED",1),("foreign","NO_RADIO",0),("security","NO_MATCH",0),
               ("overflow","NO_MATCH",0),("wrong","NO_MATCH",0),("delay","JOINED",1),
               ("badpass","REJECTED",1),("drop","JOINED",1),("uncertain","UNCERTAIN",1),
               ("mesh","JOINED",1),("reverse","JOINED",1)]
        for case,want,posts in cases:
            radio.case,radio.scans,radio.posts,radio.name=case,0,0,"46616b65"
            nonce=issued()
            body=encrypt(out,secret,nonce,DUMMY)
            # Arm both children before releasing either input.
            pair=[subprocess.Popen([exe],cwd=tmp,env={},stdin=subprocess.PIPE,stdout=subprocess.PIPE) for _ in range(2)]
            for p in pair:
                p.stdin.write(body)
                p.stdin.close()
            replies=[result(p.stdout.read()) for p in pair]
            require(all(p.wait(timeout=9)==0 for p in pair) and replies.count(b"NO\n")==1,"Race")
            require(check_response(next(d for d in replies if d!=b"NO\n"),secret)==("SEARCHING",nonce),"Receipt")
            wait(want)
            require(radio.posts==posts and not radio.bad and post(body)==b"NO\n","Unexpected network write")
            if want=="NO_MATCH" or case=="delay":
                require(radio.scans==2,"Expected one retry before the phone times out")
        print(f"Passed {len(cases)} duplicate races, expiry, restart, wrong key, malformed codes, read-only probe and radio states")
        if browser:
            sample_cards(out)
            # The setup hotspot still answers when there is no previous router.
            radio.case,radio.name,radio.posts,radio.associated="browser","",0,0
            cmd=["node",SOURCE/"enroll.cjs",out]
            if browser=="webkit":
                cmd.append("--webkit")
            subprocess.run(cmd,check=True,timeout=240,env=dict(os.environ,PRIA_TEST_HEADERS=json.dumps(HEADERS)))
            # Only an explicit retry can send a second request. One password is
            # deliberately wrong. A missing network and a wrong radio get none.
            require(not radio.bad and radio.posts==33 and radio.associated==64,"Unexpected radio writes")
            print("32 fictional Wi-Fi joins, 64 association checks and one rejected password")


def sample_cards(out):
    key = (out / "card.bin").read_bytes()
    password = base64.b32encode(secrets.token_bytes(10))
    (out / "setup.key").write_bytes(password)
    (out / "sample.html").write_text(_home_layout(key, setup_name(key), password.decode()))
    (out / "sample-check.html").write_text(_layout(key, "v2", "check.AAAA", dict(
        TITLE="Check the spare", ALT="the spare speaker", INTRO="Fictional speaker.",
        NOTE="Your speaker is <span>SoundSystem_AAAA</span>.",
        DETAIL="This check won’t change Pria’s Wi-Fi.", EXTRA="strong span{white-space:nowrap}")))


def _home_layout(key,ssid,password):
    if ssid!=setup_name(key) or not re.fullmatch(r"[A-Z2-7]{16}",password):
        raise ValueError("Check the pairing details.")
    return _layout(key,"v3",f"wifi.{ssid[-4:]}.{password}",
                   dict(TITLE="Connect Pria",ALT="Pria",
                        INTRO="Plug in Pria. With your phone on home Wi-Fi, scan this code.",
                        NOTE="1. Tap <b>Copy Pria’s password</b> on the setup page. In Wi-Fi settings, "
                             f"join the locked network {ssid} and paste the password. "
                             "Stay connected if you see “No Internet.”",
                        DETAIL="2. Return to the setup page and tap <b>I joined Pria</b>. "
                               "Choose your home Wi-Fi and enter its password.",
                        REMAINING='<p class="note">3. Rejoin home Wi-Fi on your phone. '
                               "Play a song in Spotify, tap <b>Devices</b> and choose <b>Pria</b>.</p>"
                               '<p class="note small">Keep this card private. Scan it again if you move.</p>',
                        EXTRA=""))


def _layout(key,version,route,copy):
    value = f"{ORIGIN}/#{version}.{encode(key[:256]).decode('ascii')}.{encode(key[256:]).decode('ascii')}.{route}"
    with TemporaryDirectory() as temp:
        folder=Path(temp)
        tool=folder/"qr"
        subprocess.run(["clang","-fobjc-arc","-framework","AppKit","-framework","CoreImage",
                        "-framework","CoreGraphics","-framework","PDFKit",SOURCE/"qr.m","-o",tool],check=True)
        subprocess.run([tool,folder/"card.png"],input=value.encode("ascii"),check=True)
        raw=(folder/"card.png").read_bytes()
    pixels=struct.unpack(">I",raw[16:20])[0]
    if not pixels or pixels%16:
        raise ValueError("Unexpected QR dimensions.")
    template=(SOURCE/"insert.html").read_text()
    copy.setdefault("REMAINING","")
    values=dict(STYLE=style(),SVG=(ASSETS/"mark-ii.svg").read_text(),LINK=value,
                QR=base64.b64encode(raw).decode(),PIXELS=str(pixels),
                WIDE=str(pixels//4),MID=str(3*pixels//16),**copy)
    result=re.sub(r"__([A-Z]+)__",lambda match:values[match[1]],template)
    return result + credits()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=("chrome", "webkit"))
    args = parser.parse_args()
    os.umask(0o077)
    with TemporaryDirectory(prefix="pria-test-") as folder:
        out = Path(folder)
        tmp = out / "native"
        tmp.mkdir()
        secret = keys(tmp, out)
        flags = ["-Oz", "-Wall", "-Wextra", "-Werror", "-I", tmp, SOURCE / "join.c"]
        (out / "pria.html").write_bytes(screen("bridge"))
        (out / "phone.html").write_bytes(screen("enroll"))
        native(tmp, out, MOCK_MAC, secret, flags, args.browser)


if __name__ == "__main__":
    main()
