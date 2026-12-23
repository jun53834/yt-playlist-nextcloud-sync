import os
import sys
import time
import logging
import smtplib
import ssl
import subprocess
from collections import defaultdict
from email.message import EmailMessage
from dotenv import load_dotenv
from webdav3.client import Client

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
load_dotenv()

NEXTCLOUD_URL = os.getenv("NEXTCLOUD_URL")
NEXTCLOUD_USER = os.getenv("NEXTCLOUD_USER")
NEXTCLOUD_PASSWORD = os.getenv("NEXTCLOUD_PASSWORD")
NEXTCLOUD_FOLDER = os.getenv("NEXTCLOUD_FOLDER", "YouTube_Playlists")
PLAYLIST_URLS = os.getenv("PLAYLIST_URLS", "").split(",")
AUDIO_ONLY = os.getenv("AUDIO_ONLY", "false").lower() == "true"
SYNC_INTERVAL = int(os.getenv("SYNC_INTERVAL", "3600"))  # Intervall in Sekunden (Standard: 1 Stunde)
YOUTUBE_COOKIES_FILE = os.getenv("YOUTUBE_COOKIES_FILE")
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", SMTP_USERNAME)
EMAIL_TO = os.getenv("EMAIL_TO", "")
SMTP_USE_SSL = os.getenv("SMTP_USE_SSL", "false").lower() == "true"
SMTP_STARTTLS = os.getenv("SMTP_STARTTLS", "true").lower() == "true"

DOWNLOAD_DIR = "/tmp/yt_downloads"
ARCHIVE_FILE = "/app/data/download_history.txt"
MEDIA_EXTENSIONS = {
    ".aac", ".flac", ".m4a", ".mkv", ".mov", ".mp3", ".mp4", ".ogg",
    ".opus", ".wav", ".webm", ".wma",
}

def get_webdav_client():
    options = {
        'webdav_hostname': NEXTCLOUD_URL,
        'webdav_login': NEXTCLOUD_USER,
        'webdav_password': NEXTCLOUD_PASSWORD
    }
    return Client(options)

def download_playlist(url):
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(ARCHIVE_FILE), exist_ok=True)
    
    cmd = [
        "yt-dlp",
        "--download-archive", ARCHIVE_FILE,
        "--ignore-errors",
        "--js-runtimes", "node",
        "--embed-metadata",
        "--parse-metadata", "playlist_title:%(meta_album)s",
        "--parse-metadata", "playlist_index:%(track_number)s",
        "--embed-thumbnail",
        "--convert-thumbnails", "jpg",
        "-o", f"{DOWNLOAD_DIR}/%(playlist_title,playlist|Playlists)s/%(playlist_index)02d - %(title)s.%(ext)s"
    ]

    if YOUTUBE_COOKIES_FILE:
        cmd.extend(["--cookies", YOUTUBE_COOKIES_FILE])
    
    if AUDIO_ONLY:
        cmd.extend(["-x", "--audio-format", "mp3", "--audio-quality", "0"])
    else:
        cmd.extend(["-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"])
        
    cmd.append(url)
    logging.info(f"Processing playlist: {url}")
    result = subprocess.run(cmd, check=False)
    if result.returncode:
        logging.warning(
            "yt-dlp exited with status %s; continuing with files downloaded successfully.",
            result.returncode,
        )

def upload_to_nextcloud():
    client = get_webdav_client()
    uploaded_tracks = []
    
    if not client.check(NEXTCLOUD_FOLDER):
        client.mkdir(NEXTCLOUD_FOLDER)

    for root, _, files in os.walk(DOWNLOAD_DIR):
        for filename in files:
            local_path = os.path.join(root, filename)
            rel_path = os.path.relpath(local_path, DOWNLOAD_DIR)
            remote_path = os.path.join(NEXTCLOUD_FOLDER, rel_path).replace("\\", "/")

            try:
                remote_dir = os.path.dirname(remote_path)
                parts = remote_dir.strip('/').split('/')
                current_path = ""
                for part in parts:
                    current_path = f"{current_path}/{part}" if current_path else part
                    if not client.check(current_path):
                        client.mkdir(current_path)

                logging.info(f"Uploading {rel_path}...")
                client.upload_sync(remote_path=remote_path, local_path=local_path)
                if os.path.splitext(filename)[1].lower() in MEDIA_EXTENSIONS:
                    playlist_name = rel_path.split(os.sep, 1)[0]
                    uploaded_tracks.append((playlist_name, filename))
            except Exception as e:
                logging.exception(f"Failed to upload {rel_path}: {e}")
                continue

            try:
                os.remove(local_path)
            except OSError as e:
                logging.warning(f"Uploaded {rel_path}, but could not remove the local copy: {e}")

    for root, _, _ in os.walk(DOWNLOAD_DIR, topdown=False):
        try:
            if not os.listdir(root):
                os.rmdir(root)
        except OSError as e:
            logging.warning(f"Could not remove empty download directory {root}: {e}")

    return uploaded_tracks


def send_upload_report(uploaded_tracks):
    grouped_tracks = defaultdict(list)
    for playlist_name, filename in uploaded_tracks:
        grouped_tracks[playlist_name].append(filename)

    lines = [f"Erfolgreich auf Nextcloud hochgeladen: {len(uploaded_tracks)} Lied(er).", ""]
    for playlist_name, filenames in grouped_tracks.items():
        lines.append(f"Playlist: {playlist_name}")
        lines.extend(f"  - {filename}" for filename in filenames)
        lines.append("")

    message = EmailMessage()
    message["Subject"] = f"[YouTube-Nextcloud] {len(uploaded_tracks)} Lied(er) hochgeladen"
    message["From"] = SMTP_FROM
    message["To"] = EMAIL_TO
    message.set_content("\n".join(lines))

    smtp_factory = smtplib.SMTP_SSL if SMTP_USE_SSL else smtplib.SMTP
    with smtp_factory(SMTP_HOST, SMTP_PORT, timeout=30) as smtp:
        if not SMTP_USE_SSL and SMTP_STARTTLS:
            smtp.starttls(context=ssl.create_default_context())
        smtp.login(SMTP_USERNAME, SMTP_PASSWORD)
        smtp.send_message(message)

def main():
    if not NEXTCLOUD_URL or not NEXTCLOUD_USER or not NEXTCLOUD_PASSWORD:
        logging.error("Missing required environment variables in .env file.")
        sys.exit(1)

    email_settings = (SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, EMAIL_TO)
    if any(email_settings) and not all(email_settings):
        logging.error(
            "Email reporting requires SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, and EMAIL_TO."
        )
        sys.exit(1)
    if not all(email_settings):
        logging.warning("Email reporting is disabled; SMTP settings are incomplete.")

    while True:
        logging.info("Starting sync cycle...")
        uploaded_tracks = []
        for url in PLAYLIST_URLS:
            clean_url = url.strip()
            if not clean_url:
                continue
            try:
                download_playlist(clean_url)
                uploaded_tracks.extend(upload_to_nextcloud())
            except Exception as e:
                logging.error(f"Failed to process {clean_url}: {e}")

        if uploaded_tracks and all(email_settings):
            try:
                send_upload_report(uploaded_tracks)
                logging.info(f"Sent email report for {len(uploaded_tracks)} uploaded track(s).")
            except Exception as e:
                logging.exception(f"Failed to send upload report: {e}")

        logging.info(f"Sync cycle complete. Waiting {SYNC_INTERVAL} seconds until next run...")
        time.sleep(SYNC_INTERVAL)

if __name__ == "__main__":
    main()