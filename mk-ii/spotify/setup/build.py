"""Reproduce the two public phone files. No private cards or board access."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
ASSETS = SOURCE / "assets"
ORIGIN = "https://pria-mark-ii-link.vercel.app"
HEADERS = {
    "Content-Security-Policy": "frame-ancestors 'none'; base-uri 'none'; object-src 'none'; worker-src 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "X-Robots-Tag": "noindex, nofollow",
    "Cache-Control": "no-store",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
}


def style(fonts=True):
    css = (ASSETS / "spears-tokens.css").read_text() + (ASSETS / "pria.css").read_text()
    if fonts:
        for weight, name, family in [
            (400, "Regular", "Spears Sans"),
            (500, "Medium", "Spears Sans"),
            (600, "SemiBold", "Spears Sans"),
            (500, "Medium", "Spears Sans Heading"),
        ]:
            stem = family.replace(" ", "") + "-" + name
            data = base64.b64encode((ASSETS / f"{stem}.woff2").read_bytes()).decode()
            css += (f'@font-face{{font-family:"{family}";font-weight:{weight};'
                    f'src:url(data:font/woff2;base64,{data}) format("woff2")}}')
    return css


def credits():
    text = (ASSETS / "OFL.txt").read_text() + "\n" + (ASSETS / "LICENSE").read_text()
    return "\n<!--\n" + text.replace("--", "—") + "\n-->\n"


def screen(part):
    if part not in ("enroll", "bridge"):
        raise ValueError("Expected the phone or speaker page")
    phone = part == "enroll"
    page = (SOURCE / "shell.html").read_text().replace("/* STYLES */", style(phone))
    page = page.replace("<!-- ART -->", (ASSETS / "mark-ii.svg").read_text())
    page = page.replace("SETUP_POLICY", "'none'" if phone else "'self'")
    page += "\n" + (SOURCE / (part + ".html")).read_text().replace("SETUP_ORIGIN", ORIGIN)
    script = page.split("<script>")[1].split("</script>")[0].encode()
    digest = base64.b64encode(hashlib.sha256(script).digest()).decode()
    return (page.replace("SCRIPT_HASH", digest, 1) + credits()).encode()


def site(folder):
    folder.mkdir(mode=0o700)
    (folder / "index.html").write_bytes(screen("enroll"))
    headers = [{"key": key, "value": value} for key, value in HEADERS.items()]
    config = {"headers": [{"source": "/(.*)", "headers": headers}]}
    (folder / "vercel.json").write_text(json.dumps(config, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="New folder for the two public files")
    site(parser.parse_args().folder)
