# yt-playlist-nextcloud-sync
This program syncs your youtube playlist onto your nextcloud filesystem, so you can listen to your youtube music on Amperfy or Subsonic with the Nextcloud Music App

Each downloaded track gets the name of its YouTube playlist written to the album metadata field, its position in the playlist written to the track number, and its own YouTube thumbnail embedded as cover art. The playlist position is also included in the filename so tracks with the same title do not overwrite each other.

## Installation
This project is a docker based program

Projectstructure
```bash
.
├── .env                # User-configuration
├── docker-compose.yml  
├── Dockerfile
├── main.py
├── requirements.txt
└── README.md
```

### Optional YouTube authentication

Private YouTube videos require a Netscape-format cookies file. Mount the file into
the container and set `YOUTUBE_COOKIES_FILE` in `.env`, for example:

```yaml
volumes:
  - ./data:/app/data
  - ./youtube-cookies.txt:/app/youtube-cookies.txt:ro
```

```dotenv
YOUTUBE_COOKIES_FILE=/app/youtube-cookies.txt
```

### Upload email report

After a sync cycle, the program sends an email only if at least one audio or video
file was successfully uploaded to Nextcloud. Configure the SMTP connection in `.env`:

```dotenv
SMTP_HOST=mail.joelunger.de
SMTP_PORT=587
SMTP_USERNAME=noreply@joelunger.de
SMTP_PASSWORD=your-mailbox-password
SMTP_FROM=noreply@joelunger.de
EMAIL_TO=mail@joelunger.de
```

Port `587` uses STARTTLS by default. For implicit TLS on port `465`, set
`SMTP_PORT=465` and `SMTP_USE_SSL=true`. `SMTP_STARTTLS` defaults to `true` for
non-SSL connections and can be set to `false` if the server does not offer STARTTLS.
Keep the SMTP password in your local `.env` file and do not commit it.

