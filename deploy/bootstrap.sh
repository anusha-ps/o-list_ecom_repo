#!/usr/bin/env bash
# Ubuntu 22.04/24.04 on AWS EC2 or OCI Compute. Run as the default ubuntu user: bash bootstrap.sh
set -euo pipefail
REPO_URL="${REPO_URL:-https://github.com/anusha-ps/o-list_ecom_repo.git}"
APP_DIR="$HOME/o-list_ecom_repo"

if [ "$(free -m | awk '/Mem:/{print $2}')" -lt 3000 ] && ! grep -q swapfile /proc/swaps; then
  sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile >/dev/null && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi
sudo apt-get install -y -q unzip git >/dev/null

[ -d "$APP_DIR/.git" ] || git clone "$REPO_URL" "$APP_DIR"
cd "$APP_DIR" && git pull -q

if [ ! -f data/raw/olist_orders_dataset.csv ]; then
  # Kaggle can refuse anonymous downloads from cloud IPs; then scp olist.zip to /tmp and rerun
  [ -f /tmp/olist.zip ] || curl -fsSL -o /tmp/olist.zip https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce
  unzip -o -q /tmp/olist.zip -d data/raw && rm /tmp/olist.zip
fi
[ -f .env ] || cp .env.example .env
PUBLIC_IP=$(curl -fsS --max-time 5 https://checkip.amazonaws.com || true)
if curl -fsS --max-time 2 -X PUT http://169.254.169.254/latest/api/token -H "X-aws-ec2-metadata-token-ttl-seconds: 60" >/dev/null; then
  ENV_NAME="AWS EC2 / Docker Compose"
else
  ENV_NAME="OCI Compute / Docker Compose"
fi
sed -i "/^DEPLOYMENT_ENV=/d; /^PUBLIC_API_URL=/d" .env
printf 'DEPLOYMENT_ENV=%s\nPUBLIC_API_URL=http://%s:8000\n' "$ENV_NAME" "${PUBLIC_IP:-localhost}" >> .env

# OCI Ubuntu images ship an iptables REJECT rule; AWS images don't
if grep -q REJECT <<< "$(sudo iptables -S INPUT)"; then
  for port in 8000 8501; do
    sudo iptables -C INPUT -p tcp --dport $port -j ACCEPT 2>/dev/null || \
      sudo iptables -I INPUT 1 -p tcp --dport $port -j ACCEPT
  done
  sudo sh -c 'command -v netfilter-persistent >/dev/null && netfilter-persistent save' || true
fi

sudo docker compose up --build -d
sudo docker compose exec -T api python -m member3_cloud_dataops.pipeline --force --trigger bootstrap

CRON="*/2 * * * * $APP_DIR/member3_cloud_dataops/scheduler.sh"
{ crontab -l 2>/dev/null | grep -v scheduler.sh || true; echo "$CRON"; } | crontab -
echo "Done. API: http://${PUBLIC_IP:-<public-ip>}:8000/docs  Dashboard: http://${PUBLIC_IP:-<public-ip>}:8501"
