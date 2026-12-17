# RoboFight on robo.tinfo.space

Use a Linux VPS with SSH access, Docker Engine, a recent Docker Compose plugin, Bash, OpenSSL and curl. These commands assume Ubuntu or Debian with permission to run Docker. Allow at least 2 GB RAM for a small pilot, with additional headroom for builds and other sites. Capacity has not been load tested.

## Recommended · one-time setup for automatic updates

On a Debian or Ubuntu VPS with systemd, open the Hostinger browser terminal as root and run:

```bash
curl -fsSL https://raw.githubusercontent.com/HansTydecks/RoboFight/main/deploy/install.sh -o /root/robofight-install.sh && bash /root/robofight-install.sh
```

The installer asks once for a public support email. It installs Docker Engine and the Compose plugin if Docker is absent on a clean server. If another container runtime is already present or Compose is missing from an existing Docker installation, complete Docker setup first. It preserves existing sites. With ports 80 and 443 free it sets up Caddy for robo.tinfo.space. With an existing web server it starts in loopback mode. In that case follow the proxy instructions in section 3 once. DNS and firewall prerequisites in section 1 apply to both modes. Keep the teacher key private.

This command grants code from the repository deployment privileges on this VPS. Restrict write access to main, review changes to deployment scripts and protect GitHub accounts with two-factor authentication. Use a dedicated VPS when possible. The public GitHub repository needs no server SSH key, webhook or personal access token. Making it private will stop this update mechanism.

**After installation** push changes to main. Every three minutes a systemd timer checks GitHub Actions for the latest successful CI push on main. The VPS checks the exact commit against the upstream history, backs up the running database and deploys. A failed CI run never qualifies. A failed deployment attempts to rebuild the previous code without reverting the database. A failed automatic attempt has an hour of backoff for that same commit. The installer uses a managed checkout under /opt/robofight with a detached HEAD pinned to the tested revision. Do not edit tracked files there or use git pull in that directory.

```bash
cd /opt/robofight
systemctl status robofight-update.timer --no-pager
journalctl -u robofight-update.service -n 40 --no-pager
cat .git/robofight-live
docker compose ps
grep '^ROBOFIGHT_TEACHER_KEY=' .env
```

Run `systemctl start robofight-update.service` to check immediately. To retry a failed release manually run `cd /opt/robofight && python3 deploy/update.py --retry`. To pause deployment use `systemctl disable --now robofight-update.timer`. Wait for any running update to finish before manual maintenance. Resume with `systemctl enable --now robofight-update.timer`. The timer does not sign in to a domain provider or modify an existing reverse proxy. Preserve .env, take regular off-site backups and monitor disk usage. The script takes a backup on each update without automatic expiration.

**Skip the manual installation instructions below when using the installer.** Use sections 1 and 4 for network setup and verification, and the backup instructions in section 5 from /opt/robofight. Use the manual Git and archive update procedures only for unmanaged installations.

## 1. Check the VPS and DNS

Find the IPv4 address under VPS in Hostinger hPanel. In your VPS terminal run the following.

```bash
docker --version
docker compose version
ss -ltnp '( sport = :80 or sport = :443 )'
```

If Docker is missing, follow Docker's instructions for [Ubuntu](https://docs.docker.com/engine/install/ubuntu/) or [Debian](https://docs.docker.com/engine/install/debian/). Keep your existing installation and websites. Use a current Engine and Compose with support for `up --wait`.

At the provider hosting DNS for tinfo.space, add or correct a single A record. Use host **robo**, value **the VPS public IPv4**, TTL **Automatic**. Keep the root and www records unchanged. Remove conflicting records for robo only after verifying they are obsolete. Use an AAAA record only if that IPv6 address routes to this VPS. The DNS authority seen during preparation was registrar-servers.com. Check [Namecheap Advanced DNS](https://www.namecheap.com/support/knowledgebase/article.aspx/9776/2237/how-to-create-a-subdomain-for-my-domain/) or your DNS provider. Use [Hostinger DNS](https://www.hostinger.com/support/1583227-how-to-point-a-domain-to-your-vps-at-hostinger/) only if Hostinger hosts the zone.

Preserve your SSH access rule in both the [Hostinger firewall](https://www.hostinger.com/support/4805502-how-to-set-up-a-firewall-at-vps/) and the OS firewall. Permit TCP 80 and 443 for web traffic. Keep 8000, 8787 and the Docker API closed to the internet. Verify the DNS result before requesting a certificate.

```bash
getent ahostsv4 robo.tinfo.space
```

## 2. Transfer the release

The supplied RoboFight-VPS.tar.gz includes the committed source, Docker build instructions and deployment scripts. npm and pip dependencies are fetched on the VPS during the build. No database or live keys are included. Run this from the directory containing the archive on your computer. Replace USER and VPS_IP with your SSH login and address. For a custom SSH port add `-P PORT` to scp and `-p PORT` to ssh.

```sh
scp RoboFight-VPS.tar.gz USER@VPS_IP:~/
ssh USER@VPS_IP
```

On the VPS use a fresh folder.

```bash
mkdir -p ~/robofight
tar -xzf ~/RoboFight-VPS.tar.gz -C ~/robofight
cd ~/robofight
```

**Alternative for a Git-based installation**. First publish the local main commit to your GitHub repository from your development machine with `git push origin main`. Verify that the Linux CI job passes. Then on the server, instead of extracting the archive, use:

```bash
git clone --branch main --single-branch https://github.com/HansTydecks/RoboFight.git ~/robofight
cd ~/robofight
```

For a private repository use a read-only deploy key and the SSH repository URL. The two installation paths are alternatives. Extracting an archive does not create Git history.

## 3. Start the game

Use an email address suitable for public display in the game's data and contact dialog. The script creates a private .env file on the first run and preserves it on subsequent runs. It configures a single-instance API and a separate networkless Python runner. The runner receives simulation requests over a Unix socket and has no database volume or teacher key. Startup checks exercise real Python movement, combat and error handling.

**Free ports 80 and 443**. Use the bundled [Caddy HTTPS proxy](https://caddyserver.com/docs/automatic-https).

```bash
bash deploy/start.sh admin@your-domain.example
```

**Existing host reverse proxy**. Keep the current web server. Use the following first-run command instead.

```bash
bash deploy/start.sh admin@your-domain.example proxy
curl -fsS http://127.0.0.1:8787/api/health
```

Create a separate HTTPS virtual host for robo.tinfo.space with your existing proxy and certificate manager. Forward the entire site, including /api, to http://127.0.0.1:8787. Overwrite X-Real-IP with the actual client address for rate limits. Disable caching for /api. For a host Nginx server, the location block inside the new TLS virtual host can be:

```nginx
location / {
    proxy_pass http://127.0.0.1:8787;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

A containerized proxy such as Traefik cannot reach host loopback through its own 127.0.0.1. In that case attach the existing proxy to the robofight_default Docker network using its own Compose configuration, route to http://api:8000, and keep the runner isolated. Do not publish the API on all interfaces.

If a port conflict was detected after .env was created, edit COMPOSE_FILE in .env to read `compose.yaml:compose.proxy.yaml` and rerun `bash deploy/start.sh`. The first run selects the mode. Do not launch both proxy options together.

## 4. Verify before inviting players

```bash
docker compose ps
docker compose exec -T api python -m server.smoke
curl -fsS https://robo.tinfo.space/api/health
docker compose logs --tail=60
```

Expect healthy api and runner services, a successful simulation check, and a health response with ok set to true. Certificate issuance can take time after DNS changes. If HTTPS fails, check DNS, firewall and Caddy logs. If a simulation fails, inspect the runner logs. Do not enable the test execution mode.

On your private terminal, read the teacher key once.

```bash
grep '^ROBOFIGHT_TEACHER_KEY=' .env
```

Open https://robo.tinfo.space and register a new teacher under “Klasse oder Lehrkraft” using the value after the equals sign. Keep the key private. Create a test class and a separate student. Save each account's one-time recovery code under Konto. Check the first mission and a duel, then sign out and back in to verify persistence. The local demo accounts and progress are intentionally absent.

Before opening registration to children, review the deployment and isolation with a qualified operator. Set the actual contact address, supply appropriate privacy information and permissions, agree on data retention and backup deletion, and test restore and incident handling. The included contact panel is a technical summary. Registration is open as soon as the website is reachable. Restrict ingress to your test network during a private pilot.

## 5. Updates and backups

Use the same directory and keep .env. The Compose project is named robofight. Accounts live in the players volume. Do not run `docker compose down -v`. The deployment script takes an online SQLite backup before rebuilding when the API is running. To create one independently:

```bash
cd ~/robofight
bash deploy/backup.sh
```

Copy the verified database backup and .env to encrypted storage off the VPS. Set a retention period and delete expired backups. Check available disk space and service health regularly. No backup schedule is enabled automatically.

For Git updates, commit and push main from the development machine. Then on the VPS:

```bash
cd ~/robofight
git pull --ff-only origin main
bash deploy/start.sh
```

For archive updates upload the new archive, back up first and extract over the same project directory. Keep .env and backups private. The deployment script does not reset accounts.

To restore, take a fresh backup first. Verify the selected backup, stop writes and use the same release version that created the backup. Replace BACKUP.db below with the verified file. The restore replaces the current game database, revokes old sessions and recovery codes and requires users to sign in again.

```bash
cd ~/robofight
bash deploy/restore.sh backups/BACKUP.db
```

A restore can reintroduce deleted accounts or old recovery codes. Review recent deletion requests before reopening access. For application rollback, check out the last working commit or extract the previous release, then rerun the deployment script.
