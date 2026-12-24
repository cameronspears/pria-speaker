# How Pria joins Wi-Fi

[Set up a speaker with its card](../README.md#connect-to-wi-fi) · [See the hardware results](../README.md#what-we-tested)

This folder contains the phone page, the page on the speaker, the receiver source and an offline simulator. You can rebuild the public site and test the exchange with a fictional speaker. The simulator has no installer or connection to a real board.

## What happens when you scan

1. The phone loads [the setup page](enroll.html) while it still has internet. Each printed code carries the speaker’s setup password and pairing information after the `#` in the link. The page removes that part from the address bar. Keep the original link and card private.
2. The owner copies the **speaker password** and joins the locked network in Wi-Fi settings. That password can stay on the clipboard. The [speaker page](bridge.html) opens in a second tab over local HTTP. Stop if the phone shows a security warning.
3. The phone checks the speaker’s signed reply before displaying available networks. The owner picks a name and enters the **home password**. The browser encrypts those details for the speaker. The [receiver](join.c) accepts the request once and [checks the network](link.h) before asking the radio to join.
4. A successful switch can close the connection before the phone gets a reply. The page tells the owner to check Spotify on home Wi-Fi. It won’t send the same credentials again automatically.

The A31 runs the [startup script](access.sh). It restores the setup network when the old router is unavailable. Run the simulation below to test that behavior. Leave the script itself on disk. It expects the speaker’s operating system.

## Rebuild the public page

From the repository root with Python 3.9 or newer, run the following in a shell.

```sh
out=$(mktemp -d)
python3 mk-ii/spotify/setup/build.py "$out/site"
shasum -a 256 "$out/site/index.html" "$out/site/vercel.json"
```

[build.py](build.py) writes two files. The index needs the matching QR card to start setup. The page on the speaker stays separate.

| File | SHA-256 for the tested build |
| --- | --- |
| index.html | `a0b8e9937abdf8ed9f0dba6436a4e840d85085f35713e46153da1191c3581995` |
| vercel.json | `575d2e4c51442b58fc4fa47bb626373d32bbf5a6bee616fa04dc7d9f458038e4` |

## Test without a speaker

I ran these checks on an Apple silicon Mac with the Xcode command line tools, Homebrew OpenSSL 3 and json-c under `/opt/homebrew`, Node.js 22, Chrome and Playwright 1.65.2 with its WebKit browser. With those dependencies installed, run each command separately. Node needs to be able to find the `playwright` package.

```sh
cd mk-ii/spotify/setup
python3 check_ap.py
python3 simulate.py --browser webkit
python3 simulate.py --browser chrome
```

[check_ap.py](check_ap.py) substitutes temporary files and fake radio commands. All 16 simulated starts kept the setup network visible for 330 seconds. A simulated radio can’t tell you what a phone sees over the air.

[simulate.py](simulate.py) compiles the receiver with disposable keys and starts a local radio simulator. [The browser tests](enroll.cjs) intercept all requests, including the Spotify link. Sample QR codes and test files live in a temporary folder for the duration of each run.

Each browser completed 32 simulated joins and rejected one deliberately wrong password. The tests cover duplicate network names, retries, a different speaker, expired codes, interrupted replies and repeated submissions. We used iPhone 16 and Pixel 9 screen profiles. The phone profiles use taps. On desktop, Chrome uses mouse clicks. WebKit checks which control is under the pointer and presses Enter because the simulator sent desktop clicks to the page background.

[Spears Sans license](assets/OFL.txt) · [Spears design tokens license](assets/LICENSE) · [Project license](../../../LICENSE)
