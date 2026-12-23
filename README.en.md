# Bookmark Island

[简体中文](README.md) | [English](README.en.md) | [Français](README.fr.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

A local bookmark manager built with Python's standard library and SQLite. No dependencies are needed for local use.

## Run locally

Run this in the project directory:

```sh
python3 app.py
```

Open http://127.0.0.1:8080 in your browser. On first use, create an account with a password of at least 8 characters. Other users can create separate accounts from the login page. Each account has its own bookmarks, groups, categories, and favorites. Change the port with `PORT=8081 python3 app.py`.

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

The server listens on localhost by default. This version is intended for local personal use and does not include a public deployment or reverse-proxy configuration. Create the first account from the local machine.

Registration is currently open to anyone who can access the login page.

## Run with Docker

The project includes a Dockerfile and `compose.yaml`. The container runs the WSGI app with Waitress and stores bookmarks in the `bookmarks-data` named volume.

```sh
docker compose up -d --build
docker compose logs -f bookmarks
```

Port 8080 is exposed only inside the container. A reverse proxy must be able to reach the container network; this repository does not include reverse-proxy configuration. An existing local `bookmarks.db` is not copied into the container volume or image.

Compose mounts the project-root `background/` directory read-only in the container. Add or replace an image there and reload the login page. Set `GITHUB_REPOSITORY_URL` in the Compose environment or a `.env` file to customize the repository link.

Stop the service with `docker compose down`. The named volume is retained by default. Back up the database and stop writes before migrating existing data.

Registration is currently open. Container builds and reverse-proxy integration have not been verified in this environment.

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
