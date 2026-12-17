#!/usr/bin/env bash
set -euo pipefail
cd /opt/robofight
python3 deploy/edge.py
cat > /etc/systemd/system/robofight-edge.service <<'UNIT'
[Unit]
Description=Restore RoboFight route after shared Caddy reloads
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
WorkingDirectory=/opt/robofight
ExecStart=/usr/bin/python3 /opt/robofight/deploy/edge.py
UNIT
cat > /etc/systemd/system/robofight-edge.timer <<'UNIT'
[Unit]
Description=Check RoboFight HTTPS routing

[Timer]
OnBootSec=45s
OnUnitInactiveSec=1min
AccuracySec=5s

[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now robofight-edge.timer
echo "Waiting for Caddy to obtain its HTTPS certificate..."
curl --resolve robo.tinfo.space:443:127.0.0.1 --retry 12 --retry-delay 5 --retry-all-errors --max-time 10 -fsS https://robo.tinfo.space/api/health | grep -F robofight
echo "HTTPS ready at https://robo.tinfo.space"
