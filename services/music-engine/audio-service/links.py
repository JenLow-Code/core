"""Reference links and explicitly authorized direct media ingestion.
Local operator CLI only. Never fetch protected streaming content or guess a substitute.
"""
import ipaddress
import re
import socket
from urllib.parse import urlsplit, parse_qs, urlencode
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

MAX_BYTES=1024**3

def reference(url):
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.port not in (None,443):
        raise ValueError("A plain HTTPS URL is required")
    h=p.hostname.lower()
    if h in ("youtube.com","www.youtube.com","m.youtube.com","music.youtube.com","youtu.be"):
        ident=p.path.strip("/") if h=="youtu.be" else parse_qs(p.query).get("v",[""])[0] if p.path=="/watch" else p.path.split("/")[-1] if p.path.startswith(("/shorts/","/live/")) else ""
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}",ident):
            raise ValueError("Expected a single YouTube video, not a playlist")
        service="youtube_music" if h=="music.youtube.com" else "youtube"
        return {"service":service,"id":ident,"url":"https://www.youtube.com/watch?"+urlencode({"v":ident}),"audio_status":"authorized_source_required"}
    if h=="open.spotify.com":
        m=re.fullmatch(r"/(?:intl-[a-zA-Z-]+/)?track/([A-Za-z0-9]{22})/?",p.path)
        if not m: raise ValueError("Expected a Spotify track link")
        return {"service":"spotify","id":m[1],"url":"https://open.spotify.com/track/"+m[1],"audio_status":"authorized_source_required"}
    if h in ("deezer.com","www.deezer.com"):
        m=re.fullmatch(r"/(?:[a-zA-Z-]+/)?track/([0-9]+)/?",p.path)
        if not m: raise ValueError("Expected a full Deezer track link; short links are not expanded")
        return {"service":"deezer","id":m[1],"url":"https://www.deezer.com/track/"+m[1],"audio_status":"authorized_source_required"}
    if h in ("spotify.link","deezer.page.link","dzr.page.link"):
        raise ValueError("Use the full canonical track URL")
    return {"service":"direct","url":url,"audio_status":"requires_operator_allowlist"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("Redirected downloads are not accepted")


def download(url, destination, allowed_hosts):
    """Fetch only a direct HTTPS audio/video file from an operator-configured host.
    For public deployment an isolated egress proxy with DNS pinning is required.
    """
    parsed=urlsplit(url)
    ref=reference(url)
    if ref["service"]!="direct" or parsed.hostname not in allowed_hosts:
        raise ValueError("Direct media host is not allowlisted")
    ips={item[4][0] for item in socket.getaddrinfo(parsed.hostname,443,type=socket.SOCK_STREAM)}
    if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
        raise ValueError("Private or nonpublic media address rejected")
    opener=build_opener(ProxyHandler({}),NoRedirect())
    try:
        with opener.open(Request(url,headers={"User-Agent":"JenLow-Music-Engine/0.1"}),timeout=30) as response:
            if response.headers.get_content_type().split("/")[0] not in ("audio","video") and response.headers.get_content_type()!="application/octet-stream":
                raise ValueError("URL did not return a media file")
            length=response.headers.get("Content-Length")
            if length and int(length)>MAX_BYTES: raise ValueError("Media exceeds byte limit")
            count=0
            with open(destination,"xb") as f:
                while True:
                    data=response.read(65536)
                    if not data: break
                    count+=len(data)
                    if count>MAX_BYTES: raise ValueError("Media exceeds byte limit")
                    f.write(data)
            if not count: raise ValueError("Empty media file")
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    return destination
