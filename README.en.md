# Bookmark Island

[简体中文](README.md) | [English](README.en.md) | [Français](README.fr.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

A local bookmark manager built with Python's standard library and SQLite. No dependencies are needed for local use.

## Run locally

Run this in the project directory:

```sh
python3 app.py
```

Open http://127.0.0.1:8080 in your browser. On first use, create an account with a username, email address, and password of at least 8 characters. Email is not verified; it is only a login identifier and cannot be used for password recovery. Log in with either your username or email address. Each account has its own bookmarks, groups, categories, and favorites. Change the port with `PORT=8081 python3 app.py`. Direct execution listens on localhost by default. To enable account registration for local testing, explicitly set `ALLOW_REGISTRATION=true`.

## Features

- Add, edit, and delete bookmarks; change their names, URLs, groups, and categories; or mark them as favorites.
- Create, rename, and delete groups and categories from **Manage groups and categories**. Categories can be moved between groups. Move bookmarks out of a category before deleting it, and move or delete a group's categories before deleting the group.
- Older databases are migrated automatically. Existing categories are assigned to the default group, and category paths containing groups are split during migration.
- Browse by category and search bookmark names, URLs, and categories.
- Select multiple bookmarks for deletion in **Bulk management**. **Clear all** requires the current account password and removes all bookmarks, groups, and categories while keeping the account and personal settings.
- Import browser-exported bookmark HTML, preserving folder paths and skipping duplicate URLs.
- Export browser-compatible bookmark HTML with nested **group → category** folders. Importing the exported file restores both levels.
- Data is stored in `bookmarks.db` in the project directory. Stop the app before copying this file for backup.
- The login page links to the project GitHub repository by default. Set `GITHUB_REPOSITORY_URL` to use a different repository URL; set it to an empty value to hide the link.
- Put a `.jpg`, `.jpeg`, `.png`, `.webp`, `.avif`, or `.gif` image in the project-root `background/` directory to customize the login page. Each image must be at most 12 MiB. With no supported image, the default gradient is used; if there are multiple images, the first filename in sorted order is selected.

Direct local execution listens on localhost by default. For public deployment, use the container and an HTTPS reverse proxy; do not expose the application port directly to the internet.

## Run with Docker

The project includes a Dockerfile and `compose.yaml`. On pushes to `main` or `v*` tags, GitHub Actions runs the tests and publishes an image to GitHub Container Registry at `ghcr.io/guohuaxin123/bookmark-sland:latest`. After the first publish, set the package visibility to Public in GitHub Packages if anonymous pulls are needed.

```sh
cp .env.example .env
docker network create proxy
docker compose up -d
docker compose logs -f bookmarks
```

Compose uses the published image and connects it to an external Docker network named `proxy`. If your reverse proxy uses a different network, set `PROXY_NETWORK` in `.env` to that existing network. A proxy on the same Docker network can reach the app at `bookmarks:8080`; a proxy running on the host can use `http://127.0.0.1:8080`. The host port is bound to loopback only, not exposed to the public internet. Configure your domain and TLS certificate at the reverse proxy and point its upstream to the app container.

The container runs as a non-root user with a read-only root filesystem and dropped Linux capabilities. SQLite data persists in the `bookmarks-data` named volume. The health-check endpoint is `/health`. Compose enables `COOKIE_SECURE=true`, so users must access the site over HTTPS. The first account can still be created during setup; after that, `ALLOW_REGISTRATION=false` by default. Explicitly enable public registration only if needed. Never disable `COOKIE_SECURE` for an internet-facing deployment.

The reverse proxy should preserve the external `Host` header and set forwarding headers such as `X-Forwarded-Proto: https`; the app does not blindly trust these headers. Configure login rate limiting and a request-body limit at the proxy (bookmark import requests are limited to about 8 MB), and expose only the required HTTPS entry point. Do not publish the container's port 8080 directly or use an open-registration instance with untrusted users.

Compose mounts the project-root `background/` directory read-only in the container. Add or replace an image there and reload the login page. Set `GITHUB_REPOSITORY_URL` in `.env` to customize the repository link. Update with `docker compose pull && docker compose up -d`.

Stop the service with `docker compose down`. The named volume is retained by default. Back up the database and stop writes before migrating existing data. An existing local `bookmarks.db` is not automatically imported into the container volume; back it up and migrate it using SQLite/Docker-volume procedures.

The repository provides a generic container entry point, but does not include domain, TLS certificate, or reverse-proxy configuration.

## AI categorization

Select **AI settings** on the home page, choose a model provider, and enter the model ID and required keys.

- OpenAI Responses and OpenAI-compatible APIs support a custom base URL for compatible providers.
- Claude and Gemini use their native APIs, relayed through the Bookmark Island server.
- Ollama uses its native `/api/chat` endpoint. The default base URL is `http://localhost:11434`, referring to the device viewing the page. Compatible APIs and Ollama are called directly by the browser, so the service must support browser CORS requests.

Web search can be disabled, provided by the model, or handled by Tavily. Built-in search requires a supported provider tool; Responses and Gemini options are available. Tavily requires a separate API key and sends search results to the selected model. Search and model calls may incur separate charges.

Use **Suggest a category** when adding or editing a bookmark. After importing, you can generate suggestions, or select **Smart organize** on the home page. Suggestions can be reviewed and edited before applying.

Keys are stored in browser `sessionStorage`. Logging out clears Bookmark Island's AI configuration and in-page account data. Configure each device separately. Bookmark URLs, titles, and existing categories are sent to the selected model provider. When Tavily is enabled, bookmark URLs and titles are also sent to the search service.

## Personal settings

**Settings** in the upper-right corner are saved to the account and synced across devices. Options include nickname, home-page title, theme and accent color, card density and columns, card hover effect, sorting, link-opening behavior, default group and category, search engine, and home-page sections for favorites, recent bookmarks, and frequently visited bookmarks.

The login page and personal settings support Simplified Chinese, English, French, Japanese, and Korean. The language preference syncs with the account, and AI categorization follows the current interface language.

When manual sorting is enabled, use the arrows on bookmark cards to reorder them. Visit counts are recorded only when a bookmark is opened from the navigation page. Enter a query in the search box and choose **Web search**, or press Enter to use the selected search engine.
