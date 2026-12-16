# SIGC Smart Campus: Automated Grievance and Issue Management System

Flask (Python) backend, HTML/CSS/JavaScript frontend, SQLite database.

## Run it
```
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## First login
| Portal | Login | Password |
|---|---|---|
| Admin | admin@sigc.edu | Admin@123 (you must change it at first login) |
| Worker | created by the admin (Workers tab) | temporary password set by the admin |
| Student / staff | register with your own @sigc.edu email | your own |

## Settings (copy `.env.example` to `.env`)
- `ALLOWED_DOMAIN` - the college email domain (default `sigc.edu`). Change it to your real domain.
- `SMTP_*` - email account used to send registration OTP codes. If left empty, the OTP is printed in the terminal (demo mode).
- Edit `config.py` to change teams, problem types, blocks and Tamil names.

## How it works
- Only emails ending in the allowed domain can register or log in; others get an error. Registration needs an emailed OTP, so nobody can use someone else's address.
- A complaint needs a photo and goes to the team for its problem type. "Something else" complaints are routed by keywords in the description.
- Same problem, same place, still open: a second complaint is refused with "already raised"; that person is added as a follower of the original.
- Admin creates worker accounts per team, assigns/moves complaints, and sets the final status.
- Workers choose English or Tamil; the choice is saved. Workers set Start work -> Work done; admin sets Resolved.
- All dashboards refresh every 4 seconds from the server.

## Before real use
Run behind HTTPS (e.g. gunicorn + nginx) and use a real SMTP account.
