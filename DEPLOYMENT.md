# NewPvt VPS deployment (Ubuntu)

## Install
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip
sudo useradd --system --create-home --home-dir /opt/newpvt newpvt
sudo mkdir -p /opt/newpvt
sudo chown -R newpvt:newpvt /opt/newpvt
```
Copy the project to `/opt/newpvt`, then:
```bash
sudo -u newpvt python3 -m venv /opt/newpvt/venv
sudo -u newpvt /opt/newpvt/venv/bin/pip install --upgrade pip
sudo -u newpvt /opt/newpvt/venv/bin/pip install -r /opt/newpvt/requirements.txt
sudo -u newpvt cp /opt/newpvt/.env.example /opt/newpvt/.env
sudo chmod 600 /opt/newpvt/.env
```
Edit `.env` and set the Telegram credentials, `ADMIN_IDS`, `MONGODB_URI`,
and `MONGODB_DATABASE`. Start MongoDB locally or provide a reachable MongoDB URI.

## Migrate metadata
Stop the bot and run:
```bash
cd /opt/newpvt
sudo -u newpvt /opt/newpvt/venv/bin/python migrate_registry.py
```
The migration creates `registry.json.pre-mongodb.bak` before writes and
leaves the original registry untouched. It stores the complete original
metadata document in `meta_state` as a rollback/reference copy. This version
adds MongoDB storage primitives and migration, but the legacy bot's
synchronous `load_meta()` / `save_meta()` calls are not yet globally
redirected to MongoDB; do not treat this as a completed cutover.

## systemd
```bash
sudo cp /opt/newpvt/newpvt.service /etc/systemd/system/newpvt.service
sudo systemctl daemon-reload
sudo systemctl enable --now newpvt
sudo systemctl status newpvt
```
Logs: `sudo journalctl -u newpvt -f`
Restart: `sudo systemctl restart newpvt`
Stop: `sudo systemctl stop newpvt`

## Backup and rollback
Back up `/opt/newpvt/accstore_data/registry.json`,
`/opt/newpvt/accstore_data/packs/`, and MongoDB before upgrades.
To roll back the JSON migration reference, restore the
`registry.json.pre-mongodb.bak` file while the bot is stopped. Session files
remain on disk under `accstore_data/packs/`; MongoDB must not contain raw
session files or authentication keys.
