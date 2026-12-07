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

