# ConnectHub – Mini Social Media Platform

ConnectHub is a full-stack, responsive mini social media web application inspired by Instagram and Facebook, built with **Django**, **HTML5**, **CSS3**, and **Vanilla JavaScript**.

## Features

- **Authentication**: Registration, login, logout, password validation, duplicate username/email prevention, and login-protected views.
- **User Profiles**: Individual profile pages with avatar, bio, post count, followers/following counts, and edit-profile support (owner-only).
- **Posts**: Upload images with live preview, add/edit captions, delete own posts, and view newest-first home feed & Explore grid.
- **Likes & Comments**: Instant Fetch API like/unlike, dynamic comment creation and deletion without page reloads, and toast notifications.
- **Follow System & Search**: Follow/unfollow users via Fetch API, followers/following lists, self-follow prevention, and user search.
- **Theme & Responsive UI**: Modern dark theme with light mode toggle, desktop sidebar, and mobile bottom navigation bar.

## Running Locally in VS Code (Windows)

1. Open the `connecthub` folder in VS Code.
2. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
4. Apply database migrations:
   ```powershell
   python manage.py migrate
   ```
5. Start the development server:
   ```powershell
   python manage.py runserver
   ```
6. Open `http://127.0.0.1:8000` in your browser.

## Deploying to GitHub

```bash
git init
git add .
git commit -m "Initial ConnectHub social media project"
git branch -M main
git remote add origin YOUR_GITHUB_REPOSITORY_URL
git push -u origin main
```

## Deploying to Render

1. Push your repository to GitHub.
2. In Render, click **New +** -> **Blueprint** (or **Web Service**), connect your GitHub repository, and Render will detect `render.yaml`.
3. Configure environment variables (`SECRET_KEY`, `DEBUG=False`, `DATABASE_URL` from Render PostgreSQL).
4. Render runs `./build.sh` (`pip install -r requirements.txt`, `collectstatic`, `migrate`) and starts the app with `gunicorn config.wsgi:application`.
5. For persistent user-uploaded media in production, attach a Render Persistent Disk mounted at `/var/data/media` and set `MEDIA_ROOT=/var/data/media`.
