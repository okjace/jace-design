"""Bringing a video from another program into Jace Design, as a new video design.

    jace-design --import /path/to/video.mp4
    jace-design "jacedesign://import?file=/path/to/video.mp4"

Jace Record (the Minecraft recorder in Jace OneClient) uses this for its "Edit in Jace Design"
button. The page can't read files from the computer, so this app serves that one file, and only
that file, at jdimport://file/<random token>, and opens the Create page with ?import=<address>.
The page (lib/desktopImport.js) reads it, uploads it like the editor's own video upload, and makes
the design.
"""
import secrets
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

SCHEME = b"jdimport"
VIDEO_TYPES = {".mp4": b"video/mp4", ".m4v": b"video/mp4", ".webm": b"video/webm",
               ".mov": b"video/quicktime", ".mkv": b"video/x-matroska"}

_files: dict[str, Path] = {}
_handler = None


def register_scheme():
    """Must run before the QApplication exists."""
    from PySide6.QtWebEngineCore import QWebEngineUrlScheme
    scheme = QWebEngineUrlScheme(SCHEME)
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Path)
    flags = QWebEngineUrlScheme.Flag.SecureScheme | QWebEngineUrlScheme.Flag.CorsEnabled
    if hasattr(QWebEngineUrlScheme.Flag, "FetchApiAllowed"):
        flags |= QWebEngineUrlScheme.Flag.FetchApiAllowed
    scheme.setFlags(flags)
    QWebEngineUrlScheme.registerScheme(scheme)


def file_from_argv(argv) -> Path | None:
    """The video to import, from --import <file>, --import=<file> or a jacedesign://import link."""
    raw = None
    for i, arg in enumerate(argv):
        if arg == "--import" and i + 1 < len(argv):
            raw = argv[i + 1]
        elif arg.startswith("--import="):
            raw = arg.split("=", 1)[1]
        elif arg.lower().startswith("jacedesign://"):
            link = urlparse(arg)
            if (link.netloc or link.path.strip("/")).lower() == "import":
                raw = (parse_qs(link.query).get("file") or [None])[0]
        if raw:
            break
    if not raw:
        return None
    if raw.startswith("file://"):
        raw = unquote(urlparse(raw).path)
    path = Path(raw).expanduser()
    try:
        path = path.resolve()
    except OSError:
        return None
    if not path.is_file() or path.suffix.lower() not in VIDEO_TYPES:
        return None
    return path


def start_url(site_url: str, path: Path) -> str:
    """The Create page, told to import this file."""
    token = secrets.token_urlsafe(24)
    _files[token] = path
    address = f"jdimport://file/{token}"
    return f"{site_url}/new?import={quote(address, safe='')}&name={quote(path.name, safe='')}"


def install(profile, site_url: str):
    """Serve the files offered by start_url to pages of our own site."""
    global _handler
    if _handler is not None:
        return
    from PySide6.QtCore import QFile, QIODevice, QUrl
    from PySide6.QtWebEngineCore import QWebEngineUrlRequestJob, QWebEngineUrlSchemeHandler

    site_origin = QUrl(site_url).adjusted(QUrl.UrlFormattingOption.RemovePath)

    class Handler(QWebEngineUrlSchemeHandler):
        def requestStarted(self, job):
            initiator = job.initiator()
            if initiator.scheme() != site_origin.scheme() or initiator.host() != site_origin.host():
                job.fail(QWebEngineUrlRequestJob.Error.RequestDenied)
                return
            token = job.requestUrl().path().strip("/").split("/")[-1]
            path = _files.get(token)
            if path is None or not path.is_file():
                job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
                return
            if hasattr(job, "setAdditionalResponseHeaders"):
                job.setAdditionalResponseHeaders({
                    b"Access-Control-Allow-Origin": site_origin.toString().rstrip("/").encode(),
                })
            device = QFile(str(path), job)
            if not device.open(QIODevice.OpenModeFlag.ReadOnly):
                job.fail(QWebEngineUrlRequestJob.Error.RequestFailed)
                return
            job.reply(VIDEO_TYPES[path.suffix.lower()], device)

    _handler = Handler()
    profile.installUrlSchemeHandler(SCHEME, _handler)
