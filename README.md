# ERP HR Access Security — Odoo 17

Analysis and optimization of human resources access security in Odoo 17 Community.
The `hr_secure_access` module adds an audit log, least-privilege roles and temporary,
approved access requests to the Employees app, without changing Odoo's own code.

All data is fictional (Odoo demo data).

## Project structure

## 1. Requirements

- Docker and Docker Compose (tested under WSL 2, Ubuntu)
- A web browser on the same computer (Odoo is only reachable on 127.0.0.1)

## 2. Installation

### 2.1 Database credentials

Create a `.env` file next to `docker-compose.yml`:

```ini
DB_USER=odoo
DB_PASSWORD=choose-a-strong-password
```

Protect it and keep it out of Git:

```bash
chmod 600 .env
echo ".env" >> .gitignore
```

### 2.2 Master password

The master password protects Odoo's database manager (create, back up, restore,
delete databases). Only its hash is stored in `config/odoo.conf`.

Start the stack once, then generate the hash (the password is typed hidden):

```bash
docker compose up -d
docker compose exec odoo python3 -c "import getpass; from passlib.context import CryptContext; print(CryptContext(['pbkdf2_sha512'], pbkdf2_sha512__rounds=600000).hash(getpass.getpass('New master password: ')))"
```

Copy the template, then put the printed line in `config/odoo.conf`:

```bash
cp config/odoo.conf.example config/odoo.conf
nano config/odoo.conf
```

The file then looks like this:

```ini
[options]
addons_path = /mnt/extra-addons
data_dir = /var/lib/odoo
admin_passwd = $pbkdf2-sha512$600000$...
```

Restart and check that Odoo reads it:

```bash
docker compose up -d
docker compose exec odoo cat /etc/odoo/odoo.conf
```

The file is mounted read-only (`:ro`), so the master password cannot be changed from
the web interface: it can only be changed by whoever controls the project files.

### 2.3 Start

```bash
docker compose up -d
docker compose ps     # odoo must show 127.0.0.1:8069->8069/tcp
```

Open http://localhost:8069.

### 2.4 Database and apps

1. Create a database named `HR-Database` **with demo data** (database manager:
   http://localhost:8069/web/database/manager).
2. Install the apps **Employees**, **Employee Contracts** and **Skills Management**.
3. Settings → activate the developer mode, then Apps → **Update Apps List**.
4. Search **HR Secure Access** and install it.

After a change in the module code:

```bash
docker compose restart odoo
```

then Apps → HR Secure Access → **Upgrade**.

## 3. Configuration

### 3.1 Test users

| User | Login | Linked employee | Rights |
|---|---|---|---|
| Test Employee | employee@test.com | Eli Lambert | Internal user, no HR right |
| Test Manager | manager@test.com | Jeffrey Kelly (manager of Eli Lambert) | Internal user + **Team Manager** |
| Test HR | hr@test.com | Jennie Fletcher | Employees: Administrator |

Each user is linked to an employee through the **Related User** field (HR Settings tab).

### 3.2 Groups added by the module (Settings → Users → HR Secure Access)

| Group | Give it to | Effect |
|---|---|---|
| Access Auditor | The administrator only | Reads the Access Log (nobody else can) |
| Team Manager | Employees who manage a team | "My Team's Contracts" menu: contracts of their team, without the wage |

**Check after lowering a user's rights:** setting the Employees right back to empty does not
remove the Contracts groups that came with it. Check the user's real groups
(Settings → Users → the user → Groups in developer mode) and remove
Contracts / Administrator and Contracts / Employee Manager by hand if needed.

### 3.3 Authentication

- **Password policy:** install **Password Policy** (`auth_password_policy`), then Settings →
  Permissions → Minimum Password Length = **12**. Applies to new passwords only.
- **Two-factor authentication:** each administrator and HR user enables it in
  My Profile → Account Security → Two-factor Authentication (authenticator app).
- **Sign-up:** Settings → Permissions → Customer Account → **On invitation**.

## 4. Backup and restore

Both are done from the database manager, http://localhost:8069/web/database/manager,
and require the master password.

### 4.1 Backup

1. Click **Backup** on `HR-Database`.
2. Enter the master password.
3. Format: **zip (includes filestore)**: the database and the attached files (photos, documents).
4. Click **Backup**: a file `HR-Database_YYYY-MM-DD_HH-MM-SS.zip` is downloaded (time in UTC).

Store the zip outside the computer (external drive or cloud storage): a backup kept
on the same machine is lost with it.

### 4.2 Restore

1. Click **Restore Database**.
2. Enter the master password and choose the zip file.
3. Database name: a new name, for example `HR-Database-restore`.
4. Choose **This database is a copy** (new database ID, so it is never confused with the
   original). Choose **This database was moved** only when it replaces a lost original.
5. Click **Continue** and wait.

### 4.3 Checking a restore

Log in to the restored database (same users and passwords as the original) and check:

- Employees → Eli Lambert → Contract: the wage is still 2,500.
- Apps: HR Secure Access is installed.
- Access Log: the old lines are present, and new views are logged.

Tested on 30 December 2026: all three checks passed.

## 5. Security measures of the deployment

| Measure | Where |
|---|---|
| Odoo reachable only from this computer | `ports: "127.0.0.1:8069:8069"` |
| Database password not in the compose file | `.env` (mode 600, in `.gitignore`) |
| Database manager protected | Master password, stored as a PBKDF2-SHA512 hash in a read-only config file |
| PostgreSQL not exposed | No `ports:` on the `db` service |
| Strong user passwords | Password Policy, 12 characters minimum |
| Two-factor authentication | Enabled on the HR account |

## 6. The hr_secure_access module

| File | Role |
|---|---|
| `__manifest__.py` | Name, version, dependencies (`hr`, `hr_contract`, `hr_skills`), data files |
| `models/hr_access_log.py` | `hr.access.log`: one line per access to sensitive data; lines cannot be changed or deleted |
| `models/hr_employee.py` | Logs every view or change of private employee fields |
| `models/hr_contract.py` | Logs every view or change of the wage; wage visible to contract administrators only |
| `models/hr_access_request.py` | `hr.access.request`: temporary access workflow (draft, submitted, approved/rejected, expired) |
| `models/hr_access_data_view.py` | Read-only window opened by an approved request; values are never stored |
| `security/security.xml` | Groups Access Auditor and Team Manager |
| `security/ir.model.access.csv` | Model access rights |
| `security/rules.xml` | Record rules: team contracts, own and team résumés, requests |
| `data/sequence.xml` | Request numbers REQ/0001, REQ/0002… |
| `data/cron.xml` | Hourly scheduled action that expires requests |
| `views/*.xml` | Access Log, My Team's Contracts, Access Requests menus and forms |

### Temporary access request, in short

1. A user creates a request (Access Requests menu): employee, data needed, end of access, justification.
2. **Submit**: the approver is the requester's own manager (an HR manager if there is none).
3. The approver clicks **Approve** or **Reject**. Nobody can decide on their own request.
4. The requester clicks **View the data**: a read-only window opens, and the access is written to the Access Log.
5. After the end time, access is refused and the scheduled action sets the request to **Expired**.

## 7. Known limits

- HR users still see all employee data, as their job requires: they are traced, not restricted.
- The audit log detects misuse but does not prevent it.
- The IP address in the log is the Docker gateway (172.20.0.1) in this local setup.
- "Enforce two-factor authentication" by email is not used: there is no mail server.
