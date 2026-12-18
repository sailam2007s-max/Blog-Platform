# Thiranex Task 4 – Blog Platform with Comments

Full-stack starter project using Python Flask, SQLite, HTML/Jinja and CSS.

## Features
- Register and log in using username or email
- Password hashing
- Session-based authentication
- Create, read, edit and delete blog posts
- Post ownership checks
- Add comments to posts
- SQLite relational database
- CSRF token checks for form submissions
- Responsive layout

## Run on Windows
1. Extract the ZIP and open this folder in VS Code.
2. Open VS Code Terminal.
3. Run `py -m venv venv`
4. Run `venv\Scripts\activate`
5. Run `pip install -r requirements.txt`
6. Run `python app.py`
7. Visit `http://127.0.0.1:5000`
8. Register, log in, create a post and add a comment.

The database file is created automatically on first run.

## GitHub
Create a repository and upload the source files. Do not upload `venv/` or `blog_platform.db`. Include this README.

## Deployment note
This is a Flask + SQLite application intended for local testing and source-code submission. Cloudflare Pages does not run this Flask server directly as-is. For a live deployment, host the Python backend on a Python-compatible service or adapt it to a supported serverless runtime. Set a strong `SECRET_KEY`, disable debug mode and review production security before public deployment.
